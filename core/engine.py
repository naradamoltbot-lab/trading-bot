"""
Trading Engine - Main bot logic
"""
import asyncio
import logging
from datetime import datetime
from typing import List, Dict, Optional, Any
from uuid import uuid4

from exchanges import BaseExchange, BinanceClient, AlpacaClient, OrderSide, OrderType
from strategies import BaseStrategy, TradeSignal, Signal
from .portfolio import Portfolio, Trade
from .risk import RiskManager
from config import Settings, TradingMode

logger = logging.getLogger(__name__)

class TradingEngine:
    """Main trading bot engine"""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.exchanges: Dict[str, BaseExchange] = {}
        self.strategies: List[BaseStrategy] = []
        self.portfolio = Portfolio(
            data_dir=settings.data_dir,
            initial_capital=10000.0  # Will be updated from exchange balances
        )
        self.risk_manager = RiskManager(settings.risk)
        self.running = False
        self._notify_callback = None
    
    def set_notify_callback(self, callback):
        """Set callback for notifications"""
        self._notify_callback = callback
    
    async def notify(self, message: str, level: str = "info"):
        """Send notification"""
        if self._notify_callback:
            await self._notify_callback(message, level)
        logger.log(getattr(logging, level.upper(), logging.INFO), message)
    
    async def initialize(self) -> bool:
        """Initialize exchanges and connections"""
        success = True
        
        # Initialize Binance
        if self.settings.binance.api_key:
            binance = BinanceClient(
                api_key=self.settings.binance.api_key,
                api_secret=self.settings.binance.api_secret,
                paper=self.settings.binance.testnet
            )
            if await binance.connect():
                self.exchanges['binance'] = binance
                await self.notify(f"✅ Connected to {binance.name}")
            else:
                await self.notify(f"❌ Failed to connect to Binance", "error")
                success = False
        
        # Initialize Alpaca
        if self.settings.alpaca.api_key:
            alpaca = AlpacaClient(
                api_key=self.settings.alpaca.api_key,
                api_secret=self.settings.alpaca.api_secret,
                paper=self.settings.alpaca.paper
            )
            if await alpaca.connect():
                self.exchanges['alpaca'] = alpaca
                await self.notify(f"✅ Connected to {alpaca.name}")
            else:
                await self.notify(f"❌ Failed to connect to Alpaca", "error")
                success = False
        
        if not self.exchanges:
            await self.notify("⚠️ No exchanges configured!", "warning")
            success = False
        
        return success
    
    def add_strategy(self, strategy: BaseStrategy) -> None:
        """Add a trading strategy"""
        self.strategies.append(strategy)
        logger.info(f"Added strategy: {strategy.name}")
    
    async def run(self) -> None:
        """Main trading loop"""
        self.running = True
        await self.notify("🚀 Trading bot started!")
        
        mode_str = "PAPER" if self.settings.mode == TradingMode.PAPER else "LIVE"
        await self.notify(f"Mode: {mode_str} | Check interval: {self.settings.check_interval_seconds}s")
        
        while self.running:
            try:
                await self._trading_cycle()
            except Exception as e:
                logger.exception(f"Error in trading cycle: {e}")
                await self.notify(f"❌ Error: {e}", "error")
            
            await asyncio.sleep(self.settings.check_interval_seconds)
    
    async def stop(self) -> None:
        """Stop the trading bot"""
        self.running = False
        await self.notify("🛑 Trading bot stopping...")
        
        # Disconnect from exchanges
        for name, exchange in self.exchanges.items():
            await exchange.disconnect()
        
        await self.notify("Trading bot stopped")
    
    async def _trading_cycle(self) -> None:
        """Execute one trading cycle"""
        
        # Get current portfolio value
        total_value = await self._get_portfolio_value()
        positions = await self._get_all_positions()
        
        # Process each exchange
        for exchange_name, exchange in self.exchanges.items():
            symbols = self._get_symbols_for_exchange(exchange_name)
            
            for symbol in symbols:
                await self._process_symbol(exchange, symbol, total_value, positions)
    
    async def _process_symbol(
        self,
        exchange: BaseExchange,
        symbol: str,
        portfolio_value: float,
        positions: Dict[str, float]
    ) -> None:
        """Process a single symbol through all strategies"""
        
        try:
            # Get current price and historical data
            ticker = await exchange.get_ticker(symbol)
            historical = await exchange.get_historical_prices(symbol, '1h', 100)
            
            if not historical:
                return
            
            # Run each strategy
            for strategy in self.strategies:
                if not strategy.enabled or symbol not in strategy.symbols:
                    continue
                
                signal = await strategy.analyze(
                    symbol=symbol,
                    current_price=ticker.last,
                    historical_data=historical,
                    positions=positions
                )
                
                if signal and strategy.should_trade(signal):
                    await self._execute_signal(
                        exchange=exchange,
                        signal=signal,
                        portfolio_value=portfolio_value,
                        positions=positions
                    )
        
        except Exception as e:
            logger.error(f"Error processing {symbol}: {e}")
    
    async def _execute_signal(
        self,
        exchange: BaseExchange,
        signal: TradeSignal,
        portfolio_value: float,
        positions: Dict[str, float]
    ) -> None:
        """Execute a trading signal"""
        
        # Get current positions count
        current_positions = len([v for v in positions.values() if v > 0])
        
        # Calculate quantity if not specified
        quantity = signal.suggested_quantity
        if quantity is None:
            # Use a portion of portfolio based on signal strength
            position_value = portfolio_value * (self.settings.risk.max_position_size_pct / 100)
            position_value *= signal.strength  # Scale by confidence
            quantity = position_value / (signal.metadata.get('current_price', 1))
        
        # Risk check
        risk_check = self.risk_manager.check_trade(
            symbol=signal.symbol,
            side=signal.signal.value,
            quantity=quantity,
            price=signal.metadata.get('current_price', 0),
            portfolio_value=portfolio_value,
            current_positions=current_positions
        )
        
        if not risk_check.allowed:
            logger.warning(f"Trade blocked by risk manager: {risk_check.reason}")
            await self.notify(f"⚠️ Trade blocked: {signal.symbol} - {risk_check.reason}")
            return
        
        # Use adjusted quantity if risk manager modified it
        if risk_check.adjusted_quantity:
            quantity = risk_check.adjusted_quantity
        
        # Execute the trade
        side = OrderSide.BUY if signal.signal == Signal.BUY else OrderSide.SELL
        
        try:
            order = await exchange.place_order(
                symbol=signal.symbol,
                side=side,
                quantity=quantity,
                order_type=OrderType.MARKET
            )
            
            # Record the trade
            trade = Trade(
                id=str(uuid4()),
                symbol=signal.symbol,
                side=signal.signal.value,
                quantity=quantity,
                price=order.avg_fill_price or signal.metadata.get('current_price', 0),
                timestamp=datetime.utcnow(),
                exchange=exchange.name,
                fees=0  # TODO: Calculate from order response
            )
            self.portfolio.record_trade(trade)
            
            # Notify
            emoji = "🟢" if side == OrderSide.BUY else "🔴"
            msg = f"{emoji} {side.value.upper()} {quantity:.4f} {signal.symbol} @ ${trade.price:.2f}\n"
            msg += f"Strategy: {signal.reason}"
            await self.notify(msg)
            
        except Exception as e:
            logger.error(f"Failed to execute trade: {e}")
            await self.notify(f"❌ Trade failed: {signal.symbol} - {e}", "error")
    
    async def _get_portfolio_value(self) -> float:
        """Get total portfolio value across all exchanges"""
        total = 0.0
        
        for exchange in self.exchanges.values():
            balances = await exchange.get_balance()
            for bal in balances:
                if bal.asset in ['USD', 'USDT', 'USDC']:
                    total += bal.total
                else:
                    # Get USD value of other assets
                    try:
                        ticker = await exchange.get_ticker(f"{bal.asset}/USDT")
                        total += bal.total * ticker.last
                    except:
                        pass
        
        return total or 10000.0  # Default for paper trading
    
    async def _get_all_positions(self) -> Dict[str, float]:
        """Get all positions across exchanges"""
        positions = {}
        
        for exchange in self.exchanges.values():
            exchange_positions = await exchange.get_positions()
            for pos in exchange_positions:
                positions[pos.symbol] = positions.get(pos.symbol, 0) + pos.quantity
        
        return positions
    
    def _get_symbols_for_exchange(self, exchange_name: str) -> List[str]:
        """Get trading symbols for an exchange"""
        if exchange_name == 'binance':
            return self.settings.binance.symbols
        elif exchange_name == 'alpaca':
            return self.settings.alpaca.symbols
        return []
    
    async def get_status(self) -> Dict[str, Any]:
        """Get current bot status"""
        portfolio_value = await self._get_portfolio_value()
        positions = await self._get_all_positions()
        
        return {
            'running': self.running,
            'mode': self.settings.mode.value,
            'exchanges': list(self.exchanges.keys()),
            'strategies': [s.name for s in self.strategies if s.enabled],
            'portfolio_value': portfolio_value,
            'positions': positions,
            'risk': self.risk_manager.get_status(portfolio_value),
            'daily_summary': self.portfolio.get_daily_summary()
        }
