"""
Market Trend Filter for Regime Detection

Implements SPY SMA(200) trend filter to identify bull/bear market regimes.
This is Layer 1 of the multi-layer regime detection system.

Theory:
-------
When SPY < SMA(200), market is in downtrend (bear regime):
- Reduce long exposure (capital preservation)
- Maintain or increase short exposure (profit from decline)
- Move to defensive positioning

When SPY > SMA(200), market is in uptrend (bull regime):
- Normal long-short operation
- Full capital deployment
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class MarketTrendFilter:
    """
    SPY SMA(200) trend filter for market regime detection.
    """
    
    def __init__(self, spy_data_path, sma_period=200):
        """
        Initialize market trend filter.
        
        Args:
            spy_data_path: Path to SPY price CSV
            sma_period: SMA period (default 200 days)
        """
        self.sma_period = sma_period
        self.spy_prices = None
        self.sma = None
        
        # Load SPY data
        self._load_spy_data(spy_data_path)
        
        logger.info(f"Market trend filter initialized (SMA{sma_period})")
        logger.info(f"  SPY data: {len(self.spy_prices)} days")
        logger.info(f"  Date range: {self.spy_prices.index[0].date()} to {self.spy_prices.index[-1].date()}")
    
    def _load_spy_data(self, spy_data_path):
        """Load and prepare SPY price data."""
        if not Path(spy_data_path).exists():
            raise FileNotFoundError(f"SPY data not found: {spy_data_path}")
        
        df = pd.read_csv(spy_data_path)
        
        # Handle column name (might be 'SPY' or 'Close')
        if 'SPY' in df.columns:
            price_col = 'SPY'
        elif 'Close' in df.columns:
            price_col = 'Close'
        else:
            # Assume second column is price
            price_col = df.columns[1]
        
        # Parse date column (first column) and remove timezone
        date_col = df.columns[0]
        df[date_col] = pd.to_datetime(df[date_col], utc=True).dt.tz_localize(None)
        
        # Set index and extract price series
        df.set_index(date_col, inplace=True)
        self.spy_prices = df[price_col]
        
        # Compute SMA
        self.sma = self.spy_prices.rolling(window=self.sma_period, min_periods=self.sma_period).mean()
    
    def get_trend_state(self, date):
        """
        Get market trend state for a specific date.
        
        Args:
            date: pd.Timestamp or date to check
            
        Returns:
            dict with:
                - state: 'bull' or 'bear'
                - spy_price: Current SPY price
                - sma_value: SMA value
                - distance_pct: Distance from SMA as percentage
                - score: 0-100 (0=deep bear, 100=strong bull)
        """
        date = pd.Timestamp(date)
        
        # Find nearest date in SPY data
        if date not in self.spy_prices.index:
            # Get closest date
            idx = self.spy_prices.index.get_indexer([date], method='nearest')[0]
            date = self.spy_prices.index[idx]
        
        spy_price = self.spy_prices.loc[date]
        sma_value = self.sma.loc[date]
        
        # Check if SMA is NaN (not enough data yet)
        if pd.isna(sma_value):
            logger.warning(f"SMA not available for {date.date()} - defaulting to bull")
            return {
                'state': 'bull',
                'spy_price': spy_price,
                'sma_value': np.nan,
                'distance_pct': 0.0,
                'score': 50.0,  # Neutral
                'confidence': 'low'
            }
        
        # Calculate distance from SMA
        distance_pct = ((spy_price / sma_value) - 1) * 100
        
        # Determine state
        state = 'bull' if spy_price >= sma_value else 'bear'
        
        # Calculate regime score (0-100)
        # +20% above SMA = 100 (strong bull)
        # At SMA = 50 (neutral)
        # -20% below SMA = 0 (deep bear)
        score = 50 + (distance_pct / 0.20) * 50
        score = np.clip(score, 0, 100)
        
        # Confidence based on distance from SMA
        abs_distance = abs(distance_pct)
        if abs_distance < 1:
            confidence = 'low'
        elif abs_distance < 3:
            confidence = 'medium'
        else:
            confidence = 'high'
        
        return {
            'state': state,
            'spy_price': spy_price,
            'sma_value': sma_value,
            'distance_pct': distance_pct,
            'score': score,
            'confidence': confidence
        }
    
    def get_exposure_multipliers(self, date, config):
        """
        Get exposure multipliers based on market trend.
        
        Args:
            date: Date to check
            config: REGIME_CONFIG['market_trend_filter'] dict
            
        Returns:
            dict with:
                - long_multiplier: 0.0-1.0 for long positions
                - short_multiplier: 0.0-1.0 for short positions
        """
        if not config.get('enable', True):
            return {'long_multiplier': 1.0, 'short_multiplier': 1.0}
        
        trend = self.get_trend_state(date)
        
        if trend['state'] == 'bear':
            # Bear market: reduce long exposure, keep shorts
            return {
                'long_multiplier': config.get('bear_long_exposure', 0.30),
                'short_multiplier': config.get('bear_short_exposure', 1.00)
            }
        else:
            # Bull market: normal operation
            return {
                'long_multiplier': 1.0,
                'short_multiplier': 1.0
            }
    
    def get_historical_states(self, start_date, end_date):
        """
        Get trend states for a date range.
        
        Args:
            start_date: Start date
            end_date: End date
            
        Returns:
            DataFrame with trend states
        """
        dates = pd.date_range(start=start_date, end=end_date, freq='D')
        
        results = []
        for date in dates:
            if date in self.spy_prices.index:
                state = self.get_trend_state(date)
                state['date'] = date
                results.append(state)
        
        if not results:
            return pd.DataFrame()
        
        df = pd.DataFrame(results)
        df.set_index('date', inplace=True)
        
        return df
    
    def summarize_period(self, start_date, end_date):
        """
        Summarize market trend for a period.
        
        Args:
            start_date: Start date
            end_date: End date
            
        Returns:
            dict with summary statistics
        """
        states = self.get_historical_states(start_date, end_date)
        
        if states.empty:
            return {}
        
        bull_days = (states['state'] == 'bull').sum()
        bear_days = (states['state'] == 'bear').sum()
        total_days = len(states)
        
        return {
            'total_days': total_days,
            'bull_days': bull_days,
            'bear_days': bear_days,
            'bull_pct': bull_days / total_days * 100,
            'bear_pct': bear_days / total_days * 100,
            'avg_score': states['score'].mean(),
            'avg_distance_pct': states['distance_pct'].mean(),
            'max_drawdown_from_sma': states['distance_pct'].min(),
            'max_premium_to_sma': states['distance_pct'].max(),
        }


def compute_simple_sma(prices, period):
    """
    Compute simple moving average.
    
    Args:
        prices: Series of prices
        period: SMA period
        
    Returns:
        Series with SMA values
    """
    return prices.rolling(window=period, min_periods=period).mean()


def test_market_trend_filter():
    """Test the market trend filter with recent data."""
    from paper_trading_config import REGIME_CONFIG
    
    config = REGIME_CONFIG['market_trend_filter']
    
    # Initialize filter
    filter = MarketTrendFilter(
        spy_data_path=config['spy_data_path'],
        sma_period=config['sma_period']
    )
    
    # Test recent dates
    test_dates = [
        '2020-03-23',  # COVID crash bottom
        '2020-12-31',  # Recovery
        '2022-01-01',  # Pre-bear market
        '2022-10-13',  # 2022 bottom
        '2024-12-31',  # Recent
        '2026-02-25',  # Latest
    ]
    
    print("\n" + "="*80)
    print("MARKET TREND FILTER TEST")
    print("="*80)
    
    for date_str in test_dates:
        try:
            state = filter.get_trend_state(date_str)
            print(f"\n{date_str}:")
            print(f"  State: {state['state'].upper()}")
            print(f"  SPY: ${state['spy_price']:.2f}")
            print(f"  SMA200: ${state['sma_value']:.2f}")
            print(f"  Distance: {state['distance_pct']:+.2f}%")
            print(f"  Score: {state['score']:.1f}/100")
            print(f"  Confidence: {state['confidence']}")
        except Exception as e:
            print(f"\n{date_str}: Error - {e}")
    
    # Test period summary
    print("\n" + "="*80)
    print("PERIOD SUMMARY: 2022 (Bear Market Year)")
    print("="*80)
    summary = filter.summarize_period('2022-01-01', '2022-12-31')
    for key, value in summary.items():
        if 'pct' in key or 'score' in key or 'distance' in key or 'drawdown' in key or 'premium' in key:
            print(f"  {key}: {value:.2f}")
        else:
            print(f"  {key}: {value}")


if __name__ == '__main__':
    test_market_trend_filter()
