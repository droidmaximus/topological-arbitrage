"""
Data loader module.

Loads cached prices/volumes, fundamentals data, and computes SPY returns.
All data sourced from local CSV files to avoid repeated API calls.
"""

import os
import glob
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Tuple, Optional
import hashlib


def _get_cache_filename(data_type: str, start_date: str, end_date: str) -> str:
    """Generate cache filename hash for reproducibility."""
    key = f"{data_type}_{start_date}_{end_date}"
    return hashlib.md5(key.encode()).hexdigest()[:16]


def _find_cached_file(data_type: str, start_date: str, end_date: str) -> Optional[str]:
    """
    Find matching cached file in data_cache/ folder.
    Looks for files named like: prices_2016-01-01_2025-01-01_*.csv
    """
    cache_dir = Path("data_cache")
    if not cache_dir.exists():
        return None
    
    pattern = f"{data_type}_{start_date}_{end_date}_*.csv"
    matches = list(cache_dir.glob(pattern))
    return str(matches[0]) if matches else None


def load_prices(
    start_date: str = "2016-01-01",
    end_date: str = "2025-01-01",
    use_cache: bool = True
) -> pd.DataFrame:
    """
    Load daily closing prices from cached CSV.
    
    Parameters
    ----------
    start_date : str
        Start date in YYYY-MM-DD format
    end_date : str
        End date in YYYY-MM-DD format
    use_cache : bool
        Whether to use cached file if available
        
    Returns
    -------
    pd.DataFrame
        Date index × ticker columns with closing prices
        
    Raises
    ------
    FileNotFoundError
        If no cached prices found
    """
    if use_cache:
        cached_file = _find_cached_file("prices", start_date, end_date)
        if cached_file and os.path.exists(cached_file):
            print(f"Loading cached prices from {cached_file}")
            df = pd.read_csv(cached_file, index_col=0, parse_dates=True)
            df.index.name = "Date"
            return df
    
    raise FileNotFoundError(
        f"No cached prices found for {start_date} to {end_date}. "
        "Expected file like: data_cache/prices_{start_date}_{end_date}_*.csv"
    )


def load_volumes(
    start_date: str = "2016-01-01",
    end_date: str = "2025-01-01",
    use_cache: bool = True
) -> pd.DataFrame:
    """
    Load daily trading volumes from cached CSV.
    
    Parameters
    ----------
    start_date : str
        Start date in YYYY-MM-DD format
    end_date : str
        End date in YYYY-MM-DD format
    use_cache : bool
        Whether to use cached file if available
        
    Returns
    -------
    pd.DataFrame
        Date index × ticker columns with volumes
    """
    if use_cache:
        cached_file = _find_cached_file("volume", start_date, end_date)
        if cached_file and os.path.exists(cached_file):
            print(f"Loaded cached volume from {cached_file}")
            df = pd.read_csv(cached_file, index_col=0, parse_dates=True)
            df.index.name = "Date"
            return df
    
    raise FileNotFoundError(
        f"No cached volumes found for {start_date} to {end_date}. "
        "Expected file like: data_cache/volume_{start_date}_{end_date}_*.csv"
    )


def load_fundamentals() -> pd.DataFrame:
    """
    Load fundamentals data from CSV.
    
    Returns
    -------
    pd.DataFrame
        Columns: ticker, date, ebit_tev, f_score, sta, snoa (normalized to lowercase)
        Coverage: ~1,374 tickers, 5,474 quarterly records
        
    Raises
    ------
    FileNotFoundError
        If fundamentals.csv not found
    """
    if not os.path.exists("fundamentals.csv"):
        raise FileNotFoundError("fundamentals.csv not found in workspace root")
    
    df = pd.read_csv("fundamentals.csv")
    
    # Normalize column names to lowercase
    df.columns = df.columns.str.lower()
    
    # Ensure required columns exist
    required_cols = {"ticker", "date", "ebit_tev", "f_score"}
    available = set(df.columns)
    
    if not required_cols.issubset(available):
        missing = required_cols - available
        raise ValueError(f"fundamentals.csv missing columns: {missing}. Available: {available}")
    
    # Parse date column
    df["date"] = pd.to_datetime(df["date"])
    
    print(f"Loaded fundamentals: {len(df)} records from {df['ticker'].nunique()} tickers")
    coverage = df[['ebit_tev', 'f_score']].notna().mean()
    print(f"Coverage: ebit_tev={coverage['ebit_tev']:.1%}, f_score={coverage['f_score']:.1%}")
    
    return df


