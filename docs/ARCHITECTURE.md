# Architecture & Code Organization

## High-Level System Design

```
┌─────────────────────────────────────────────────────────────┐
│         TOPOLOGICAL ARBITRAGE TRADING SYSTEM                 │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  INPUT: Daily Market Data (Prices, Volumes)                │
│    ↓                                                         │
│    └→ data_loader.py (yfinance)                            │
│                                                              │
│  PREPROCESSING                                              │
│    ├→ capm.py (remove market beta)                         │
│    └→ graph_diffusion.py (Laplacian decomposition)         │
│                                                              │
│  SIGNAL GENERATION → rough_component = ACTUAL SIGNAL        │
│    ├→ Correlation matrix computation                       │
│    ├→ Graph-based smoothing                                │
│    └→ Extract idiosyncratic residuals                      │
│                                                              │
│  REGIME DETECTION (3 Layers)                               │
│    ├→ market_trend_filter.py (Layer 1: SPY trend)          │
│    ├→ correlation_regime.py (Layer 2: corr sweet-spot)     │
│    └→ riemannian_regime.py (Layer 3: manifold drift)       │
│                                                              │
│  POSITION GENERATION                                        │
│    ├→ Select top N longs (most negative signals)           │
│    ├→ Select top N shorts (most positive signals)          │
│    └→ Apply regime exposure multipliers                    │
│                                                              │
│  PORTFOLIO MANAGEMENT                                       │
│    ├→ paper_trading_engine.py (execution logic)            │
│    └→ paper_trading_monitor.py (tracking)                  │
│                                                              │
│  OUTPUT: Portfolio Value + Performance Metrics              │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## Module Breakdown

### Data & Configuration
```
paper_trading_config.py
├── STRATEGY_PARAMS          # n_longs, n_shorts, rebalance_interval
├── REGIME_CONFIG            # Threshold values for all 3 layers
├── DATA_CONFIG              # Data paths and cache settings
├── EXPECTED_PERFORMANCE     # Target metrics
└── BACKTEST_RANGES          # Historical performance ranges
```

### Core Strategy
```
paper_trading_main.py
├── load_live_data()         # Fetch OHLCV from yfinance
├── compute_signals()        # All signal generation steps
├── generate_target_positions() # Select 10L/10S with exposure
├── run_backtest()           # Main orchestrator
└── main()                   # Entry point
```

### Signal Generation Pipeline
```
data_loader.py              # Data fetching & caching
    ↓
capm.py                     # Beta estimation & decomposition
    ├── estimate_capm_beta()
    └── compute_residuals()
    ↓
graph_diffusion.py          # Laplacian-based signal extraction
    ├── build_correlation_matrix()
    ├── build_graph_laplacian()
    ├── diffuse_signal()     → rough_component (THE SIGNAL)
    └── compute_spectral_features()
```

### 3-Layer Regime Detection
```
market_trend_filter.py          # Layer 1: Market Trend
├── estimate_sma200()
├── calculate_distance()
└── get_regime() → {"state": "bull"/"bear", "long": 0-1.0, "short": 0-1.0}

correlation_regime.py           # Layer 2: Correlation Stability
├── compute_mean_correlation()
├── classify_regime()  → {"regime": "favorable"/"neutral"/"hostile"}
└── get_regime() → exposure multipliers

riemannian_regime.py            # Layer 3: Manifold Drift
├── compute_frechet_mean()
├── compute_airm_distance()     # Geodesic distance on SPD manifold
└── get_regime() → drift-based exposure

riemannian_geometry.py          # SPD Manifold Operations (helper)
├── airm_distance()             # Affine Invariant Riemannian Metric
├── frechet_mean()              # Geometric mean on manifold
├── geodesic_interpolation()
└── riemannian_kmeans()         # Clustering on manifold
```

### Portfolio Management
```
paper_trading_engine.py         # Core portfolio logic
├── PaperTradingEngine class
│   ├── __init__()               # Initialize with capital
│   ├── update_prices()          # Load new market data
│   ├── rebalance()              # Execute trades
│   ├── calculate_positions()    # Compute weights
│   └── calculate_returns()      # Track P&L
├── execute_trades()            # Order execution simulation
└── apply_transaction_costs()   # Fee modeling

paper_trading_monitor.py        # Analytics & logging
├── PerformanceMonitor class
│   ├── calculate_sharpe()
│   ├── calculate_max_drawdown()
│   ├── calculate_win_rate()
│   └── generate_report()
└── SignalMonitor class
    ├── track_signals()
    └── log_decisions()
