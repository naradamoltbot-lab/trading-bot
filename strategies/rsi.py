"""
RSI (Relative Strength Index) Strategy

Buy when oversold (RSI < 30), sell when overbought (RSI > 70).
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging

from .base import BaseStrategy, TradeSignal, Signal

logger = logging.getLogger(__name__)

class RSIStrategy(BaseStrategy):
    """
    RSI Strategy
    
    Parameters:
        period: RSI calculation period (default: 14)
        oversold: RSI level considered oversold (default: 30)
        overbought: RSI level considered overbought (default: 70)
    """
    
    def __init__(self, symbols: List[str], params: Dict[str, Any] = None):
        default_params = {
            'period': 14,
            'oversold': 30,
            'overbought': 70
        }
        if params:
            default_params.update(params)
        
        super().__init__(
            name="RSI",
            symbols=symbols,
            params=default_params
        )
    
    def calculate_rsi(self, closes: List[float], period: int) -> Optional[float]:
        """Calculate RSI from closing prices"""
        if len(closes) < period + 1:
            return None
        
        # Calculate price changes
        deltas = [closes[i] - closes[i-1] for i in range(1, len(closes))]
        
        # Get recent deltas for the period
        recent_deltas = deltas[-(period):]
        
        # Separate gains and losses
        gains = [d if d > 0 else 0 for d in recent_deltas]
        losses = [-d if d < 0 else 0 for d in recent_deltas]
        
        # Calculate average gain and loss
        avg_gain = sum(gains) / period
        avg_loss = sum(losses) / period
        
        if avg_loss == 0:
            return 100.0  # All gains, no losses
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        return rsi
    
    async def analyze(
        self,
        symbol: str,
        current_price: float,
        historical_data: List[Dict[str, Any]],
        positions: Dict[str, float]
    ) -> Optional[TradeSignal]:
        """Generate signal based on RSI levels"""
        
        period = self.params['period']
        oversold = self.params['oversold']
        overbought = self.params['overbought']
        
        # Need enough data
        if len(historical_data) < period + 1:
            return None
        
        closes = [candle['close'] for candle in historical_data]
        rsi = self.calculate_rsi(closes, period)
        
        if rsi is None:
            return None
        
        signal = Signal.HOLD
        strength = 0.0
        reason = ""
        
        # Oversold - potential buy
        if rsi < oversold:
            signal = Signal.BUY
            # Stronger signal the more oversold
            strength = (oversold - rsi) / oversold
            strength = min(0.5 + strength * 0.5, 1.0)
            reason = f"RSI oversold: {rsi:.1f} < {oversold} (buy signal)"
            logger.info(f"📈 {symbol}: {reason}")
        
        # Overbought - potential sell
        elif rsi > overbought:
            signal = Signal.SELL
            # Stronger signal the more overbought
            strength = (rsi - overbought) / (100 - overbought)
            strength = min(0.5 + strength * 0.5, 1.0)
            reason = f"RSI overbought: {rsi:.1f} > {overbought} (sell signal)"
            logger.info(f"📉 {symbol}: {reason}")
        
        else:
            return None  # RSI in neutral zone
        
        # Only sell if we have a position
        if signal == Signal.SELL:
            holding = positions.get(symbol, 0)
            if holding <= 0:
                return None
        
        return TradeSignal(
            symbol=symbol,
            signal=signal,
            strength=strength,
            reason=reason,
            timestamp=datetime.utcnow(),
            metadata={
                'rsi': rsi,
                'current_price': current_price
            }
        )
