"""
Example 2: Quarterly Analysis
==============================

Compare performance across different quarters.
Just run: python examples/example_2_quarterly_analysis.py
"""

from paper_trading_main import run_backtest
from datetime import datetime

quarters = {
    'Q1': (datetime(2025, 1, 2), datetime(2025, 3, 31)),
    'Q2': (datetime(2025, 4, 1), datetime(2025, 6, 30)),
    'Q3': (datetime(2025, 7, 1), datetime(2025, 9, 30)),
    'Q4': (datetime(2025, 10, 1), datetime(2025, 12, 31)),
}

print("\n" + "="*70)
print("QUARTERLY PERFORMANCE ANALYSIS 2025")
print("="*70)
print(f"{'Quarter':<10} {'Return':<12} {'Sharpe':<12} {'Max DD':<12}")
print("-"*70)

for quarter_name, (start, end) in quarters.items():
    results = run_backtest(
        start_date=start,
        end_date=end,
        initial_capital=100000,
        reporting=False
    )
    print(f"{quarter_name:<10} {results['total_return']:>10.2%}  {results['sharpe_ratio']:>10.2f}  {results['max_drawdown']:>10.2%}")

print("="*70 + "\n")
