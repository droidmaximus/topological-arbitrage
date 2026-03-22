# Live Paper Trading System

Real-time paper trading implementation of the topological arbitrage strategy with multi-layer regime detection.

## 🚀 Quick Start

### 1. Initialize Portfolio

```powershell
python live_paper_trading.py --init --capital 100000
```

### 2. Configure Rebalance Frequency

Edit `paper_trading_config.py` and set your desired rebalance interval:

```python
STRATEGY_PARAMS = {
    'n_longs': 10,
    'n_shorts': 10,
    'rebalance_interval': 1,  # Change this value:
```

**Rebalance Options**:
- `rebalance_interval: 1` → **Daily rebalancing** (recommended for active trading)
- `rebalance_interval: 7` → Weekly rebalancing
- `rebalance_interval: 14` → Bi-weekly rebalancing (conservative)
- `rebalance_interval: 30` → Monthly rebalancing

### 3. Run Daily Update

```powershell
python live_paper_trading.py
```

### 4. Check Status

```powershell
python live_paper_trading.py --status
```

### 5. Launch Dashboard

```powershell
python live_dashboard.py
```

Then open: http://localhost:5000

## 📁 File Structure

- **live_paper_trading.py** - Main live trading engine
- **live_dashboard.py** - Web-based monitoring dashboard (Flask)
- **schedule_live_trading.py** - Scheduler for automated daily updates
- **live_trading_state/** - Persistent state storage (JSON)
- **live_trading_logs/** - Trading logs and decisions

## 🔄 Automated Scheduling

### Option 1: Windows Task Scheduler

1. Open Task Scheduler (`taskschd.msc`)
2. Create Basic Task:
   - **Name**: Live Paper Trading Daily Update
   - **Trigger**: Daily at 4:30 PM EST (after market close)
   - **Action**: Start a program
     - **Program**: `C:\Users\ASUS\Documents\dsml\fuckass\.venv\Scripts\python.exe`
     - **Arguments**: `C:\Users\ASUS\Documents\dsml\fuckass\schedule_live_trading.py`
     - **Start in**: `C:\Users\ASUS\Documents\dsml\fuckass`

### Option 2: Daemon Mode (24/7 process)

```powershell
python schedule_live_trading.py --daemon
```

This runs continuously and executes trades at 4:30 PM daily.

### Option 3: Manual Scheduling

Add to your crontab (Linux/Mac):

```bash
30 16 * * 1-5 cd /path/to/fuckass && .venv/bin/python live_paper_trading.py
```

## 📊 Dashboard Features

The web dashboard displays:

- **Portfolio Value** - Current total value
- **Total Return** - Cumulative return %
- **Cash Position** - Available cash
- **Open Positions** - Current holdings (long/short)
- **Regime Status** - Current state of all 3 layers:
  - Layer 1: Market Trend (SPY vs SMA200)
  - Layer 2: Correlation Regime (sweet-spot model)
  - Layer 5: Riemannian Regime (manifold drift)
- **Combined Exposure** - Final long/short exposure
- **Position Table** - All holdings with weights

## 🔍 How It Works

### Daily Workflow

1. **Fetch Data** - Downloads last 120 days of prices/volumes via yfinance
2. **Compute Signals**:
   - CAPM residuals (remove market beta)
   - Laplacian diffusion (separate smooth/rough components)
   - Rough residuals = primary trading signal
3. **Regime Detection**:
   - Layer 1: Market trend filter (SPY vs SMA200)
   - Layer 2: Correlation regime (0.40-0.65 sweet spot)
   - Layer 5: Riemannian manifold drift
4. **Combined Exposure**:
   - Multiply all layers: `final = L1 × L2 × L5`
   - If any layer is hostile (×0) → move to cash
5. **Position Selection**:
   - Filter by liquidity (top 200 stocks by volume)
   - Long: Bottom 20 signals (negative rough residuals)
   - Short: Top 20 signals (positive rough residuals)
   - Equal-weight each leg, scaled by exposure multipliers
6. **Rebalance Check**:
   - Every N days (configurable: default = 1 day for daily rebalancing, change `rebalance_interval` in `paper_trading_config.py`)
7. **State Persistence**:
   - Save portfolio state to JSON
   - Log all decisions and trades

### Regime Logic

| Regime | Long Exposure | Short Exposure | Action |
|--------|---------------|----------------|--------|
| **All Favorable** | 100% | 100% | Full positions |
| **Market Bear** | 30% | 100% | Reduce longs |
| **Correlation Hostile** | 0% | 0% | Move to cash |
| **Riemannian Hostile** | 0% | 0% | Move to cash |

## 📈 State Management

State is stored in `live_trading_state/live_trading_state.json`:

```json
{
  "initialized": true,
  "initial_capital": 100000,
  "current_capital": 105234,
  "portfolio_value": 105234,
  "cash": 52617,
  "positions": {
    "AAPL": 10.5,
    "MSFT": -5.2
  },
  "position_values": {
    "AAPL": 1785.0,
    "MSFT": -2010.5
  },
  "last_rebalance_date": "2026-02-26",
  "days_since_rebalance": 3,
  "rebalance_count": 15,
  "trade_history": [...],
  "signal_history": [...]
}
```

## 🛡️ Safety Features

- **Stop-Loss**: Terminates if max drawdown > 10%
- **Hostile Regime Protection**: Moves to cash when structure breaks
- **State Backup**: All state persisted to disk before each update
- **Logging**: Complete audit trail of all decisions
- **Data Validation**: Checks for stale/missing data

## 🔧 Configuration

All parameters are in `paper_trading_config.py`:

```python
STRATEGY_PARAMS = {
    'rebalance_interval': 14,  # Days between rebalances
    'n_longs': 20,             # Number of long positions
    'n_shorts': 20,            # Number of short positions
    'universe_size': 200,      # Top N stocks by liquidity
    'window_size': 60,         # Lookback for correlation
    'laplacian_alpha': 0.8     # Diffusion parameter
}

REGIME_CONFIG = {
    'market_trend_filter': {
        'sma_period': 200,
        'bear_long_multiplier': 0.3
    },
    'correlation_regime': {
        'favorable_min': 0.40,
        'favorable_max': 0.65,
        'hostile_low': 0.25,
        'hostile_high': 0.75
    },
    'riemannian_regime': {
        'drift_favorable': 0.5,
        'drift_hostile': 1.0,
        'method': 'drift'
    }
}
```

## 📝 Logs

All activity logged to `live_trading_logs/`:

- **live_trading.log** - Daily updates and decisions
- **scheduler.log** - Scheduler activity (if using daemon mode)

## 🐛 Troubleshooting

### Portfolio not initialized
```
ERROR: Portfolio not initialized. Run with --init first.
```
**Solution**: `python live_paper_trading.py --init`

### No data fetched
```
WARNING: Failed to fetch ticker XYZ
```
**Solution**: Check internet connection, verify ticker still exists

### Dashboard not loading
```
ModuleNotFoundError: No module named 'flask'
```
**Solution**: `pip install flask`

### Scheduler not running
**Solution**: Check Task Scheduler settings, verify Python path is correct

## 🔬 Testing

Test the system before going live:

```powershell
# Initialize test portfolio
python live_paper_trading.py --init --capital 10000

# Run once manually
python live_paper_trading.py

# Check status
python live_paper_trading.py --status

# View dashboard
python live_dashboard.py
```

## 📊 Expected Performance

Based on validation (2025-04-02 to 2025-11-14):

- **Sharpe Ratio**: 0.25 (OOS period with hostile regimes)
- **Max Drawdown**: -2.53%
- **Win Rate**: ~55-60% on rebalance periods
- **Regime Protection**: Successfully moved to cash during structure breakdown

### Regime-Specific:
- **Favorable Regime** (0.40-0.65 corr): Sharpe 2.5-3.5
- **Neutral Regime**: Sharpe 1.0-2.0
- **Hostile Regime**: 0% exposure (cash position)

## 🚨 Important Notes

1. **Paper Trading Only**: This is a simulation, no real money at risk
2. **After Market Close**: Run daily after 4:30 PM EST when markets close
3. **Weekend Handling**: No updates on weekends/holidays
4. **Data Delays**: yfinance data may have 15-minute delay
5. **Transaction Costs**: Not modeled in paper trading (would reduce returns)

## 📚 Next Steps

1. **Live Deployment**:
   - Initialize with real capital amount
   - Set up Task Scheduler
   - Monitor dashboard daily
   
2. **Optional Enhancements**:
   - Connect to real broker API (e.g., Interactive Brokers, Alpaca)
   - Add SMS/email alerts for critical events
   - Implement transaction cost model
   - Add performance attribution by regime
   
3. **Monitoring**:
   - Check dashboard weekly
   - Review logs for errors
   - Validate regime decisions
   - Track performance vs expectations

## 🤝 Support

For issues or questions:
- Check logs: `live_trading_logs/live_trading.log`
- Review state: `live_trading_state/live_trading_state.json`
- Validate data: Ensure yfinance is working
- Test manually: Run with `python live_paper_trading.py --status`
