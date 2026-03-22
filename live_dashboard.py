"""
LIVE PAPER TRADING DASHBOARD
=============================
Simple web dashboard to monitor live paper trading performance with live terrain topology.

Usage:
    python live_dashboard.py
    
    Then open: http://localhost:5000
"""

from flask import Flask, render_template_string, jsonify
from pathlib import Path
import json
from datetime import datetime
import pandas as pd
import numpy as np
import yfinance as yf
from functools import lru_cache
from datetime import timedelta
import plotly.graph_objects as go

app = Flask(__name__)

# Cache for terrain topology (updates every 30 minutes)
_terrain_cache = {'figure_html': None, 'timestamp': None, 'cache_duration': 1800}

# HTML template
DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Live Paper Trading Dashboard</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background: #0d1117;
            color: #c9d1d9;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
        }
        h1 {
            color: #58a6ff;
            border-bottom: 2px solid #58a6ff;
            padding-bottom: 10px;
        }
        .metrics-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin: 30px 0;
        }
        .metric-card {
            background: #161b22;
            border: 1px solid #30363d;
            border-radius: 6px;
            padding: 20px;
        }
        .metric-label {
            font-size: 14px;
            color: #8b949e;
            margin-bottom: 5px;
        }
        .metric-value {
            font-size: 32px;
            font-weight: bold;
            color: #58a6ff;
        }
        .metric-value.positive {
            color: #3fb950;
        }
        .metric-value.negative {
            color: #f85149;
        }
        .section {
            background: #161b22;
            border: 1px solid #30363d;
            border-radius: 6px;
            padding: 20px;
            margin: 20px 0;
        }
        .section h2 {
            color: #58a6ff;
            margin-top: 0;
        }
        .regime-status {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
        }
        .regime-item {
            padding: 15px;
            background: #0d1117;
            border-radius: 4px;
            border-left: 4px solid #58a6ff;
        }
        .regime-item.favorable {
            border-left-color: #3fb950;
        }
        .regime-item.hostile {
            border-left-color: #f85149;
        }
        .regime-item.neutral {
            border-left-color: #d29922;
        }
        .regime-label {
            font-size: 12px;
            color: #8b949e;
            text-transform: uppercase;
        }
        .regime-value {
            font-size: 18px;
            font-weight: bold;
            margin: 5px 0;
        }
        .positions-table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }
        .positions-table th {
            background: #0d1117;
            padding: 10px;
            text-align: left;
            border-bottom: 2px solid #30363d;
        }
        .positions-table td {
            padding: 10px;
            border-bottom: 1px solid #21262d;
        }
        .long-position {
            color: #3fb950;
        }
        .short-position {
            color: #f85149;
        }
        .timestamp {
            text-align: center;
            color: #8b949e;
            margin-top: 30px;
            font-size: 14px;
        }
        .alert {
            background: #21262d;
            border-left: 4px solid #d29922;
            padding: 15px;
            margin: 20px 0;
            border-radius: 4px;
        }
        .refresh-btn {
            background: #238636;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 6px;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
        }
        .positions-table td {
            padding: 10px;
            border-bottom: 1px solid #21262d;
        }
        .long-position {
            color: #3fb950;
        }
        .short-position {
            color: #f85149;
        }
        .timestamp {
            text-align: center;
            color: #8b949e;
            margin-top: 30px;
            font-size: 14px;
        }
        .alert {
            background: #21262d;
            border-left: 4px solid #d29922;
            padding: 15px;
            margin: 20px 0;
            border-radius: 4px;
        }
        .refresh-btn {
            background: #238636;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 6px;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
        }
        .refresh-btn:hover {
            background: #2ea043;
        }
        .visualization-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(450px, 1fr));
            gap: 20px;
            margin: 20px 0;
        }
        .visualization-card {
            background: #0d1117;
            border: 1px solid #30363d;
            border-radius: 8px;
            overflow: hidden;
            transition: all 0.3s ease;
            cursor: pointer;
        }
        .visualization-card:hover {
            border-color: #58a6ff;
            box-shadow: 0 0 20px rgba(88, 166, 255, 0.2);
            transform: translateY(-4px);
        }
        .visualization-card img {
            width: 100%;
            height: auto;
            display: block;
            transition: transform 0.3s ease;
        }
        .visualization-card:hover img {
            transform: scale(1.02);
        }
        .visualization-label {
            padding: 12px;
            color: #8b949e;
            font-size: 12px;
            border-top: 1px solid #30363d;
            text-align: center;
        }
        .topology-container {
            background: #0d1117;
            border: 1px solid #30363d;
            border-radius: 8px;
            overflow: hidden;
            margin: 20px 0;
            box-shadow: inset 0 0 20px rgba(0, 0, 0, 0.3);
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>Live Paper Trading Dashboard</h1>
        
        <div style="text-align: right; margin-bottom: 20px;">
            <button class="refresh-btn" onclick="location.reload()">Refresh</button>
        </div>
        
        {% if not state.initialized %}
        <div class="alert">
            <strong>[!] Portfolio Not Initialized</strong><br>
            Run: <code>python live_paper_trading.py --init</code>
        </div>
        {% else %}
        
        <!-- Performance Metrics -->
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-label">Portfolio Value</div>
                <div class="metric-value">${{ "%.0f"|format(state.portfolio_value) }}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Total Return</div>
                <div class="metric-value {{ 'positive' if return_pct > 0 else 'negative' }}">
                    {{ "%.2f"|format(return_pct) }}%
                </div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Cash</div>
                <div class="metric-value">${{ "%.0f"|format(state.cash) }}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Open Positions</div>
                <div class="metric-value">{{ state.positions|length }}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Days Since Rebalance</div>
                <div class="metric-value">{{ state.days_since_rebalance }}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Total Rebalances</div>
                <div class="metric-value">{{ state.rebalance_count }}</div>
            </div>
        </div>
        
        <!-- Regime Status -->
        {% if latest_signal %}
        <div class="section">
            <h2>📊 Current Regime Status</h2>
            <div class="regime-status">
                <div class="regime-item {{ latest_signal.market_state.state|lower }}">
                    <div class="regime-label">Market Trend</div>
                    <div class="regime-value">{{ latest_signal.market_state.state }}</div>
                    <div style="font-size: 12px; color: #8b949e;">
                        SPY vs SMA200: {{ "%.2f"|format(latest_signal.market_state.distance_pct) }}%
                    </div>
                </div>
                
                <div class="regime-item {{ latest_signal.correlation_regime.regime|lower }}">
                    <div class="regime-label">Correlation Regime</div>
                    <div class="regime-value">{{ latest_signal.correlation_regime.regime }}</div>
                    <div style="font-size: 12px; color: #8b949e;">
                        Mean ρ: {{ "%.3f"|format(latest_signal.mean_correlation) }}
                    </div>
                </div>
                
                <div class="regime-item {{ latest_signal.riemannian_regime.regime|lower }}">
                    <div class="regime-label">Riemannian Regime</div>
                    <div class="regime-value">{{ latest_signal.riemannian_regime.regime }}</div>
                    <div style="font-size: 12px; color: #8b949e;">
                        Drift: {{ "%.3f"|format(latest_signal.riemannian_regime.drift) }}
                    </div>
                </div>
                
                <div class="regime-item">
                    <div class="regime-label">Combined Exposure</div>
                    <div class="regime-value">
                        L: {{ "%.0f"|format(latest_signal.combined_long_exposure * 100) }}%
                        / S: {{ "%.0f"|format(latest_signal.combined_short_exposure * 100) }}%
                    </div>
                </div>
            </div>
        </div>
        {% endif %}
        
        <!-- Current Positions -->
        <div class="section">
            <h2>💼 Current Positions</h2>
            {% if state.positions %}
            <table class="positions-table">
                <thead>
                    <tr>
                        <th>Ticker</th>
                        <th>Quantity</th>
                        <th>Market Value</th>
                        <th>Weight</th>
                    </tr>
                </thead>
                <tbody>
                {% for ticker, qty in state.positions.items() %}
                    <tr>
                        <td><strong>{{ ticker }}</strong></td>
                        <td class="{{ 'long-position' if qty > 0 else 'short-position' }}">
                            {{ "%.2f"|format(qty) }}
                        </td>
                        <td>${{ "%.0f"|format(state.position_values.get(ticker, 0)) }}</td>
                        <td>{{ "%.2f"|format((state.position_values.get(ticker, 0) / state.portfolio_value) * 100) }}%</td>
                    </tr>
                {% endfor %}
                </tbody>
            </table>
            {% else %}
            <p style="color: #8b949e; text-align: center; padding: 20px;">
                No open positions (Cash position)
            </p>
            {% endif %}
        </div>
        
        <!-- Trading History -->
        <div class="section">
            <h2>📈 Recent Activity</h2>
            <p style="color: #8b949e;">Last Rebalance: {{ state.last_rebalance_date or 'Never' }}</p>
            <p style="color: #8b949e;">Created: {{ state.creation_date }}</p>
            <p style="color: #8b949e;">Last Update: {{ state.last_update_date }}</p>
        </div>
        
        <!-- Live Terrain Topology -->
        <div class="section">
            <h2>Live Universe Topology</h2>
            
            {% if terrain_html %}
            <p style="color: #8b949e; font-size: 12px; margin-bottom: 15px;">
                Interactive 3D terrain showing correlation structure and signal strength. <b>Drag to rotate</b> | <b>Scroll to zoom</b> | <b>Hover for details</b>
            </p>
            <div class="topology-container">
                {{ terrain_html | safe }}
            </div>
            <p style="color: #8b949e; font-size: 11px; margin-top: 10px; text-align: center;">
                Terrain surface based on Laplacian diffusion. Height = Signal strength. Color = Mean correlation.
            </p>
            {% else %}
            <p style="color: #f85149;">
                [!] Terrain visualization generating... This may take a moment on first load.
            </p>
            <p style="color: #8b949e; font-size: 12px;">
                Refreshing your browser in a few seconds will display the interactive topology.
            </p>
            {% endif %}
        </div>
        
        {% endif %}
        
        <div class="timestamp">
            Last refreshed: {{ now }}
        </div>
    </div>
    
    <script>
        // Auto-refresh every 5 minutes
        setTimeout(function() {
            location.reload();
        }, 5 * 60 * 1000);
    </script>
</body>
</html>
"""


def load_state():
    """Load current trading state."""
    state_file = Path('live_trading_state') / 'live_trading_state.json'
    
    if not state_file.exists():
        return {
            'initialized': False,
            'initial_capital': 0,
            'portfolio_value': 0,
            'cash': 0,
            'positions': {},
            'position_values': {},
            'days_since_rebalance': 0,
            'rebalance_count': 0,
            'last_rebalance_date': None,
            'creation_date': None,
            'last_update_date': None,
            'signal_history': []
        }
    
    with open(state_file, 'r') as f:
        return json.load(f)


def fetch_live_prices(tickers, days=120):
    """Fetch live price data from yfinance with robust error handling and timeout."""
    try:
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=days)
        
        # Use a smaller batch to avoid timeouts
        batch_size = 15
        ticker_batches = [tickers[i:i+batch_size] for i in range(0, len(tickers), batch_size)]
        
        all_prices = []
        for batch in ticker_batches:
            try:
                data = yf.download(
                    ' '.join(batch),
                    start=str(start_date),
                    end=str(end_date),
                    interval='1d',
                    progress=False,
                    prepost=False,
                    timeout=10  # 10 second timeout per batch
                )
                
                if data is not None and not data.empty:
                    if len(batch) == 1:
                        prices = pd.DataFrame({batch[0]: data['Adj Close']})
                    else:
                        prices = data['Adj Close'] if 'Adj Close' in data.columns else data
                    all_prices.append(prices)
            except Exception as e:
                print(f"[!] Error fetching batch {batch}: {type(e).__name__}")
                continue
        
        if not all_prices:
            return None
        
        combined = pd.concat(all_prices, axis=1)
        return combined.dropna(axis=1, thresh=int(len(combined) * 0.5))
    
    except Exception as e:
        print(f"[!] Error fetching prices: {e}")
        return None


def get_fallback_prices(tickers):
    """Try to load prices from local cache files if yfinance fails."""
    import glob
    
    cache_dir = Path('data_cache')
    if not cache_dir.exists():
        print("[!] data_cache directory not found")
        return None
    
    try:
        # Prefer OOS file (most recent)
        oos_file = cache_dir / 'prices_2025-01-01_2026-02-26_oos.csv'
        if oos_file.exists():
            print(f"[*] Loading from OOS cache: {oos_file.name}")
            prices = pd.read_csv(oos_file, index_col=0, parse_dates=True)
            available = [t for t in tickers if t in prices.columns]
            if available:
                result = prices[available].iloc[-120:]  # Last 120 days
                print(f"[+] Loaded {len(available)} tickers, {len(result)} days")
                return result
        
        # Fall back to finding most recent prices file
        price_files = glob.glob(str(cache_dir / 'prices_*.csv'))
        if not price_files:
            print("[!] No price cache files found")
            return None
        
        latest_file = max(price_files, key=lambda x: Path(x).stat().st_mtime)
        print(f"[*] Loading from cache: {Path(latest_file).name}")
        prices = pd.read_csv(latest_file, index_col=0, parse_dates=True)
        
        # Filter to available tickers
        available = [t for t in tickers if t in prices.columns]
        if not available:
            print("[!] No matching tickers in cache")
            return None
        
        result = prices[available].iloc[-120:]  # Last 120 days
        print(f"[+] Loaded {len(available)} tickers, {len(result)} days")
        return result
    
    except Exception as e:
        print(f"[!] Fallback cache load failed: {type(e).__name__}: {e}")
        return None


def fetch_or_use_cached_prices(tickers, days=120):
    """Use cached prices or try fetching from yfinance as fallback."""
    # Try cache first (faster and more reliable)
    print("[*] Trying cache first...")
    prices = get_fallback_prices(tickers)
    
    if prices is not None and len(prices) >= 20:
        print(f"[+] Using cached prices: {len(prices)} days, {prices.shape[1]} tickers")
        return prices
    
    # Fall back to yfinance if cache failed
    print("[*] Cache insufficient, trying yfinance...")
    prices = fetch_live_prices(tickers, days=days)
    
    if prices is not None and len(prices) >= 20:
        print(f"[+] Using yfinance data: {len(prices)} days, {prices.shape[1]} tickers")
        return prices
    
    print("[!] All fetch attempts failed")
    return None
    """Fetch live price data from yfinance with robust error handling and timeout."""
    try:
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=days)
        
        # Use a smaller batch to avoid timeouts
        batch_size = 15
        ticker_batches = [tickers[i:i+batch_size] for i in range(0, len(tickers), batch_size)]
        
        all_prices = []
        for batch in ticker_batches:
            try:
                data = yf.download(
                    ' '.join(batch),
                    start=str(start_date),
                    end=str(end_date),
                    interval='1d',
                    progress=False,
                    prepost=False,
                    timeout=10  # 10 second timeout per batch
                )
                
                if data is not None and not data.empty:
                    if len(batch) == 1:
                        prices = pd.DataFrame({batch[0]: data['Adj Close']})
                    else:
                        prices = data['Adj Close'] if 'Adj Close' in data.columns else data
                    all_prices.append(prices)
            except Exception as e:
                print(f"[!] Error fetching batch {batch}: {type(e).__name__}")
                continue
        
        if not all_prices:
            return None
        
        combined = pd.concat(all_prices, axis=1)
        return combined.dropna(axis=1, thresh=int(len(combined) * 0.5))
    
    except Exception as e:
        print(f"[!] Error fetching prices: {e}")
        return None


def compute_correlation_distance(returns_window):
    """Compute correlation and distance matrices."""
    corr = returns_window.corr().fillna(0).clip(-1, 1)
    dist = np.sqrt(2 * (1 - corr))
    return corr, dist


def compute_laplacian_embedding(corr, n_components=2):
    """Compute 2D embedding using normalized graph Laplacian."""
    n = corr.shape[0]
    if n < 3:
        return np.zeros((n, n_components))

    dist = np.sqrt(2 * (1 - corr))
    sigma = np.nanstd(dist.values)
    W = np.exp(-(dist.values ** 2) / (sigma ** 2 + 1e-8))

    D = np.diag(W.sum(axis=1))
    D_inv_sqrt = np.diag(1.0 / np.sqrt(np.diag(D) + 1e-8))
    L = np.eye(n) - D_inv_sqrt @ W @ D_inv_sqrt

    eigvals, eigvecs = np.linalg.eigh(L)
    idx = np.argsort(eigvals)
    coords = eigvecs[:, idx[1:1 + n_components]]

    return coords


def compute_rough_signal(returns_window, alpha=0.8):
    """Compute rough (idiosyncratic) signal from returns."""
    corr = returns_window.corr().fillna(0).clip(-1, 1)
    dist = np.sqrt(2 * (1 - corr))
    sigma = np.nanstd(dist.values)
    W = np.exp(-(dist.values ** 2) / (sigma ** 2 + 1e-8))

    D = np.diag(W.sum(axis=1))
    D_inv_sqrt = np.diag(1.0 / np.sqrt(np.diag(D) + 1e-8))
    L = np.eye(len(corr)) - D_inv_sqrt @ W @ D_inv_sqrt

    diffusion_matrix = np.linalg.inv(np.eye(len(corr)) + alpha * L)
    smooth = returns_window.values @ diffusion_matrix.T
    rough = returns_window.values - smooth

    mean_rough = rough.mean(axis=0)
    return pd.Series(mean_rough, index=returns_window.columns)


def build_terrain_surface(coords2d, z_values, grid_size=50, sigma=0.18, z_scale=1.0):
    """Build smooth terrain surface from scattered points."""
    coords = coords2d.copy()
    
    # Normalize coords to [0, 1]
    min_xy = coords.min(axis=0)
    max_xy = coords.max(axis=0)
    span = np.where(max_xy - min_xy < 1e-8, 1.0, max_xy - min_xy)
    coords = (coords - min_xy) / span

    # Normalize z values
    z = z_values.copy()
    z = (z - np.mean(z)) / (np.std(z) + 1e-8)

    x_lin = np.linspace(0, 1, grid_size)
    y_lin = np.linspace(0, 1, grid_size)
    X, Y = np.meshgrid(x_lin, y_lin)
    Z = np.zeros_like(X)

    # Kernel smoothing
    for i in range(grid_size):
        dx = X[i, :, None] - coords[:, 0][None, :]
        dy = Y[i, :, None] - coords[:, 1][None, :]
        dist2 = dx ** 2 + dy ** 2
        w = np.exp(-dist2 / (2 * sigma ** 2))
        Z[i, :] = (w @ z) / (w.sum(axis=1) + 1e-8)

    # Re-normalize after smoothing
    Z = (Z - Z.mean()) / (Z.std() + 1e-8)
    Z = Z * z_scale

    return X, Y, Z, coords, z


def generate_live_terrain_figure(prices_data, tickers, window=60):
    """Generate interactive 3D terrain plot from live data."""
    if prices_data is None or len(prices_data) < window:
        print(f"[!] Insufficient data: {len(prices_data) if prices_data is not None else 0} < {window}")
        return None
    
    try:
        print(f"[*] Computing returns over {window} days...")
        # Compute returns over window
        returns = prices_data.pct_change().fillna(0)
        returns_window = returns.iloc[-window:]
        
        # Filter to available tickers in the data
        available = [t for t in tickers if t in returns_window.columns]
        if len(available) < 5:
            print(f"[!] Only {len(available)} tickers available, need at least 5")
            return None
        
        print(f"[*] Using {len(available)} tickers for terrain")
        returns_window = returns_window[available]
        
        print("[*] Computing correlation...")
        corr, dist = compute_correlation_distance(returns_window)
        
        # Compute 2D coordinates and heights
        print("[*] Computing embeddings...")
        coords2d = compute_laplacian_embedding(corr, n_components=2)
        z_series = compute_rough_signal(returns_window)
        z_values = z_series.loc[available].values
        
        # Build terrain with smaller grid for speed
        print("[*] Building terrain surface...")
        X, Y, Z, coords_norm, z_norm = build_terrain_surface(
            coords2d, z_values, grid_size=40, sigma=0.18, z_scale=3.0
        )
        
        # Node color by mean correlation
        mean_corr = corr.mean(axis=1).values
        
        # Create surface
        print("[*] Creating Plotly figure...")
        surface = go.Surface(
            x=X, y=Y, z=Z,
            colorscale='Viridis',
            showscale=False,
            opacity=0.9,
            name='Terrain'
        )
        
        # Overlay points
        points = go.Scatter3d(
            x=coords_norm[:, 0],
            y=coords_norm[:, 1],
            z=z_norm,
            mode='markers+text',
            text=available,
            textposition='top center',
            textfont=dict(size=7),
            marker=dict(
                size=4,
                color=mean_corr,
                colorscale='Viridis',
                colorbar=dict(title='Mean Corr', thickness=15, len=0.6),
                opacity=0.9,
                line=dict(color='white', width=0.5)
            ),
            hovertemplate=(
                "<b>%{text}</b><br>"
                "X: %{x:.3f}<br>Y: %{y:.3f}<br>Height: %{z:.3f}<br>"
                "Mean Corr: %{marker.color:.3f}<extra></extra>"
            ),
            name='Stocks'
        )
        
        fig = go.Figure(data=[surface, points])
        
        latest_date = returns_window.index[-1].date()
        mean_corr_val = returns_window.corr().values.mean()
        
        print("[*] Rendering to HTML...")
        fig.update_layout(
            title=dict(
                text=f"Live Universe Topology Terrain [{latest_date}]<br><sub>Mean Correlation: {mean_corr_val:.3f}</sub>",
                x=0.5,
                xanchor='center',
                font=dict(size=14)
            ),
            scene=dict(
                xaxis_title='Topology X',
                yaxis_title='Topology Y',
                zaxis_title='Signal Height',
                bgcolor='rgba(0, 0, 0, 0.1)',
                camera=dict(
                    eye=dict(x=1.5, y=1.5, z=1.2)
                )
            ),
            height=700,
            margin=dict(l=10, r=10, t=80, b=10),
            hovermode='closest',
            showlegend=True
        )
        
        html = fig.to_html(include_plotlyjs='cdn', div_id='live-terrain')
        print("[+] Terrain HTML generated successfully!")
        return html
    
    except Exception as e:
        print(f"[!] Error in terrain generation: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return None


def get_cached_terrain(tickers, window=60):
    """Get terrain from cache or generate if expired. Returns cached even if generation fails."""
    now = datetime.now()
    
    # Check if cached version is still valid
    if (_terrain_cache['figure_html'] is not None and 
        _terrain_cache['timestamp'] is not None and
        (now - _terrain_cache['timestamp']).total_seconds() < _terrain_cache['cache_duration']):
        return _terrain_cache['figure_html']
    
    # Try to generate new terrain with timeout
    try:
        print("[*] Generating live terrain topology...")
        prices = fetch_or_use_cached_prices(tickers, days=window + 20)
        
        if prices is not None and len(prices) >= window:
            terrain_html = generate_live_terrain_figure(prices, tickers, window=window)
            
            if terrain_html:
                _terrain_cache['figure_html'] = terrain_html
                _terrain_cache['timestamp'] = now
                print("[+] Terrain generated successfully!")
                return terrain_html
        else:
            print("[!] Insufficient price data for terrain generation")
    
    except Exception as e:
        print(f"[!] Error generating terrain: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
    
    # Return cached version even if generation failed
    if _terrain_cache['figure_html'] is not None:
        print("[*] Returning cached terrain")
        return _terrain_cache['figure_html']
    
    print("[!] No cached terrain and generation failed")
    return None


@app.route('/')
def dashboard():
    """Render dashboard."""
    state = load_state()
    
    # Calculate metrics
    if state['initialized']:
        return_pct = ((state['portfolio_value'] / state['initial_capital']) - 1) * 100
        
        # Get latest signal
        latest_signal = None
        if state.get('signal_history') and len(state['signal_history']) > 0:
            latest_signal = state['signal_history'][-1]
    else:
        return_pct = 0
        latest_signal = None
    
    # Load available tickers from cache (not from our_stocks.csv which may not match)
    tickers = []
    cache_dir = Path('data_cache')
    oos_file = cache_dir / 'prices_2025-01-01_2026-02-26_oos.csv'
    
    if oos_file.exists():
        try:
            cache_df = pd.read_csv(oos_file, index_col=0, nrows=0)  # Just read columns
            tickers = cache_df.columns.tolist()
            print(f"[*] Loaded {len(tickers)} tickers from cache")
        except Exception as e:
            print(f"[!] Error reading cache columns: {e}")
    
    # Generate live terrain (cached for 30 minutes)
    terrain_html = None
    if tickers:
        terrain_html = get_cached_terrain(tickers, window=60)
    else:
        print("[!] No tickers available for terrain generation")
    
    return render_template_string(
        DASHBOARD_HTML,
        state=state,
        return_pct=return_pct,
        latest_signal=latest_signal,
        now=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        terrain_html=terrain_html
    )


@app.route('/viz/<filename>')
def get_visualization(filename):
    """Serve visualization files."""
    from flask import send_file, abort
    viz_path = Path('visualizations') / filename
    if viz_path.exists() and viz_path.suffix in ['.png', '.gif', '.jpg']:
        return send_file(viz_path, mimetype=f'image/{viz_path.suffix[1:]}')
    abort(404)


@app.route('/topology')
def topology_3d():
    """Serve interactive 3D topology visualization."""
    from flask import send_file, abort
    viz_path = Path('visualizations') / 'topology_3d.html'
    if viz_path.exists():
        return send_file(viz_path)
    abort(404)


@app.route('/api/state')
def api_state():
    """API endpoint for state."""
    state = load_state()
    return jsonify(state)


if __name__ == '__main__':
    print("\n" + "="*60)
    print("🚀 Live Paper Trading Dashboard")
    print("="*60)
    print("\nStarting web server on http://localhost:5000")
    print("\nPress Ctrl+C to stop")
    print("="*60 + "\n")
    
    app.run(host='0.0.0.0', port=5000, debug=False)
