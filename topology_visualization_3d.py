"""
INTERACTIVE 3D TOPOLOGY VISUALIZATION
=====================================
Creates an interactive 3D view of the universe topology based on correlation
structure. Produces a Plotly HTML file that you can open in a browser.
"""

import argparse
import numpy as np
import pandas as pd
from pathlib import Path


def load_prices(prices_file):
    """Load price data from CSV."""
    return pd.read_csv(prices_file, index_col=0, parse_dates=True)


def compute_returns(prices):
    """Compute daily returns."""
    return prices.pct_change().fillna(0)


def compute_correlation_distance(returns_window):
    """Compute correlation distance matrix."""
    corr = returns_window.corr().fillna(0).clip(-1, 1)
    dist = np.sqrt(2 * (1 - corr))
    return corr, dist


def compute_laplacian_embedding(corr, n_components=3):
    """
    Compute a 3D embedding using the normalized graph Laplacian.
    Returns the smallest non-trivial eigenvectors as coordinates.
    """
    n = corr.shape[0]
    if n < 4:
        # Not enough nodes for meaningful embedding
        return np.zeros((n, n_components))

    # Similarity matrix from correlation
    dist = np.sqrt(2 * (1 - corr))
    sigma = np.nanstd(dist.values)
    W = np.exp(-(dist.values ** 2) / (sigma ** 2 + 1e-8))

    # Normalized Laplacian
    D = np.diag(W.sum(axis=1))
    D_inv_sqrt = np.diag(1.0 / np.sqrt(np.diag(D) + 1e-8))
    L = np.eye(n) - D_inv_sqrt @ W @ D_inv_sqrt

    # Eigen decomposition
    eigvals, eigvecs = np.linalg.eigh(L)

    # Skip first eigenvector (trivial), take next 3
    idx = np.argsort(eigvals)
    coords = eigvecs[:, idx[1:1 + n_components]]

    return coords


def compute_classical_mds(dist, n_components=2):
    """
    Classical MDS embedding from a distance matrix.
    Returns 2D coordinates that preserve pairwise distances.
    """
    n = dist.shape[0]
    if n < 3:
        return np.zeros((n, n_components))

    dist2 = dist.values ** 2
    J = np.eye(n) - np.ones((n, n)) / n
    B = -0.5 * J @ dist2 @ J

    eigvals, eigvecs = np.linalg.eigh(B)
    idx = np.argsort(eigvals)[::-1]
    eigvals = eigvals[idx]
    eigvecs = eigvecs[:, idx]

    pos_eigvals = np.maximum(eigvals[:n_components], 0)
    coords = eigvecs[:, :n_components] * np.sqrt(pos_eigvals)
    return coords


def compute_rough_signal_from_returns(returns_window, alpha=0.8):
    """
    Compute rough (idiosyncratic) signal from returns via Laplacian diffusion.
    Returns per-stock mean rough signal for height mapping.
    """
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


def build_terrain_surface(coords2d, z_values, grid_size=60, sigma=0.18, z_scale=1.0):
    """
    Build a smooth terrain surface from scattered points using a Gaussian kernel.
    """
    coords = coords2d.copy()

    # Normalize coords to [0, 1]
    min_xy = coords.min(axis=0)
    max_xy = coords.max(axis=0)
    span = np.where(max_xy - min_xy < 1e-8, 1.0, max_xy - min_xy)
    coords = (coords - min_xy) / span

    # Normalize z values for nicer terrain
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

    # Re-normalize after smoothing to preserve vertical relief.
    Z = (Z - Z.mean()) / (Z.std() + 1e-8)
    Z = Z * z_scale

    return X, Y, Z, coords, z


def build_plotly_figure(coords, tickers, corr, title):
    """Create an interactive 3D Plotly scatter plot."""
    try:
        import plotly.graph_objects as go
    except ImportError as exc:
        raise ImportError(
            "plotly is required for interactive visualization. "
            "Install with: pip install plotly"
        ) from exc

    # Node color by mean correlation (rough proxy for centrality)
    mean_corr = corr.mean(axis=1).values

    fig = go.Figure(
        data=[
            go.Scatter3d(
                x=coords[:, 0],
                y=coords[:, 1],
                z=coords[:, 2],
                mode='markers+text',
                text=tickers,
                textposition='top center',
                marker=dict(
                    size=6,
                    color=mean_corr,
                    colorscale='Viridis',
                    colorbar=dict(title='Mean Corr'),
                    opacity=0.85
                ),
                hovertemplate=(
                    "<b>%{text}</b><br>"
                    "x: %{x:.3f}<br>y: %{y:.3f}<br>z: %{z:.3f}<br>"
                    "Mean Corr: %{marker.color:.3f}<extra></extra>"
                )
            )
        ]
    )

    fig.update_layout(
        title=title,
        scene=dict(
            xaxis_title='Laplacian-1',
            yaxis_title='Laplacian-2',
            zaxis_title='Laplacian-3',
            bgcolor='white'
        ),
        height=800,
        margin=dict(l=10, r=10, t=60, b=10)
    )

    return fig


