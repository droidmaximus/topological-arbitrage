"""
Generate 3D terrain topology GIF from price history.
Creates a daily-cadence animation (one frame per trading day by default).
"""

import argparse
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image

from topology_visualization_3d import (
    load_prices,
    compute_returns,
    compute_correlation_distance,
    compute_classical_mds,
    compute_rough_signal_from_returns,
    build_terrain_surface,
)


def build_frame_payloads(
    prices_file,
    window=60,
    step=1,
    start_date=None,
    end_date=None,
    terrain_grid=60,
    terrain_sigma=0.18,
    terrain_z='rough',
    terrain_z_scale=4.0,
):
    prices = load_prices(prices_file)

    start_ts = pd.Timestamp(start_date) if start_date else None
    end_ts = pd.Timestamp(end_date) if end_date else None
    if end_ts is not None:
        prices = prices.loc[:end_ts]

    returns = compute_returns(prices)

    if len(returns) < window + 1:
        raise ValueError(
            f"Not enough data for window={window}. Have {len(returns)} rows after date filtering."
        )

    endpoints = list(range(window, len(returns) + 1, step))
    payloads = []

    global_z_min = np.inf
    global_z_max = -np.inf

    for idx in endpoints:
        frame_date = returns.index[idx - 1]
        if start_ts is not None and frame_date < start_ts:
            continue

        returns_window = returns.iloc[idx - window:idx]
        corr, dist = compute_correlation_distance(returns_window)

        tickers = corr.columns.tolist()

        coords2d = compute_classical_mds(dist, n_components=2)
        if terrain_z == 'rough':
            z_series = compute_rough_signal_from_returns(returns_window)
        else:
            z_series = corr.mean(axis=1)

        z_values = z_series.loc[tickers].values

        X, Y, Z, coords_norm, z_norm = build_terrain_surface(
            coords2d,
            z_values,
            grid_size=terrain_grid,
            sigma=terrain_sigma,
            z_scale=terrain_z_scale,
        )

        date_label = frame_date.strftime('%Y-%m-%d')
        mean_corr = corr.mean(axis=1).values

        global_z_min = min(global_z_min, float(np.min(Z)), float(np.min(z_norm)))
        global_z_max = max(global_z_max, float(np.max(Z)), float(np.max(z_norm)))

        payloads.append({
            'date': date_label,
            'X': X,
            'Y': Y,
            'Z': Z,
            'coords': coords_norm,
            'z_points': z_norm,
            'mean_corr': mean_corr,
        })

    return payloads, global_z_min, global_z_max


def render_frame(payload, zmin, zmax, dpi=120, elev=27, azim=42):
    fig = plt.figure(figsize=(9, 7), dpi=dpi)
    ax = fig.add_subplot(111, projection='3d')

    ax.plot_surface(
        payload['X'],
        payload['Y'],
        payload['Z'],
        cmap='viridis',
        linewidth=0,
        antialiased=True,
        alpha=0.92,
    )

    scatter = ax.scatter(
        payload['coords'][:, 0],
        payload['coords'][:, 1],
        payload['z_points'],
        c=payload['mean_corr'],
        cmap='viridis',
        s=14,
        alpha=0.95,
        edgecolors='k',
        linewidths=0.2,
    )

    ax.set_title(f"Universe Topology Terrain - {payload['date']}", pad=14)
    ax.set_xlabel('Topology-X')
    ax.set_ylabel('Topology-Y')
    ax.set_zlabel('Signal Height')

    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_zlim(zmin, zmax)
    ax.view_init(elev=elev, azim=azim)

    cbar = fig.colorbar(scatter, shrink=0.68, pad=0.08)
    cbar.set_label('Mean Corr')

    fig.tight_layout()

    buffer = BytesIO()
    fig.savefig(buffer, format='png', dpi=dpi)
    plt.close(fig)
    buffer.seek(0)

    return Image.open(buffer).convert('RGB')


def save_gif(frames, output_gif, fps=8):
    output_path = Path(output_gif)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    duration_ms = int(1000 / max(fps, 1))

    frames[0].save(
        output_path,
        save_all=True,
        append_images=frames[1:],
        loop=0,
        duration=duration_ms,
        optimize=False,
        disposal=2,
    )

    return output_path


def main():
    parser = argparse.ArgumentParser(description='Generate daily 3D terrain topology GIF')
    parser.add_argument('--prices', required=True, type=str, help='Path to prices CSV')
    parser.add_argument('--output', type=str, default='visualizations/topology_terrain_daily.gif', help='Output GIF path')
    parser.add_argument('--window', type=int, default=60, help='Rolling lookback window')
    parser.add_argument('--step', type=int, default=1, help='Frame step in trading days (1 = every day)')
    parser.add_argument('--fps', type=int, default=8, help='GIF playback FPS')
    parser.add_argument('--start-date', type=str, default=None, help='Start date YYYY-MM-DD')
    parser.add_argument('--end-date', type=str, default=None, help='End date YYYY-MM-DD')
    parser.add_argument('--terrain-grid', type=int, default=60, help='Terrain grid resolution')
    parser.add_argument('--terrain-sigma', type=float, default=0.18, help='Terrain smoothing sigma')
    parser.add_argument('--terrain-z', type=str, default='rough', choices=['rough', 'corr'], help='Height source')
    parser.add_argument('--terrain-z-scale', type=float, default=4.0, help='Terrain z scaling')
    args = parser.parse_args()

    print('Building daily topology payloads...')
    payloads, zmin, zmax = build_frame_payloads(
        prices_file=args.prices,
        window=args.window,
        step=args.step,
        start_date=args.start_date,
        end_date=args.end_date,
        terrain_grid=args.terrain_grid,
        terrain_sigma=args.terrain_sigma,
        terrain_z=args.terrain_z,
        terrain_z_scale=args.terrain_z_scale,
    )

    print(f'Frames to render: {len(payloads)}')

    frames = []
    for i, payload in enumerate(payloads, start=1):
        if i == 1 or i % 25 == 0 or i == len(payloads):
            print(f'Rendering frame {i}/{len(payloads)} ({payload["date"]})')
        frames.append(render_frame(payload, zmin, zmax))

    out_path = save_gif(frames, args.output, fps=args.fps)
    print(f'[OK] GIF saved: {out_path}')


if __name__ == '__main__':
    main()
