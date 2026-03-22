# Quick Start Guide

## 30-Second Setup

```bash
# 1. Clone and enter directory
git clone <repo>
cd topological-arbitrage

# 2. Create environment
python -m venv venv
source venv/Scripts/activate  # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run backtest
python paper_trading_main.py
```

That's it. You should see 42.50% return for 2025.

---

## What You'll Get

```
Backtest Results (2025):
├── Return: 42.50%
├── Sharpe Ratio: 1.99
├── Max Drawdown: -13.74%
├── Win Rate: 56.0%
└── Trade Count: 1,013
```

---

## Understanding the Results

### Return (42.50%)
- Your $100,000 becomes $142,500 in 2025
- Annualized: 42.84% (good for a market-neutral strategy)

### Sharpe Ratio (1.99)
- Risk-adjusted return: 1.99× volatility
- Industry standard: >1.5 is excellent, <1.0 is weak
- This is strong ✅

### Max Drawdown (-13.74%)
- Worst single loss during the year: -13.74%
- Happened in January (Q1), recovered by Q2
- Acceptable risk level for these returns

### Win Rate (56%)
- 56% of trading days made money
- 44% of trading days lost money
- Better than 50% random = reliable edge

---

## Key Files

**For Running**:
- `paper_trading_main.py` - Main backtester (run this)
- `paper_trading_config.py` - Configuration (change parameters here)
- `our_stocks.csv` - Universe of 80 stocks

**For Understanding**:
- `docs/METHODOLOGY.md` - How it works (math)
- `RESULTS.md` - Performance breakdown
- `README.md` - Full overview

**For Customizing**:
- `examples/basic_backtest.py` - Code templates
- `paper_trading_config.py` - Parameters to tune

---

## Common Customizations

### 1. Change Date Range

In `paper_trading_main.py`, modify:
```python
START_DATE = '2025-06-01'  # Different start
END_DATE = '2025-08-31'    # Different end
```

### 2. Change Position Sizing

In `paper_trading_config.py`, modify:
```python
STRATEGY_PARAMS = {
    'n_longs': 20,   # Was 10, now more positions
    'n_shorts': 20,  # Was 10, now more positions
    ...
}
```

### 3. Turn Off Regime Filters

In `paper_trading_config.py`:
```python
REGIME_CONFIG = {
    'market_trend_enabled': False,
    'correlation_regime_enabled': False,
    'riemannian_regime_enabled': False,
}
```

### 4. Change Window Size

In `paper_trading_config.py`:
```python
STRATEGY_PARAMS = {
    'window_size': 90,  # Was 60, now use 90-day correlation
    ...
}
```

---

## Troubleshooting

### Problem: "ModuleNotFoundError: No module named 'pandas'"

**Fix**: Install requirements
```bash
pip install -r requirements.txt
```

### Problem: "yfinance" throws connection error

**Fix**: Check internet connection or wait a moment (API limits)
```bash
pip install --upgrade yfinance
```

### Problem: Different numbers than expected

**Check**:
1. Are you using the same date range? (2025-01-02 to 2025-12-31)
2. Is `initial_capital=100000`?
3. Are regime filters enabled?
4. Any modified parameters in `paper_trading_config.py`?

---

## Next Steps

### Deepening Understanding
1. Read `docs/METHODOLOGY.md` - Understand the math
2. Read `RESULTS.md` - Understand the performance
3. Run examples in `examples/basic_backtest.py` - Try variations

### Live Testing
1. Review `LIVE_TRADING_README.md` - Live trading setup
2. Run `python live_paper_trading.py --init` - Start paper trading
3. Check `python live_dashboard.py` - Monitor in real-time

### Customization
1. Modify `paper_trading_config.py` parameters
2. Run backtests on different periods
3. Compare results and iterate

### Research
1. Try different correlation windows (30, 60, 90, 120)
2. Try different position counts (5, 10, 20)
3. Try turning regime filters on/off
4. Measure impact of each change

---

## Code Structure

```
Main Flow:
load_data() 
  ↓
compute_capm_residuals()
  ↓
compute_laplacian_signals()
  ↓
select_positions() [top/bottom residuals]
  ↓
apply_regime_filters() [3 layers]
  ↓
rebalance_portfolio()
  ↓
calculate_returns()
```

Key functions in `paper_trading_main.py`:
- `load_live_data()` - Get market data
- `compute_signals()` - Generate trading signals
- `generate_target_positions()` - Select long/short
- `run_backtest()` - Run full simulation

---

## Performance Summary

| Period | Return | Sharpe | Max DD |
|--------|--------|--------|--------|
| Full 2025 | 42.50% | 1.99 | -13.74% |
| Q1 2025 | -10.95% | -2.61 | -13.39% |
| Q2 2025 | +34.75% | 7.02 | -2.58% |
| Q3 2025 | +6.46% | 1.49 | -4.92% |
| Q4 2025 | +10.63% | 2.15 | -3.98% |

Best performance in Q2 when stocks showed clear correlation structure.
Worst in Q1 when correlations broke down.

---

## Resources

- **Math**: See `docs/METHODOLOGY.md` 
- **Results**: See `RESULTS.md`
- **Code Examples**: See `examples/basic_backtest.py`
- **Live Trading**: See `LIVE_TRADING_README.md`
- **Architecture**: See `docs/ARCHITECTURE.md`

---

## What's Next?

Once comfortable with the backtest:

1. **Understand each component**
   - Read `graph_diffusion.py` (Laplacian code)
   - Read `correlation_regime.py` (regime detection)
   - Read `capm.py` (CAPM calculation)

2. **Test your own ideas**
   - Modify parameters
   - Test different universes
   - Try different rebalance frequencies

3. **Deploy to live trading**
   - Run `live_paper_trading.py` for real-time signals
   - Monitor via `live_dashboard.py`
   - Keep decision logs for analysis

---

**Created**: March 3, 2026  
**Status**: Ready for production testing
