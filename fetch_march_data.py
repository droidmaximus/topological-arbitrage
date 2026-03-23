"""
Fetch March 2026 data for paper trading simulation.
Downloads price and volume data with warmup from 2024-01-01.
Uses same 100 tickers as previous simulation for consistency.
"""

import yfinance as yf
import pandas as pd
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load tickers from existing warmup file (same universe)
logger.info("Loading stock universe from previous warmup file...")
warmup_file = 'data_cache/prices_2024-01-01_2026-02-26_oos_warmup.csv'
warmup_df = pd.read_csv(warmup_file, nrows=0)  # Just get headers
tickers = [col for col in warmup_df.columns if col != 'Date']
logger.info(f"Found {len(tickers)} tickers from warmup universe")
logger.info(f"Sample: {tickers[:10]}")

# Date range: warmup from 2024-01-01 + trading through March 9, 2026
start_date = '2024-01-01'
end_date = '2026-03-10'  # yfinance excludes end date, so use next day to get March 9

logger.info(f"Fetching data from {start_date} to {end_date}...")
logger.info("This may take a few minutes...")

# Fetch data
all_prices = {}
all_volumes = {}
failed_tickers = []

for i, ticker in enumerate(tickers, 1):
    try:
        if i % 10 == 0:
            logger.info(f"Progress: {i}/{len(tickers)} tickers...")
        
        data = yf.download(ticker, start=start_date, end=end_date, progress=False)
        
        if not data.empty and len(data) > 10:
            # Store close prices and volumes
            all_prices[ticker] = data['Close']
            all_volumes[ticker] = data['Volume']
        else:
            failed_tickers.append(ticker)
            
    except Exception as e:
        logger.debug(f"Failed to fetch {ticker}: {e}")
        failed_tickers.append(ticker)

logger.info(f"Successfully fetched {len(all_prices)} tickers")
if failed_tickers:
    logger.info(f"Failed tickers ({len(failed_tickers)}): {failed_tickers[:10]}...")

# Log sample for debugging
if all_prices:
    sample_ticker = list(all_prices.keys())[0]
    logger.info(f"Sample ticker {sample_ticker}: {len(all_prices[sample_ticker])} rows")

# Create DataFrames with proper alignment
logger.info("Aligning data...")
try:
    prices_df = pd.DataFrame(all_prices)
    volumes_df = pd.DataFrame(all_volumes)
except ValueError as e:
    logger.info(f"Using alternative DataFrame construction: {e}")
    # Manually construct with concat
    prices_df = pd.concat(all_prices, axis=1)
    volumes_df = pd.concat(all_volumes, axis=1)
    # Flatten column names if multi-indexed
    if isinstance(prices_df.columns, pd.MultiIndex):
        prices_df.columns = prices_df.columns.get_level_values(0)
    if isinstance(volumes_df.columns, pd.MultiIndex):
        volumes_df.columns = volumes_df.columns.get_level_values(0)

# Drop timezone info if present
if prices_df.index.tz is not None:
    prices_df.index = prices_df.index.tz_localize(None)
if volumes_df.index.tz is not None:
    volumes_df.index = volumes_df.index.tz_localize(None)

# Sort and fill missing values
prices_df = prices_df.sort_index()
volumes_df = volumes_df.sort_index()

logger.info("Data shape:")
logger.info(f"Prices: {prices_df.shape} (dates x tickers)")
logger.info(f"Date range: {prices_df.index[0].date()} to {prices_df.index[-1].date()}")

# Save to data_cache
cache_dir = Path('data_cache')
cache_dir.mkdir(exist_ok=True)

prices_file = f'data_cache/prices_2024-01-01_2026-03-09_march_sim.csv'
volumes_file = f'data_cache/volume_2024-01-01_2026-03-09_march_sim.csv'

prices_df.to_csv(prices_file)
volumes_df.to_csv(volumes_file)

logger.info("Saved data to:")
logger.info(prices_file)
logger.info(volumes_file)

logger.info("Ready to run simulation!")