def build_plotly_terrain_figure(coords2d, z_values, tickers, corr, title, grid_size=60, sigma=0.18, z_scale=4.0):
    """Create an interactive 3D terrain plot with overlaid points."""
    try:
        import plotly.graph_objects as go
    except ImportError as exc:
        raise ImportError(
            "plotly is required for interactive visualization. "
            "Install with: pip install plotly"
        ) from exc

    X, Y, Z, coords_norm, z_norm = build_terrain_surface(
        coords2d, z_values, grid_size=grid_size, sigma=sigma, z_scale=z_scale
    )

    # Node color by mean correlation (proxy for centrality)
    mean_corr = corr.mean(axis=1).values

    surface = go.Surface(
        x=X,
        y=Y,
        z=Z,
        colorscale='Viridis',
        showscale=False,
        opacity=0.95
    )

    points = go.Scatter3d(
        x=coords_norm[:, 0],
        y=coords_norm[:, 1],
        z=z_norm,
        mode='markers+text',
        text=tickers,
        textposition='top center',
        marker=dict(
            size=5,
            color=mean_corr,
            colorscale='Viridis',
            colorbar=dict(title='Mean Corr'),
            opacity=0.9
        ),
        hovertemplate=(
            "<b>%{text}</b><br>"
            "x: %{x:.3f}<br>y: %{y:.3f}<br>z: %{z:.3f}<br>"
            "Mean Corr: %{marker.color:.3f}<extra></extra>"
        )
    )

    fig = go.Figure(data=[surface, points])
    fig.update_layout(
        title=title,
        scene=dict(
            xaxis_title='Topology-X',
            yaxis_title='Topology-Y',
            zaxis_title='Signal Height',
            bgcolor='white'
        ),
        height=800,
        margin=dict(l=10, r=10, t=60, b=10)
    )

    return fig


def generate_topology_snapshot(
    prices_file,
    window=60,
    end_date=None,
    output_file='visualizations/topology_3d.html',
    terrain=False,
    terrain_grid=60,
    terrain_sigma=0.18,
    terrain_z='rough',
    terrain_z_scale=4.0
):
    """Generate an interactive 3D topology snapshot."""
    prices = load_prices(prices_file)

    if end_date:
        end_date = pd.Timestamp(end_date)
        prices = prices.loc[:end_date]

    returns = compute_returns(prices)

    if len(returns) < window:
        raise ValueError(f"Not enough data for window={window}. Only {len(returns)} days available.")

    returns_window = returns.iloc[-window:]
    corr, dist = compute_correlation_distance(returns_window)
    coords = compute_laplacian_embedding(corr, n_components=3)

    tickers = corr.columns.tolist()
    latest_date = returns_window.index[-1].date()

    title = f"Universe Topology (3D) - {latest_date} (Window={window}d)"

    if terrain:
        coords2d = compute_classical_mds(dist, n_components=2)
        if terrain_z == 'rough':
            z_series = compute_rough_signal_from_returns(returns_window)
        else:
            z_series = corr.mean(axis=1)

        z_values = z_series.loc[tickers].values
        fig = build_plotly_terrain_figure(
            coords2d,
            z_values,
            tickers,
            corr,
            title + " (Terrain)",
            grid_size=terrain_grid,
            sigma=terrain_sigma,
            z_scale=terrain_z_scale
        )
    else:
        fig = build_plotly_figure(coords, tickers, corr, title)

    # Save
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(output_path), include_plotlyjs='cdn')

    print(f"✅ Topology visualization saved: {output_path}")


