"""Four-panel SET Index breadth chart in the layout of the Bloomberg screen (price bars + 200-day MA, 4-week
highs/lows, 52-week highs/lows, % above 10/50/200-day MAs), from set_breadth_7.csv (Bloomberg rules).
`python make_chart.py [start YYYY-MM-DD]` -> SET_Breadth_chart.png. Default window: the last 14 months."""
import sys
from pathlib import Path

import logging

import matplotlib
matplotlib.use("Agg")
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)   # missing fallback fonts are fine
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection

HERE = Path(__file__).resolve().parent
OUT = HERE / "SET_Breadth_chart.png"
plt.rcParams.update({"font.family": ["Arial", "Liberation Sans", "DejaVu Sans"], "font.size": 9})

BLUE_MA = "#2A8BF2"
PANELS = [
    [("pct_new_4wk_low", "Percentage of Members With New 4 Week Lows", "#FF6A13", 1.3),
     ("pct_new_4wk_high", "Percentage of Members with New 4 Week Highs", "#4DA8F5", 1.3)],
    [("pct_new_52wk_high", "Percentage of Members with New 52 Week Highs", "#4B8A1C", 2.4),
     ("pct_new_52wk_low", "Percentage of Members With New 52 Week Lows", "#FF2D55", 1.0)],
    [("pct_above_sma10", "Percentage of Members with Px > 10 Day Moving Avg", "#000000", 1.0),
     ("pct_above_sma50", "Percentage of Members with Px > 50 Day Moving Avg", "#FFA200", 2.0),
     ("pct_above_sma200", "Percent of Members Above 200 Day Moving Average", "#8B3FB8", 2.4)],
]


def tags(ax, items, fmt):
    """Value boxes on the right edge, nudged apart so they don't overlap: items = [(value, color, text color)]."""
    lo, hi = ax.get_ylim()
    h_pt = ax.get_window_extent().height * 72 / ax.figure.dpi
    gap = (hi - lo) * 15 / h_pt            # one 15-pt box height in data units
    items = sorted(items, key=lambda t: t[0])
    ys = [v for v, _, _ in items]
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + gap)
    over = ys[-1] - (hi - gap / 2) if ys else 0
    if over > 0:
        ys = [y - over for y in ys]
    for (v, c, tc), y in zip(items, ys):
        ax.annotate(fmt(v), xy=(1, y), xycoords=("axes fraction", "data"), xytext=(4, 0), textcoords="offset points",
                    va="center", ha="left", color=tc, fontsize=8.5, fontweight="bold",
                    bbox=dict(boxstyle="square,pad=0.25", fc=c, ec=c), annotation_clip=False)


def legend_box(ax, rows):
    """Bloomberg-style legend: 'SET Index' title, then a colored square + name + last value per series."""
    lines = ["SET Index"] + [f"     {name}  {val}" for name, val, _ in rows]
    ax.annotate("\n".join(lines), xy=(0, 1), xycoords="axes fraction", xytext=(8, -5), textcoords="offset points",
                va="top", ha="left", fontsize=8.5, linespacing=1.35, zorder=5,
                bbox=dict(boxstyle="round,pad=0.4", fc="white", ec="#9A9A9A", alpha=0.95))
    for i, (_, _, color) in enumerate(rows):
        ax.annotate("■", xy=(0, 1), xycoords="axes fraction", xytext=(11, -5 - 11.5 * (i + 1)),
                    textcoords="offset points", va="top", ha="left", fontsize=9, color=color, zorder=6)


