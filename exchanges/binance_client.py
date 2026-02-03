"""
Binance Exchange Client
"""
import asyncio
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging

try:
    import ccxt.async_support as ccxt
except ImportError:
    ccxt = None

from .base import (
    BaseExchange, Order, Position, Balance, Ticker,
    OrderSide, OrderType, OrderStatus
)

logger = logging.getLogger(__name__)

class BinanceClient(BaseExchange):
    """Binance exchange integration using ccxt"""
    
    def __init__(self, api_key: str, api_secret: str, paper: bool = True):
        super().__init__(api_key, api_secret, paper)
        self.exchange = None
        
    @property
    def name(self) -> str:
        return "Binance" + (" Testnet" if self.paper else "")
    
    async def connect(self) -> bool:
        """Initialize connection to Binance"""
        if ccxt is None:
            raise ImportError("ccxt is required. Install with: pip install ccxt")
        
        try:
            config = {
                'apiKey': self.api_key,
                'secret': self.api_secret,
                'sandbox': self.paper,  # Use testnet
                'enableRateLimit': True,
                'options': {
                    'defaultType': 'spot',
                }
            }
            
            self.exchange = ccxt.binance(config)
            
            if self.paper:
                self.exchange.set_sandbox_mode(True)
            
            # Test connection
            await self.exchange.load_markets()
            self._connected = True
            logger.info(f"Connected to {self.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to Binance: {e}")
            return False
    
    async def disconnect(self) -> None:
        """Close connection"""
        if self.exchange:
            await self.exchange.close()
            self._connected = False
            logger.info(f"Disconnected from {self.name}")
    
    async def get_balance(self, asset: str = None) -> List[Balance]:
        """Get account balances"""
        try:
            balance_data = await self.exchange.fetch_balance()
            balances = []
            
            for currency, data in balance_data.items():
                if isinstance(data, dict) and 'free' in data:
                    total = float(data.get('total', 0) or 0)
                    if total > 0 or currency == asset:
                        balances.append(Balance(
                            asset=currency,
                            free=float(data.get('free', 0) or 0),
                            locked=float(data.get('used', 0) or 0),
                            total=total
                        ))
            
            if asset:
                balances = [b for b in balances if b.asset == asset]
            
            return balances
            
        except Exception as e:
            logger.error(f"Error fetching balance: {e}")
            return []
    
    async def get_positions(self) -> List[Position]:
        """Get open positions (spot = non-zero balances)"""
        balances = await self.get_balance()
        positions = []
        
        for bal in balances:
            if bal.total > 0 and bal.asset != 'USDT':
                symbol = f"{bal.asset}/USDT"
                try:
                    ticker = await self.get_ticker(symbol)
                    market_value = bal.total * ticker.last
                    # For spot, we don't track entry price easily
                    positions.append(Position(
                        symbol=symbol,
                        quantity=bal.total,
                        entry_price=0,  # Would need to track separately
                        current_price=ticker.last,
                        unrealized_pnl=0,
                        unrealized_pnl_pct=0,
                        market_value=market_value
                    ))
                except:
                    pass
        
        return positions
    
    async def get_ticker(self, symbol: str) -> Ticker:
        """Get current price for symbol"""
        try:
            ticker_data = await self.exchange.fetch_ticker(symbol)
            return Ticker(
                symbol=symbol,
                bid=float(ticker_data.get('bid', 0) or 0),
                ask=float(ticker_data.get('ask', 0) or 0),
                last=float(ticker_data.get('last', 0) or 0),
                volume=float(ticker_data.get('baseVolume', 0) or 0),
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
            ccxt_type = 'market' if order_type == OrderType.MARKET else 'limit'
            ccxt_side = side.value
            
            params = {}
            
            order_data = await self.exchange.create_order(
                symbol=symbol,
                type=ccxt_type,
                side=ccxt_side,
                amount=quantity,
                price=price,
                params=params
            )
            
            order = self._parse_order(order_data)
            logger.info(f"Order placed: {order}")
            
            # TODO: Place separate stop loss / take profit orders if specified
            
            return order
            
        except Exception as e:
            logger.error(f"Error placing order: {e}")
            raise
    
    async def cancel_order(self, order_id: str, symbol: str = None) -> bool:
        """Cancel an open order"""
        try:
            await self.exchange.cancel_order(order_id, symbol)
            logger.info(f"Order {order_id} cancelled")
            return True
        except Exception as e:
            logger.error(f"Error cancelling order {order_id}: {e}")
            return False
    
    async def get_order(self, order_id: str, symbol: str = None) -> Order:
        """Get order status"""
        try:
            order_data = await self.exchange.fetch_order(order_id, symbol)
            return self._parse_order(order_data)
        except Exception as e:
            logger.error(f"Error fetching order {order_id}: {e}")
            raise
    
    async def get_open_orders(self, symbol: str = None) -> List[Order]:
        """Get all open orders"""
        try:
            orders_data = await self.exchange.fetch_open_orders(symbol)
            return [self._parse_order(o) for o in orders_data]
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
            ohlcv = await self.exchange.fetch_ohlcv(symbol, interval, limit=limit)
            
            return [
                {
                    'timestamp': candle[0],
                    'open': candle[1],
                    'high': candle[2],
                    'low': candle[3],
                    'close': candle[4],
                    'volume': candle[5]
                }
                for candle in ohlcv
            ]
        except Exception as e:
            logger.error(f"Error fetching historical prices: {e}")
            return []
    
    def _parse_order(self, order_data: dict) -> Order:
        """Parse ccxt order response to Order object"""
        status_map = {
            'open': OrderStatus.OPEN,
            'closed': OrderStatus.FILLED,
            'canceled': OrderStatus.CANCELLED,
            'cancelled': OrderStatus.CANCELLED,
            'rejected': OrderStatus.REJECTED,
        }
        
        return Order(
            id=str(order_data['id']),
            symbol=order_data['symbol'],
            side=OrderSide.BUY if order_data['side'] == 'buy' else OrderSide.SELL,
            order_type=OrderType.MARKET if order_data['type'] == 'market' else OrderType.LIMIT,
            quantity=float(order_data['amount'] or 0),
            price=float(order_data['price'] or 0) if order_data.get('price') else None,
            status=status_map.get(order_data['status'], OrderStatus.PENDING),
            filled_qty=float(order_data.get('filled', 0) or 0),
            avg_fill_price=float(order_data.get('average', 0) or 0),
            created_at=datetime.fromtimestamp(order_data['timestamp'] / 1000) if order_data.get('timestamp') else datetime.utcnow()
        )
