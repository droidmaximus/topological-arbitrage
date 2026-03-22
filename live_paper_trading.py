"""
LIVE PAPER TRADING APPLICATION
================================
Real-time paper trading with the topological arbitrage strategy.

Features:
- Fetches live market data daily
- Generates trading signals using 3-layer regime detection
- Maintains persistent portfolio state
- Logs all trades and decisions
- Email/console alerts for critical events

Usage:
    python live_paper_trading.py              # Run daily update
    python live_paper_trading.py --init       # Initialize new portfolio
    python live_paper_trading.py --status     # Show current status
"""

import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import logging
from pathlib import Path
import json
import argparse
import sys

# Import strategy components
from paper_trading_config import STRATEGY_PARAMS, REGIME_CONFIG
from market_trend_filter import MarketTrendFilter
from correlation_regime import CorrelationRegimeDetector
from riemannian_regime import RiemannianRegimeDetector

# Setup logging
log_dir = Path('live_trading_logs')
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'live_trading.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class LivePaperTradingState:
    """Manages persistent state for live paper trading."""
    
    def __init__(self, state_file='live_trading_state.json'):
        self.state_file = Path('live_trading_state') / state_file
        self.state_file.parent.mkdir(exist_ok=True)
        
        # Default state
        self.state = {
            'initialized': False,
            'initial_capital': 100000,
            'current_capital': 100000,
            'positions': {},  # {ticker: quantity}
            'position_values': {},  # {ticker: market_value}
            'cash': 100000,
            'portfolio_value': 100000,
            'last_rebalance_date': None,
            'days_since_rebalance': 0,
            'rebalance_count': 0,
            'trade_history': [],
            'performance_history': [],
            'signal_history': [],
            'creation_date': None,
            'last_update_date': None
        }
        
        self.load()
    
    def load(self):
        """Load state from disk."""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r') as f:
                    saved_state = json.load(f)
                    self.state.update(saved_state)
                logger.info(f"Loaded state from {self.state_file}")
            except Exception as e:
                logger.error(f"Failed to load state: {e}")
        else:
            logger.info("No existing state found. Use --init to initialize.")
    
    def save(self):
        """Save state to disk."""
        try:
            self.state['last_update_date'] = datetime.now().isoformat()
            with open(self.state_file, 'w') as f:
                json.dump(self.state, f, indent=2, default=str)
            logger.info(f"Saved state to {self.state_file}")
        except Exception as e:
            logger.error(f"Failed to save state: {e}")
    
    def initialize(self, initial_capital=100000):
        """Initialize new portfolio."""
        logger.info(f"Initializing new portfolio with ${initial_capital:,.0f}")
        
        self.state = {
            'initialized': True,
            'initial_capital': initial_capital,
            'current_capital': initial_capital,
            'positions': {},
            'position_values': {},
            'cash': initial_capital,
            'portfolio_value': initial_capital,
            'last_rebalance_date': None,
            'days_since_rebalance': 0,
            'rebalance_count': 0,
            'trade_history': [],
            'performance_history': [],
            'signal_history': [],
            'creation_date': datetime.now().isoformat(),
            'last_update_date': datetime.now().isoformat()
        }
        
        self.save()
        logger.info("Portfolio initialized successfully")


