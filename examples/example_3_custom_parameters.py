"""
Example 3: Custom Parameters
=============================

Test different position sizing configurations.
Just run: python examples/example_3_custom_parameters.py
"""

from paper_trading_main import run_backtest
from paper_trading_config import STRATEGY_PARAMS
from copy import deepcopy

# Test different position sizes
test_configs = [
    {'n_longs': 5, 'n_shorts': 5},
    {'n_longs': 10, 'n_shorts': 10},
    {'n_longs': 20, 'n_shorts': 20},
]

print("\n" + "="*80)
print("PARAMETER SENSITIVITY: Position Count")
print("="*80)
print(f"{'Config':<15} {'Return':<12} {'Sharpe':<12} {'Max DD':<12}")
print("-"*80)

for config in test_configs:
    # Create a copy to avoid modifying the original
    params = deepcopy(STRATEGY_PARAMS)
    params.update(config)
    
    results = run_backtest(
        start_date='2025-01-02',
        end_date='2025-12-31',
        initial_capital=100000,
        strategy_params=params,
        reporting=False
    )
    
    n_pos = config['n_longs']
    config_name = f"{n_pos}L/{n_pos}S"
    print(f"{config_name:<15} {results['total_return']:>10.2%}  {results['sharpe_ratio']:>10.2f}  {results['max_drawdown']:>10.2%}")

print("="*80 + "\n")
