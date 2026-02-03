"""
Simulated Exchange for Testing - No API keys required
"""
import asyncio
import random
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from uuid import uuid4
import logging

from .base import (
    BaseExchange, Order, Position, Balance, Ticker,
    OrderSide, OrderType, OrderStatus
)

logger = logging.getLogger(__name__)

class SimulatedExchange(BaseExchange):
    """
    Simulated exchange for testing strategies without real API keys.
    Generates realistic price movements and executes paper trades.
    """
    
    def __init__(
        self,
        name: str = "Simulator",
        initial_balance: float = 10000.0,
        symbols: List[str] = None,
        volatility: float = 0.02  # 2% price volatility
    ):
        super().__init__("", "", paper=True)
        self._name = name
        self.initial_balance = initial_balance
        self.symbols = symbols or ["BTC/USDT", "ETH/USDT", "AAPL", "TSLA"]
        self.volatility = volatility
        
        # Simulated state
        self.cash = initial_balance
        self.holdings: Dict[str, float] = {}  # symbol -> quantity
        self.orders: Dict[str, Order] = {}
        self.prices: Dict[str, float] = {}
        self.price_history: Dict[str, List[Dict]] = {}
        
        # Initialize prices
        self._init_prices()
    
    def _init_prices(self):
        """Initialize starting prices for symbols"""
        default_prices = {
            "BTC/USDT": 67500.0,
            "ETH/USDT": 3450.0,
            "SOL/USDT": 145.0,
            "AAPL": 195.0,
            "GOOGL": 175.0,
            "MSFT": 420.0,
            "TSLA": 250.0,
        }
        
        for symbol in self.symbols:
            self.prices[symbol] = default_prices.get(symbol, 100.0)
            self.price_history[symbol] = self._generate_history(symbol)
    
    def _generate_history(self, symbol: str, periods: int = 100) -> List[Dict]:
        """Generate fake historical data"""
        history = []
        price = self.prices[symbol]
        now = datetime.utcnow()
        
        for i in range(periods, 0, -1):
            # Random walk
            change = random.gauss(0, self.volatility)
            price = price * (1 + change)
            
            high = price * (1 + random.uniform(0, 0.01))
            low = price * (1 - random.uniform(0, 0.01))
            open_price = price * (1 + random.gauss(0, 0.005))
            
            history.append({
                'timestamp': (now - timedelta(hours=i)).timestamp() * 1000,
                'open': open_price,
                'high': high,
                'low': low,
                'close': price,
                'volume': random.uniform(1000, 10000)
            })
        
        self.prices[symbol] = price
        return history
    
    def _update_price(self, symbol: str) -> float:
        """Simulate price movement"""
        if symbol not in self.prices:
            self.prices[symbol] = 100.0
        
        change = random.gauss(0, self.volatility / 10)  # Smaller changes per tick
        self.prices[symbol] *= (1 + change)
        
        # Update history
        if symbol in self.price_history:
            price = self.prices[symbol]
            self.price_history[symbol].append({
                'timestamp': datetime.utcnow().timestamp() * 1000,
                'open': price,
                'high': price * 1.001,
                'low': price * 0.999,
                'close': price,
                'volume': random.uniform(100, 1000)
            })
            # Keep last 200 candles
            self.price_history[symbol] = self.price_history[symbol][-200:]
        
        return self.prices[symbol]
    
    @property
    def name(self) -> str:
        return f"{self._name} (Simulated)"
    
    async def connect(self) -> bool:
        """Initialize simulated connection"""
        self._connected = True
        logger.info(f"Connected to {self.name} with ${self.initial_balance:,.2f}")
        return True
    
    async def disconnect(self) -> None:
        """Close simulated connection"""
        self._connected = False
        logger.info(f"Disconnected from {self.name}")
    
    async def get_balance(self, asset: str = None) -> List[Balance]:
        """Get simulated balances"""
        balances = [
            Balance(
                asset="USD" if "USDT" not in str(self.symbols) else "USDT",
                free=self.cash,
                locked=0,
                total=self.cash
            )
        ]
        
        for symbol, qty in self.holdings.items():
            if qty > 0:
                asset_name = symbol.split('/')[0] if '/' in symbol else symbol
                balances.append(Balance(
                    asset=asset_name,
                    free=qty,
                    locked=0,
                    total=qty
                ))
        
        return balances
    
    async def get_positions(self) -> List[Position]:
        """Get simulated positions"""
        positions = []
        
        for symbol, qty in self.holdings.items():
            if qty > 0:
                current_price = self._update_price(symbol)
                positions.append(Position(
                    symbol=symbol,
                    quantity=qty,
                    entry_price=0,  # Simplified
                    current_price=current_price,
                    unrealized_pnl=0,
                    unrealized_pnl_pct=0,
                    market_value=qty * current_price
                ))
        
        return positions
    
    async def get_ticker(self, symbol: str) -> Ticker:
        """Get simulated ticker"""
        price = self._update_price(symbol)
        spread = price * 0.001  # 0.1% spread
        
        return Ticker(
            symbol=symbol,
            bid=price - spread/2,
            ask=price + spread/2,
            last=price,
            volume=random.uniform(10000, 100000),
            timestamp=datetime.utcnow()
        )
    
    async def place_order(
        self,
        symbol: str,
        side: OrderSide,
        quantity: float,
        order_type: OrderType = OrderType.MARKET,
        price: Optional[float] = None,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None
    ) -> Order:
        """Execute simulated order"""
        current_price = self._update_price(symbol)
        fill_price = current_price
        
        # Simulate slippage
        slippage = random.uniform(0, 0.001)  # 0-0.1%
        if side == OrderSide.BUY:
            fill_price *= (1 + slippage)
        else:
            fill_price *= (1 - slippage)
        
        order_id = str(uuid4())[:8]
        
        # Execute trade
        if side == OrderSide.BUY:
            cost = quantity * fill_price
            if cost > self.cash:
                raise ValueError(f"Insufficient funds: need ${cost:.2f}, have ${self.cash:.2f}")
            
            self.cash -= cost
            self.holdings[symbol] = self.holdings.get(symbol, 0) + quantity
            logger.info(f"SIM BUY: {quantity:.4f} {symbol} @ ${fill_price:.2f} (cost: ${cost:.2f})")
            
        else:  # SELL
            current_holding = self.holdings.get(symbol, 0)
            if quantity > current_holding:
                raise ValueError(f"Insufficient holdings: need {quantity}, have {current_holding}")
            
            proceeds = quantity * fill_price
            self.cash += proceeds
            self.holdings[symbol] = current_holding - quantity
            logger.info(f"SIM SELL: {quantity:.4f} {symbol} @ ${fill_price:.2f} (proceeds: ${proceeds:.2f})")
        
        order = Order(
            id=order_id,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=fill_price,
            status=OrderStatus.FILLED,
            filled_qty=quantity,
            avg_fill_price=fill_price,
            created_at=datetime.utcnow()
        )
        
        self.orders[order_id] = order
        return order
    
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel simulated order"""
        if order_id in self.orders:
            self.orders[order_id].status = OrderStatus.CANCELLED
            return True
        return False
    
    async def get_order(self, order_id: str) -> Order:
        """Get simulated order"""
        if order_id not in self.orders:
            raise ValueError(f"Order {order_id} not found")
        return self.orders[order_id]
    
    async def get_open_orders(self, symbol: str = None) -> List[Order]:
        """Get open simulated orders"""
        orders = [o for o in self.orders.values() if o.status == OrderStatus.OPEN]
        if symbol:
            orders = [o for o in orders if o.symbol == symbol]
        return orders
    
    async def get_historical_prices(
        self,
        symbol: str,
        interval: str = '1h',
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get simulated historical data"""
        if symbol not in self.price_history:
            self.price_history[symbol] = self._generate_history(symbol)
        
        return self.price_history[symbol][-limit:]
    
    def get_portfolio_summary(self) -> Dict:
        """Get current portfolio state"""
        total_value = self.cash
        positions = []
        
        for symbol, qty in self.holdings.items():
            if qty > 0:
                price = self.prices.get(symbol, 0)
                value = qty * price
                total_value += value
                positions.append({
                    'symbol': symbol,
                    'quantity': qty,
                    'price': price,
                    'value': value
                })
        
        return {
            'cash': self.cash,
            'positions': positions,
            'total_value': total_value,
            'pnl': total_value - self.initial_balance,
            'pnl_pct': (total_value / self.initial_balance - 1) * 100
        }