class LiveDataFetcher:
    """Fetches live market data."""
    
    def __init__(self, universe_file='our_stocks.csv'):
        self.universe_file = universe_file
        self.universe = self.load_universe()
    
    def load_universe(self):
        """Load stock universe."""
        try:
            df = pd.read_csv(self.universe_file)
            tickers = df['Ticker'].tolist() if 'Ticker' in df.columns else df.iloc[:, 0].tolist()
            logger.info(f"Loaded {len(tickers)} tickers from {self.universe_file}")
            return tickers
        except Exception as e:
            logger.error(f"Failed to load universe: {e}")
            return []
    
    def fetch_recent_data(self, days=120):
        """
        Fetch recent price and volume data in batches.
        
        Parameters
        ----------
        days : int
            Number of days of historical data to fetch
        
        Returns
        -------
        prices : pd.DataFrame
            Price data (dates × tickers)
        volumes : pd.DataFrame
            Volume data (dates × tickers)
        """
        logger.info(f"Fetching {days} days of data for {len(self.universe)} tickers...")
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days + 30)  # Extra buffer for holidays
        
        # Download in batch (much faster!)
        try:
            logger.info("Downloading data in batch mode...")
            
            data = yf.download(
                tickers=self.universe,
                start=start_date,
                end=end_date,
                progress=True,
                group_by='column',
                threads=True
            )
            
            if data is None or len(data) == 0:
                raise RuntimeError("No data returned from yfinance")
            
            # Extract Close and Volume
            if isinstance(data.columns, pd.MultiIndex):
                # Multi-ticker format
                prices = data['Close'] if 'Close' in data else data['Adj Close']
                volumes = data['Volume']
            else:
                # Single ticker or flat format
                prices = data[['Close']] if 'Close' in data.columns else data[['Adj Close']]
                volumes = data[['Volume']]
            
            # Drop columns with too much missing data
            threshold = len(prices) * 0.5  # Require at least 50% valid data
            prices = prices.dropna(axis=1, thresh=threshold)
            volumes = volumes.dropna(axis=1, thresh=threshold)
            
            # Forward fill remaining gaps
            prices = prices.ffill()
            volumes = volumes.ffill()
            
            # Backward fill any leading NaNs
            prices = prices.bfill()
            volumes = volumes.bfill()
            
            # Get last N days
            prices = prices.iloc[-days:]
            volumes = volumes.iloc[-days:]
            
            logger.info(f"Successfully fetched: {len(prices)} days, {len(prices.columns)} tickers")
            
            if len(prices.columns) < 50:
                logger.warning(f"Only {len(prices.columns)} tickers fetched. May need to check data source.")
            
            return prices, volumes
            
        except Exception as e:
            logger.error(f"Batch download failed: {e}")
            logger.error("Try reducing universe size or check internet connection")
            raise


def compute_returns(prices):
    """Compute daily returns."""
    return prices.pct_change().fillna(0)


def compute_capm_residuals_fast(returns, market_returns, window=60):
    """Compute CAPM residuals."""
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
    """Laplacian diffusion to separate smooth and rough components."""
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


