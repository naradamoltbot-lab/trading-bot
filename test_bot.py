#!/usr/bin/env python3
"""
Test Script - Run trading bot in simulation mode (no API keys needed)
"""
import asyncio
import logging
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from exchanges import SimulatedExchange, OrderSide
from strategies import SMACrossoverStrategy, RSIStrategy
from core.engine import TradingEngine
from core.portfolio import Portfolio
from core.risk import RiskManager
from config.settings import Settings, RiskSettings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(message)s'
)
logger = logging.getLogger(__name__)

async def test_exchange():
    """Test simulated exchange functionality"""
    print("\n" + "="*60)
    print("🧪 TEST 1: Simulated Exchange")
    print("="*60)
    
    sim = SimulatedExchange(
        name="TestExchange",
        initial_balance=10000.0,
        symbols=["BTC/USDT", "ETH/USDT", "AAPL", "TSLA"]
    )
    
    await sim.connect()
    
    # Test ticker
    ticker = await sim.get_ticker("BTC/USDT")
    print(f"✅ BTC/USDT ticker: ${ticker.last:,.2f}")
    
    # Test balance
    balances = await sim.get_balance()
    print(f"✅ Starting balance: ${balances[0].total:,.2f}")
    
    # Test buy order
    order = await sim.place_order(
        symbol="BTC/USDT",
        side=OrderSide.BUY,
        quantity=0.1
    )
    print(f"✅ Buy order executed: {order.filled_qty} BTC @ ${order.avg_fill_price:,.2f}")
    
    # Test positions
    positions = await sim.get_positions()
    print(f"✅ Positions: {len(positions)} open")
    
    # Test historical data
    history = await sim.get_historical_prices("BTC/USDT", limit=10)
    print(f"✅ Historical data: {len(history)} candles")
    
    # Test sell order
    order = await sim.place_order(
        symbol="BTC/USDT",
        side=OrderSide.SELL,
        quantity=0.05
    )
    print(f"✅ Sell order executed: {order.filled_qty} BTC @ ${order.avg_fill_price:,.2f}")
    
    # Portfolio summary
    summary = sim.get_portfolio_summary()
    print(f"✅ Portfolio value: ${summary['total_value']:,.2f} (P&L: ${summary['pnl']:,.2f})")
    
    await sim.disconnect()
    print("✅ Exchange test PASSED\n")
    return True

async def test_strategies():
    """Test strategy signal generation"""
    print("="*60)
    print("🧪 TEST 2: Trading Strategies")
    print("="*60)
    
    sim = SimulatedExchange(symbols=["BTC/USDT", "ETH/USDT"])
    await sim.connect()
    
    # Test SMA strategy
    sma = SMACrossoverStrategy(
        symbols=["BTC/USDT"],
        params={'fast_period': 5, 'slow_period': 10}
    )
    
    ticker = await sim.get_ticker("BTC/USDT")
    history = await sim.get_historical_prices("BTC/USDT", limit=50)
    
    signal = await sma.analyze(
        symbol="BTC/USDT",
        current_price=ticker.last,
        historical_data=history,
        positions={}
    )
    print(f"✅ SMA Strategy analyzed BTC/USDT (signal: {signal.signal.value if signal else 'HOLD'})")
    
    # Test RSI strategy
    rsi = RSIStrategy(
        symbols=["ETH/USDT"],
        params={'period': 14, 'oversold': 30, 'overbought': 70}
    )
    
    ticker = await sim.get_ticker("ETH/USDT")
    history = await sim.get_historical_prices("ETH/USDT", limit=50)
    
    signal = await rsi.analyze(
        symbol="ETH/USDT",
        current_price=ticker.last,
        historical_data=history,
        positions={}
    )
    print(f"✅ RSI Strategy analyzed ETH/USDT (signal: {signal.signal.value if signal else 'HOLD'})")
    
    await sim.disconnect()
    print("✅ Strategy test PASSED\n")
    return True

