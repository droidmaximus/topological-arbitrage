"""
Example 1: Basic Full-Year Backtest
===================================

This is the simplest way to run the strategy.
Just run: python examples/example_1_basic_backtest.py
"""

from paper_trading_main import run_backtest
from datetime import datetime

# Simple: just run 2025
results = run_backtest(
    start_date=datetime(2025, 1, 2),
    end_date=datetime(2025, 12, 31),
    initial_capital=100000,
    reporting=True
)

print("\n" + "="*60)
print("FULL YEAR 2025 BACKTEST RESULTS")
print("="*60)
print(f"Return:        {results['total_return']:.2%}")
print(f"Sharpe Ratio:  {results['sharpe_ratio']:.2f}")
print(f"Max Drawdown:  {results['max_drawdown']:.2%}")
print(f"Win Rate:      {results.get('win_rate', 'N/A')}")
print("="*60 + "\n")
