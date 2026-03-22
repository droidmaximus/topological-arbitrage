"""
CAPM residual computation.

Removes market beta from returns to isolate idiosyncratic price movements.
Uses rolling 60-day beta estimation.
"""

import pandas as pd
import numpy as np
from typing import Tuple, Optional
from scipy import stats


def compute_rolling_beta(
    returns: pd.DataFrame,
    market_returns: pd.Series,
    window: int = 60,
    min_obs: int = 20
) -> pd.DataFrame:
    """
    Compute rolling market beta for each stock.
    
    Parameters
    ----------
    returns : pd.DataFrame
        Stock returns (Date index × ticker columns)
    market_returns : pd.Series
        Market (SPY) returns aligned with stock returns
    window : int
        Rolling window in trading days (default 60)
    min_obs : int
        Minimum observations required for beta estimate
        
    Returns
    -------
    pd.DataFrame
        Rolling beta (same shape as returns)
        NaN where insufficient observations.
        Default to 1.0 for missing betas (market-neutral assumption).
    """
    betas = pd.DataFrame(
        index=returns.index,
        columns=returns.columns,
        dtype=float
    )
    
    for i in range(len(returns)):
        if i < window:
            window_start = 0
        else:
            window_start = i - window
        
        window_date_range = returns.index[window_start:i+1]
        window_returns = returns.loc[window_date_range]
        window_market = market_returns.loc[window_date_range]
        
        if len(window_returns) < min_obs:
            betas.iloc[i] = 1.0  # Default to 1.0 if insufficient data
            continue
        
        # Compute beta for each stock: cov(r_stock, r_market) / var(r_market)
        for col in returns.columns:
            try:
                stock_ret = window_returns[col].values
                market_ret = window_market.values
                
                # Remove NaNs
                valid = ~(np.isnan(stock_ret) | np.isnan(market_ret))
                if valid.sum() < min_obs:
                    betas.iloc[i, betas.columns.get_loc(col)] = 1.0
                    continue
                
                stock_ret_clean = stock_ret[valid]
                market_ret_clean = market_ret[valid]
                
                # Beta = cov / var
                covariance = np.cov(stock_ret_clean, market_ret_clean)[0, 1]
                market_var = np.var(market_ret_clean)
                
                if market_var > 1e-10:
                    beta = covariance / market_var
                else:
                    beta = 1.0
                
                betas.iloc[i, betas.columns.get_loc(col)] = beta
            except Exception as e:
                betas.iloc[i, betas.columns.get_loc(col)] = 1.0
    
    return betas


def compute_capm_residuals(
    returns: pd.DataFrame,
    market_returns: pd.Series,
    window: int = 60,
    min_obs: int = 20,
    fill_method: str = "forward"
) -> pd.DataFrame:
    """
    Compute CAPM residuals (alpha component).
    
    Residuals = Returns - Beta × Market_Returns
    
    This removes systematic market risk, isolating idiosyncratic alpha.
    
    Parameters
    ----------
    returns : pd.DataFrame
        Stock returns (Date index × ticker columns)
    market_returns : pd.Series
        Market (SPY) returns aligned with returns
    window : int
        Rolling beta window in days
    min_obs : int
        Minimum observations for beta estimation
    fill_method : str
        How to handle NaN values: "forward", "backward", or "drop"
        
    Returns
    -------
    pd.DataFrame
        CAPM residuals (same shape as returns)
        Primary trading signal for topological alpha.
        
    Notes
    -----
    Formula: residual_t = return_t - beta_t × market_return_t
    where beta_t is estimated over preceding window.
    """
    # Compute rolling betas
    betas = compute_rolling_beta(returns, market_returns, window, min_obs)
    
    # Ensure market_returns is properly aligned
    market_returns_aligned = market_returns.loc[returns.index]
    
    # Compute residuals: return - beta × market_return
    residuals = returns - betas.mul(market_returns_aligned, axis=0)
    
    # Handle missing values
    if fill_method == "forward":
        residuals = residuals.ffill(limit=5)
    elif fill_method == "backward":
        residuals = residuals.bfill(limit=5)
    elif fill_method == "drop":
        residuals = residuals.dropna(how="any")
    
    return residuals


def compute_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """
    Compute daily percentage returns from prices.
    
    Parameters
    ----------
    prices : pd.DataFrame
        Daily closing prices (Date index × ticker columns)
        
    Returns
    -------
    pd.DataFrame
        Daily percentage returns (same shape as prices, one row fewer)
    """
    return prices.pct_change()


def cross_sectional_standardize(residuals: pd.DataFrame, window: int = 20) -> pd.DataFrame:
    """
    Standardize residuals cross-sectionally each day.
    
    Ensures each day's residual vector has mean 0 and std 1 across stocks.
    Useful for removing systematic scale effects.
    
    Parameters
    ----------
    residuals : pd.DataFrame
        Residuals (Date index × ticker columns)
    window : int
        Rolling window for standardization (days)
        
    Returns
    -------
    pd.DataFrame
        Cross-sectionally standardized residuals
    """
    standardized = pd.DataFrame(index=residuals.index, columns=residuals.columns)
    
    for i in range(len(residuals)):
        if i < window:
            window_start = 0
        else:
            window_start = i - window
        
        window_residuals = residuals.iloc[window_start:i+1]
        
        # Compute cross-sectional mean and std for this day
        mean_res = residuals.iloc[i].mean()
        std_res = residuals.iloc[i].std()
        
        if std_res > 1e-10:
            standardized.iloc[i] = (residuals.iloc[i] - mean_res) / std_res
        else:
            standardized.iloc[i] = residuals.iloc[i]
    
    return standardized


if __name__ == "__main__":
    # Test CAPM computation
    from data_loader import load_prices, get_spy_returns
    
    prices = load_prices()
    returns = compute_returns(prices)
    spy_returns = get_spy_returns(prices)
    
    print(f"Returns shape: {returns.shape}")
    print(f"SPY returns shape: {spy_returns.shape}")
    
    # Compute CAPM residuals
    residuals = compute_capm_residuals(returns, spy_returns)
    
    print(f"\nCAPM Residuals shape: {residuals.shape}")
    print(f"Residuals mean: {residuals.mean().mean():.6f}")
    print(f"Residuals std: {residuals.std().mean():.6f}")
    print(f"NaN count: {residuals.isna().sum().sum()}")
    
    # Check beta distribution
    betas = compute_rolling_beta(returns, spy_returns)
    print(f"\nBeta distribution (latest date):")
    print(betas.iloc[-1].describe())