```

### Live Trading System
```
live_paper_trading.py           # Real-time execution
├── LivePaperTradingState       # Persistent state management
│   ├── save_state()            # JSON persistence
│   └── load_state()            # Recovery from disk
├── LiveDataFetcher             # Real-time data feed
│   ├── fetch_data()
│   └── validate_universe()
└── LivePaperTradingEngine
    ├── update()                # Daily execution
    └── rebalance_if_due()      # Conditional rebalance

live_dashboard.py               # Web monitoring (Flask)
├── create_app()                # Flask web server
├── fetch_metrics()             # Get current state
└── http://localhost:5000       # Web interface

schedule_live_trading.py        # Scheduler integration
├── run_once()                  # Single execution
├── daemon_mode()               # Continuous 24/7
└── schedule_daily()            # Windows Task Scheduler
```

### Utilities
```
our_stocks.csv                  # 80-stock universe
fundamentals.csv                # Sector/market cap data
fetch_spy_data.py               # Helper for SPY data
```

---

## Data Flow

### Backtest Flow
```
START: 2025-01-02
  ↓
FOR each trading day:
  1. Load prices for that day
  2. Compute 60-day rolling correlations
  3. Estimate CAPM betas
  4. Decompose into residuals
  5. Run Laplacian diffusion
  6. Extract rough signals
  7. Select 10L / 10S positions
  8. Apply 3-layer regime filters
  9. Calculate portfolio weights
  10. Rebalance if needed (daily)
  11. Calculate daily return
  12. Update portfolio value
  ↓
END: 2025-12-31
  ↓
Calculate: Return, Sharpe, Drawdown, Win Rate
```

### Position Selection Flow
```
Rough Signals (from Laplacian)
  ↓
Sort by magnitude
  ↓
Longs:  Bottom 10 (most negative = will revert up)
Shorts: Top 10 (most positive = will revert down)
  ↓
Sizes:  10% per stock (1/N equal weighting)
  ↓
Exposure Adjustment:
  final_weight = base_weight × market_trend × correlation × riemannian
  ↓
Result: Portfolio weights sum to 0 (market-neutral)
```

### Regime Detection Flow
```
Market Data
  ├→ Layer 1: SPY price vs SMA200
  │   └→ Multiplier: 0.3-1.0 for longs, 1.0 for shorts
  │
  ├→ Layer 2: Mean pairwise correlation
  │   └→ Multiplier: 0.0/0.5/1.0 (hostile/neutral/favorable)
  │
  └→ Layer 3: Riemannian manifold drift
      └→ Multiplier: 0.0/0.7/1.0 (hostile/neutral/favorable)

Combined = multiply all three multipliers
If any = 0 → Move to 100% cash
```

---

## Class Hierarchy

### Engine Classes
```
PaperTradingEngine
├── Manages portfolio state
├── Executes trades
└── Calculates returns

LivePaperTradingEngine (extends PaperTradingEngine)
├── Persistent state (JSON)
├── Fetches live data (yfinance)
└── Daily rebalancing logic

LiveDataFetcher
├── Handles yfinance API calls
├── Caches data locally
└── Point-in-time universe selection
```

### Monitor Classes
```
PerformanceMonitor
├── Tracks equity curve
├── Calculates Sharpe/Drawdown
└── Generates performance reports

SignalMonitor
├── Logs signal values
├── Tracks regime states
└── Stores decision history
```

### Regime Detector Classes
```
MarketTrendFilter (Layer 1)
├── Caches SPY data
├── Computes 200-day SMA
└── Returns bull/bear state

CorrelationRegimeDetector (Layer 2)
├── Computes rolling correlations
├── Detects hostile/neutral/favorable
└── Returns exposure multipliers

RiemannianRegimeDetector (Layer 3)
├── Computes correlation history
├── Builds Fréchet mean
├── Calculates AIRM distance
└── Returns drift-based regime
```

---

## Configuration Points

### Tunable Parameters (paper_trading_config.py)

**Strategy:**
- `n_longs`: Number of long positions (default: 10)
- `n_shorts`: Number of short positions (default: 10)
- `rebalance_interval`: Days between rebalances (default: 1)
- `window_size`: Correlation window (default: 60)
- `laplacian_alpha`: Smoothness parameter (default: 0.8)
- `universe_size`: Total stocks to consider (default: 80)

**Risk Management:**
- `market_trend_enabled`: Use Layer 1 filter (default: True)
- `correlation_regime_enabled`: Use Layer 2 filter (default: True)
- `riemannian_regime_enabled`: Use Layer 3 filter (default: True)
- `correlation_sweet_spot`: Favorable range (default: 0.40-0.65)

**Costs:**
- `transaction_cost_bps`: Fee per trade (default: 20)

**Output:**
- `rebalance_interval`, `lookback`, `output_dir` in DATA_CONFIG

---

## Key Algorithms

### Laplacian Diffusion (graph_diffusion.py)
```python
def solve_laplacian_diffusion(epsilon, alpha=0.8):
    # epsilon: residual vector | alpha: smoothness parameter
    # Solve: (I + alpha*L) f = epsilon
    # f = smooth component | u = epsilon - f = rough signal
    return f, u
