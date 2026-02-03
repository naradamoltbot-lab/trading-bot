#!/usr/bin/env python3
"""
Trading Bot - Main Entry Point

Usage:
    python main.py                  # Run the bot
    python main.py --status         # Show current status
    python main.py --paper          # Force paper trading mode
    python main.py --live           # Force live trading mode (careful!)
"""
import asyncio
import argparse
import logging
import signal
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.settings import Settings, TradingMode
from core.engine import TradingEngine
from strategies import SMACrossoverStrategy, RSIStrategy, DCAStrategy
from alerts import Notifier

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('logs/trading.log')
    ]
)
logger = logging.getLogger(__name__)

# Global engine reference for signal handling
engine: TradingEngine = None

def load_credentials():
    """Load API credentials from credentials.py"""
    try:
        from config.credentials import (
            BINANCE_API_KEY, BINANCE_API_SECRET,
            ALPACA_API_KEY, ALPACA_API_SECRET,
            TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID,
            DISCORD_WEBHOOK
        )
        return {
            'binance_key': BINANCE_API_KEY,
            'binance_secret': BINANCE_API_SECRET,
            'alpaca_key': ALPACA_API_KEY,
            'alpaca_secret': ALPACA_API_SECRET,
            'telegram_token': TELEGRAM_BOT_TOKEN,
            'telegram_chat_id': TELEGRAM_CHAT_ID,
            'discord_webhook': DISCORD_WEBHOOK
        }
    except ImportError:
        logger.warning("credentials.py not found - copy credentials.example.py and fill in your keys")
        return {}

def create_settings(args, creds: dict) -> Settings:
    """Create settings from args and credentials"""
    settings = Settings()
    
    # Set trading mode
    if args.live:
        settings.mode = TradingMode.LIVE
        settings.binance.testnet = False
        settings.binance.base_url = "https://api.binance.com"
        settings.alpaca.paper = False
        settings.alpaca.base_url = "https://api.alpaca.markets"
    else:
        settings.mode = TradingMode.PAPER
    
    # Load API keys
    settings.binance.api_key = creds.get('binance_key', '')
    settings.binance.api_secret = creds.get('binance_secret', '')
    settings.alpaca.api_key = creds.get('alpaca_key', '')
    settings.alpaca.api_secret = creds.get('alpaca_secret', '')
    
    # Notification settings
    settings.notifications.telegram_bot_token = creds.get('telegram_token', '')
    settings.notifications.telegram_chat_id = creds.get('telegram_chat_id', '')
    settings.notifications.discord_webhook = creds.get('discord_webhook', '')
    
    return settings

def setup_strategies(engine: TradingEngine, settings: Settings):
    """Configure trading strategies"""
    
    # SMA Crossover for crypto
    crypto_symbols = settings.binance.symbols
    if crypto_symbols:
        sma_strategy = SMACrossoverStrategy(
            symbols=crypto_symbols,
            params={'fast_period': 10, 'slow_period': 20}
        )
        engine.add_strategy(sma_strategy)
    
    # RSI strategy for stocks
    stock_symbols = settings.alpaca.symbols
    if stock_symbols:
        rsi_strategy = RSIStrategy(
            symbols=stock_symbols,
            params={'period': 14, 'oversold': 30, 'overbought': 70}
        )
        engine.add_strategy(rsi_strategy)
    
    # Optional: DCA for long-term accumulation (uncomment to enable)
    # dca_strategy = DCAStrategy(
    #     symbols=['BTC/USDT'],
    #     params={'interval_hours': 24, 'amount_usd': 50}
    # )
    # engine.add_strategy(dca_strategy)

async def run_bot(args):
    """Main bot runner"""
    global engine
    
    # Ensure logs directory exists
    os.makedirs('logs', exist_ok=True)
    os.makedirs('data', exist_ok=True)
    
    # Load credentials and settings
    creds = load_credentials()
    settings = create_settings(args, creds)
    
    # Create notifier
    notifier = Notifier(
        telegram_token=settings.notifications.telegram_bot_token,
        telegram_chat_id=settings.notifications.telegram_chat_id,
        discord_webhook=settings.notifications.discord_webhook
    )
    
    # Create engine
    engine = TradingEngine(settings)
    engine.set_notify_callback(notifier.send)
    
    # Setup strategies
    setup_strategies(engine, settings)
    
    # Handle shutdown signals
    def shutdown_handler(sig, frame):
        logger.info(f"Received signal {sig}, shutting down...")
        asyncio.create_task(engine.stop())
    
    signal.signal(signal.SIGINT, shutdown_handler)
    signal.signal(signal.SIGTERM, shutdown_handler)
    
    # Initialize and run
    if await engine.initialize():
        await engine.run()
    else:
        logger.error("Failed to initialize trading engine")
        sys.exit(1)
    
    # Cleanup
    await notifier.close()

async def show_status():
    """Show current bot status"""
    global engine
    
    creds = load_credentials()
    settings = create_settings(argparse.Namespace(live=False, paper=True), creds)
    
    engine = TradingEngine(settings)
    
    if await engine.initialize():
        status = await engine.get_status()
        
        print("\n" + "="*50)
        print("📊 TRADING BOT STATUS")
        print("="*50)
        print(f"Mode: {status['mode'].upper()}")
        print(f"Exchanges: {', '.join(status['exchanges'])}")
        print(f"Strategies: {', '.join(status['strategies'])}")
        print(f"\n💰 Portfolio Value: ${status['portfolio_value']:,.2f}")
        
        if status['positions']:
            print("\n📈 Open Positions:")
            for symbol, qty in status['positions'].items():
                print(f"  • {symbol}: {qty:.4f}")
        
        print(f"\n📋 Today's Summary:")
        summary = status['daily_summary']
        print(f"  • Trades: {summary['trade_count']}")
        print(f"  • P&L: ${summary['realized_pnl']:,.2f}")
        
        risk = status['risk']
        print(f"\n🛡️ Risk Status:")
        print(f"  • Trading: {'❌ HALTED' if risk['trading_halted'] else '✅ Active'}")
        print(f"  • Daily Loss Remaining: ${risk['daily_loss_remaining']:,.2f}")
        
        print("="*50 + "\n")
        
        # Cleanup
        await engine.stop()
    else:
        print("❌ Failed to connect to exchanges")

def main():
    parser = argparse.ArgumentParser(description='Stock & Crypto Trading Bot')
    parser.add_argument('--status', action='store_true', help='Show current status')
    parser.add_argument('--paper', action='store_true', help='Force paper trading mode')
    parser.add_argument('--live', action='store_true', help='Force live trading mode')
    
    args = parser.parse_args()
    
    if args.live:
        print("\n⚠️  WARNING: LIVE TRADING MODE ⚠️")
        print("This will trade with REAL MONEY!")
        confirm = input("Type 'YES' to confirm: ")
        if confirm != 'YES':
            print("Aborting.")
            sys.exit(0)
    
    if args.status:
        asyncio.run(show_status())
    else:
        print("""
╔═══════════════════════════════════════════════════╗
║         🤖 STOCK & CRYPTO TRADING BOT 🤖          ║
╠═══════════════════════════════════════════════════╣
║  Mode: {mode:<42} ║
║  Press Ctrl+C to stop                             ║
╚═══════════════════════════════════════════════════╝
        """.format(mode="PAPER TRADING" if not args.live else "⚠️ LIVE TRADING ⚠️"))
        
        asyncio.run(run_bot(args))

if __name__ == '__main__':
    main()
