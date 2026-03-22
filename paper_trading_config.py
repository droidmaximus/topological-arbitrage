"""
PAPER TRADING CONFIGURATION
============================
Central configuration for paper trading monitoring platform.
"""

# =============================================================================
# STRATEGY PARAMETERS (From Grid Search Winners)
# =============================================================================

STRATEGY_PARAMS = {
    'n_longs': 10,
    'n_shorts': 10,
    'rebalance_interval': 1,  # days (set to 1 for daily rebalancing)
    'continuity_buffer': 30,   # ranks
    'universe_lookback': 120,  # days
    'universe_size': 80,       # stocks
    'window_size': 60,         # days for Laplacian
    'laplacian_alpha': 0.8,
    'transaction_cost_bps': 20,  # 0.20%
    'use_regime_gate': True,
    'use_position_continuity': True,
    'use_point_in_time_universe': True
}

# =============================================================================
# PERFORMANCE EXPECTATIONS (From Backtests)
# =============================================================================

# Conservative estimates blending walk-forward and OOS validation
EXPECTED_PERFORMANCE = {
    'sharpe_target': 0.5,           # Conservative (between 0.28-0.86 range)
    'sharpe_min_acceptable': 0.2,   # Below this = RED FLAG
    'sharpe_warning': 0.3,          # Below this = YELLOW FLAG
    
    'annual_return_target': 12.0,   # Conservative % (between 3.7-44% range)
    'annual_return_min': 5.0,       # Below this = concern
    
    'max_drawdown_target': 15.0,    # Maximum % drawdown before alert
    'max_drawdown_critical': 25.0,  # Stop if exceeded
    
    'daily_loss_limit': 3.0,        # Max single-day loss %
    'weekly_loss_limit': 8.0,       # Max weekly loss %
    'monthly_loss_limit': 12.0,     # Max monthly loss %
}

# Backtest reference ranges for comparison
BACKTEST_RANGES = {
    'sharpe': {
        'walk_forward': 0.86,
        'oos_validation_is': 0.28,
        'oos_validation_oos': 2.39,
        'conservative_estimate': 0.5
    },
    'annual_return': {
        'walk_forward': 30.14,
        'oos_validation_is': 3.71,
        'oos_validation_oos': 44.48,
        'conservative_estimate': 12.0
    }
}

# =============================================================================
# MONITORING THRESHOLDS
# =============================================================================

ALERT_THRESHOLDS = {
    # Performance alerts
    'sharpe_rolling_30d': 0.3,      # Warn if 30-day rolling Sharpe < this
    'sharpe_rolling_60d': 0.4,      # Warn if 60-day rolling Sharpe < this
    
    # Drawdown alerts
    'drawdown_yellow': 10.0,        # Yellow flag at -10%
    'drawdown_red': 15.0,           # Red flag at -15%
    'drawdown_critical': 25.0,      # Consider stopping at -25%
    
    # Turnover alerts (vs backtest avg of 0.03-0.09 per rebalance)
    'turnover_high': 0.15,          # Warn if > 15% per rebalance
    'turnover_critical': 0.30,      # Critical if > 30%
    
    # Cost alerts
    'cost_per_trade_high': 0.05,    # Warn if > 5 bps per trade
    'cost_per_trade_critical': 0.10, # Critical if > 10 bps
    
    # Signal degradation
    'correlation_extreme': 0.85,    # Market correlation too high
    'laplacian_alpha_ratio': 0.5,   # Rough/smooth signal ratio warning
}

# =============================================================================
# POSITION LIMITS
# =============================================================================

POSITION_LIMITS = {
    'max_position_size': 0.15,      # Max 15% of portfolio in one stock
    'min_position_size': 0.01,      # Min 1% (for 10 longs + 10 shorts = 10% each)
    'max_sector_exposure': 0.30,    # Max 30% in one sector
    'max_leverage': 2.0,            # Max gross exposure (1.0 long + 1.0 short)
    'target_leverage': 2.0,         # Target leverage
}

# =============================================================================
# DATA SOURCES
# =============================================================================

DATA_CONFIG = {
    'prices_cache': 'data_cache/prices_2016-01-01_2025-01-01_d412f852e23e.csv',
    'volume_cache': 'data_cache/volume_2019-01-01_2025-01-01_a877184747be.csv',
    'prices_oos': 'data_cache/prices_2025-01-01_2026-02-26_oos.csv',
    'volume_oos': 'data_cache/volume_2025-01-01_2026-02-26_oos.csv',
    
    # For live/paper trading (would be API connections in production)
    'live_data_source': 'yahoo_finance',  # or 'alpaca', 'interactive_brokers'
    'update_frequency': 'daily',          # 'daily' or 'intraday'
}

