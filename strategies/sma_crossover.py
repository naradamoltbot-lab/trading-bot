"""
Simple Moving Average Crossover Strategy

Classic strategy: Buy when fast MA crosses above slow MA, sell when it crosses below.
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging

from .base import BaseStrategy, TradeSignal, Signal

logger = logging.getLogger(__name__)

class SMACrossoverStrategy(BaseStrategy):
    """
    SMA Crossover Strategy
    
    Parameters:
        fast_period: Fast moving average period (default: 10)
        slow_period: Slow moving average period (default: 20)
        min_strength: Minimum signal strength to trade (default: 0.6)
    """
    
    def __init__(self, symbols: List[str], params: Dict[str, Any] = None):
        default_params = {
            'fast_period': 10,
            'slow_period': 20,
            'min_strength': 0.6
        }
        if params:
            default_params.update(params)
        
        super().__init__(
            name="SMA Crossover",
            symbols=symbols,
            params=default_params
        )
        
        # Track previous MA values for crossover detection
        self.prev_fast_ma: Dict[str, float] = {}
        self.prev_slow_ma: Dict[str, float] = {}
    
    async def analyze(
        self,
        symbol: str,
        current_price: float,
        historical_data: List[Dict[str, Any]],
        positions: Dict[str, float]
    ) -> Optional[TradeSignal]:
        """Generate signal based on SMA crossover"""
        
        fast_period = self.params['fast_period']
        slow_period = self.params['slow_period']
        
        # Need enough data for slow MA
        if len(historical_data) < slow_period:
            logger.debug(f"{symbol}: Not enough data ({len(historical_data)}/{slow_period})")
            return None
        
        # Calculate moving averages using closing prices
        closes = [candle['close'] for candle in historical_data]
        
        fast_ma = sum(closes[-fast_period:]) / fast_period
        slow_ma = sum(closes[-slow_period:]) / slow_period
        
        # Get previous values
        prev_fast = self.prev_fast_ma.get(symbol, fast_ma)
        prev_slow = self.prev_slow_ma.get(symbol, slow_ma)
        
        # Update stored values
        self.prev_fast_ma[symbol] = fast_ma
        self.prev_slow_ma[symbol] = slow_ma
        
        # Check for crossover
        signal = Signal.HOLD
        strength = 0.0
        reason = ""
        
        # Bullish crossover: fast crosses above slow
        if prev_fast <= prev_slow and fast_ma > slow_ma:
            signal = Signal.BUY
            # Strength based on distance between MAs
            strength = min((fast_ma - slow_ma) / slow_ma * 100, 1.0)
            strength = max(0.5 + strength, 0.5)  # Ensure minimum 0.5 for crossovers
            reason = f"Bullish crossover: Fast MA ({fast_ma:.2f}) crossed above Slow MA ({slow_ma:.2f})"
            logger.info(f"📈 {symbol}: {reason}")
        
        # Bearish crossover: fast crosses below slow
        elif prev_fast >= prev_slow and fast_ma < slow_ma:
            signal = Signal.SELL
            # Strength based on distance between MAs
            strength = min((slow_ma - fast_ma) / slow_ma * 100, 1.0)
            strength = max(0.5 + strength, 0.5)
            reason = f"Bearish crossover: Fast MA ({fast_ma:.2f}) crossed below Slow MA ({slow_ma:.2f})"
            logger.info(f"📉 {symbol}: {reason}")
        
        # No crossover but still generate HOLD signal with trend info
        else:
            if fast_ma > slow_ma:
                reason = f"Uptrend: Fast MA ({fast_ma:.2f}) > Slow MA ({slow_ma:.2f})"
            else:
                reason = f"Downtrend: Fast MA ({fast_ma:.2f}) < Slow MA ({slow_ma:.2f})"
            return None  # No action needed
        
        # Only generate sell signal if we hold the asset
        if signal == Signal.SELL:
            holding = positions.get(symbol, 0)
            if holding <= 0:
                return None  # Can't sell what we don't have
        
        return TradeSignal(
            symbol=symbol,
            signal=signal,
            strength=strength,
            reason=reason,
            timestamp=datetime.utcnow(),
            metadata={
                'fast_ma': fast_ma,
                'slow_ma': slow_ma,
                'current_price': current_price
            }
        )
