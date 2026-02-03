"""
Portfolio Management - Track positions, P&L, and performance
"""
import json
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime, date
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)

@dataclass
class Trade:
    """Record of an executed trade"""
    id: str
    symbol: str
    side: str  # 'buy' or 'sell'
    quantity: float
    price: float
    timestamp: datetime
    exchange: str
    fees: float = 0.0
    pnl: float = 0.0  # Realized P&L (for closing trades)
    
    def to_dict(self) -> dict:
        return {
            **asdict(self),
            'timestamp': self.timestamp.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'Trade':
        data['timestamp'] = datetime.fromisoformat(data['timestamp'])
        return cls(**data)

@dataclass
class PortfolioSnapshot:
    """Point-in-time portfolio state"""
    timestamp: datetime
    total_value: float
    cash: float
    positions_value: float
    daily_pnl: float
    daily_pnl_pct: float
    total_pnl: float
    total_pnl_pct: float

class Portfolio:
    """Track and manage portfolio state"""
    
    def __init__(self, data_dir: str = "data", initial_capital: float = 10000.0):
        self.data_dir = data_dir
        self.initial_capital = initial_capital
        self.trades: List[Trade] = []
        self.daily_snapshots: Dict[str, PortfolioSnapshot] = {}
        
        os.makedirs(data_dir, exist_ok=True)
        self._load_history()
    
    def record_trade(self, trade: Trade) -> None:
        """Record a completed trade"""
        self.trades.append(trade)
        self._save_trade(trade)
        logger.info(f"Trade recorded: {trade.side.upper()} {trade.quantity} {trade.symbol} @ ${trade.price:.2f}")
    
    def get_trades(
        self,
        symbol: str = None,
        start_date: datetime = None,
        end_date: datetime = None
    ) -> List[Trade]:
        """Get trades with optional filters"""
        result = self.trades
        
        if symbol:
            result = [t for t in result if t.symbol == symbol]
        if start_date:
            result = [t for t in result if t.timestamp >= start_date]
        if end_date:
            result = [t for t in result if t.timestamp <= end_date]
        
        return result
    
    def calculate_pnl(self, symbol: str = None) -> Dict[str, float]:
        """Calculate realized P&L"""
        trades = self.get_trades(symbol=symbol)
        
        total_pnl = sum(t.pnl for t in trades)
        total_fees = sum(t.fees for t in trades)
        
        # Calculate by symbol
        by_symbol = {}
        for trade in trades:
            if trade.symbol not in by_symbol:
                by_symbol[trade.symbol] = {'pnl': 0, 'fees': 0, 'trades': 0}
            by_symbol[trade.symbol]['pnl'] += trade.pnl
            by_symbol[trade.symbol]['fees'] += trade.fees
            by_symbol[trade.symbol]['trades'] += 1
        
        return {
            'total_pnl': total_pnl,
            'total_fees': total_fees,
            'net_pnl': total_pnl - total_fees,
            'trade_count': len(trades),
            'by_symbol': by_symbol
        }
    
    def get_daily_summary(self, target_date: date = None) -> Dict:
        """Get trading summary for a specific day"""
        if target_date is None:
            target_date = date.today()
        
        day_trades = [
            t for t in self.trades 
            if t.timestamp.date() == target_date
        ]
        
        return {
            'date': target_date.isoformat(),
            'trade_count': len(day_trades),
            'buys': len([t for t in day_trades if t.side == 'buy']),
            'sells': len([t for t in day_trades if t.side == 'sell']),
            'total_volume': sum(t.quantity * t.price for t in day_trades),
            'realized_pnl': sum(t.pnl for t in day_trades),
            'fees': sum(t.fees for t in day_trades)
        }
    
    def save_snapshot(self, snapshot: PortfolioSnapshot) -> None:
        """Save a portfolio snapshot"""
        key = snapshot.timestamp.strftime('%Y-%m-%d')
        self.daily_snapshots[key] = snapshot
        
        snapshot_file = os.path.join(self.data_dir, 'snapshots.json')
        snapshots_data = {}
        
        if os.path.exists(snapshot_file):
            with open(snapshot_file, 'r') as f:
                snapshots_data = json.load(f)
        
        snapshots_data[key] = {
            'timestamp': snapshot.timestamp.isoformat(),
            'total_value': snapshot.total_value,
            'cash': snapshot.cash,
            'positions_value': snapshot.positions_value,
            'daily_pnl': snapshot.daily_pnl,
            'daily_pnl_pct': snapshot.daily_pnl_pct,
            'total_pnl': snapshot.total_pnl,
            'total_pnl_pct': snapshot.total_pnl_pct
        }
        
        with open(snapshot_file, 'w') as f:
            json.dump(snapshots_data, f, indent=2)
    
    def _save_trade(self, trade: Trade) -> None:
        """Append trade to history file"""
        trades_file = os.path.join(self.data_dir, 'trades.jsonl')
        with open(trades_file, 'a') as f:
            f.write(json.dumps(trade.to_dict()) + '\n')
    
    def _load_history(self) -> None:
        """Load trade history from file"""
        trades_file = os.path.join(self.data_dir, 'trades.jsonl')
        
        if os.path.exists(trades_file):
            with open(trades_file, 'r') as f:
                for line in f:
                    if line.strip():
                        try:
                            self.trades.append(Trade.from_dict(json.loads(line)))
                        except Exception as e:
                            logger.warning(f"Failed to parse trade: {e}")
        
        logger.info(f"Loaded {len(self.trades)} historical trades")
