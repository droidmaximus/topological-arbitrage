#!/usr/bin/env python3
"""
Generate publication-ready performance charts from backtest results.
Ensures proper formatting of all metrics, especially Sharpe ratios (2 decimal places).
"""

import json
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from pathlib import Path
import pandas as pd

# Load data
results_file = Path('publication_results/comprehensive_validation_results.json')
with open(results_file) as f:
    results = json.load(f)

# Create output directory
chart_dir = Path('publication_results/charts')
chart_dir.mkdir(parents=True, exist_ok=True)

# Extract quarterly data
quarters = [r for r in results if 'Q' in r.get('period_name', '')]
full_year = [r for r in results if r.get('period_name') == 'Full_2025'][0]

# ============================================================================
# Chart 1: Quarterly Performance
# ============================================================================
fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(14, 10))
fig.suptitle('2025 Quarterly Performance Analysis', fontsize=18, fontweight='bold')

q_names = [q['period_name'] for q in quarters]
q_returns = [q['total_return'] for q in quarters]
q_sharpe = [q['sharpe_ratio'] for q in quarters]
q_drawdowns = [q['max_drawdown'] for q in quarters]
q_winrate = [q['win_rate'] for q in quarters]

# Returns
colors = ['red' if r < 0 else 'green' for r in q_returns]
ax1.bar(q_names, q_returns, color=colors, alpha=0.7, edgecolor='black', linewidth=1.5)
ax1.set_ylabel('Return (%)', fontsize=12, fontweight='bold')
ax1.set_title('Quarterly Returns', fontsize=13, fontweight='bold')
ax1.grid(axis='y', alpha=0.3)
for i, (name, ret) in enumerate(zip(q_names, q_returns)):
    ax1.text(i, ret + (1 if ret > 0 else -2), f'{ret:.2f}%', ha='center', fontweight='bold')

# Sharpe Ratio - FORMAT WITH 2 DECIMAL PLACES
colors_sharpe = ['blue' if s < 0 else 'darkblue' for s in q_sharpe]
ax2.bar(q_names, q_sharpe, color=colors_sharpe, alpha=0.7, edgecolor='black', linewidth=1.5)
ax2.set_ylabel('Sharpe Ratio', fontsize=12, fontweight='bold')
ax2.set_title('Sharpe Ratios', fontsize=13, fontweight='bold')
ax2.grid(axis='y', alpha=0.3)
for i, (name, sharpe) in enumerate(zip(q_names, q_sharpe)):
    ax2.text(i, sharpe + 0.3, f'{sharpe:.2f}', ha='center', fontweight='bold', fontsize=11)

# Max Drawdown
ax3.bar(q_names, q_drawdowns, color='orange', alpha=0.7, edgecolor='black', linewidth=1.5)
ax3.set_ylabel('Max Drawdown (%)', fontsize=12, fontweight='bold')
ax3.set_title('Maximum Drawdowns', fontsize=13, fontweight='bold')
ax3.grid(axis='y', alpha=0.3)
for i, (name, dd) in enumerate(zip(q_names, q_drawdowns)):
    ax3.text(i, dd - 0.5, f'{dd:.2f}%', ha='center', fontweight='bold')

# Win Rate
ax4.bar(q_names, q_winrate, color='purple', alpha=0.7, edgecolor='black', linewidth=1.5)
ax4.set_ylabel('Win Rate (%)', fontsize=12, fontweight='bold')
ax4.set_title('Win Rates', fontsize=13, fontweight='bold')
ax4.set_ylim([0, 100])
ax4.grid(axis='y', alpha=0.3)
for i, (name, wr) in enumerate(zip(q_names, q_winrate)):
    ax4.text(i, wr + 2, f'{wr:.1f}%', ha='center', fontweight='bold')

plt.tight_layout()
plt.savefig(chart_dir / '1_quarterly_performance.png', dpi=300, bbox_inches='tight')
print("✅ Created: 1_quarterly_performance.png")
plt.close()

# ============================================================================
# Chart 2: Full Year Summary
# ============================================================================
fig = plt.figure(figsize=(14, 8))
gs = fig.add_gridspec(2, 3, hspace=0.35, wspace=0.3)

fig.suptitle('2025 Full Year Performance Summary', fontsize=18, fontweight='bold')

# Metrics as cards
metrics_data = [
    ('Annual Return', f"{full_year['total_return']:.2f}%", 'green' if full_year['total_return'] > 0 else 'red'),
    ('Sharpe Ratio', f"{full_year['sharpe_ratio']:.2f}", 'blue'),
    ('Max Drawdown', f"{full_year['max_drawdown']:.2f}%", 'orange'),
    ('Win Rate', f"{full_year['win_rate']:.1f}%", 'purple'),
    ('Annual Volatility', f"{full_year['annual_volatility']:.2f}%", 'gray'),
    ('Num Trades', f"{full_year['num_trades']}", 'brown'),
]

