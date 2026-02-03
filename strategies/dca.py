"""
Dollar Cost Averaging (DCA) Strategy

Simple periodic buying regardless of price. Low risk, long-term approach.
"""
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import logging

from .base import BaseStrategy, TradeSignal, Signal

logger = logging.getLogger(__name__)

class DCAStrategy(BaseStrategy):
    """
    Dollar Cost Averaging Strategy
    
    Parameters:
        interval_hours: Hours between buys (default: 24 = daily)
        amount_usd: USD amount to buy each interval (default: 100)
    """
    
    def __init__(self, symbols: List[str], params: Dict[str, Any] = None):
        default_params = {
            'interval_hours': 24,
            'amount_usd': 100
        }
        if params:
            default_params.update(params)
        
        super().__init__(
            name="DCA",
            symbols=symbols,
            params=default_params
        )
        
        # Track last buy time per symbol
        self.last_buy: Dict[str, datetime] = {}
    
    async def analyze(
        self,
        symbol: str,
        current_price: float,
        historical_data: List[Dict[str, Any]],
        positions: Dict[str, float]
    ) -> Optional[TradeSignal]:
        """Generate buy signal if interval has passed"""
        
        interval_hours = self.params['interval_hours']
        amount_usd = self.params['amount_usd']
        
        now = datetime.utcnow()
        last = self.last_buy.get(symbol)
        
        # Check if interval has passed
        if last is not None:
            elapsed = now - last
            if elapsed < timedelta(hours=interval_hours):
                return None  # Not time yet
        
        # Time to buy
        quantity = amount_usd / current_price
        
        # Update last buy time
        self.last_buy[symbol] = now
        
        logger.info(f"📅 {symbol}: DCA buy triggered - ${amount_usd} = {quantity:.6f} units")
        
        return TradeSignal(
            symbol=symbol,
            signal=Signal.BUY,
            strength=0.7,  # Consistent moderate strength
            reason=f"DCA scheduled buy: ${amount_usd} every {interval_hours}h",
            timestamp=now,
            suggested_quantity=quantity,
            metadata={
                'amount_usd': amount_usd,
                'interval_hours': interval_hours,
                'current_price': current_price
            }
        )
