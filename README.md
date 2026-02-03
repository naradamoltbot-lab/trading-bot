# 🤖 Stock & Crypto Trading Bot

Automated trading bot for Binance (crypto) and Alpaca (stocks) with paper trading support.

## Features

- **Multi-Exchange**: Binance for crypto, Alpaca for stocks
- **Paper Trading**: Test strategies without risking real money
- **Risk Management**: Position limits, stop losses, daily loss limits
- **Multiple Strategies**: SMA Crossover, RSI, DCA (easily extensible)
- **Notifications**: Telegram and Discord alerts
- **Portfolio Tracking**: Trade history, P&L, daily summaries

## Quick Start

### 1. Install Dependencies

```bash
cd trading-bot
pip install -r requirements.txt
```

### 2. Configure API Keys

```bash
cp config/credentials.example.py config/credentials.py
```

Edit `config/credentials.py` with your API keys:

**Binance (Paper Trading):**
- Go to https://testnet.binance.vision/
- Create account and generate API keys

**Alpaca (Paper Trading):**
- Sign up at https://alpaca.markets/
- Go to Paper Trading dashboard
- Generate API keys

### 3. Run the Bot

```bash
# Paper trading (default - safe!)
python main.py

# Check status
python main.py --status

# Live trading (⚠️ REAL MONEY!)
python main.py --live
```

## Configuration

### Trading Pairs

Edit `config/settings.py`:

```python
# Crypto pairs (Binance)
binance.symbols = ["BTC/USDT", "ETH/USDT", "SOL/USDT"]

# Stock tickers (Alpaca)
alpaca.symbols = ["AAPL", "GOOGL", "MSFT", "TSLA"]
```

### Risk Settings

```python
risk = RiskSettings(
    max_position_size_pct=5.0,   # Max 5% of portfolio per trade
    max_daily_loss_pct=3.0,      # Stop if down 3% in a day
    max_open_positions=10,       # Max 10 positions at once
    stop_loss_pct=2.0,           # 2% stop loss
    take_profit_pct=5.0          # 5% take profit
)
```

### Strategies

The bot comes with three strategies:

1. **SMA Crossover** - Buy when fast MA crosses above slow MA
2. **RSI** - Buy when oversold (<30), sell when overbought (>70)
3. **DCA** - Dollar cost average on a schedule

Enable/disable in `main.py`:

```python
def setup_strategies(engine, settings):
    # Enable SMA for crypto
    engine.add_strategy(SMACrossoverStrategy(symbols=['BTC/USDT']))
    
    # Enable RSI for stocks
    engine.add_strategy(RSIStrategy(symbols=['AAPL', 'TSLA']))
```

## Creating Custom Strategies

Create a new file in `strategies/`:

```python
from strategies.base import BaseStrategy, TradeSignal, Signal

class MyStrategy(BaseStrategy):
    def __init__(self, symbols, params=None):
        super().__init__("My Strategy", symbols, params)
    
    async def analyze(self, symbol, current_price, historical_data, positions):
        # Your logic here
        if should_buy:
            return TradeSignal(
                symbol=symbol,
                signal=Signal.BUY,
                strength=0.8,
                reason="My buy reason"
            )
        return None
```

## Project Structure

```
trading-bot/
├── main.py              # Entry point
├── config/
│   ├── settings.py      # Configuration
│   └── credentials.py   # API keys (gitignored)
├── exchanges/
│   ├── base.py          # Exchange interface
│   ├── binance_client.py
│   └── alpaca_client.py
├── strategies/
│   ├── base.py          # Strategy interface
│   ├── sma_crossover.py
│   ├── rsi.py
│   └── dca.py
├── core/
│   ├── engine.py        # Main trading logic
│   ├── portfolio.py     # Position tracking
│   └── risk.py          # Risk management
├── alerts/
│   └── notifier.py      # Notifications
├── data/                # Trade history
└── logs/                # Log files
```

## ⚠️ Disclaimer

This bot is for educational purposes. Trading involves risk of loss. 

- **Always** start with paper trading
- **Never** invest more than you can afford to lose
- **Past performance** does not guarantee future results
- The authors are **not responsible** for any financial losses

## License

MIT
