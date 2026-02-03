"""
Trading Bot Configuration
"""
from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum

class TradingMode(Enum):
    PAPER = "paper"      # Simulated trading
    LIVE = "live"        # Real money

class Market(Enum):
    CRYPTO = "crypto"
    STOCK = "stock"

@dataclass
class RiskSettings:
    """Risk management configuration"""
    max_position_size_pct: float = 5.0       # Max % of portfolio per trade
    max_daily_loss_pct: float = 3.0          # Stop trading if daily loss exceeds this
    max_open_positions: int = 10             # Maximum concurrent positions
    stop_loss_pct: float = 2.0               # Default stop loss %
    take_profit_pct: float = 5.0             # Default take profit %
    trailing_stop_pct: Optional[float] = None  # Optional trailing stop

@dataclass
class BinanceSettings:
    """Binance exchange configuration"""
    api_key: str = ""
    api_secret: str = ""
    testnet: bool = True  # Use testnet for paper trading
    base_url: str = "https://testnet.binance.vision"  # Testnet URL
    symbols: List[str] = field(default_factory=lambda: ["BTC/USDT", "ETH/USDT"])

@dataclass 
class AlpacaSettings:
    """Alpaca broker configuration"""
    api_key: str = ""
    api_secret: str = ""
    paper: bool = True  # Use paper trading
    base_url: str = "https://paper-api.alpaca.markets"  # Paper trading URL
    symbols: List[str] = field(default_factory=lambda: ["AAPL", "GOOGL", "MSFT", "TSLA"])

@dataclass
class NotificationSettings:
    """Alert/notification configuration"""
    enabled: bool = True
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    discord_webhook: str = ""
    notify_on_trade: bool = True
    notify_on_error: bool = True
    notify_daily_summary: bool = True

@dataclass
class Settings:
    """Main configuration"""
    mode: TradingMode = TradingMode.PAPER
    risk: RiskSettings = field(default_factory=RiskSettings)
    binance: BinanceSettings = field(default_factory=BinanceSettings)
    alpaca: AlpacaSettings = field(default_factory=AlpacaSettings)
    notifications: NotificationSettings = field(default_factory=NotificationSettings)
    
    # General settings
    check_interval_seconds: int = 60  # How often to check for signals
    log_level: str = "INFO"
    data_dir: str = "data"
    log_dir: str = "logs"

# Default settings instance
settings = Settings()
