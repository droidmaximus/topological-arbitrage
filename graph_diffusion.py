"""
Graph Laplacian diffusion for signal decomposition.

Separates "Sector/Group Mispricing" (smooth) from "Idiosyncratic Alpha" (rough)
using spectral graph theory on correlation networks.

Main equation: f_t = (I + α*L)^{-1} * ε_t
where:
  - L is normalized Laplacian from correlation graph
  - ε_t is CAPM residuals  
  - α is diffusion strength (typically 0.5)
  - f_t is smooth component (sector-level moves)
  - u_t = ε_t - f_t is rough component (primary trading signal)
"""

import pandas as pd
import numpy as np
from scipy import sparse, linalg
from typing import Tuple, Optional
import warnings


def build_correlation_graph(
    residuals: pd.DataFrame,
    window: Optional[int] = None
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Build correlation matrix and normalized Laplacian from residuals.
    
    Parameters
    ----------
    residuals : pd.DataFrame
        CAPM residuals (Date index × ticker columns)
    window : int, optional
        Rolling window size (if None, uses entire residuals)
        
    Returns
    -------
    Tuple[np.ndarray, np.ndarray]
        - correlation: Pearson correlation matrix
        - laplacian_norm: Normalized Laplacian matrix L = I - D^{-1/2} W D^{-1/2}
        
    Notes
    -----
    Distance metric: d_ij = sqrt(2(1 - C_ij))
    Weight function: W_ij = exp(-d_ij^2 / sigma^2) with sigma=1.0
    """
    # Use specified window or all data
    if window is not None and len(residuals) > window:
        data = residuals.iloc[-window:].copy()
    else:
        data = residuals.copy()
    
    # Remove NaN values
    data = data.dropna()
    
    if len(data) < 2:
        raise ValueError("Insufficient non-NaN observations to compute correlation")
    
    # Compute Pearson correlation
    correlation = data.corr()
    
    # Convert to distance: d_ij = sqrt(2(1 - C_ij))
    distance = np.sqrt(2 * (1 - correlation.values))
    
    # Build Gaussian weight matrix: W_ij = exp(-d_ij^2 / sigma^2)
    sigma = 1.0
    W = np.exp(-distance ** 2 / (sigma ** 2))
    
    # Set diagonal to 0 (no self-loops)
    np.fill_diagonal(W, 0)
    
    # Compute degree matrix D
    D = np.diag(W.sum(axis=1))
    
    # Check for zero degree nodes
    degree_inv_sqrt = np.linalg.pinv(np.sqrt(D))
    
    # Laplacian: L = I - D^{-1/2} W D^{-1/2}
    I = np.eye(len(W))
    laplacian_norm = I - degree_inv_sqrt @ W @ degree_inv_sqrt
    
    return correlation.values, laplacian_norm


def decompose_signals(
    residuals: pd.Series,
    laplacian: np.ndarray,
    alpha: float = 0.5
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Decompose residuals into smooth and rough components.
    
    Smooth component: f_t = (I + α*L)^{-1} * ε_t (sector-level moves)
    Rough component: u_t = ε_t - f_t (idiosyncratic alpha)
    
    Parameters
    ----------
    residuals : pd.Series
        Residual vector (one day, all stocks)
    laplacian : np.ndarray
        Normalized Laplacian matrix
    alpha : float
        Diffusion strength parameter (default 0.5)
        Controls smooth/rough trade-off
        
    Returns
    -------
    Tuple[np.ndarray, np.ndarray]
        - smooth: f_t (sector-level component)
        - rough: u_t (idiosyncratic component)
    """
    # Handle NaN values
    residuals_clean = residuals.fillna(residuals.mean()).values
    
    # Solve (I + α*L) * f = ε
    n = len(laplacian)
    I = np.eye(n)
    A = I + alpha * laplacian
    
    try:
        # Use dense solver for small matrices
        if n < 1000:
            smooth = np.linalg.solve(A, residuals_clean)
        else:
            # Use sparse solver for larger matrices
            A_sparse = sparse.csr_matrix(A)
            smooth = sparse.linalg.spsolve(A_sparse, residuals_clean)
    except np.linalg.LinAlgError:
        # Fallback: add regularization if singular
        A_reg = I + alpha * laplacian + 1e-6 * I
        smooth = np.linalg.lstsq(A_reg, residuals_clean, rcond=None)[0]
    
    # Rough component
    rough = residuals_clean - smooth
    
    return smooth, rough


def rolling_decompose(
    residuals: pd.DataFrame,
    fast_window: int = 12,
    slow_window: int = 24,
    alpha: float = 0.5,
    resampling_freq: str = "W"  # Weekly
) -> pd.DataFrame:
    """
    Decompose residuals over rolling windows.
    
    Computes rough component for both fast and slow windows.
    Returns rough component from fast window (primary trading signal).
    
    Parameters
    ----------
    residuals : pd.DataFrame
        CAPM residuals (Date index × ticker columns)
    fast_window : int
        Fast window size in periods (default 12 weeks)
    slow_window : int
        Slow window size in periods (default 24 weeks)
    alpha : float
        Diffusion strength (default 0.5)
    resampling_freq : str
        Resampling frequency for windowing ("W" for weekly, "D" for daily)
        
    Returns
    -------
    pd.DataFrame
        Rough component from fast window (same shape as residuals if weekly)
    """
    # Resample if needed
    if resampling_freq == "W":
        residuals_rs = residuals.resample("W-FRI").last()
    else:
        residuals_rs = residuals
    
    rough_fast_list = []
    dates_list = []
    
    # For each date, compute decomposition
    for i in range(len(residuals_rs)):
        if i < fast_window:
            continue  # Skip warmup period
        
        # Fast window
        fast_data = residuals_rs.iloc[i-fast_window:i]
        _, laplacian_fast = build_correlation_graph(fast_data)
        
        # Rough component for this day
        residuals_today = residuals_rs.iloc[i]
        _, rough = decompose_signals(residuals_today, laplacian_fast, alpha=alpha)
        
        rough_fast_list.append(rough)
        dates_list.append(residuals_rs.index[i])
    
    # Return as DataFrame
    rough_df = pd.DataFrame(rough_fast_list, index=dates_list, columns=residuals_rs.columns)
    
    return rough_df


def detect_regime_spectral(
    laplacian: np.ndarray,
    n_eigenvalues: int = 3,
    threshold_percentile: float = 50.0
) -> int:
    """
    Detect market regime using Laplacian eigenspectrum.
    
    Uses algebraic connectivity (smallest non-zero eigenvalue) to classify:
    - Low connectivity → Fragmented market → Defensive regime (0)
    - High connectivity → Cohesive market → Risk-on regime (1)
    
    Parameters
    ----------
    laplacian : np.ndarray
        Normalized Laplacian matrix
    n_eigenvalues : int
        Number of smallest eigenvalues to extract (default 3)
    threshold_percentile : float
        Percentile for regime classification (default 50)
        
    Returns
    -------
    int
        Regime label: 0 (defensive/fragmented) or 1 (bullish/cohesive)
    """
    try:
        # Compute smallest eigenvalues
        if laplacian.shape[0] < 10:
            # Dense eigendecomposition for small matrices
            eigenvalues = np.sort(np.linalg.eigvalsh(laplacian))
        else:
            # Sparse eigendecomposition
            try:
                eigenvalues = sparse.linalg.eigsh(
                    sparse.csr_matrix(laplacian),
                    k=min(n_eigenvalues, laplacian.shape[0] - 2),
                    which="SM", return_eigenvectors=False
                )
                eigenvalues = np.sort(eigenvalues)
            except Exception:
                eigenvalues = np.sort(np.linalg.eigvalsh(laplacian))
        
        # Algebraic connectivity is second-smallest eigenvalue (skip 0)
        # Use the smallest non-zero if available
        non_zero = eigenvalues[eigenvalues > 1e-10]
        if len(non_zero) > 0:
            algebraic_connectivity = non_zero[0]
        else:
            algebraic_connectivity = eigenvalues[1] if len(eigenvalues) > 1 else 0.0
        
        # Regime classification
        # Higher connectivity → market is cohesive → risk-on (1)
        # Lower connectivity → market is fragmented → defensive (0)
        regime = 1 if algebraic_connectivity > np.percentile(eigenvalues, threshold_percentile) else 0
        
        return regime
    
    except Exception as e:
        warnings.warn(f"Regime detection failed: {e}, defaulting to bullish")
        return 1


if __name__ == "__main__":
    # Test Laplacian decomposition
    from data_loader import load_prices
    from capm import compute_returns, compute_capm_residuals, get_spy_returns
    
    prices = load_prices()
    returns = compute_returns(prices)
    spy_returns = get_spy_returns(prices)
    residuals = compute_capm_residuals(returns, spy_returns)
    
    # Test decomposition on one day
    print("Testing Laplacian decomposition...")
    print(f"Residuals shape: {residuals.shape}")
    
    # Get recent non-NaN slice
    residuals_clean = residuals.dropna()
    if len(residuals_clean) > 20:
        recent_residuals = residuals_clean.iloc[-20:]
        corr, lap = build_correlation_graph(recent_residuals)
        print(f"Correlation shape: {corr.shape}")
        print(f"Laplacian shape: {lap.shape}")
        print(f"Laplacian condition number: {np.linalg.cond(lap):.2e}")
        
        # Decompose last day
        today = recent_residuals.iloc[-1]
        smooth, rough = decompose_signals(today, lap)
        print(f"\nSmooth component (mean): {smooth.mean():.6f}")
        print(f"Rough component (mean): {rough.mean():.6f}")
        print(f"Reconstruction error: {np.linalg.norm(today.fillna(today.mean()).values - (smooth + rough)):.6f}")
        
        # Test regime detection
        regime = detect_regime_spectral(lap)
        print(f"Detected regime: {regime} (0=defensive, 1=bullish)")