```

### CAPM Decomposition (capm.py)
```python
def compute_residuals(returns, market_returns, window=60):
    # For each stock:
    # 1. Estimate beta over rolling window
    # 2. Compute expected return = alpha + beta * market
    # 3. Extract residual = actual - expected
    return residuals
```

### Correlation Regime (correlation_regime.py)
```python
def classify_correlation_regime(mean_correlation):
    if mean_correlation < 0.25 or mean_correlation > 0.75:
        return "hostile"    # Move to cash
    elif 0.25 <= mean_correlation < 0.40 or 0.65 < mean_correlation <= 0.75:
        return "neutral"    # 50% exposure
    else:  # 0.40 <= corr <= 0.65
        return "favorable"  # 100% exposure
```

### Riemannian Distance (riemannian_geometry.py)
```python
def airm_distance(C1, C2):
    # Affine Invariant Riemannian Metric
    # d = ||log(C1^{-1/2} * C2 * C1^{-1/2})||_F
    # = correct geodesic distance on SPD manifold
    return distance
```

---

## Dependencies

**Core:**
- numpy: Numerical computing
- pandas: Data manipulation
- scipy: Linear algebra (Laplacian, matrix ops)
- scikit-learn: KMeans clustering

**Data:**
- yfinance: Market data API

**Monitoring:**
- matplotlib, seaborn: Visualization
- flask: Web dashboard

**Utilities:**
- logging: Audit trails
- json: State persistence

See `requirements.txt` for versions.

---

## Performance Characteristics

### Computational Complexity
| Operation | Complexity | N=80 | Time |
|-----------|-----------|------|------|
| Correlation | O(NT²) | 80×60² | 20ms |
| Laplacian | O(N³) | 80³ | 100ms |
| Inversion | O(N³) | 80³ | 100ms |
| Diffusion | O(N) | 80 | 1ms |
| Position select | O(N log N) | 80 log 80 | <1ms |
| **Total per day** | - | - | ~250ms |

### Memory Usage
- Price history: ~80 stocks × 120 days × 4 bytes = 40 KB
- Correlation matrix: 80×80 × 8 bytes = 51 KB
- Laplacian: 80×80 × 8 bytes = 51 KB
- **Total: ~200 KB** (negligible)

### Scaling
- Scales linearly with number of stocks
- Scales quadratically with lookback window
- Currently comfortable to ~500 stocks

---

## Testing & Validation

### Unit Tests
- `test_capm.py`: CAPM residuals calculation
- `test_graph_diffusion.py`: Laplacian properties
- `test_regimes.py`: Regime classification logic
- `test_riemannian.py`: Manifold operations

### Integration Tests
- `test_full_pipeline.py`: End-to-end backtest
- `test_regime_filtering.py`: Combined filter effects
- `test_live_trading.py`: State persistence

### Validation
- In-sample: 2018-2024 (optimization period)
- OOS: 2025 full year (validation)
- Live: 2026 ongoing (production)

---

## Deployment

### Development
```bash
python paper_trading_main.py  # Run backtest
python live_dashboard.py      # View web UI
```

### Production (Live Trading)
```bash
python schedule_live_trading.py --daemon  # 24/7 process
python live_dashboard.py                   # Monitor via web
```

### Monitoring
- Real-time regime status
- Daily P&L tracking
- Decision log audit trail
- Email/SMS alerts (future)

---

## Future Enhancements

### Planned
1. **Broker Integration**: Interactive Brokers API
2. **Advanced Risk**: Sector constraints, leverage limits
3. **ML Enhancement**: Learn optimal parameters
4. **Execution**: Smart order routing

### Experimental
1. **Spectral Connectivity**: Add eigenvalue monitoring
2. **TDA Drift**: Persistence diagram analysis
3. **Advanced Regimes**: Multi-factor classification
4. **Reinforcement Learning**: Adaptive position sizing

---

**Last Updated**: March 3, 2026  
**Status**: Production ready
