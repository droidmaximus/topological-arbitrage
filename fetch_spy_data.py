"""
Fetch SPY price data for market trend filter.

Downloads SPY daily prices for the full backtest period (2019-2026)
and saves to data cache for use in regime detection.
"""

import yfinance as yf
import pandas as pd
from pathlib import Path
from datetime import datetime

def fetch_spy_prices(start_date='2018-01-01', end_date='2026-03-01'):
    """
    Fetch SPY daily prices from Yahoo Finance.
    
    Args:
        start_date: Start date (include buffer for SMA calculation)
        end_date: End date
        
    Returns:
        DataFrame with Date index and Close prices
    """
    print(f"Fetching SPY data from {start_date} to {end_date}...")
    
    spy = yf.Ticker("SPY")
    data = spy.history(start=start_date, end=end_date)
    
    if data.empty:
        raise ValueError("No SPY data retrieved")
    
    # Extract just the close prices
    prices = data[['Close']].copy()
    prices.columns = ['SPY']
    
    print(f"  Retrieved {len(prices)} days of SPY data")
    print(f"  Date range: {prices.index[0].date()} to {prices.index[-1].date()}")
    print(f"  Price range: ${prices['SPY'].min():.2f} to ${prices['SPY'].max():.2f}")
    
    return prices


def save_spy_data(prices, output_dir='data_cache'):
    """Save SPY prices to cache directory."""
    Path(output_dir).mkdir(exist_ok=True)
    
    start_str = prices.index[0].strftime('%Y-%m-%d')
    end_str = prices.index[-1].strftime('%Y-%m-%d')
    
    output_file = Path(output_dir) / f'spy_prices_{start_str}_{end_str}.csv'
    
    prices.to_csv(output_file)
    print(f"\nSaved to: {output_file}")
    print(f"  Size: {len(prices)} rows")
    
    return output_file


if __name__ == '__main__':
    # Fetch SPY data (include 2018 for SMA200 warmup)
    spy_prices = fetch_spy_prices(start_date='2018-01-01', end_date='2026-03-01')
    
    # Save to cache
    output_path = save_spy_data(spy_prices)
    
    # Display sample
    print("\nFirst 5 days:")
    print(spy_prices.head())
    print("\nLast 5 days:")
    print(spy_prices.tail())
    
    print("\n✓ SPY data ready for market trend filter")