def generate_trading_signals(prices, volumes, state_manager):
    """
    Generate trading signals for today.
    
    Parameters
    ----------
    prices : pd.DataFrame
        Recent price data
    volumes : pd.DataFrame
        Recent volume data
    state_manager : LivePaperTradingState
        State manager
    
    Returns
    -------
    signals : dict
        Trading signals and regime information
    """
    logger.info("\n" + "="*80)
    logger.info("GENERATING TRADING SIGNALS")
    logger.info("="*80)
    
    # Compute returns
    returns = compute_returns(prices)
    market_returns = returns.mean(axis=1)  # Equal-weighted market proxy
    
    # CAPM residuals
    capm_residuals = compute_capm_residuals_fast(
        returns, 
        market_returns, 
        window=STRATEGY_PARAMS['window_size']
    )
    
    # Laplacian decomposition
    window_size = STRATEGY_PARAMS['window_size']
    capm_window = capm_residuals.iloc[-window_size:]
    
    smooth_signal, rough_signal = compute_laplacian_decomposition(
        capm_window,
        alpha=STRATEGY_PARAMS['laplacian_alpha']
    )
    
    # Trading signal = mean rough residuals
    mean_rough = rough_signal.mean()
    
    # Sort by signal
    sorted_signals = mean_rough.sort_values()
    
    # Current date
    current_date = prices.index[-1]
    
    # === LAYER 1: Market Trend Filter ===
    market_filter = MarketTrendFilter(
        spy_data_path=REGIME_CONFIG['market_trend_filter']['spy_data_path'],
        sma_period=REGIME_CONFIG['market_trend_filter']['sma_period']
    )
    
    market_state = market_filter.get_trend_state(current_date)
    market_exposure = market_filter.get_exposure_multipliers(
        current_date,
        REGIME_CONFIG['market_trend_filter']
    )
    
    logger.info(f"\nLayer 1 - Market Trend: {market_state['state']}")
    logger.info(f"  SPY vs SMA200: {market_state['distance_pct']:.2f}%")
    logger.info(f"  Exposure: {market_exposure['long_multiplier']:.0%} long, {market_exposure['short_multiplier']:.0%} short")
    
    # === LAYER 2: Correlation Regime ===
    corr_config = {
        'hostile_high': REGIME_CONFIG['correlation_regime']['hostile_high'],
        'hostile_low': REGIME_CONFIG['correlation_regime']['hostile_low'],
        'favorable_min': REGIME_CONFIG['correlation_regime']['favorable_min'],
        'favorable_max': REGIME_CONFIG['correlation_regime']['favorable_max']
    }
    corr_detector = CorrelationRegimeDetector(corr_config)
    
    returns_window = returns.iloc[-window_size:]
    mean_corr = returns_window.corr().values[np.triu_indices_from(returns_window.corr().values, k=1)].mean()
    
    corr_state = corr_detector.get_exposure_multipliers(mean_corr)
    
    logger.info(f"\nLayer 2 - Correlation Regime: {corr_state['regime']}")
    logger.info(f"  Mean correlation: {mean_corr:.3f}")
    logger.info(f"  Score: {corr_state['score']:.0f}/100")
    logger.info(f"  Exposure: {corr_state['long']:.0%} long, {corr_state['short']:.0%} short")
    
    # === LAYER 5: Riemannian Regime ===
    riemannian_config = {
        'favorable_baseline_path': REGIME_CONFIG['riemannian_regime']['favorable_baseline_path'],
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
    
    # Filter returns to baseline tickers if available (for dimension alignment)
    if riemannian_detector.baseline_tickers is not None:
        baseline_tickers = riemannian_detector.baseline_tickers
        common_tickers = [t for t in baseline_tickers if t in returns.columns]
        
        if len(common_tickers) < len(baseline_tickers) * 0.8:
            logger.warning(f"  Only {len(common_tickers)}/{len(baseline_tickers)} baseline tickers available ({100*len(common_tickers)/len(baseline_tickers):.1f}%)")
            logger.warning(f"  Falling back to rolling baseline computation")
            # Clear baseline to force rolling computation
            riemannian_detector.favorable_baseline = None
            riemannian_detector.baseline_tickers = None
            returns_riemannian = returns
        else:
            logger.info(f"  Using {len(common_tickers)}/{len(baseline_tickers)} baseline tickers for Riemannian ({100*len(common_tickers)/len(baseline_tickers):.1f}% coverage)")
            returns_riemannian = returns[common_tickers]
            
            # Also subset the baseline to match available tickers
            baseline_ticker_indices = [baseline_tickers.index(t) for t in common_tickers]
            riemannian_detector.favorable_baseline = riemannian_detector.favorable_baseline[np.ix_(baseline_ticker_indices, baseline_ticker_indices)]
            riemannian_detector.baseline_tickers = common_tickers
            logger.info(f"  Aligned baseline to {len(common_tickers)} tickers")
    else:
        returns_riemannian = returns
    
    # Build correlation history
    for i in range(60, len(returns_riemannian)):
        window = returns_riemannian.iloc[i-60:i]
        corr_matrix = window.corr().values
        riemannian_detector.add_correlation(corr_matrix)
    
    current_corr = returns_riemannian.iloc[-window_size:].corr().values
    riemannian_state = riemannian_detector.get_exposure_multipliers(
        current_corr,
        method=REGIME_CONFIG['riemannian_regime']['method']
    )
    
    logger.info(f"\nLayer 5 - Riemannian Regime: {riemannian_state['regime']}")
    logger.info(f"  Manifold drift: {riemannian_state['drift']:.3f}")
    if 'drift_percentile' in riemannian_state:
        logger.info(f"  Drift percentile: {riemannian_state['drift_percentile']:.1f}th")
    logger.info(f"  Score: {riemannian_state['score']:.0f}/100")
    logger.info(f"  Exposure: {riemannian_state['long']:.0%} long, {riemannian_state['short']:.0%} short")
    
    # === COMBINED EXPOSURE ===
    combined_long = (
        market_exposure['long_multiplier'] *
        corr_state['long'] *
        riemannian_state['long']
    )
    combined_short = (
        market_exposure['short_multiplier'] *
        corr_state['short'] *
        riemannian_state['short']
    )
    
    logger.info(f"\n=== COMBINED EXPOSURE ===")
    logger.info(f"  Final long: {combined_long:.0%}")
    logger.info(f"  Final short: {combined_short:.0%}")
    
    # === POSITION SELECTION ===
    target_positions = {}
    
    if combined_long > 0 or combined_short > 0:
        # Select top/bottom stocks
        top_universe = STRATEGY_PARAMS['universe_size']
        universe_lookback = STRATEGY_PARAMS['universe_lookback']
        
        # Filter by volume (point-in-time universe)
        volumes_window = volumes.iloc[-universe_lookback:]
        avg_vol = volumes_window.mean()
        top_liquid = avg_vol.nlargest(top_universe).index
        
        signals_filtered = mean_rough[mean_rough.index.isin(top_liquid)]
        signals_sorted = signals_filtered.sort_values()
        
        # Longs (bottom signals)
        n_longs = STRATEGY_PARAMS['n_longs']
        long_tickers = signals_sorted.index[:n_longs].tolist()
        
        for ticker in long_tickers:
            base_weight = 1.0 / n_longs
            target_positions[ticker] = base_weight * combined_long
        
        # Shorts (top signals)
        n_shorts = STRATEGY_PARAMS['n_shorts']
        short_tickers = signals_sorted.index[-n_shorts:].tolist()
        
        for ticker in short_tickers:
            base_weight = -1.0 / n_shorts
            target_positions[ticker] = base_weight * combined_short
        
        logger.info(f"\nTarget Positions:")
        logger.info(f"  {len(long_tickers)} longs: {long_tickers[:5]}...")
        logger.info(f"  {len(short_tickers)} shorts: {short_tickers[:5]}...")
    else:
        logger.info("\n[!] HOSTILE REGIME - Moving to CASH")
        target_positions = {}
    
    # Return signals
    signals = {
        'date': current_date,
        'target_positions': target_positions,
        'market_state': market_state,
        'correlation_regime': corr_state,
        'riemannian_regime': riemannian_state,
        'combined_long_exposure': combined_long,
        'combined_short_exposure': combined_short,
        'mean_correlation': mean_corr,
        'signal_strength': mean_rough.std()
    }
    
    logger.info("="*80)
    
    return signals


def main():
    """Main entry point for live paper trading."""
    parser = argparse.ArgumentParser(description='Live Paper Trading Application')
    parser.add_argument('--init', action='store_true', help='Initialize new portfolio')
    parser.add_argument('--status', action='store_true', help='Show current status')
    parser.add_argument('--capital', type=float, default=100000, help='Initial capital (default: 100000)')
    
    args = parser.parse_args()
    
    # Initialize state manager
    state = LivePaperTradingState()
    
    if args.init:
        state.initialize(initial_capital=args.capital)
        return
    
    if args.status:
        print("\n" + "="*80)
        print("LIVE PAPER TRADING STATUS")
        print("="*80)
        print(f"Initialized: {state.state['initialized']}")
        print(f"Initial Capital: ${state.state['initial_capital']:,.0f}")
        print(f"Current Portfolio Value: ${state.state['portfolio_value']:,.0f}")
        print(f"Cash: ${state.state['cash']:,.0f}")
        print(f"Total Return: {(state.state['portfolio_value'] / state.state['initial_capital'] - 1) * 100:.2f}%")
        print(f"Open Positions: {len(state.state['positions'])}")
        print(f"Last Rebalance: {state.state['last_rebalance_date']}")
        print(f"Days Since Rebalance: {state.state['days_since_rebalance']}")
        print(f"Total Rebalances: {state.state['rebalance_count']}")
        print("="*80)
        return
    
    # Check if initialized
    if not state.state['initialized']:
        logger.error("Portfolio not initialized. Run with --init first.")
        return
    
    # Fetch live data
    logger.info("\n" + "="*80)
    logger.info("LIVE PAPER TRADING - DAILY UPDATE")
    logger.info("="*80)
    logger.info(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
    logger.info(f"Portfolio Value: ${state.state['portfolio_value']:,.0f}")
    logger.info(f"Days Since Rebalance: {state.state['days_since_rebalance']}")
    
    fetcher = LiveDataFetcher()
    prices, volumes = fetcher.fetch_recent_data(days=120)

    # Data quality gate: skip signal generation/rebalance if data fetch quality is too low
    expected_tickers = max(len(fetcher.universe), 1)
    fetched_tickers = len(prices.columns)
    coverage_ratio = fetched_tickers / expected_tickers

    min_coverage_ratio = 0.80
    min_absolute_tickers = max(100, int(0.20 * expected_tickers))

    logger.info(
        f"Data quality: {fetched_tickers}/{expected_tickers} tickers "
        f"({coverage_ratio:.1%} coverage)"
    )

    data_quality_ok = (
        fetched_tickers >= min_absolute_tickers and
        coverage_ratio >= min_coverage_ratio and
        len(prices) >= 60
    )

    if not data_quality_ok:
        logger.warning("\n[!] DATA QUALITY GATE TRIGGERED - Skipping rebalance for this run")
        logger.warning(f"  Required coverage: >= {min_coverage_ratio:.0%}")
        logger.warning(f"  Required tickers: >= {min_absolute_tickers}")
        logger.warning(f"  Required history: >= 60 days")
        logger.warning(f"  Actual: {fetched_tickers} tickers, {coverage_ratio:.1%} coverage, {len(prices)} days")

        state.save()
        logger.info("\n[-] Daily update complete (no rebalance due to data quality)")
        return
    
    # Increment days counter (represents days since last rebalance)
    if state.state['rebalance_count'] > 0:  # Don't increment before first rebalance
        state.state['days_since_rebalance'] += 1
    
    # Check if rebalance needed
    should_rebalance = (
        state.state['days_since_rebalance'] >= STRATEGY_PARAMS['rebalance_interval'] or
        state.state['rebalance_count'] == 0
    )
    
    if should_rebalance:
        logger.info("\n[>] REBALANCING DUE")
        
        # Generate signals
        signals = generate_trading_signals(prices, volumes, state)
        
        # Save signals
        state.state['signal_history'].append(signals)
        state.state['last_rebalance_date'] = signals['date'].isoformat()
        state.state['days_since_rebalance'] = 0
        state.state['rebalance_count'] += 1
        
        # Execute trades (paper trading - just update state)
        # In real implementation, this would send orders to broker
        logger.info("\n[*] PAPER TRADES LOGGED")
        logger.info(f"Target positions: {len(signals['target_positions'])}")
        
        # Save state
        state.save()
        
        logger.info("\n[+] Daily update complete")
    else:
        logger.info(f"\n[-] No rebalance needed ({state.state['days_since_rebalance']}/{STRATEGY_PARAMS['rebalance_interval']} days)")
        state.save()


if __name__ == "__main__":
    main()
