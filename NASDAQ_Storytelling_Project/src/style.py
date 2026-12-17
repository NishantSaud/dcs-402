"""One visual system for every chart: notebooks, dashboard and slides.

Colour decisions
----------------
* Categorical (sector) colours are Okabe-Ito hues in a fixed order, checked
  with a palette validator (lightness band, chroma floor and colour-vision-
  deficiency separation of adjacent pairs all pass). Orange and sky blue are
  below 3:1 contrast on white, so charts using them always carry direct
  labels, legends or a table view.
* A colour always means the same thing. Sector colours follow the sector,
  never its rank; small sectors share one grey "Other".
* Semantic roles (used outside sector charts):
    - the real market (QQQ) is near-black: the reference everything is judged against;
    - the survivor basket is blue;
    - the one thing the chart is about is vermillion; everything else is grey context.
* Gains and losses use a blue <-> vermillion diverging scale with a neutral
  grey midpoint, never red vs green.
"""
from __future__ import annotations

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from . import config

# --- Okabe-Ito base hues ----------------------------------------------------------
BLUE = "#0072B2"
ORANGE = "#E69F00"
GREEN = "#009E73"
VERMILLION = "#D55E00"
SKY = "#56B4E9"
PURPLE = "#CC79A7"

# --- Semantic roles --------------------------------------------------------------
INK = "#1A1A1A"            # primary text
INK_MUTED = "#5F5F5F"      # secondary text, axis labels
GRID = "#E6E6E6"           # hairline grid
CONTEXT = "#BDBDBD"        # de-emphasised data
SHADE = "#EEEEEE"          # background enclosure (e.g. bear-market bands)
SURFACE = "#FFFFFF"

MARKET = INK               # QQQ, the real NASDAQ-100
SURVIVORS = BLUE           # equal-weight basket of today's survivors
HIGHLIGHT = VERMILLION     # the focus of a chart
GAIN, LOSS = BLUE, VERMILLION

# --- Sector categorical scheme (validated order) -----------------------------------
SECTOR_ORDER = [
    "Technology", "Consumer Cyclical", "Healthcare", "Industrials",
    "Communication Services", "Consumer Defensive", "Other",
]
SECTOR_COLORS = dict(zip(SECTOR_ORDER, [BLUE, ORANGE, GREEN, VERMILLION, SKY, PURPLE, "#999999"]))

# --- Continuous scales -------------------------------------------------------------
DIVERGING = LinearSegmentedColormap.from_list("loss_gain", [LOSS, "#F2F2F2", GAIN])
SEQUENTIAL = LinearSegmentedColormap.from_list("blue_seq", ["#F2F7FB", "#9CC3E0", BLUE, "#003A5C"])


def apply_matplotlib_style() -> None:
    """Recessive axes, hairline solid grid, readable type, no chartjunk."""
    mpl.rcParams.update({
        "figure.dpi": 110,
        "savefig.dpi": 200,
        "savefig.bbox": "tight",
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "font.family": "sans-serif",
        "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
        "font.size": 10.5,
        "text.color": INK,
        "axes.labelcolor": INK_MUTED,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.titlepad": 24,           # leaves room for the subtitle line under the title
        "axes.edgecolor": CONTEXT,
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.7,
        "grid.linestyle": "-",
        "xtick.color": INK_MUTED,
        "ytick.color": INK_MUTED,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "lines.linewidth": 1.8,
        "lines.solid_capstyle": "round",
        "legend.frameon": False,
        "legend.fontsize": 9.5,
        "axes.prop_cycle": mpl.cycler(color=[BLUE, ORANGE, GREEN, VERMILLION, SKY, PURPLE]),
    })


def subtitle(ax, text: str) -> None:
    """A muted one-line subtitle directly under the axes title."""
    ax.text(0, 1.012, text, transform=ax.transAxes, fontsize=9.5, color=INK_MUTED, va="bottom")


def source_note(fig, text: str = "Source: course NASDAQ-100 dataset (2000-01-03 to 2026-02-18); QQQ from Yahoo Finance.") -> None:
    fig.text(0.0, -0.02, text, fontsize=8, color=INK_MUTED, ha="left", va="top", transform=fig.transFigure)


def save_fig(fig, name: str, folder: str = "eda") -> None:
    out = config.CHART_DIR / folder
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.png")


def shade_periods(ax, episodes, label: str | None = "QQQ bear market") -> None:
    """Grey bands for bear markets (enclosure: groups the crisis dates visually)."""
    for i, e in enumerate(episodes.itertuples()):
        ax.axvspan(e.peak_date, e.trough_date, color=SHADE, lw=0, zorder=0,
                   label=label if i == 0 else None)
