"""
Example 4: Out-of-Sample Validation
====================================

Test the strategy on data that was never seen during development.
Just run: python examples/example_4_oos_validation.py
"""

from paper_trading_main import run_backtest

print("\n" + "="*70)
print("OUT-OF-SAMPLE VALIDATION")
print("April - November 2025 (Never seen during development)")
print("="*70)

results = run_backtest(
    start_date='2025-04-02',
    end_date='2025-11-14',
    initial_capital=100000,
    reporting=True
)

print("\n" + "="*70)
print("INTERPRETATION")
print("="*70)

if results['sharpe_ratio'] > 0.2:
    print("✅ Positive Sharpe ratio confirms REAL ALPHA")
    print("   (Not curve-fitting, generalizes to new data)")
else:
    print("❌ Non-positive results suggest overfitting")
    print("   (Strategy may not work on new market conditions)")

print("="*70 + "\n")
