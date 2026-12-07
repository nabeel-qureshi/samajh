"""Simple, consistent charts rendered on this computer as PNG images."""
from __future__ import annotations

import base64
import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

INK = "#15202B"
SOFT = "#4B5563"
GRID = "#E9EDF0"
TEAL = "#0F766E"
AMBER = "#B45309"
PALETTE = ["#0F766E", "#B45309", "#1D4ED8", "#7C3AED", "#64748B", "#D9A62E", "#BE185D", "#15803D"]

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#AEB7BE",
    "axes.labelcolor": INK, "xtick.color": SOFT, "ytick.color": SOFT,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "bold",
    "axes.titlesize": 11, "axes.titlecolor": INK, "axes.grid": True, "grid.color": GRID,
    "axes.axisbelow": True, "figure.dpi": 110, "savefig.dpi": 150,
})


def fig(w=6.4, h=3.6):
    return plt.subplots(figsize=(w, h))


def to_chart(f, title: str, alt: str, note: str = "") -> dict:
    buf = io.BytesIO()
    f.tight_layout()
    f.savefig(buf, format="png", facecolor="white")
    plt.close(f)
    return {"title": title, "alt": alt, "note": note,
            "png": base64.b64encode(buf.getvalue()).decode("ascii")}


def short(label, n=22):
    s = str(label)
    return s if len(s) <= n else s[: n - 1] + "…"


def hbar(labels, values, title, xlabel="", colors=None, fmt="{:,.0f}", alt=""):
    n = len(labels)
    f, ax = fig(6.4, max(2.2, 0.42 * n + 0.9))
    y = np.arange(n)[::-1]
    ax.barh(y, values, color=colors or TEAL, height=0.62)
    ax.set_yticks(y, [short(l, 28) for l in labels])
    ax.set_xlabel(xlabel)
    ax.grid(axis="y", visible=False)
    vmax = max([abs(v) for v in values] + [1e-9])
    for yi, v in zip(y, values):
        ax.text(v + (vmax * 0.01 if v >= 0 else -vmax * 0.01), yi, fmt.format(v),
                va="center", ha="left" if v >= 0 else "right", fontsize=9, color=INK)
    if min(values) < 0:
        ax.axvline(0, color="#AEB7BE", lw=1)
    ax.margins(x=0.15)
    return to_chart(f, title, alt or title)


def date_axis(ax):
    """Readable dates on the x-axis (no overlapping labels)."""
    import matplotlib.dates as mdates
    loc = mdates.AutoDateLocator(minticks=4, maxticks=8)
    ax.xaxis.set_major_locator(loc)
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))


def money_axis(ax, axis="y"):
    """1,200 / 45k / 2.1M instead of scientific notation."""
    from matplotlib.ticker import FuncFormatter

    def f(v, _):
        a = abs(v)
        if a >= 1e9:
            return f"{v / 1e9:.1f}B"
        if a >= 1e6:
            return f"{v / 1e6:.1f}M"
        if a >= 1e4:
            return f"{v / 1e3:.0f}k"
        return f"{v:,.0f}" if a >= 10 else f"{v:,.2f}"
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(FuncFormatter(f))