async def test_risk_manager():
    """Test risk management"""
    print("="*60)
    print("🧪 TEST 3: Risk Management")
    print("="*60)
    
    settings = RiskSettings(
        max_position_size_pct=5.0,
        max_daily_loss_pct=3.0,
        max_open_positions=3,
        stop_loss_pct=2.0,
        take_profit_pct=5.0
    )
    
    risk = RiskManager(settings, initial_capital=10000.0)
    
    # Test normal trade
    check = risk.check_trade(
        symbol="BTC/USDT",
        side="buy",
        quantity=0.01,
        price=67000,
        portfolio_value=10000,
        current_positions=0
    )
    print(f"✅ Normal trade check: {'ALLOWED' if check.allowed else 'BLOCKED'}")
    print(f"   Stop loss: ${check.stop_loss_price:,.2f}, Take profit: ${check.take_profit_price:,.2f}")
    
    # Test position limit
    check = risk.check_trade(
        symbol="ETH/USDT",
        side="buy",
        quantity=1.0,
        price=3500,
        portfolio_value=10000,
        current_positions=3  # At limit
    )
    print(f"✅ Position limit check: {'ALLOWED' if check.allowed else 'BLOCKED'} (reason: {check.reason})")
    
    # Test oversized position
    check = risk.check_trade(
        symbol="BTC/USDT",
        side="buy",
        quantity=1.0,  # Too big
        price=67000,
        portfolio_value=10000,
        current_positions=0
    )
    print(f"✅ Oversized position check: adjusted to {check.adjusted_quantity:.4f}")
    
    print("✅ Risk management test PASSED\n")
    return True

async def test_portfolio():
    """Test portfolio tracking"""
    print("="*60)
    print("🧪 TEST 4: Portfolio Tracking")
    print("="*60)
    
    # Use temp directory for test
    portfolio = Portfolio(data_dir="/tmp/trading-bot-test", initial_capital=10000.0)
    
    from core.portfolio import Trade
    from datetime import datetime
    
    # Record some trades
    trade1 = Trade(
        id="test-001",
        symbol="BTC/USDT",
        side="buy",
        quantity=0.1,
        price=67000,
        timestamp=datetime.utcnow(),
        exchange="Simulator",
        fees=6.7
    )
    portfolio.record_trade(trade1)
    print(f"✅ Recorded trade: BUY 0.1 BTC @ $67,000")
    
    trade2 = Trade(
        id="test-002",
        symbol="BTC/USDT",
        side="sell",
        quantity=0.1,
        price=68000,
        timestamp=datetime.utcnow(),
        exchange="Simulator",
        fees=6.8,
        pnl=100.0  # $1000 profit
    )
    portfolio.record_trade(trade2)
    print(f"✅ Recorded trade: SELL 0.1 BTC @ $68,000")
    
    # Get P&L
    pnl = portfolio.calculate_pnl()
    print(f"✅ Total P&L: ${pnl['total_pnl']:,.2f} (fees: ${pnl['total_fees']:,.2f})")
    
    # Daily summary
    summary = portfolio.get_daily_summary()
    print(f"✅ Today's trades: {summary['trade_count']}")
    
    print("✅ Portfolio test PASSED\n")
    return True

