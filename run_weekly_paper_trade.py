"""
Weekly Paper Trading Test
=========================
Run a 1-week paper trading simulation with positions and signals.
Uses warmup data (starts from 2024-01-01) to provide sufficient history.
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import logging
from pathlib import Path
import argparse

# Import paper trading components
from paper_trading_engine import PaperTradingEngine
from paper_trading_config import STRATEGY_PARAMS, REGIME_CONFIG
from market_trend_filter import MarketTrendFilter
from correlation_regime import CorrelationRegimeDetector
from riemannian_regime import RiemannianRegimeDetector

# Import strategy functions from paper_trading_main
from paper_trading_main import (
    compute_returns, 
    compute_capm_residuals_fast, 
    detect_regime,
    get_point_in_time_universe,
    generate_target_positions,
    compute_laplacian_decomposition
)

# Simple monitoring stubs (since paper_trading_monitor doesn't exist)
class SimpleMonitor:
    def analyze_signals(self, capm_window, rough_signal, smooth_signal):
        return {}
    def check_performance_alerts(self, stats, returns):
        return []
    def check_turnover_alerts(self, history):
        return []

Path('paper_trading_logs').mkdir(exist_ok=True)
Path('paper_trading_reports').mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('paper_trading_logs/weekly_test.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def run_weekly_simulation(
    start_date='2025-11-01',
    end_date=None,
    initial_capital=100000,
    disable_regime=False,
    prices_file=None,
    volumes_file=None
):
    """
    Run a paper trading simulation for specified period.
    
    Args:
        start_date: Start date for simulation (YYYY-MM-DD)
        end_date: End date for simulation (YYYY-MM-DD), None = use all available data
        initial_capital: Starting capital
        disable_regime: If True, bypass all regime detection (always full exposure)
        prices_file: Path to prices CSV (default: oos_warmup file)
        volumes_file: Path to volumes CSV (default: oos_warmup file)
    """
    logger.info("="*80)
    logger.info("PAPER TRADING SIMULATION")
    if disable_regime:
        logger.info("*** REGIME DETECTION DISABLED - FULL EXPOSURE MODE ***")
    logger.info("="*80)
    
    # Load data with warmup (starts from 2024-01-01)
    logger.info("Loading data with warmup...")
    if prices_file is None:
        prices_file = 'data_cache/prices_2024-01-01_2026-02-26_oos_warmup.csv'
    if volumes_file is None:
        volumes_file = 'data_cache/volume_2024-01-01_2026-02-26_oos_warmup.csv'
    
    logger.info(f"  Prices: {prices_file}")
    logger.info(f"  Volumes: {volumes_file}")
    
    prices = pd.read_csv(prices_file, index_col=0, parse_dates=True)
    volumes = pd.read_csv(volumes_file, index_col=0, parse_dates=True)
    
    # Align data
    common_dates = prices.index.intersection(volumes.index)
    common_tickers = prices.columns.intersection(volumes.columns)
    prices = prices.loc[common_dates, common_tickers]
    volumes = volumes.loc[common_dates, common_tickers]
    
    logger.info(f"  Data loaded: {len(prices)} days, {len(prices.columns)} stocks")
    logger.info(f"  Date range: {prices.index[0].date()} to {prices.index[-1].date()}")
    
    # Compute returns and CAPM residuals
    returns = compute_returns(prices)
    market_returns = returns.mean(axis=1)
    capm_residuals = compute_capm_residuals_fast(returns, market_returns)
    
    # Find start date index
    start_date_dt = pd.to_datetime(start_date)
    if start_date_dt not in prices.index:
        # Find nearest date after start_date
        valid_dates = prices.index[prices.index >= start_date_dt]
        if len(valid_dates) == 0:
            raise ValueError(f"No data available after {start_date}")
        start_date_dt = valid_dates[0]
    
    start_idx = prices.index.get_loc(start_date_dt)
    
    # Find end date index
    if end_date:
        end_date_dt = pd.to_datetime(end_date)
        if end_date_dt not in prices.index:
            # Find nearest date before end_date
            valid_dates = prices.index[prices.index <= end_date_dt]
            if len(valid_dates) == 0:
                raise ValueError(f"No data available before {end_date}")
            end_date_dt = valid_dates[-1]
        end_idx = prices.index.get_loc(end_date_dt) + 1
    else:
        end_idx = len(prices)
    
    simulation_dates = prices.index[start_idx:end_idx]
    logger.info(f"\nSimulation period: {simulation_dates[0].date()} to {simulation_dates[-1].date()}")
    logger.info(f"Number of trading days: {len(simulation_dates)}")
    
    # Initialize components
    engine = PaperTradingEngine(initial_capital, simulation_dates[0])
    signal_monitor = SimpleMonitor()
    
    # Initialize regime detectors (if enabled)
    market_filter = None
    corr_regime_detector = None
    riemannian_detector = None
    
    if not disable_regime:
        market_filter = MarketTrendFilter(
            spy_data_path=REGIME_CONFIG['market_trend_filter']['spy_data_path'],
            sma_period=REGIME_CONFIG['market_trend_filter']['sma_period']
        )
        
        # Use default correlation thresholds
        corr_regime_config = {
            'hostile_high': 0.75,
            'hostile_low': 0.25,
            'favorable_min': 0.40,
            'favorable_max': 0.65
        }
        corr_regime_detector = CorrelationRegimeDetector(corr_regime_config)
        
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
        logger.info("Regime detection ENABLED (3 layers active)")
    else:
        logger.info("Regime detection DISABLED (always full exposure)")
    
    logger.info(f"Initial capital: ${initial_capital:,.0f}")
    logger.info(f"Strategy: {STRATEGY_PARAMS['n_longs']} longs + {STRATEGY_PARAMS['n_shorts']} shorts")
    logger.info(f"Rebalance interval: {STRATEGY_PARAMS['rebalance_interval']} days")
    
    # Store daily results
    daily_results = []
    
    # Main simulation loop
    logger.info("\n" + "="*80)
    logger.info("DAILY SIMULATION")
    logger.info("="*80)
    
    for i, current_date in enumerate(simulation_dates):
        idx = prices.index.get_loc(current_date)
        
        logger.info(f"\n--- Day {i+1}/{len(simulation_dates)}: {current_date.date()} ---")
        
        # Check if enough warmup data
        if idx < STRATEGY_PARAMS['window_size']:
            logger.info(f"  Skipping (insufficient warmup)")
            continue
        
        # Get current prices
        prices_current = prices.iloc[idx]
        
        # Update portfolio values
        engine.update_portfolio_value(prices_current)
        engine.current_date = current_date
        
        # Check if rebalance needed
        should_rebalance = (engine.days_since_rebalance >= STRATEGY_PARAMS['rebalance_interval'])
        
        if should_rebalance:
            logger.info(f"  >> REBALANCE #{engine.rebalance_count + 1}")
            
            # Windows for signals
            signal_start = max(0, idx - STRATEGY_PARAMS['window_size'])
            signal_end = idx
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
            
            # Log regime state (only if enabled)
            if not disable_regime:
                logger.info(f"  Market Trend: {signal_data.get('market_trend_state', 'N/A')}")
                logger.info(f"    Distance from SMA200: {signal_data.get('market_trend_distance_pct', 0):.2f}%")
                logger.info(f"  Correlation Regime: {signal_data.get('corr_regime_state', 'N/A')}")
                logger.info(f"    Mean Correlation: {signal_data.get('mean_correlation', 0):.3f}")
                logger.info(f"  Riemannian Regime: {signal_data.get('riemannian_regime', 'N/A')}")
                logger.info(f"    Manifold Drift: {signal_data.get('riemannian_drift', 0):.3f}")
                logger.info(f"  Combined Exposure: Long={signal_data.get('combined_long_multiplier', 0):.1%}, Short={signal_data.get('combined_short_multiplier', 0):.1%}")
            else:
                logger.info(f"  Regime Detection: DISABLED (full exposure mode)")
                logger.info(f"    Mean Correlation: {signal_data.get('mean_correlation', 0):.3f} (for reference only)")

            
            # Display positions
            if target_positions:
                longs = {k: v for k, v in target_positions.items() if v > 0}
                shorts = {k: v for k, v in target_positions.items() if v < 0}
                
                if longs:
                    logger.info(f"\n  === LONG POSITIONS ({len(longs)}) ===")
                    for ticker, weight in sorted(longs.items(), key=lambda x: x[1], reverse=True):
                        dollar_value = weight * engine.portfolio_value
                        signal_val = rough_signal.mean()[ticker] if ticker in rough_signal.mean() else np.nan
                        current_price = prices_current[ticker] if ticker in prices_current else np.nan
                        logger.info(f"    {ticker:6s}: {weight:6.2%} (${dollar_value:10,.0f})  Price: ${current_price:7.2f}  Signal: {signal_val:7.4f}")
                
                if shorts:
                    logger.info(f"\n  === SHORT POSITIONS ({len(shorts)}) ===")
                    for ticker, weight in sorted(shorts.items(), key=lambda x: x[1]):
                        dollar_value = weight * engine.portfolio_value
                        signal_val = rough_signal.mean()[ticker] if ticker in rough_signal.mean() else np.nan
                        current_price = prices_current[ticker] if ticker in prices_current else np.nan
                        logger.info(f"    {ticker:6s}: {weight:6.2%} (${dollar_value:10,.0f})  Price: ${current_price:7.2f}  Signal: {signal_val:7.4f}")
            else:
                logger.info(f"  >>> MOVING TO CASH (hostile regime)")
            
            # Execute rebalance
            engine.rebalance(target_positions, prices_current, signal_data)
        else:
            logger.info(f"  No rebalance (days since last: {engine.days_since_rebalance})")
            engine.days_since_rebalance += 1
        
        # Store daily snapshot
        stats = engine.get_summary_stats()
        daily_result = {
            'date': current_date,
            'portfolio_value': engine.portfolio_value,
            'cash': engine.cash,
            'total_return': stats.get('total_return', 0.0) if stats else 0.0,
            'num_positions': len(engine.positions),
            'rebalanced': should_rebalance
        }
        daily_results.append(daily_result)
        
        logger.info(f"  Portfolio Value: ${engine.portfolio_value:,.2f}")
        logger.info(f"  Return: {stats.get('total_return', 0.0) if stats else 0.0:+.2f}%")
        logger.info(f"  Positions: {len(engine.positions)}")
    
    # Final summary
    logger.info("\n" + "="*80)
    logger.info("WEEKLY SUMMARY")
    logger.info("="*80)
    
    final_stats = engine.get_summary_stats()
    
    logger.info(f"\nPortfolio Performance:")
    logger.info(f"  Initial Capital:    ${initial_capital:,.2f}")
    logger.info(f"  Final Value:        ${engine.portfolio_value:,.2f}")
    logger.info(f"  Total Return:       {final_stats.get('total_return', 0.0):+.2f}%")
    logger.info(f"  Max Drawdown:       {final_stats.get('max_drawdown', 0.0):.2f}%")
    
    logger.info(f"\nTrading Activity:")
    logger.info(f"  Total Trades:       {final_stats.get('num_trades', 0)}")
    logger.info(f"  Rebalances:         {final_stats.get('num_rebalances', 0)}")
    logger.info(f"  Transaction Costs:  ${sum([t.get('cost', 0) for t in engine.trade_history]):,.2f}")
    
    # Save results
    results_df = pd.DataFrame(daily_results)
    regime_suffix = "_no_regime" if disable_regime else "_with_regime"
    output_file = f'paper_trading_reports/simulation_{simulation_dates[0].strftime("%Y%m%d")}_{simulation_dates[-1].strftime("%Y%m%d")}{regime_suffix}.csv'
    results_df.to_csv(output_file, index=False)
    logger.info(f"\nResults saved to: {output_file}")
    
    # Save final positions
    if engine.positions:
        positions_data = []
        for ticker, shares in engine.positions.items():
            price = prices.loc[simulation_dates[-1], ticker]
            value = shares * price
            weight = value / engine.portfolio_value
            positions_data.append({
                'ticker': ticker,
                'shares': shares,
                'price': price,
                'value': value,
                'weight_pct': weight * 100
            })
        
        positions_df = pd.DataFrame(positions_data)
        positions_df = positions_df.sort_values('weight_pct', ascending=False)
        final_pos_file = f'paper_trading_reports/final_positions_{simulation_dates[-1].strftime("%Y%m%d")}.csv'
        positions_df.to_csv(final_pos_file, index=False)
        logger.info(f"Final positions saved to: {final_pos_file}")
        
        logger.info(f"\nFinal Holdings ({len(positions_df)} positions):")
        logger.info(positions_df.to_string(index=False))
    
    return engine, results_df


if __name__ == "__main__":
    # Parse command-line arguments
    parser = argparse.ArgumentParser(description='Run paper trading simulation')
    parser.add_argument('--start-date', type=str, default='2026-01-03',
                        help='Simulation start date (YYYY-MM-DD)')
    parser.add_argument('--end-date', type=str, default='2026-02-26',
                        help='Simulation end date (YYYY-MM-DD)')
    parser.add_argument('--capital', type=float, default=100000,
                        help='Initial capital (default: 100000)')
    parser.add_argument('--no-regime', action='store_true',
                        help='Disable all regime detection (always full exposure)')
    parser.add_argument('--prices', type=str, default=None,
                        help='Path to prices CSV file')
    parser.add_argument('--volumes', type=str, default=None,
                        help='Path to volumes CSV file')
    
    args = parser.parse_args()
    
    # Update log file path based on regime mode and dates
    log_suffix = "no_regime" if args.no_regime else "with_regime"
    start_str = args.start_date.replace('-', '')
    end_str = args.end_date.replace('-', '')
    log_file = f'paper_trading_logs/{start_str}_{end_str}_{log_suffix}.log'
    
    # Reconfigure logging with new filename
    logger.handlers.clear()
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ],
        force=True
    )
    logger = logging.getLogger(__name__)
    
    # Run simulation from Jan 3, 2026 to latest available data (Feb 26, 2026)
    engine, results = run_weekly_simulation(
        start_date=args.start_date,
        end_date=args.end_date,
        initial_capital=args.capital,
        disable_regime=args.no_regime,
        prices_file=args.prices,
        volumes_file=args.volumes
    )
