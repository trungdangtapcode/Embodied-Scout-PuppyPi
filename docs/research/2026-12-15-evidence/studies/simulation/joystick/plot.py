"""Plot the recorded joystick-envelope diagnostic (summary.json) for the report."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

R = Path(__file__).resolve().parent
OUT = R.parents[1] / 'docs/research/2026-11-13-vendor-joystick-envelope'
rows = [r for r in json.loads((R / 'summary.json').read_text()) if not r['fault']]
SERIES = [('VelocityFun', 'Deployed: VelocityFun + Slow', '#2a78d6'),
          ('VelocityAutogaitFun', 'Vendor joystick: autogait + Fast default', '#eb6834')]
INK, MUTED, GRID = '#0b0b0b', '#52514e', '#e4e3df'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.edgecolor': MUTED,
                     'axes.labelcolor': INK, 'xtick.color': MUTED, 'ytick.color': MUTED})

def latest(callback, label):
    hits = [r for r in rows if r['callback'] == callback and r['label'] == label]
    return hits[-1] if hits else None

def style(ax):
    ax.spines[['top', 'right']].set_visible(False)
    ax.grid(axis='y', color=GRID, linewidth=.8); ax.set_axisbelow(True)
    ax.axhline(0, color=MUTED, linewidth=.8)

def grouped(ax, labels, ticks, value, nominal=None, fmt='{:+.1f}'):
    x = np.arange(len(labels)); w = .36
    for i, (cb, name, color) in enumerate(SERIES):
        vals = [value(latest(cb, l)) for l in labels]
        bars = ax.bar(x + (i - .5) * w, vals, w - .03, color=color, label=name, edgecolor='white', linewidth=1)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + (.6 if v >= 0 else -.6), fmt.format(v), ha='center',
                    va='bottom' if v >= 0 else 'top', fontsize=7.2, color=INK)
    if nominal is not None:
        ax.scatter(x, [nominal(l) for l in labels], marker='_', s=420, linewidths=2.2, color=INK, zorder=3,
                   label='Nominal = speed × hold (not measured)')
    ax.set_xticks(x, ticks); style(ax)

fwd = ['fwd_0.72', 'fwd_5', 'back_5', 'fwd_10', 'back_10', 'fwd_15', 'back_15']
nom = {r['label']: r['nominal_forward_cm'] for r in rows}
fig, ax = plt.subplots(figsize=(9.2, 4.6))
grouped(ax, fwd, ['+0.72 cm/s\n5 s (app 20%)', '+5\n3 s', '−5\n3 s', '+10\n3 s', '−10\n3 s', '+15\n2 s', '−15\n2 s'],
        lambda r: r['net_after_stop']['forward_cm'], lambda l: nom[l])
ax.axvspan(-.5, .5, color='#f0efec', zorder=0)
ax.text(0, 31, 'below vendor\nminimum 5 cm/s', ha='center', va='top', fontsize=7.5, color=MUTED)
ax.set_ylabel('Net forward travel after Stop (cm)')
ax.set_title('Forward/backward: net travel after Stop vs nominal (diagnostic, 1 run per bar)', fontsize=10.5, color=INK, loc='left')
ax.legend(fontsize=7.5, frameon=False, loc='lower left'); fig.tight_layout()
fig.savefig(OUT / 'forward-envelope.png', dpi=200); plt.close(fig)

turns = ['left_20deg', 'right_20deg', 'left_7deg', 'right_7deg']
ticks = ['+20°/s', '−20°/s', '+7.2°/s\n(app 60%)', '−7.2°/s\n(app 60%)']
noyaw = {r['label']: r['nominal_yaw_deg'] for r in rows}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.2, 4.0))
grouped(a1, turns, ticks, lambda r: r['net_after_stop']['yaw_deg'], lambda l: noyaw[l], '{:+.0f}°')
a1.set_ylabel('Net yaw after Stop (degrees)'); a1.set_title('Yaw achieved vs nominal (3 s hold)', fontsize=10, color=INK, loc='left')
grouped(a2, turns, ticks, lambda r: r['net_after_stop']['forward_cm'])
a2.set_ylabel('Unintended forward travel (cm)'); a2.set_title('Body drift during pure yaw (ideal 0)', fontsize=10, color=INK, loc='left')
a2.set_ylim(-9, 1.5)
h, l = a1.get_legend_handles_labels(); fig.legend(h, l, fontsize=7.5, frameon=False, loc='lower center', ncol=3)
fig.tight_layout(rect=(0, .08, 1, 1)); fig.savefig(OUT / 'turn-envelope.png', dpi=200); plt.close(fig)
print('plots written')