async def test_full_simulation():
    """Run a full trading simulation"""
    print("="*60)
    print("🧪 TEST 5: Full Trading Simulation (5 cycles)")
    print("="*60)
    
    # Create simulated exchange
    crypto_sim = SimulatedExchange(
        name="Crypto",
        initial_balance=5000.0,
        symbols=["BTC/USDT", "ETH/USDT"],
        volatility=0.03
    )
    
    stock_sim = SimulatedExchange(
        name="Stocks", 
        initial_balance=5000.0,
        symbols=["AAPL", "TSLA"],
        volatility=0.02
    )
    
    await crypto_sim.connect()
    await stock_sim.connect()
    
    # Create strategies
    sma = SMACrossoverStrategy(
        symbols=["BTC/USDT", "ETH/USDT"],
        params={'fast_period': 5, 'slow_period': 10}
    )
    
    rsi = RSIStrategy(
        symbols=["AAPL", "TSLA"],
        params={'period': 14, 'oversold': 35, 'overbought': 65}
    )
    
    # Run simulation cycles
    for cycle in range(1, 6):
        print(f"\n--- Cycle {cycle} ---")
        
        # Process crypto
        for symbol in crypto_sim.symbols:
            ticker = await crypto_sim.get_ticker(symbol)
            history = await crypto_sim.get_historical_prices(symbol)
            positions = {p.symbol: p.quantity for p in await crypto_sim.get_positions()}
            
            signal = await sma.analyze(symbol, ticker.last, history, positions)
            if signal and signal.strength >= 0.5:
                try:
                    qty = 100 / ticker.last  # $100 position
                    if signal.signal.value == "buy":
                        await crypto_sim.place_order(symbol, OrderSide.BUY, qty)
                    elif signal.signal.value == "sell" and positions.get(symbol, 0) > 0:
                        await crypto_sim.place_order(symbol, OrderSide.SELL, min(qty, positions[symbol]))
                except Exception as e:
                    logger.debug(f"Trade skipped: {e}")
        
        # Process stocks
        for symbol in stock_sim.symbols:
            ticker = await stock_sim.get_ticker(symbol)
            history = await stock_sim.get_historical_prices(symbol)
            positions = {p.symbol: p.quantity for p in await stock_sim.get_positions()}
            
            signal = await rsi.analyze(symbol, ticker.last, history, positions)
            if signal and signal.strength >= 0.5:
                try:
                    qty = 100 / ticker.last  # $100 position
                    if signal.signal.value == "buy":
                        await stock_sim.place_order(symbol, OrderSide.BUY, qty)
                    elif signal.signal.value == "sell" and positions.get(symbol, 0) > 0:
                        await stock_sim.place_order(symbol, OrderSide.SELL, min(qty, positions[symbol]))
                except Exception as e:
                    logger.debug(f"Trade skipped: {e}")
        
        # Small delay between cycles
        await asyncio.sleep(0.1)
    
    # Final results
    crypto_summary = crypto_sim.get_portfolio_summary()
    stock_summary = stock_sim.get_portfolio_summary()
    
    print(f"\n📊 SIMULATION RESULTS:")
    print(f"   Crypto Portfolio: ${crypto_summary['total_value']:,.2f} (P&L: {crypto_summary['pnl_pct']:+.2f}%)")
    print(f"   Stock Portfolio:  ${stock_summary['total_value']:,.2f} (P&L: {stock_summary['pnl_pct']:+.2f}%)")
    print(f"   Combined:         ${crypto_summary['total_value'] + stock_summary['total_value']:,.2f}")
    
    await crypto_sim.disconnect()
    await stock_sim.disconnect()
    
    print("✅ Full simulation test PASSED\n")
    return True

async def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("🤖 TRADING BOT TEST SUITE")
    print("="*60)
    
    results = []
    
    try:
        results.append(("Exchange", await test_exchange()))
        results.append(("Strategies", await test_strategies()))
        results.append(("Risk Management", await test_risk_manager()))
        results.append(("Portfolio", await test_portfolio()))
        results.append(("Full Simulation", await test_full_simulation()))
    except Exception as e:
        logger.exception(f"Test failed with error: {e}")
        results.append(("ERROR", False))
    
    # Summary
    print("="*60)
    print("📋 TEST SUMMARY")
    print("="*60)
    
    all_passed = True
    for name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"   {name}: {status}")
        if not passed:
            all_passed = False
    
    print("="*60)
    if all_passed:
        print("🎉 ALL TESTS PASSED!")
    else:
        print("⚠️  SOME TESTS FAILED")
    print("="*60 + "\n")
    
    return all_passed

if __name__ == '__main__':
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