def main(start=None):
    b = pd.read_csv(HERE / "set_breadth_7.csv", parse_dates=["date"])
    end = b.date.iloc[-1]
    start = pd.Timestamp(start) if start else end - pd.DateOffset(months=14)
    d = b[b.date >= start].reset_index(drop=True)
    x = np.arange(len(d))

    fig = plt.figure(figsize=(12.8, 7.6), dpi=150)
    gs = fig.add_gridspec(4, 1, height_ratios=[3.0, 1.15, 1.2, 1.5], hspace=0.04,
                          left=0.012, right=0.925, top=0.985, bottom=0.075)
    axes = [fig.add_subplot(gs[i]) for i in range(4)]
    for ax in axes:
        ax.set_xlim(-1, len(d) + 2)
        ax.yaxis.tick_right()
        ax.tick_params(axis="y", length=3, labelsize=8.5)
        ax.tick_params(axis="x", length=0)
        ax.grid(axis="x", color="#D9D9D9", lw=0.6, ls=(0, (1, 2)))
        for sp in ("top", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color("#8C8C8C")
        ax.spines["right"].set_color("#8C8C8C")
    for ax in axes[:-1]:
        ax.tick_params(labelbottom=False)
    for ax in axes[1:]:
        ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(4, prune="upper"))

    # ---- price: OHLC bars + 200-day MA
    ax = axes[0]
    hl = [((i, lo), (i, hi)) for i, lo, hi in zip(x, d.set_low, d.set_high)]
    op = [((i - 0.35, o), (i, o)) for i, o in zip(x, d.set_open)]
    cl = [((i, c), (i + 0.35, c)) for i, c in zip(x, d["set_index"])]
    ax.add_collection(LineCollection(hl + op + cl, colors="black", linewidths=0.8))
    ax.plot(x, d.set_sma200, color=BLUE_MA, lw=1.6)
    lo, hi = d.set_low.min(), d.set_high.max()
    pad = (hi - lo) * 0.06
    ax.set_ylim(lo - pad, hi + pad * 2.2)
    last, ma = d["set_index"].iloc[-1], d.set_sma200.iloc[-1]
    ax.text(0.012, 0.965, "■", transform=ax.transAxes, va="top", fontsize=10)
    ax.text(0.028, 0.965, f"SET Index - Last Price  {last:,.2f}", transform=ax.transAxes, va="top", fontsize=9.5,
            bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#9A9A9A"))
    ax.text(0.012, 0.865, "▬", transform=ax.transAxes, va="top", fontsize=10, color=BLUE_MA)
    ax.text(0.028, 0.865, f"200-day moving average  {ma:,.2f}", transform=ax.transAxes, va="top", fontsize=9.5)
    tags(ax, [(ma, BLUE_MA, "black"), (last, "black", "white")], lambda v: f"{v:,.2f}")

    # ---- breadth panels
    for ax, series in zip(axes[1:], PANELS):
        top = 0
        for col, name, color, lw in series:
            ax.plot(x, d[col], color=color, lw=lw)
            top = max(top, d[col].max())
        ax.set_ylim(0, top * 1.12 if series[0][0] != "pct_above_sma10" else 100)
        legend_box(ax, [(n, f"{d[c].iloc[-1]:.2f}", col) for c, n, col, _ in series])
        tags(ax, [(d[c].iloc[-1], col, "white" if col in ("#000000", "#8B3FB8", "#4B8A1C", "#FF2D55") else "black")
                  for c, _, col, _ in series], lambda v: f"{v:.2f}")

    # ---- x axis: month names, year underneath
    month_start = d.date.dt.to_period("M").ne(d.date.dt.to_period("M").shift())
    pos = x[month_start.values]
    ax = axes[-1]
    ends = list(pos[1:]) + [len(d)]
    keep = [(p, e) for p, e in zip(pos, ends) if e - p >= 8]        # no label for a sliver of a month
    ax.set_xticks([(p + e - 1) / 2 for p, e in keep])               # label mid-month, as on Bloomberg
    ax.set_xticklabels([d.date[p].strftime("%b") for p, _ in keep])
    for a in axes:
        a.set_xticks(pos, minor=True)
        a.grid(axis="x", which="minor", color="#D9D9D9", lw=0.6, ls=(0, (1, 2)))
        a.grid(axis="x", which="major", visible=False)
    for yr in sorted(d.date.dt.year.unique()):
        idx = x[(d.date.dt.year == yr).values]
        ax.annotate(str(yr), xy=((idx[0] + idx[-1]) / 2, 0), xycoords=("data", "axes fraction"),
                    xytext=(0, -24), textcoords="offset points", ha="center", fontsize=9)
        if idx[0] > 0:
            ax.annotate("", xy=(idx[0], 0), xycoords=("data", "axes fraction"), xytext=(idx[0], -30),
                        textcoords=("data", "offset points"), arrowprops=dict(arrowstyle="-", color="#8C8C8C", lw=0.8))

    fig.text(0.012, 0.012, f"Source: TradingView daily bars, SET main-board common stocks; breadth calculated to "
             f"Bloomberg's rules. {d.date.iloc[0]:%d %b %Y} to {end:%d %b %Y}.", fontsize=7.5, color="#595959")
    fig.savefig(OUT, facecolor="white")
    print("wrote", OUT, len(d), "sessions")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
