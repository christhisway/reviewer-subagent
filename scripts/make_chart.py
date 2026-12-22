"""Draw docs/assets/results.png from results/trials.csv. Free: reads files only.

    uv run --no-project --with matplotlib python3 scripts/make_chart.py

Two panels with one axis each (never two scales on one axis): held-out success rate,
with the range across the 3 attempts, and median tokens per task against each budget's
cap. Colours are the first three categorical slots of the dataviz reference palette,
in fixed order (A blue, B orange, C aqua); every column is labelled with its value.
"""

from __future__ import annotations

import csv
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import PathPatch  # noqa: E402
from matplotlib.path import Path as MplPath  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "docs" / "assets" / "results.png"

SURFACE, INK, INK_2, MUTED = "#fcfcfb", "#0b0b0b", "#52514e", "#898781"
GRID, BASELINE = "#e1e0d9", "#c3c2b7"
SERIES = {"A": "#2a78d6", "B": "#eb6834", "C": "#1baf7a"}
NAMES = {"A": "A: no review", "B": "B: self-review", "C": "C: fresh reviewer"}
BUDGETS = {"200k": 200_000, "300k": 300_000}
DPI = 200
BAR_PX = 22  # CSS pixels, under the 24px cap; the figure is drawn at 2x (DPI 200)
RADIUS_PX = 4  # rounded data end


def load() -> list[dict[str, str]]:
    rows = csv.DictReader(open(REPO / "results" / "trials.csv"))
    return [r for r in rows if r["split"] == "held_out" and r["infra"] != "True"]


def summarise(trials: list[dict[str, str]]) -> dict[tuple[str, str], dict[str, float]]:
    out = {}
    for budget in BUDGETS:
        for c in SERIES:
            mine = [t for t in trials if t["budget"] == budget and t["condition"] == c]
            by_attempt: dict[str, list[bool]] = defaultdict(list)
            for t in mine:
                by_attempt[t["attempt"]].append(t["solved"] == "True")
            rates = [100 * sum(v) / len(v) for v in by_attempt.values()]
            out[(budget, c)] = {
                "rate": 100 * sum(t["solved"] == "True" for t in mine) / len(mine),
                "low": min(rates),
                "high": max(rates),
                "tokens": statistics.median(int(t["tokens"]) for t in mine),
            }
    return out


def px_to_data(ax: plt.Axes) -> tuple[float, float]:
    """Data units per CSS pixel along x and y for this axis."""
    box = ax.get_window_extent()
    scale = DPI / 100
    (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
    return (x1 - x0) / (box.width / scale), (y1 - y0) / (box.height / scale)


def column(ax: plt.Axes, x: float, height: float, colour: str) -> None:
    """A column grown from the baseline, square at the bottom and rounded at the data end."""
    per_px_x, per_px_y = px_to_data(ax)
    width = BAR_PX * per_px_x
    r_x, r_y = RADIUS_PX * per_px_x, min(RADIUS_PX * per_px_y, height / 2)
    left, right = x - width / 2, x + width / 2
    top = height
    verts = [
        (left, 0), (left, top - r_y), (left, top), (left + r_x, top),
        (right - r_x, top), (right, top), (right, top - r_y), (right, 0), (left, 0),
    ]  # fmt: skip
    codes = [
        MplPath.MOVETO, MplPath.LINETO, MplPath.CURVE3, MplPath.CURVE3,
        MplPath.LINETO, MplPath.CURVE3, MplPath.CURVE3, MplPath.LINETO, MplPath.CLOSEPOLY,
    ]  # fmt: skip
    ax.add_patch(PathPatch(MplPath(verts, codes), facecolor=colour, edgecolor="none", zorder=3))


def style(ax: plt.Axes, title: str, subtitle: str) -> None:
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(BASELINE)
    ax.spines["bottom"].set_linewidth(1)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8, linestyle="-", zorder=0)
    ax.tick_params(axis="y", colors=MUTED, length=0, labelsize=9)
    ax.tick_params(axis="x", colors=INK_2, length=0, labelsize=10, pad=6)
    ax.set_title(title, loc="left", fontsize=12, color=INK, fontweight="semibold", pad=20)
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9, color=INK_2, va="bottom")


def main() -> None:
    data = summarise(load())
    plt.rcParams["font.family"] = ["Helvetica Neue", "Arial", "DejaVu Sans"]
    fig, (left, right) = plt.subplots(1, 2, figsize=(9.6, 4.4), dpi=DPI, facecolor=SURFACE)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.78, bottom=0.12, wspace=0.28)

    group_gap, slot = 1.0, 0.22
    centres = {b: i * group_gap for i, b in enumerate(BUDGETS)}
    offsets = {c: (i - 1) * slot for i, c in enumerate(SERIES)}

    for ax in (left, right):
        ax.set_xlim(-0.55, group_gap + 0.55)
        ax.set_xticks(list(centres.values()), [f"{b} budget" for b in BUDGETS])

    # Left: success rate with the range across the 3 attempts.
    left.set_ylim(0, 50)
    left.set_yticks([0, 10, 20, 30, 40, 50], ["0%", "10%", "20%", "30%", "40%", "50%"])
    style(left, "Success rate", "Held-out, 20 tasks × 3 attempts; whisker = range across attempts")
    w = BAR_PX * px_to_data(left)[0]
    for (b, c), d in data.items():
        x = centres[b] + offsets[c]
        column(left, x, d["rate"], SERIES[c])
        left.vlines(x, d["low"], d["high"], color=INK_2, linewidth=1.2, zorder=4)
        left.hlines([d["low"], d["high"]], x - w * 0.22, x + w * 0.22, color=INK_2, linewidth=1.2, zorder=4)
        left.text(x, d["high"] + 1.2, f"{d['rate']:.0f}%", ha="center", va="bottom", fontsize=9, color=INK)

    # Right: median tokens per task against each budget's cap.
    right.set_ylim(0, 320_000)
    right.set_yticks([0, 100_000, 200_000, 300_000], ["0", "100K", "200K", "300K"])
    style(right, "Median tokens per task", "Author plus reviewer; line = that budget's cap")
    for (b, c), d in data.items():
        x = centres[b] + offsets[c]
        column(right, x, d["tokens"], SERIES[c])
        right.text(x, d["tokens"] + 5_000, f"{d['tokens'] / 1000:.0f}K", ha="center", va="bottom", fontsize=9, color=INK)
    for b, cap in BUDGETS.items():
        x0, x1 = centres[b] - slot * 1.75, centres[b] + slot * 1.75
        right.hlines(cap, x0, x1, color=INK_2, linewidth=1, zorder=5)
        right.text(x1, cap + 4_000, "cap", ha="right", va="bottom", fontsize=8, color=INK_2)

    # One legend for both panels: swatch beside text in ink colour.
    handles = [plt.Rectangle((0, 0), 1, 1, facecolor=SERIES[c], edgecolor="none") for c in SERIES]
    fig.legend(handles, [NAMES[c] for c in SERIES], loc="upper left", bbox_to_anchor=(0.07, 0.995),
               ncol=3, frameon=False, fontsize=10, labelcolor=INK, handlelength=1.0, handleheight=1.0,
               columnspacing=1.6)  # fmt: skip

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=DPI, facecolor=SURFACE)
    print(f"wrote {OUT}")
    for (b, c), d in sorted(data.items()):
        print(f"  {b} {c}: {d['rate']:.1f}% ({d['low']:.0f}-{d['high']:.0f}), {d['tokens']:,.0f} tokens")


if __name__ == "__main__":
    main()
