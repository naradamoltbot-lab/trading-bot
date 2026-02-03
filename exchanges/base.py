"""
Base Exchange Interface
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime

class OrderSide(Enum):
    BUY = "buy"
    SELL = "sell"

class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"

class OrderStatus(Enum):
    PENDING = "pending"
    OPEN = "open"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"

@dataclass
class Order:
    """Represents a trade order"""
    id: str
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: float
    price: Optional[float]
    status: OrderStatus
    filled_qty: float = 0.0
    avg_fill_price: float = 0.0
    created_at: datetime = None
    updated_at: datetime = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        self.updated_at = self.created_at

@dataclass
class Position:
    """Represents an open position"""
    symbol: str
    quantity: float
    entry_price: float
    current_price: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    market_value: float

@dataclass
class Balance:
    """Account balance for an asset"""
    asset: str
    free: float       # Available to trade
    locked: float     # In open orders
    total: float      # free + locked

@dataclass 
class Ticker:
    """Current price data for a symbol"""
    symbol: str
    bid: float
    ask: float
    last: float
    volume: float
    timestamp: datetime

class BaseExchange(ABC):
    """Abstract base class for exchange integrations"""
    
    def __init__(self, api_key: str, api_secret: str, paper: bool = True):
        self.api_key = api_key
        self.api_secret = api_secret
        self.paper = paper
        self._connected = False
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Exchange name"""
        pass
    
    @abstractmethod
    async def connect(self) -> bool:
        """Initialize connection to exchange"""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection"""
        pass
    
    @abstractmethod
    async def get_balance(self, asset: str = None) -> List[Balance]:
        """Get account balances"""
        pass
    
    @abstractmethod
    async def get_positions(self) -> List[Position]:
        """Get open positions"""
        pass
    
    @abstractmethod
    async def get_ticker(self, symbol: str) -> Ticker:
        """Get current price for symbol"""
        pass
    
    @abstractmethod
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
        pass
    
    @abstractmethod
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an open order"""
        pass
    
    @abstractmethod
    async def get_order(self, order_id: str) -> Order:
        """Get order status"""
        pass
    
    @abstractmethod
    async def get_open_orders(self, symbol: str = None) -> List[Order]:
        """Get all open orders"""
        pass
    
    @abstractmethod
    async def get_historical_prices(
        self,
        symbol: str,
        interval: str,  # '1m', '5m', '1h', '1d'
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get historical OHLCV data"""
        pass