# =============================================================================
# REPORTING
# =============================================================================

REPORTING_CONFIG = {
    'daily_report': True,
    'weekly_report': True,
    'monthly_report': True,
    
    'report_dir': 'paper_trading_reports',
    'log_dir': 'paper_trading_logs',
    'position_history_file': 'position_history.csv',
    'trade_log_file': 'trade_log.csv',
    'performance_log_file': 'performance_log.csv',
    
    'email_alerts': False,  # Set to True for email notifications
    'email_recipients': [],
    'slack_webhook': None,  # Add Slack webhook URL for notifications
}

# =============================================================================
# TOPOLOGY VISUALIZATION
# =============================================================================

TOPOLOGY_CONFIG = {
    'enable': True,
    'output_dir': 'visualizations',
    'window': STRATEGY_PARAMS['window_size'],
    'terrain': True,
    'animate': False,
    'terrain_grid': 60,
    'terrain_sigma': 0.18,
    'terrain_z': 'rough',
    'terrain_z_scale': 4.0,
    'refresh_on_rebalance': True,
    'file_prefix': 'topology_terrain_snapshot'
}

# =============================================================================
# REGIME DETECTION (Multi-Layer)
# =============================================================================

REGIME_CONFIG = {
    # Layer 1: Market Trend Filter (SPY SMA)
    'market_trend_filter': {
        'enable': False,
        'spy_data_path': 'data_cache/spy_prices_2018-01-02_2026-02-25.csv',
        'sma_period': 200,              # SMA(200) - industry standard
        'bear_long_exposure': 0.30,     # Reduce long exposure to 30% when SPY < SMA200
        'bear_short_exposure': 1.00,    # Keep full short exposure in bear markets
    },
    
    # Layer 2: Correlation Regime (Sweet Spot Model)
    'correlation_regime': {
        'enable': False,  # DISABLE - it's not helping, let signal trade
    },
    
    # Layer 3: Spectral Connectivity (Laplacian)
    'spectral_regime': {
        'enable': False,
        'connectivity_threshold': 0.30,  # Algebraic connectivity threshold
        'use_percentile': True,          # Use rolling percentile instead of fixed
        'percentile': 50,                # Median split
    },
    
    # Layer 4: TDA Topology Drift (Future enhancement)
    'tda_drift': {
        'enable': False,                 # Not implemented yet
        'fast_window': 20,               # Days for fast persistence diagram
        'slow_window': 60,               # Days for slow persistence diagram
        'drift_threshold_percentile': 75, # High drift = unstable
    },
    
    # Layer 5: Riemannian Manifold Geometry (IMPLEMENTED)
    'riemannian_regime': {
        'enable': False,
        'method': 'drift',               # 'drift' or 'stability'
        'favorable_baseline_path': 'favorable_baseline.npz',  # Pre-computed favorable baseline
        'baseline_window': 60,           # Days for Fréchet mean baseline (if no pre-computed baseline)
        'fast_window': 20,               # Days for fast cluster
        'slow_window': 60,               # Days for slow cluster
        # CALIBRATED THRESHOLDS (based on analyze_riemannian_drift.py results)
        # Historical: drift 7.6-12.5, favorable periods: 8.5±0.7, hostile: 11.2±0.4
        'drift_favorable': 9.0,          # Max drift for favorable (below ~25th percentile of hostile)
        'drift_hostile': 11.0,           # Min drift for hostile (above ~75th percentile of favorable)
        'stability_favorable': 0.7,      # Min stability for favorable
        'stability_hostile': 0.5,        # Max stability for hostile
        'n_clusters': 5,                 # K-Means clusters
        # Exposure by regime
        'hostile_exposure': {'long': 0.0, 'short': 0.0},    # Move to cash
        'neutral_exposure': {'long': 0.7, 'short': 0.7},    # Reduce exposure
        'favorable_exposure': {'long': 1.0, 'short': 1.0},  # Full exposure
    },
    
    # Regime Score Weighting (0-100 scale)
    'score_weights': {
        'market_trend': 0.35,            # 35% weight - most important
        'correlation': 0.25,             # 25% weight
        'riemannian': 0.20,              # 20% weight - geometrically correct
        'spectral': 0.15,                # 15% weight
        'tda_drift': 0.05,               # 5% weight (when enabled)
    },
    
    # Exposure Scaling by Regime Score
    'exposure_scaling': {
        'score_80_100': 1.00,            # Highly favorable: 100% target exposure
        'score_60_80': 0.80,             # Moderately favorable: 80%
        'score_40_60': 0.50,             # Neutral: 50%
        'score_20_40': 0.30,             # Unfavorable: 30%
        'score_0_20': 0.10,              # Hostile: 10% (mostly cash)
    },
    
    # Position Structure by Regime
    'position_structure': {
        'favorable': 'long_short',       # Score > 60: Full long-short
        'neutral': 'long_short',         # Score 40-60: Reduced long-short
        'unfavorable': 'long_only',      # Score 20-40: Long-only defensive
        'hostile': 'cash',               # Score < 20: Move to cash
    },
    
    # Regime Stability (prevent whipsawing)
    'stability': {
        'min_days_between_transitions': 5,  # Minimum 5 days before regime change
        'transition_buffer': 5,           # Buffer zone to prevent rapid flipping
    },
}