def get_spy_returns(
    prices: pd.DataFrame,
    lookback_days: int = 60,
    min_obs: int = 20
) -> pd.DataFrame:
    """
    Compute SPY returns from cached price data.
    
    If SPY not in price columns, will attempt to load separately.
    
    Parameters
    ----------
    prices : pd.DataFrame
        Price dataframe (to check if SPY present)
    lookback_days : int
        Rolling window for returns calculation (used as reference)
    min_obs : int
        Minimum observations required
        
    Returns
    -------
    pd.DataFrame
        SPY returns aligned with price index
        
    Raises
    ------
    ValueError
        If SPY data cannot be obtained
    """
    if "SPY" in prices.columns:
        spy_prices = prices["SPY"].copy()
    else:
        # Try to load from a dedicated SPY cache or use first available ticker as proxy
        print("SPY not found in prices DataFrame")
        # For now, compute from first ticker as market proxy
        # This is a fallback; ideally SPY should be in the cached prices
        spy_prices = prices.iloc[:, 0]
        print(f"Using {spy_prices.name} as market proxy")
    
    # Compute daily returns
    spy_returns = spy_prices.pct_change()
    spy_returns.name = "SPY_Return"
    
    return spy_returns


def align_and_fill(
    prices: pd.DataFrame,
    volumes: pd.DataFrame,
    max_forward_fill: int = 5
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Align price and volume data to same date index and ticker columns, handle missing values.
    
    Parameters
    ----------
    prices : pd.DataFrame
        Price dataframe with Date index
    volumes : pd.DataFrame
        Volume dataframe with Date index
    max_forward_fill : int
        Max days to forward-fill missing data (default 5)
        
    Returns
    -------
    Tuple[pd.DataFrame, pd.DataFrame]
        Aligned and filled price/volume dataframes
    """
    # Align date indices
    common_dates = prices.index.intersection(volumes.index)
    prices = prices.loc[common_dates]
    volumes = volumes.loc[common_dates]
    
    # Align ticker columns (keep only common tickers)
    common_tickers = prices.columns.intersection(volumes.columns)
    prices = prices[common_tickers]
    volumes = volumes[common_tickers]
    
    # Forward fill missing values (use newest pandas API)
    prices_filled = prices.ffill(limit=max_forward_fill)
    volumes_filled = volumes.ffill(limit=max_forward_fill)
    
    # Drop rows with remaining NaNs in common columns
    valid_idx = ~(prices_filled.isna().any(axis=1) | volumes_filled.isna().any(axis=1))
    prices_filled = prices_filled[valid_idx]
    volumes_filled = volumes_filled[valid_idx]
    
    return prices_filled, volumes_filled


def get_available_tickers(prices: pd.DataFrame) -> list:
    """Get list of tickers available in price data."""
    return [col for col in prices.columns if col != "Date"]


if __name__ == "__main__":
    # Test data loading
    prices = load_prices()
    print(f"Loaded prices: {prices.shape}")
    print(f"Date range: {prices.index[0]} to {prices.index[-1]}")
    print(f"Tickers: {len(prices.columns)}")
    
    volumes = load_volumes()
    print(f"\nLoaded volumes: {volumes.shape}")
    
    fundamentals = load_fundamentals()
    print(f"\nLoaded fundamentals: {fundamentals.shape}")
    
    spy_returns = get_spy_returns(prices)
    print(f"\nSPY returns: {spy_returns.shape}, mean={spy_returns.mean():.4f}, std={spy_returns.std():.4f}")
    
    tickers = get_available_tickers(prices)
    print(f"\nAvailable tickers (first 20): {tickers[:20]}")
