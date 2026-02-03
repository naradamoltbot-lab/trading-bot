"""
Alpaca Broker Client for Stock Trading
"""
import asyncio
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging

try:
    from alpaca.trading.client import TradingClient
    from alpaca.trading.requests import MarketOrderRequest, LimitOrderRequest, StopLossRequest
    from alpaca.trading.enums import OrderSide as AlpacaOrderSide, TimeInForce, OrderStatus as AlpacaOrderStatus
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame
except ImportError:
    TradingClient = None

from .base import (
    BaseExchange, Order, Position, Balance, Ticker,
    OrderSide, OrderType, OrderStatus
)

logger = logging.getLogger(__name__)

class AlpacaClient(BaseExchange):
    """Alpaca broker integration for stocks"""
    
    def __init__(self, api_key: str, api_secret: str, paper: bool = True):
        super().__init__(api_key, api_secret, paper)
        self.trading_client = None
        self.data_client = None
        
    @property
    def name(self) -> str:
        return "Alpaca" + (" Paper" if self.paper else " Live")
    
    async def connect(self) -> bool:
        """Initialize connection to Alpaca"""
        if TradingClient is None:
            raise ImportError("alpaca-py is required. Install with: pip install alpaca-py")
        
        try:
            self.trading_client = TradingClient(
                api_key=self.api_key,
                secret_key=self.api_secret,
                paper=self.paper
            )
            
            self.data_client = StockHistoricalDataClient(
                api_key=self.api_key,
                secret_key=self.api_secret
            )
            
            # Test connection by getting account
            account = self.trading_client.get_account()
            self._connected = True
            logger.info(f"Connected to {self.name}. Account status: {account.status}")
            logger.info(f"Buying power: ${float(account.buying_power):,.2f}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to Alpaca: {e}")
            return False
    
    async def disconnect(self) -> None:
        """Close connection"""
        self.trading_client = None
        self.data_client = None
        self._connected = False
        logger.info(f"Disconnected from {self.name}")
    
    async def get_balance(self, asset: str = None) -> List[Balance]:
        """Get account balances"""
        try:
            account = self.trading_client.get_account()
            
            balances = [
                Balance(
                    asset="USD",
                    free=float(account.buying_power),
                    locked=float(account.portfolio_value) - float(account.buying_power),
                    total=float(account.portfolio_value)
                )
            ]
            
            return balances
            
        except Exception as e:
            logger.error(f"Error fetching balance: {e}")
            return []
    
    async def get_positions(self) -> List[Position]:
        """Get open positions"""
        try:
            positions_data = self.trading_client.get_all_positions()
            positions = []
            
            for pos in positions_data:
                positions.append(Position(
                    symbol=pos.symbol,
                    quantity=float(pos.qty),
                    entry_price=float(pos.avg_entry_price),
                    current_price=float(pos.current_price),
                    unrealized_pnl=float(pos.unrealized_pl),
                    unrealized_pnl_pct=float(pos.unrealized_plpc) * 100,
                    market_value=float(pos.market_value)
                ))
            
            return positions
            
        except Exception as e:
            logger.error(f"Error fetching positions: {e}")
            return []
    
    async def get_ticker(self, symbol: str) -> Ticker:
        """Get current price for symbol"""
        try:
            # Get latest quote
            from alpaca.data.requests import StockLatestQuoteRequest
            request = StockLatestQuoteRequest(symbol_or_symbols=symbol)
            quotes = self.data_client.get_stock_latest_quote(request)
            quote = quotes[symbol]
            
            return Ticker(
                symbol=symbol,
                bid=float(quote.bid_price),
                ask=float(quote.ask_price),
                last=(float(quote.bid_price) + float(quote.ask_price)) / 2,
                volume=0,  # Would need to fetch separately
                timestamp=datetime.utcnow()
            )
        except Exception as e:
            logger.error(f"Error fetching ticker for {symbol}: {e}")
            raise
    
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
        """Place a trade order"""
        try:
            alpaca_side = AlpacaOrderSide.BUY if side == OrderSide.BUY else AlpacaOrderSide.SELL
            
            if order_type == OrderType.MARKET:
                order_request = MarketOrderRequest(
                    symbol=symbol,
                    qty=quantity,
                    side=alpaca_side,
                    time_in_force=TimeInForce.DAY
                )
            else:
                order_request = LimitOrderRequest(
                    symbol=symbol,
                    qty=quantity,
                    side=alpaca_side,
                    time_in_force=TimeInForce.DAY,
                    limit_price=price
                )
            
            order_data = self.trading_client.submit_order(order_request)
            order = self._parse_order(order_data)
            logger.info(f"Order placed: {order}")
            
            return order
            
        except Exception as e:
            logger.error(f"Error placing order: {e}")
            raise
    
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an open order"""
        try:
            self.trading_client.cancel_order_by_id(order_id)
            logger.info(f"Order {order_id} cancelled")
            return True
        except Exception as e:
            logger.error(f"Error cancelling order {order_id}: {e}")
            return False
    
    async def get_order(self, order_id: str) -> Order:
        """Get order status"""
        try:
            order_data = self.trading_client.get_order_by_id(order_id)
            return self._parse_order(order_data)
        except Exception as e:
            logger.error(f"Error fetching order {order_id}: {e}")
            raise
    
    async def get_open_orders(self, symbol: str = None) -> List[Order]:
        """Get all open orders"""
        try:
            from alpaca.trading.requests import GetOrdersRequest
            from alpaca.trading.enums import QueryOrderStatus
            
            request = GetOrdersRequest(status=QueryOrderStatus.OPEN)
            orders_data = self.trading_client.get_orders(request)
            
            orders = [self._parse_order(o) for o in orders_data]
            
            if symbol:
                orders = [o for o in orders if o.symbol == symbol]
            
            return orders
            
        except Exception as e:
            logger.error(f"Error fetching open orders: {e}")
            return []
    
    async def get_historical_prices(
        self,
        symbol: str,
        interval: str = '1h',
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get historical OHLCV data"""
        try:
            from datetime import timedelta
            
            # Map interval to TimeFrame
            interval_map = {
                '1m': TimeFrame.Minute,
                '5m': TimeFrame(5, 'Min'),
                '15m': TimeFrame(15, 'Min'),
                '1h': TimeFrame.Hour,
                '1d': TimeFrame.Day,
            }
            
            timeframe = interval_map.get(interval, TimeFrame.Hour)
            
            request = StockBarsRequest(
                symbol_or_symbols=symbol,
                timeframe=timeframe,
                limit=limit
            )
            
            bars = self.data_client.get_stock_bars(request)
            
            result = []
            for bar in bars[symbol]:
                result.append({
                    'timestamp': bar.timestamp.timestamp() * 1000,
                    'open': float(bar.open),
                    'high': float(bar.high),
                    'low': float(bar.low),
                    'close': float(bar.close),
                    'volume': float(bar.volume)
                })
            
            return result
            
        except Exception as e:
            logger.error(f"Error fetching historical prices: {e}")
            return []
    
    def _parse_order(self, order_data) -> Order:
        """Parse Alpaca order response to Order object"""
        status_map = {
            AlpacaOrderStatus.NEW: OrderStatus.OPEN,
            AlpacaOrderStatus.ACCEPTED: OrderStatus.OPEN,
            AlpacaOrderStatus.PENDING_NEW: OrderStatus.PENDING,
            AlpacaOrderStatus.FILLED: OrderStatus.FILLED,
            AlpacaOrderStatus.CANCELED: OrderStatus.CANCELLED,
            AlpacaOrderStatus.REJECTED: OrderStatus.REJECTED,
        }
        
        return Order(
            id=str(order_data.id),
            symbol=order_data.symbol,
            side=OrderSide.BUY if order_data.side == AlpacaOrderSide.BUY else OrderSide.SELL,
            order_type=OrderType.MARKET if order_data.type.value == 'market' else OrderType.LIMIT,
            quantity=float(order_data.qty),
            price=float(order_data.limit_price) if order_data.limit_price else None,
            status=status_map.get(order_data.status, OrderStatus.PENDING),
            filled_qty=float(order_data.filled_qty) if order_data.filled_qty else 0,
            avg_fill_price=float(order_data.filled_avg_price) if order_data.filled_avg_price else 0,
            created_at=order_data.created_at
        )
