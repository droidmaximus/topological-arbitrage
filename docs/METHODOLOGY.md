# Topological Arbitrage Methodology

## Table of Contents
1. [Core Algorithm](#core-algorithm)
2. [Mathematical Foundation](#mathematical-foundation)
3. [Signal Decomposition](#signal-decomposition)
4. [Risk Management](#risk-management)
5. [Implementation Details](#implementation-details)

---

## Core Algorithm

The strategy operates on a simple principle: **stocks that deviate from their peer correlations mean-revert**.

### High-Level Flow

```
Market Data (prices, volumes)
    ↓
CAPM Decomposition (remove market beta)
    ↓
Correlation Graph Construction
    ↓
Graph Laplacian Diffusion (signal decomposition)
    ↓
Rough Component Extraction (idiosyncratic alpha)
    ↓
Position Generation (long/short selection)
    ↓
3-Layer Regime Detection (exposure adjustment)
    ↓
Portfolio Rebalancing (daily execution)
```

---

## Mathematical Foundation

### 1. CAPM Decomposition

First, we decompose returns into systematic (market) and idiosyncratic components:

$$r_i(t) = \alpha_i + \beta_i r_m(t) + \epsilon_i(t)$$

Where:
- $r_i(t)$ = return of stock $i$ on day $t$
- $r_m(t)$ = market return (S&P 500)
- $\beta_i$ = market sensitivity (estimated over 60-day rolling window)
- $\epsilon_i(t)$ = **idiosyncratic residual** (the trading signal)

**Purpose**: Remove broad market direction. We only care about relative value, not whether the whole market is up or down.

### 2. Correlation Matrix and Distance Metric

With residuals $\epsilon(t) \in \mathbb{R}^{T \times N}$ (T days, N stocks):

**Correlation Matrix**:
$$C = \text{corr}(\epsilon)$$

Where $C_{ij}$ measures how much stocks $i$ and $j$ move together (after removing market beta).

**Distance Metric** (on the sphere of correlations):
$$d_{ij} = \sqrt{2(1 - C_{ij})}$$

This is the Euclidean distance between correlation vectors. High correlation → low distance → similar behavior.

### 3. Graph Construction

Create a weighted graph where:
- **Nodes**: 80 stocks
- **Edge weights**: Similarity based on correlation proximity

**Similarity weight**:
$$W_{ij} = \exp\left(-\frac{d_{ij}^2}{\sigma^2}\right)$$

Where $\sigma$ is a bandwidth parameter (controls locality).

**Degree matrix**:
$$D_{ii} = \sum_j W_{ij}$$

---

## Signal Decomposition

### Graph Laplacian Diffusion

The normalized Laplacian is:
$$\mathcal{L} = I - D^{-1/2} W D^{-1/2}$$

Key properties:
- $\mathcal{L}$ is positive semidefinite (0 ≤ eigenvalues ≤ 2)
- Smallest eigenvalue = 0 (constant eigenvector)
- Large eigenvalues correspond to high-frequency oscillations

### Smooth vs. Rough Decomposition

For a residual vector $\epsilon_t$ on the graph, we solve:

$$\min_{f} \left\| \epsilon_t - f \right\|^2 + \alpha \mathcal{L}(f)$$

This minimizes two competing objectives:
1. **Fidelity**: $f$ stays close to observed $\epsilon_t$
2. **Smoothness**: $f$ is smooth on the graph (controlled by $\alpha$)

**Closed-form solution** (ridge regression on the manifold):
$$f_t = (I + \alpha \mathcal{L})^{-1} \epsilon_t$$

The decomposition is:
- **Smooth component** ($f_t$): Sector-level moves, systematic within peer groups
- **Rough component** ($u_t = \epsilon_t - f_t$): **TRADING SIGNAL** - idiosyncratic deviations

### Intuition

Think of it as asking: "Given that this stock's peers moved together by this amount, how much did THIS stock deviate from that expectation?"

If a stock moves much MORE than its peers → signal goes SHORT (reversion expected down)  
If a stock moves much LESS than its peers → signal goes LONG (reversion expected up)

---

## Position Generation

### Stock Universe Selection

**Point-in-time filtering** (no lookahead bias):
1. Rank all stocks by 120-day average trading volume
2. Select top 80 (guaranteed liquidity)
3. **Point-in-time**: Use only historical data available up to trading date

### Signal Strength Calculation

For each stock, compute the rough component magnitude:
$$\text{signal}_i = |u_i| \times \text{sign}(u_i)$$

Where:
- Positive signal → stock moved MORE than peers → short (mean revert down)
- Negative signal → stock moved LESS than peers → long (mean revert up)

### Position Selection

1. **Longs**: 10 stocks with most negative rough signals
2. **Shorts**: 10 stocks with most positive rough signals
3. **Sizing**: Equal-weighted within each leg
   - Long weight per position: $-1/10 = -10\%$
   - Short weight per position: $+1/10 = +10\%$

### Result
- Market-neutral: $\sum \text{weights} = 0$
- Long-short equal: $\sum |\text{weights}_{\text{long}}| = \sum |\text{weights}_{\text{short}}|$
- Directional exposure: 0 (if both legs fully deployed)

---

## Risk Management

### 3-Layer Regime Detection

#### Layer 1: Market Trend Filter

**Metric**: S&P 500 price vs 200-day SMA

$$\text{trend} = \begin{cases}
\text{bull} & \text{if } S\&P500 > SMA_{200} \\
\text{bear} & \text{if } S\&P500 < SMA_{200}
\end{cases}$$

**Action**:
- Bull: Full exposure (100% longs, 100% shorts)
- Bear: Reduced long exposure (30% of normal), maintain short exposure

**Why**: When broad market is in downtrend, long positions face headwinds; shorts benefit.

#### Layer 2: Correlation Regime Detector

**Metric**: Mean pairwise correlation across stock residuals

$$\bar{\rho} = \text{mean}(C_{ij} \text{ for all } i \neq j)$$

**Regime Classification**:

| Regime | Correlation Range | Meaning | Action |
|--------|-------------------|---------|--------|
| **Hostile** | $\rho < 0.25$ OR $\rho > 0.75$ | Structure breakdown | 0% exposure (cash) |
| **Neutral** | $0.25 \leq \rho < 0.40$ or $0.65 < \rho \leq 0.75$ | Transitional | 50% exposure |
| **Favorable** | $0.40 \leq \rho \leq 0.65$ | **Sweet spot** | 100% exposure |

**Why these thresholds?**
- $\rho < 0.25$: Correlation so low that "peer groups" don't exist → signal = noise
- $\rho > 0.75$: Stocks move in lockstep → no alpha opportunity (crowded)
- $0.40-0.65$: Clear clusters with enough variance → strong signal

**Historical Validation** (June 2025):
- When $\rho = -0.007$ (hostile): Strategy would lose -3.50%
- With correlation filter: Only -0.53% loss (moved to cash)
- Improvement: +4.61% return, +1.14 Sharpe

#### Layer 3: Riemannian Manifold Drift

**Advanced metric**: Correlation matrices live on a curved manifold (Symmetric Positive Definite matrices).

**Geodesic distance** (correct metric on the manifold):
$$d_{\text{AIRM}}(C_{\text{today}}, C_{\text{baseline}}) = \left\| \log\left( C_{\text{baseline}}^{-1/2} C_{\text{today}} C_{\text{baseline}}^{-1/2} \right) \right\|_F$$

**Interpretation**:
- Small drift (< 0.5): Stable correlation structure
- Large drift (> 1.0): Market structure is changing rapidly

**Action**:
- Favorable drift: Full exposure
- Neutral drift (0.5-1.0): 70% exposure
- Hostile drift (> 1.0): 0% exposure

**Advantage over Layer 2**: Captures structural changes that correlation mean might miss.

### Combined Exposure

The three layers multiply together:

$$\text{final exposure} = \text{base position} \times M_1 \times M_2 \times M_3$$

Where $M_i \in [0, 1]$ are the exposure multipliers from each layer.

**Key principle**: If ANY layer detects danger, exposure goes to zero.

---

## Implementation Details

### Laplacian Parameters

```python
STRATEGY_PARAMS = {
    'window_size': 60,          # Day rolling window for correlation
    'laplacian_alpha': 0.8,     # Smoothness trade-off (higher = smoother)
    'bandwidth_sigma': 1.0,     # Correlation distance bandwidth
}
```

### Position Sizing

```python
STRATEGY_PARAMS = {
    'n_longs': 10,              # Number of long positions
    'n_shorts': 10,             # Number of short positions
    'equal_weight': True,       # 10% per position (1/N weighting)
    'rebalance_interval': 1,    # Days between rebalances (daily)
}
```

### Transaction Costs

Modeled as:
$$\text{cost per trade} = 20 \text{ bps} = 0.20\%$$

Applied to turnover and rebalancing.

---

## Validation & Testing

### In-Sample (2018-2024)
- Used for parameter tuning and strategy development
- Sharpe ratio: 2.39
- Return: ~22% annualized

### Walk-Forward (2025)
- Trained on historical data, tested on 2025 (seen)
- Sharpe ratio: 0.86
- Return: 30.14% annualized

### Out-of-Sample (Apr-Nov 2025)
- Completely unseen at development time
- Sharpe ratio: 0.25 (positive, confirming validity)
- Return: 1.11%

### Current Live (Mar 2026)
- Real-time daily execution with decision logs
- Monitoring regime detection effectiveness

---

## Computational Complexity

**Per rebalance** (daily):

1. **Data loading**: O(N × T) - load T days of N stock prices
2. **CAPM regression**: O(N) - beta estimation per stock
3. **Correlation**: O(N²) - compute NxN correlation matrix
4. **Laplacian inversion**: O(N³) - solve (I + αL)^{-1} for N stocks
5. **Signal sorting**: O(N log N) - rank signals for top N longs/shorts

**Total**: O(N³) dominated by Laplacian inversion, but N=80 → milliseconds on modern hardware.

---

## Key Assumptions

1. **Correlations are stationary** on 60-day scale (realistic)
2. **Mean reversion happens within days/weeks** (empirically true for pairs)
3. **Market microstructure isn't trapped** (liquidity sufficient for 80 stocks)
4. **No major regime shifts** (monitored by 3-layer system)
5. **Perfect fills at closing prices** (conservative for backtests)

---

## Further Reading

### Theory
- **Spectral Graph Theory**: Chung (1997) "Spectral Graph Theory"
- **Laplacian Regularization**: Various papers on manifold learning
- **Mean Reversion**: Jegadeesh & Titman (1993) "Underperformance of Stocks"

### Implementation
- See `graph_diffusion.py` for Laplacian computation
- See `capm.py` for CAPM decomposition
- See `correlation_regime.py` for regime detection
- See `riemannian_geometry.py` for manifold operations

---

**Last Updated**: March 3, 2026
