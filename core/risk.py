"""
Risk Management - Position sizing, stop losses, and limits
"""
from dataclasses import dataclass
from typing import Optional, Dict, List
from datetime import datetime, date
import logging

from config.settings import RiskSettings

logger = logging.getLogger(__name__)

@dataclass
class RiskCheck:
    """Result of a risk check"""
    allowed: bool
    reason: str = ""
    adjusted_quantity: Optional[float] = None
    stop_loss_price: Optional[float] = None
    take_profit_price: Optional[float] = None

class RiskManager:
    """Manages trading risk and enforces limits"""
    
    def __init__(self, settings: RiskSettings, initial_capital: float = 10000.0):
        self.settings = settings
        self.initial_capital = initial_capital
        self.daily_pnl: Dict[str, float] = {}  # date -> pnl
        self.open_positions: int = 0
        self.trading_halted = False
        self.halt_reason = ""
    
    def check_trade(
        self,
        symbol: str,
        side: str,  # 'buy' or 'sell'
        quantity: float,
        price: float,
        portfolio_value: float,
        current_positions: int
    ) -> RiskCheck:
        """Check if a trade passes risk rules"""
        
        # Check if trading is halted
        if self.trading_halted:
            return RiskCheck(
                allowed=False,
                reason=f"Trading halted: {self.halt_reason}"
            )
        
        # Check daily loss limit
        today = date.today().isoformat()
        daily_loss = self.daily_pnl.get(today, 0)
        max_daily_loss = portfolio_value * (self.settings.max_daily_loss_pct / 100)
        
        if daily_loss < -max_daily_loss:
            self.halt_trading(f"Daily loss limit exceeded: ${daily_loss:.2f}")
            return RiskCheck(
                allowed=False,
                reason=f"Daily loss limit exceeded (${daily_loss:.2f} / ${-max_daily_loss:.2f})"
            )
        
        # Check position count for buys
        if side == 'buy':
            if current_positions >= self.settings.max_open_positions:
                return RiskCheck(
                    allowed=False,
                    reason=f"Max positions reached ({current_positions}/{self.settings.max_open_positions})"
                )
        
        # Calculate position size limit
        trade_value = quantity * price
        max_position_value = portfolio_value * (self.settings.max_position_size_pct / 100)
        
        if trade_value > max_position_value:
            # Adjust quantity to fit within limits
            adjusted_qty = max_position_value / price
            logger.warning(
                f"Position size reduced: {quantity} -> {adjusted_qty:.4f} "
                f"(max {self.settings.max_position_size_pct}% of portfolio)"
            )
            quantity = adjusted_qty
        
        # Calculate stop loss and take profit prices
        if side == 'buy':
            stop_loss = price * (1 - self.settings.stop_loss_pct / 100)
            take_profit = price * (1 + self.settings.take_profit_pct / 100)
        else:
            stop_loss = price * (1 + self.settings.stop_loss_pct / 100)
            take_profit = price * (1 - self.settings.take_profit_pct / 100)
        
        return RiskCheck(
            allowed=True,
            adjusted_quantity=quantity,
            stop_loss_price=stop_loss,
            take_profit_price=take_profit
        )
    
    def record_pnl(self, pnl: float) -> None:
        """Record realized P&L for the day"""
        today = date.today().isoformat()
        self.daily_pnl[today] = self.daily_pnl.get(today, 0) + pnl
        logger.debug(f"Daily P&L updated: ${self.daily_pnl[today]:.2f}")
    
    def halt_trading(self, reason: str) -> None:
        """Halt all trading"""
        self.trading_halted = True
        self.halt_reason = reason
        logger.warning(f"🛑 TRADING HALTED: {reason}")
    
    def resume_trading(self) -> None:
        """Resume trading after halt"""
        self.trading_halted = False
        self.halt_reason = ""
        logger.info("✅ Trading resumed")
    
    def reset_daily_limits(self) -> None:
        """Reset daily counters (call at market open)"""
        today = date.today().isoformat()
        self.daily_pnl[today] = 0
        
        # Auto-resume if halted due to daily limit
        if "daily loss" in self.halt_reason.lower():
            self.resume_trading()
        
        logger.info("Daily limits reset")
    
    def get_status(self, portfolio_value: float) -> Dict:
        """Get current risk status"""
        today = date.today().isoformat()
        daily_pnl = self.daily_pnl.get(today, 0)
        max_daily_loss = portfolio_value * (self.settings.max_daily_loss_pct / 100)
        
        return {
            'trading_halted': self.trading_halted,
            'halt_reason': self.halt_reason,
            'daily_pnl': daily_pnl,
            'daily_loss_limit': -max_daily_loss,
            'daily_loss_remaining': max_daily_loss + daily_pnl,
            'max_position_size_pct': self.settings.max_position_size_pct,
            'max_position_value': portfolio_value * (self.settings.max_position_size_pct / 100),
            'stop_loss_pct': self.settings.stop_loss_pct,
            'take_profit_pct': self.settings.take_profit_pct
        }
