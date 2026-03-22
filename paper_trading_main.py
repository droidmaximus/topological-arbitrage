"""
PAPER TRADING ORCHESTRATOR
===========================
Main script to run paper trading simulation with the optimized strategy.
Integrates data loading, signal generation, portfolio management, and monitoring.
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import logging
from pathlib import Path

# Import paper trading components
from paper_trading_engine import PaperTradingEngine
from paper_trading_monitor import PerformanceMonitor, SignalMonitor
from paper_trading_config import (
    STRATEGY_PARAMS,
    DATA_CONFIG,
    REPORTING_CONFIG,
    TOPOLOGY_CONFIG,
    EXPECTED_PERFORMANCE,
    REGIME_CONFIG
)
from market_trend_filter import MarketTrendFilter
from correlation_regime import CorrelationRegimeDetector
from riemannian_regime import RiemannianRegimeDetector

# Import strategy components from existing code
import sys
sys.path.append('.')

Path('paper_trading_logs').mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('paper_trading_logs/paper_trading.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


# =============================================================================
# STRATEGY FUNCTIONS (from walk_forward_validation_gated.py)
# =============================================================================

def load_live_data():
    """
    Load most recent data for paper trading.
    In production, this would fetch from live API.
    """
    logger.info("Loading data for paper trading...")
    
    # For now, use OOS data as "live" data
    prices_file = DATA_CONFIG['prices_oos']
    volume_file = DATA_CONFIG['volume_oos']
    
    prices = pd.read_csv(prices_file, index_col=0, parse_dates=True)
    volumes = pd.read_csv(volume_file, index_col=0, parse_dates=True)
    
    # Align
    common_dates = prices.index.intersection(volumes.index)
    common_tickers = prices.columns.intersection(volumes.columns)
    
    prices = prices.loc[common_dates, common_tickers]
    volumes = volumes.loc[common_dates, common_tickers]
    
    logger.info(f"  Loaded {len(prices)} days, {len(prices.columns)} stocks")
    logger.info(f"  Date range: {prices.index[0].date()} to {prices.index[-1].date()}")
    
    return prices, volumes


def compute_returns(prices):
    """Compute daily returns."""
    return prices.pct_change().fillna(0)


def compute_capm_residuals_fast(returns, market_returns, window=60):
    """Compute CAPM residuals with rolling beta estimation."""
    n_days, n_stocks = returns.shape
    residuals = np.zeros_like(returns.values)
    
    for i in range(window, n_days):
        window_returns = returns.iloc[i-window:i]
        window_market = market_returns.iloc[i-window:i]
        
        # Beta estimation
        cov_matrix = np.cov(window_returns.T, window_market)
        market_var = cov_matrix[-1, -1]
        betas = cov_matrix[:-1, -1] / (market_var + 1e-8)
        
        # Residuals
        residuals[i] = returns.iloc[i].values - betas * market_returns.iloc[i]
    
    return pd.DataFrame(residuals, index=returns.index, columns=returns.columns)


def compute_laplacian_decomposition(capm_residuals, alpha=0.8):
    """Separate CAPM residuals into smooth and rough components."""
    n_days, n_stocks = capm_residuals.shape
    
    if n_stocks < 2:
        return capm_residuals, capm_residuals * 0
    
    # Correlation matrix
    corr = capm_residuals.corr()
    corr = corr.fillna(0).clip(-1, 1)
    
    # Distance and affinity
    dist = np.sqrt(2 * (1 - corr))
    sigma = dist.values.std()
    W = np.exp(-dist**2 / (sigma**2 + 1e-8))
    
    # Normalized Laplacian
    D = np.diag(W.sum(axis=1))
    D_inv_sqrt = np.diag(1.0 / np.sqrt(np.diag(D) + 1e-8))
    L = np.eye(n_stocks) - D_inv_sqrt @ W @ D_inv_sqrt
    
    # Diffusion
    diffusion_matrix = np.linalg.inv(np.eye(n_stocks) + alpha * L)
    smooth_signal = capm_residuals @ diffusion_matrix.T
    rough_signal = capm_residuals - smooth_signal
    
    return smooth_signal, rough_signal


def get_point_in_time_universe(volumes_window, max_universe=100, min_days=20):
    """Select point-in-time universe based on trailing volume."""
    if volumes_window is None or len(volumes_window) < min_days:
        return []
    
    avg_vol = volumes_window.fillna(0).mean()
    top = avg_vol.nlargest(min(max_universe, len(avg_vol))).index
    return list(top)


def detect_regime(returns_window, threshold_corr=0.80):
    """Detect market regime (favorable for long-short or not)."""
    if len(returns_window) < 10:
        return True
    
    corr = returns_window.corr()
    mean_corr = corr.values[np.triu_indices_from(corr.values, k=1)].mean()
    
    return mean_corr < threshold_corr


def generate_target_positions(
    capm_residuals_window,
    volumes_window,
    returns_window,
    params,
    current_date=None,
    market_filter=None,
    corr_regime_detector=None,
    riemannian_detector=None
):
    """
    Generate target portfolio positions based on signals.
    
    Args:
        capm_residuals_window: CAPM residuals for signal window
        volumes_window: Volume data for universe selection
        returns_window: Returns for regime detection
        params: Strategy parameters
        current_date: Current trading date (for trend filter)
        market_filter: MarketTrendFilter instance (optional)
        corr_regime_detector: CorrelationRegimeDetector instance (optional)
        riemannian_detector: RiemannianRegimeDetector instance (optional)
    
    Returns:
        target_positions: Dict of {ticker: weight}
        signal_data: Dict of signal metrics for monitoring
    """
    # Laplacian decomposition
    smooth_signal, rough_signal = compute_laplacian_decomposition(
        capm_residuals_window,
        alpha=params['laplacian_alpha']
    )
    
    # Trading signal = mean rough residuals
    mean_rough = rough_signal.mean()
    
    # Point-in-time universe
    universe_tickers = get_point_in_time_universe(
        volumes_window,
        max_universe=params['universe_size']
    )
    
    # Filter to universe
    mean_rough_filtered = mean_rough[mean_rough.index.isin(universe_tickers)]
    
    # Rank
    sorted_signals = mean_rough_filtered.sort_values()
    
    # Regime detection
    is_favorable = detect_regime(returns_window)
    
    # Calculate mean correlation for regime detection
    mean_corr = returns_window.corr().values[
        np.triu_indices_from(returns_window.corr().values, k=1)
    ].mean()
    
    # Market trend filter (Layer 1)
    market_trend_state = None
    market_exposure = {'long_multiplier': 1.0, 'short_multiplier': 1.0}
    
    if market_filter is not None and current_date is not None:
        try:
            market_trend_state = market_filter.get_trend_state(current_date)
            market_exposure = market_filter.get_exposure_multipliers(
                current_date,
                REGIME_CONFIG['market_trend_filter']
            )
        except Exception as e:
            logger.warning(f"Market trend filter error: {e}")
    
    # Correlation regime filter (Layer 2)
    corr_regime_state = None
    corr_exposure = {'long': 1.0, 'short': 1.0}
    
    if corr_regime_detector is not None:
        try:
            corr_regime_state = corr_regime_detector.get_exposure_multipliers(mean_corr)
            corr_exposure = corr_regime_state
        except Exception as e:
            logger.warning(f"Correlation regime error: {e}")
    
    # Riemannian regime filter (Layer 5)
    riemannian_state = None
    riemannian_exposure = {'long': 1.0, 'short': 1.0}
    
    if riemannian_detector is not None:
        try:
            # Compute current correlation matrix
            current_corr = returns_window.corr().values
            riemannian_state = riemannian_detector.get_exposure_multipliers(
                current_corr,
                method=REGIME_CONFIG['riemannian_regime']['method']
            )
            riemannian_exposure = riemannian_state
        except Exception as e:
            logger.warning(f"Riemannian regime error: {e}")
    
    # Combine exposure multipliers (market × correlation × riemannian)
    combined_long_multiplier = (
        market_exposure['long_multiplier'] * 
        corr_exposure['long'] * 
        riemannian_exposure['long']
    )
    combined_short_multiplier = (
        market_exposure['short_multiplier'] * 
        corr_exposure['short'] * 
        riemannian_exposure['short']
    )
    
    # Select positions
    if is_favorable:
        # Long-short
        long_tickers = sorted_signals.index[:params['n_longs']].tolist()
        short_tickers = sorted_signals.index[-params['n_shorts']:].tolist()
        
        target_positions = {}
        
        # Apply combined regime multipliers (market trend × correlation)
        for ticker in long_tickers:
            base_weight = 1.0 / params['n_longs']
            target_positions[ticker] = base_weight * combined_long_multiplier
        
        for ticker in short_tickers:
            base_weight = -1.0 / params['n_shorts']
            target_positions[ticker] = base_weight * combined_short_multiplier
    else:
        # Long-only (unfavorable regime)
        long_tickers = sorted_signals.index[:params['n_longs']].tolist()
        
        # Apply combined regime multipliers to longs
        target_positions = {
            ticker: (1.0 / params['n_longs']) * combined_long_multiplier
            for ticker in long_tickers
        }
    
    # Signal metrics for monitoring
    signal_data = {
        'mean_correlation': mean_corr,
        'rough_smooth_ratio': rough_signal.std().mean() / (smooth_signal.std().mean() + 1e-8),
        'signal_dispersion': mean_rough_filtered.std(),
        'regime_favorable': is_favorable,
        'universe_size': len(universe_tickers),
        # Market trend (Layer 1)
        'market_trend_state': market_trend_state['state'] if market_trend_state else None,
        'market_trend_score': market_trend_state['score'] if market_trend_state else None,
        'market_distance_from_sma': market_trend_state['distance_pct'] if market_trend_state else None,
        'market_long_multiplier': market_exposure['long_multiplier'],
        'market_short_multiplier': market_exposure['short_multiplier'],
        # Correlation regime (Layer 2)
        'corr_regime_state': corr_regime_state['regime'] if corr_regime_state else None,
        'corr_regime_score': corr_regime_state['score'] if corr_regime_state else None,
        'corr_long_multiplier': corr_exposure['long'],
        'corr_short_multiplier': corr_exposure['short'],
        # Combined exposure
        'combined_long_multiplier': combined_long_multiplier,
        'combined_short_multiplier': combined_short_multiplier,
    }
    
    return target_positions, signal_data


# =============================================================================
# MAIN PAPER TRADING LOOP
# =============================================================================

def run_paper_trading(start_date=None, end_date=None, initial_capital=100000):
    """
    Run paper trading simulation.
    
    Args:
        start_date: Start date for simulation (default: first date in OOS data)
        end_date: End date (default: last date in OOS data)
        initial_capital: Starting capital
    """
    logger.info("="*80)
    logger.info("PAPER TRADING SIMULATION")
    logger.info("="*80)
    
    # Load data
    prices, volumes = load_live_data()
    returns = compute_returns(prices)
    market_returns = returns.mean(axis=1)
    capm_residuals = compute_capm_residuals_fast(returns, market_returns)
    
    # Date range
    if start_date is None:
        start_date = prices.index[STRATEGY_PARAMS['window_size']]
    if end_date is None:
        end_date = prices.index[-1]
    
    # Initialize components
    engine = PaperTradingEngine(initial_capital, start_date)
    perf_monitor = PerformanceMonitor()
    signal_monitor = SignalMonitor()
    
    # Initialize market trend filter
    market_filter = None
    if REGIME_CONFIG['market_trend_filter']['enable']:
        try:
            market_filter = MarketTrendFilter(
                spy_data_path=REGIME_CONFIG['market_trend_filter']['spy_data_path'],
                sma_period=REGIME_CONFIG['market_trend_filter']['sma_period']
            )
            logger.info(f"Market trend filter enabled (SMA{REGIME_CONFIG['market_trend_filter']['sma_period']})")
        except Exception as e:
            logger.warning(f"Failed to initialize market trend filter: {e}")
            logger.warning("Continuing without market trend filter")
    
    # Initialize correlation regime detector
    corr_regime_detector = None
    if REGIME_CONFIG['correlation_regime']['enable']:
        try:
            corr_regime_config = {
                'hostile_high': REGIME_CONFIG['correlation_regime']['hostile_high'],
                'hostile_low': REGIME_CONFIG['correlation_regime']['hostile_low'],
                'favorable_min': REGIME_CONFIG['correlation_regime']['favorable_min'],
                'favorable_max': REGIME_CONFIG['correlation_regime']['favorable_max']
            }
            corr_regime_detector = CorrelationRegimeDetector(corr_regime_config)
            logger.info("Correlation regime detector enabled")
        except Exception as e:
            logger.warning(f"Failed to initialize correlation regime detector: {e}")
            logger.warning("Continuing without correlation regime detector")
    
    # Initialize Riemannian regime detector (Layer 5)
    riemannian_detector = None
    if REGIME_CONFIG['riemannian_regime']['enable']:
        try:
            riemannian_config = {
                'baseline_window': REGIME_CONFIG['riemannian_regime']['baseline_window'],
                'fast_window': REGIME_CONFIG['riemannian_regime']['fast_window'],
                'slow_window': REGIME_CONFIG['riemannian_regime']['slow_window'],
                'drift_favorable': REGIME_CONFIG['riemannian_regime']['drift_favorable'],
                'drift_hostile': REGIME_CONFIG['riemannian_regime']['drift_hostile'],
                'stability_favorable': REGIME_CONFIG['riemannian_regime']['stability_favorable'],
                'stability_hostile': REGIME_CONFIG['riemannian_regime']['stability_hostile'],
                'n_clusters': REGIME_CONFIG['riemannian_regime']['n_clusters']
            }
            riemannian_detector = RiemannianRegimeDetector(riemannian_config)
            logger.info(f"Riemannian regime detector enabled (method={REGIME_CONFIG['riemannian_regime']['method']})")
        except Exception as e:
            logger.warning(f"Failed to initialize Riemannian regime detector: {e}")
            logger.warning("Continuing without Riemannian regime detector")
    
    logger.info(f"\nSimulation period: {start_date.date()} to {end_date.date()}")
    logger.info(f"Initial capital: ${initial_capital:,.0f}")
    logger.info(f"Strategy: {STRATEGY_PARAMS['n_longs']} longs + {STRATEGY_PARAMS['n_shorts']} shorts")
    logger.info(f"Rebalance interval: {STRATEGY_PARAMS['rebalance_interval']} days")
    
    # Simulate day-by-day
    simulation_dates = prices.loc[start_date:end_date].index
    
    for i, current_date in enumerate(simulation_dates):
        engine.current_date = current_date
        engine.days_since_rebalance += 1
        
        # Get current prices
        prices_current = prices.loc[current_date].to_dict()
        
        # Update portfolio value
        engine.update_portfolio_value(prices_current)
        
        # Check for rebalancing
        should_rebalance = (
            engine.days_since_rebalance >= STRATEGY_PARAMS['rebalance_interval'] or
            engine.rebalance_count == 0  # First rebalance
        )
        
        # Check if enough historical data exists (use full dataset position, not simulation index)
        signal_end = prices.index.get_loc(current_date)
        has_enough_data = signal_end >= STRATEGY_PARAMS['window_size']
        
        if should_rebalance and has_enough_data:
            # Get signal windows
            signal_start = signal_end - STRATEGY_PARAMS['window_size']
            
            capm_window = capm_residuals.iloc[signal_start:signal_end]
            
            vol_start = max(0, signal_end - STRATEGY_PARAMS['universe_lookback'])
            volumes_window = volumes.iloc[vol_start:signal_end]
            
            returns_window = returns.iloc[signal_start:signal_end]
            
            # Generate target positions
            target_positions, signal_data = generate_target_positions(
                capm_window,
                volumes_window,
                returns_window,
                STRATEGY_PARAMS,
                current_date=current_date,
                market_filter=market_filter,
                corr_regime_detector=corr_regime_detector,
                riemannian_detector=riemannian_detector
            )
            
            # Analyze signals
            smooth_signal, rough_signal = compute_laplacian_decomposition(
                capm_window,
                alpha=STRATEGY_PARAMS['laplacian_alpha']
            )
            signal_metrics = signal_monitor.analyze_signals(
                capm_window, rough_signal, smooth_signal
            )
            signal_data.update(signal_metrics)
            
            # Execute rebalance
            engine.rebalance(target_positions, prices_current, signal_data)

            # Topology snapshot on rebalance
            if TOPOLOGY_CONFIG.get('enable') and TOPOLOGY_CONFIG.get('refresh_on_rebalance'):
                try:
                    from topology_visualization_3d import generate_topology_snapshot

                    output_dir = Path(TOPOLOGY_CONFIG['output_dir'])
                    output_dir.mkdir(parents=True, exist_ok=True)
                    output_file = output_dir / (
                        f"{TOPOLOGY_CONFIG['file_prefix']}_{current_date:%Y%m%d}.html"
                    )

                    generate_topology_snapshot(
                        prices_file=DATA_CONFIG['prices_oos'],
                        window=TOPOLOGY_CONFIG['window'],
                        end_date=current_date,
                        output_file=str(output_file),
                        terrain=TOPOLOGY_CONFIG['terrain'],
                        terrain_grid=TOPOLOGY_CONFIG['terrain_grid'],
                        terrain_sigma=TOPOLOGY_CONFIG['terrain_sigma'],
                        terrain_z=TOPOLOGY_CONFIG['terrain_z'],
                        terrain_z_scale=TOPOLOGY_CONFIG['terrain_z_scale']
                    )
                except Exception as exc:
                    logger.warning(f"Topology snapshot failed: {exc}")
        
        # Daily monitoring
        if i > 0 and i % 5 == 0:  # Check every 5 days
            stats = engine.get_summary_stats()
            
            # Performance alerts
            perf_alerts = perf_monitor.check_performance_alerts(
                stats, engine.daily_returns
            )
            
            # Turnover alerts
            turnover_alerts = perf_monitor.check_turnover_alerts(
                engine.rebalance_history
            )
            
            # Signal alerts
            signal_alerts = []
            if engine.rebalance_history:
                last_signal = engine.rebalance_history[-1].get('signal_data', {})
                signal_alerts = perf_monitor.check_signal_alerts(last_signal)
            
            all_alerts = perf_alerts + turnover_alerts + signal_alerts
            
            if all_alerts:
                logger.warning(perf_monitor.generate_alert_report(all_alerts))
                perf_monitor.save_alerts(all_alerts)
        
        # Check stop-loss
        stop_triggered, stop_reason = engine.check_stop_loss()
        if stop_triggered:
            logger.critical(f"STOP-LOSS TRIGGERED: {stop_reason}")
            logger.critical("Halting simulation")
            break
    
    # Final reporting
    logger.info("\n" + "="*80)
    logger.info("SIMULATION COMPLETE")
    logger.info("="*80)
    
    final_stats = engine.get_summary_stats()
    
    logger.info(f"\nFINAL RESULTS:")
    logger.info(f"  Portfolio value: ${engine.portfolio_value:,.0f}")
    logger.info(f"  Total return: {final_stats['total_return']:.2f}%")
    logger.info(f"  Sharpe ratio: {final_stats['sharpe_ratio']:.2f}")
    logger.info(f"  Max drawdown: {final_stats['max_drawdown']:.2f}%")
    logger.info(f"  Annual volatility: {final_stats['annual_volatility']:.2f}%")
    logger.info(f"  Total trades: {final_stats['num_trades']}")
    logger.info(f"  Rebalances: {final_stats['num_rebalances']}")
    logger.info(f"  Days tracked: {final_stats['days_tracked']}")
    
    # Signal diagnostics
    logger.info(signal_monitor.get_signal_diagnostics())
    
    # Save logs
    engine.save_state()
    engine.save_trade_log()
    engine.save_performance_log()
    
    # Comparison to expectations
    logger.info("\n" + "="*80)
    logger.info("COMPARISON TO BACKTEST EXPECTATIONS")
    logger.info("="*80)
    
    sharpe_vs_target = final_stats['sharpe_ratio'] - EXPECTED_PERFORMANCE['sharpe_target']
    logger.info(f"\nSharpe Ratio:")
    logger.info(f"  Target: {EXPECTED_PERFORMANCE['sharpe_target']:.2f}")
    logger.info(f"  Actual: {final_stats['sharpe_ratio']:.2f}")
    logger.info(f"  Difference: {sharpe_vs_target:+.2f}")
    
    if final_stats['sharpe_ratio'] >= EXPECTED_PERFORMANCE['sharpe_target']:
        logger.info("  ✅ MEETS OR EXCEEDS TARGET")
    elif final_stats['sharpe_ratio'] >= EXPECTED_PERFORMANCE['sharpe_min_acceptable']:
        logger.info("  ⚠️  BELOW TARGET BUT ACCEPTABLE")
    else:
        logger.info("  ❌ BELOW MINIMUM ACCEPTABLE LEVEL")
    
    return engine, perf_monitor, signal_monitor


if __name__ == "__main__":
    # Run paper trading simulation on OOS data
    engine, perf_monitor, signal_monitor = run_paper_trading()