# =============================================================================
# PAPER TRADING ACCOUNT
# =============================================================================

ACCOUNT_CONFIG = {
    'initial_capital': 100000,      # $100K starting capital
    'currency': 'USD',
    'start_date': '2026-02-26',     # Today
    
    # Slippage assumptions (conservative)
    'slippage_bps': 5,              # 5 bps assumed slippage
    'market_impact_model': 'linear', # 'none', 'linear', or 'sqrt'
    'market_impact_coeff': 0.1,     # Impact per 1% of ADV
}

# =============================================================================
# MONITORING INTERVALS
# =============================================================================

MONITORING_CONFIG = {
    'check_frequency': 'daily',      # How often to update
    'lookback_periods': {
        'short': 10,   # 10 days for recent performance
        'medium': 30,  # 30 days for monthly rolling
        'long': 60,    # 60 days for trend analysis
    },
    
    'metrics_to_track': [
        'portfolio_value',
        'daily_return',
        'cumulative_return',
        'sharpe_ratio',
        'max_drawdown',
        'current_drawdown',
        'volatility',
        'turnover',
        'transaction_costs',
        'gross_exposure',
        'net_exposure',
        'num_positions_long',
        'num_positions_short',
        'rebalance_count',
    ]
}

# =============================================================================
# STOP-LOSS RULES
# =============================================================================

STOP_LOSS_CONFIG = {
    'enable_stop_loss': True,
    'stop_loss_rules': [
        {
            'name': 'Max Drawdown Stop',
            'condition': 'drawdown >= 25%',
            'action': 'flatten_all_positions',
            'notify': True
        },
        {
            'name': 'Daily Loss Limit',
            'condition': 'daily_loss >= 3%',
            'action': 'no_new_trades_today',
            'notify': True
        },
        {
            'name': 'Sharpe Degradation',
            'condition': 'sharpe_60d < 0.1 for 2 weeks',
            'action': 'reduce_exposure_50%',
            'notify': True
        }
    ]
}

# =============================================================================
# VALIDATION
# =============================================================================

def validate_config():
    """Validate configuration parameters."""
    errors = []
    
    # Check strategy params sum correctly
    if STRATEGY_PARAMS['n_longs'] + STRATEGY_PARAMS['n_shorts'] > STRATEGY_PARAMS['universe_size']:
        errors.append("n_longs + n_shorts exceeds universe_size")
    
    # Check position limits make sense
    min_pos = 1.0 / (STRATEGY_PARAMS['n_longs'] + STRATEGY_PARAMS['n_shorts'])
    if POSITION_LIMITS['min_position_size'] > min_pos:
        errors.append(f"min_position_size too high for {STRATEGY_PARAMS['n_longs']+STRATEGY_PARAMS['n_shorts']} positions")
    
    # Check leverage constraints
    expected_leverage = 2.0  # 1.0 long + 1.0 short
    if POSITION_LIMITS['target_leverage'] < expected_leverage:
        errors.append("target_leverage too low for long-short strategy")
    
    if errors:
        raise ValueError("Configuration errors:\n" + "\n".join(errors))
    
    return True

if __name__ == "__main__":
    validate_config()
    print("✅ Configuration valid")
    print(f"\nStrategy: {STRATEGY_PARAMS['n_longs']} longs + {STRATEGY_PARAMS['n_shorts']} shorts")
    print(f"Rebalance: Every {STRATEGY_PARAMS['rebalance_interval']} days")
    print(f"Universe: Top {STRATEGY_PARAMS['universe_size']} by {STRATEGY_PARAMS['universe_lookback']}-day volume")
    print(f"Expected Sharpe: {EXPECTED_PERFORMANCE['sharpe_target']} (conservative)")
    print(f"Expected Return: {EXPECTED_PERFORMANCE['annual_return_target']}% annually")