def generate_topology_animation(
    prices_file,
    window=60,
    step=5,
    max_frames=60,
    output_file='visualizations/topology_3d_animation.html',
    terrain=False,
    terrain_grid=60,
    terrain_sigma=0.18,
    terrain_z='rough',
    terrain_z_scale=4.0
):
    """Generate an animated 3D topology over time."""
    try:
        import plotly.graph_objects as go
    except ImportError as exc:
        raise ImportError(
            "plotly is required for interactive visualization. "
            "Install with: pip install plotly"
        ) from exc

    prices = load_prices(prices_file)
    returns = compute_returns(prices)

    if len(returns) < window + 2:
        raise ValueError("Not enough data for animation.")

    # Select frame endpoints
    endpoints = list(range(window, len(returns), step))
    if len(endpoints) > max_frames:
        endpoints = endpoints[-max_frames:]

    frames = []
    first_frame = None

    for idx in endpoints:
        returns_window = returns.iloc[idx - window:idx]
        corr, dist = compute_correlation_distance(returns_window)
        coords = compute_laplacian_embedding(corr, n_components=3)

        tickers = corr.columns.tolist()
        mean_corr = corr.mean(axis=1).values
        date_label = returns_window.index[-1].date()

        if terrain:
            coords2d = compute_classical_mds(dist, n_components=2)
            if terrain_z == 'rough':
                z_series = compute_rough_signal_from_returns(returns_window)
            else:
                z_series = corr.mean(axis=1)

            z_values = z_series.loc[tickers].values
            X, Y, Z, coords_norm, z_norm = build_terrain_surface(
                coords2d, z_values, grid_size=terrain_grid, sigma=terrain_sigma, z_scale=terrain_z_scale
            )

            surface = go.Surface(
                x=X,
                y=Y,
                z=Z,
                colorscale='Viridis',
                showscale=False,
                opacity=0.95
            )

            points = go.Scatter3d(
                x=coords_norm[:, 0],
                y=coords_norm[:, 1],
                z=z_norm,
                mode='markers+text',
                text=tickers,
                textposition='top center',
                marker=dict(
                    size=5,
                    color=mean_corr,
                    colorscale='Viridis',
                    opacity=0.9
                )
            )

            frame = go.Frame(
                data=[surface, points],
                name=str(date_label)
            )

            if first_frame is None:
                first_frame = [surface, points]
        else:
            scatter = go.Scatter3d(
                x=coords[:, 0],
                y=coords[:, 1],
                z=coords[:, 2],
                mode='markers+text',
                text=tickers,
                textposition='top center',
                marker=dict(
                    size=6,
                    color=mean_corr,
                    colorscale='Viridis',
                    opacity=0.85
                ),
                hovertemplate=(
                    "<b>%{text}</b><br>"
                    "x: %{x:.3f}<br>y: %{y:.3f}<br>z: %{z:.3f}<extra></extra>"
                )
            )

            frame = go.Frame(
                data=[scatter],
                name=str(date_label)
            )
        frames.append(frame)

        if first_frame is None and not terrain:
            first_frame = scatter

    if terrain:
        fig = go.Figure(
            data=first_frame,
            frames=frames
        )
    else:
        fig = go.Figure(
            data=[first_frame],
            frames=frames
        )

    fig.update_layout(
        title="Universe Topology (3D) - Animated",
        scene=dict(
            xaxis_title='Topology-X',
            yaxis_title='Topology-Y',
            zaxis_title='Signal Height',
            bgcolor='white'
        ),
        height=800,
        margin=dict(l=10, r=10, t=60, b=10),
        updatemenus=[
            dict(
                type='buttons',
                showactive=False,
                buttons=[
                    dict(label='Play', method='animate',
                         args=[None, {'frame': {'duration': 200, 'redraw': True}, 'fromcurrent': True}]),
                    dict(label='Pause', method='animate',
                         args=[[None], {'frame': {'duration': 0, 'redraw': False}, 'mode': 'immediate'}])
                ]
            )
        ]
    )

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(output_path), include_plotlyjs='cdn')

    print(f"✅ Animated topology saved: {output_path}")


def main():
    parser = argparse.ArgumentParser(description='Interactive 3D Topology Visualization')
    parser.add_argument('--prices', type=str, required=True, help='Path to prices CSV')
    parser.add_argument('--window', type=int, default=60, help='Lookback window (days)')
    parser.add_argument('--end-date', type=str, default=None, help='End date for snapshot (YYYY-MM-DD)')
    parser.add_argument('--output', type=str, default='visualizations/topology_3d.html', help='Output HTML file')
    parser.add_argument('--animate', action='store_true', help='Generate animated visualization')
    parser.add_argument('--step', type=int, default=5, help='Step size for animation frames')
    parser.add_argument('--max-frames', type=int, default=60, help='Max frames for animation')
    parser.add_argument('--terrain', action='store_true', help='Render a terrain-like surface')
    parser.add_argument('--terrain-grid', type=int, default=60, help='Terrain grid resolution')
    parser.add_argument('--terrain-sigma', type=float, default=0.18, help='Terrain smoothing kernel')
    parser.add_argument('--terrain-z', type=str, default='rough', choices=['rough', 'corr'],
                        help='Height field: rough signal or mean correlation')
    parser.add_argument('--terrain-z-scale', type=float, default=4.0, help='Terrain height scaling multiplier')

    args = parser.parse_args()

    if args.animate:
        generate_topology_animation(
            prices_file=args.prices,
            window=args.window,
            step=args.step,
            max_frames=args.max_frames,
            output_file=args.output,
            terrain=args.terrain,
            terrain_grid=args.terrain_grid,
            terrain_sigma=args.terrain_sigma,
            terrain_z=args.terrain_z,
            terrain_z_scale=args.terrain_z_scale
        )
    else:
        generate_topology_snapshot(
            prices_file=args.prices,
            window=args.window,
            end_date=args.end_date,
            output_file=args.output,
            terrain=args.terrain,
            terrain_grid=args.terrain_grid,
            terrain_sigma=args.terrain_sigma,
            terrain_z=args.terrain_z,
            terrain_z_scale=args.terrain_z_scale
        )


if __name__ == '__main__':
    main()