for idx, (label, value, color) in enumerate(metrics_data):
    ax = fig.add_subplot(gs[idx // 3, idx % 3])
    ax.text(0.5, 0.6, value, ha='center', va='center', fontsize=36, fontweight='bold', color=color)
    ax.text(0.5, 0.25, label, ha='center', va='center', fontsize=13, color='gray')
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    ax.add_patch(mpatches.Rectangle((0.05, 0.05), 0.9, 0.9, fill=False, edgecolor=color, linewidth=2))

plt.savefig(chart_dir / '2_full_year_summary.png', dpi=300, bbox_inches='tight')
print("✅ Created: 2_full_year_summary.png")
plt.close()

# ============================================================================
# Chart 3: Risk-Return Scatter
# ============================================================================
fig, ax = plt.subplots(figsize=(12, 8))

for q in quarters:
    ret = q['annualized_return'] / 100
    vol = q['annual_volatility'] / 100
    sharpe = q['sharpe_ratio']
    name = q['period_name']
    
    # Bubble size proportional to Sharpe ratio
    size = abs(sharpe) * 500 if sharpe != 0 else 100
    color = 'green' if sharpe > 0 else 'red'
    
    ax.scatter(vol, ret, s=size, alpha=0.6, color=color, edgecolors='black', linewidth=2, label=name)
    ax.annotate(f"{name}\nSharpe: {sharpe:.2f}", 
                (vol, ret), 
                xytext=(5, 5), 
                textcoords='offset points',
                fontsize=10,
                fontweight='bold')

ax.set_xlabel('Annual Volatility', fontsize=13, fontweight='bold')
ax.set_ylabel('Annualized Return', fontsize=13, fontweight='bold')
ax.set_title('Risk-Adjusted Returns (Bubble size = |Sharpe Ratio|)', fontsize=15, fontweight='bold')
ax.grid(True, alpha=0.3)
ax.legend(loc='best', fontsize=11)
plt.tight_layout()
plt.savefig(chart_dir / '3_risk_return_scatter.png', dpi=300, bbox_inches='tight')
print("✅ Created: 3_risk_return_scatter.png")
plt.close()

# ============================================================================
# Chart 4: Regime Comparison
# ============================================================================
fig, ax = plt.subplots(figsize=(12, 8))

q_names = [q['period_name'] for q in quarters]
q_returns = [q['total_return'] for q in quarters]
q_sharpe = [q['sharpe_ratio'] for q in quarters]

x = np.arange(len(q_names))
width = 0.35

bars1 = ax.bar(x - width/2, q_returns, width, label='Return (%)', color='steelblue', alpha=0.8, edgecolor='black', linewidth=1.5)
bars2 = ax.bar(x + width/2, q_sharpe, width, label='Sharpe Ratio', color='coral', alpha=0.8, edgecolor='black', linewidth=1.5)

ax.set_xlabel('Quarter', fontsize=13, fontweight='bold')
ax.set_ylabel('Value', fontsize=13, fontweight='bold')
ax.set_title('Return vs Sharpe Ratio by Quarter', fontsize=15, fontweight='bold')
ax.set_xticks(x)
ax.set_xticklabels(q_names)
ax.legend(fontsize=11)
ax.grid(axis='y', alpha=0.3)

# Add value labels on bars with proper formatting
for bars in [bars1, bars2]:
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height,
                f'{height:.2f}',
                ha='center', va='bottom', fontweight='bold', fontsize=10)

plt.tight_layout()
plt.savefig(chart_dir / '4_regime_comparison.png', dpi=300, bbox_inches='tight')
print("✅ Created: 4_regime_comparison.png")
plt.close()

# ============================================================================
# Chart 5: Performance Heatmap
# ============================================================================
fig, ax = plt.subplots(figsize=(12, 8))

metrics = ['Return (%)', 'Sharpe', 'Max DD (%)', 'Win Rate (%)', 'Volatility (%)']
data = []
q_names = [q['period_name'] for q in quarters]

for q in quarters:
    data.append([
        q['total_return'],
        q['sharpe_ratio'],
        q['max_drawdown'],
        q['win_rate'],
        q['annual_volatility']
    ])

data = np.array(data)

# Normalize for heatmap (0-1 scale)
data_norm = (data - data.min(axis=0)) / (data.max(axis=0) - data.min(axis=0) + 0.001)

im = ax.imshow(data_norm.T, cmap='RdYlGn', aspect='auto')

ax.set_xticks(np.arange(len(q_names)))
ax.set_yticks(np.arange(len(metrics)))
ax.set_xticklabels(q_names)
ax.set_yticklabels(metrics)

# Add text annotations with actual values
for i in range(len(q_names)):
    for j in range(len(metrics)):
        text = ax.text(i, j, f'{data[i, j]:.2f}',
                      ha="center", va="center", color="black", fontweight='bold', fontsize=11)

ax.set_title('Quarterly Performance Metrics Heatmap', fontsize=15, fontweight='bold')
cbar = plt.colorbar(im, ax=ax)
cbar.set_label('Normalized Value', rotation=270, labelpad=20, fontweight='bold')

plt.tight_layout()
plt.savefig(chart_dir / '5_performance_heatmap.png', dpi=300, bbox_inches='tight')
print("✅ Created: 5_performance_heatmap.png")
plt.close()

# ============================================================================
# Chart 6: Combined Dashboard
# ============================================================================
fig = plt.figure(figsize=(16, 10))
gs = fig.add_gridspec(3, 3, hspace=0.4, wspace=0.35)

fig.suptitle('2025 Complete Performance Dashboard', fontsize=20, fontweight='bold')

# Top row: Key metrics
key_metrics = [
    ('Annual Return', f"{full_year['total_return']:.2f}%", 'green' if full_year['total_return'] > 0 else 'red'),
    ('Sharpe Ratio', f"{full_year['sharpe_ratio']:.2f}", 'blue'),
    ('Max Drawdown', f"{full_year['max_drawdown']:.2f}%", 'orange'),
]

for idx, (label, value, color) in enumerate(key_metrics):
    ax = fig.add_subplot(gs[0, idx])
    ax.text(0.5, 0.6, value, ha='center', va='center', fontsize=40, fontweight='bold', color=color)
    ax.text(0.5, 0.25, label, ha='center', va='center', fontsize=12, color='gray')
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    ax.add_patch(mpatches.Rectangle((0.05, 0.05), 0.9, 0.9, fill=False, edgecolor=color, linewidth=3))

# Middle row: Charts
# Quarterly returns
ax1 = fig.add_subplot(gs[1, :2])
colors = ['red' if r < 0 else 'green' for r in q_returns]
ax1.bar(q_names, q_returns, color=colors, alpha=0.7, edgecolor='black', linewidth=1.5)
ax1.set_ylabel('Return (%)', fontweight='bold')
ax1.set_title('Quarterly Returns', fontweight='bold')
ax1.grid(axis='y', alpha=0.3)
for i, (name, ret) in enumerate(zip(q_names, q_returns)):
    ax1.text(i, ret + (1 if ret > 0 else -2), f'{ret:.2f}%', ha='center', fontweight='bold', fontsize=10)

# Win rate
ax2 = fig.add_subplot(gs[1, 2])
ax2.bar(q_names, q_winrate, color='purple', alpha=0.7, edgecolor='black', linewidth=1.5)
ax2.set_ylabel('Win Rate (%)', fontweight='bold')
ax2.set_title('Win Rates', fontweight='bold')
ax2.set_ylim([0, 100])
ax2.grid(axis='y', alpha=0.3)
for i, wr in enumerate(q_winrate):
    ax2.text(i, wr + 2, f'{wr:.1f}%', ha='center', fontweight='bold', fontsize=10)

# Bottom: Sharpe ratios prominently displayed
ax3 = fig.add_subplot(gs[2, :])
colors_sharpe = ['darkgreen' if s > 2 else 'green' if s > 0 else 'orange' if s > -2 else 'red' for s in q_sharpe]
bars = ax3.bar(q_names, q_sharpe, color=colors_sharpe, alpha=0.7, edgecolor='black', linewidth=2, width=0.6)
ax3.set_ylabel('Sharpe Ratio', fontweight='bold', fontsize=12)
ax3.set_title('Sharpe Ratios (Key Risk-Adjusted Performance Metric)', fontweight='bold', fontsize=12)
ax3.grid(axis='y', alpha=0.3)
for i, sharpe in enumerate(q_sharpe):
    ax3.text(i, sharpe + 0.3, f'{sharpe:.2f}', ha='center', fontweight='bold', fontsize=13, color='black',
             bbox=dict(boxstyle='round', facecolor='yellow', alpha=0.3))
ax3.axhline(y=full_year['sharpe_ratio'], color='blue', linestyle='--', linewidth=2, label=f"Full Year: {full_year['sharpe_ratio']:.2f}")
ax3.legend(fontsize=11)

plt.savefig(chart_dir / '6_dashboard_combined.png', dpi=300, bbox_inches='tight')
print("✅ Created: 6_dashboard_combined.png")
plt.close()

print("\n" + "="*60)
print("✅ All publication charts generated successfully!")
print("="*60)
print(f"\nCharts created in: {chart_dir.absolute()}")
for chart in sorted(chart_dir.glob('*.png')):
    print(f"  - {chart.name}")
