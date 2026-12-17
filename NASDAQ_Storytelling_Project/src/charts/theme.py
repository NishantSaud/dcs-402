"""Plotly theme and helpers shared by every interactive chart.

The palette and semantic roles come from :mod:`src.style` (the same constants
the matplotlib notebooks use), so a colour means the same thing in the
notebooks, the dashboard and the slides:

* near-black = the real market (QQQ), blue = today's survivors,
  vermillion = the one thing a chart is about, grey = context;
* sector colours are validated Okabe-Ito hues in a fixed order;
* gains/losses use blue <-> vermillion with a grey midpoint, never red/green.

Every figure function builds a *complete* figure (title, subtitle, source
note) so exported HTML/PNG files stand on their own. ``for_dashboard`` and
``for_slide`` strip what the surrounding page or slide already shows.
"""
from __future__ import annotations

import re

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio

from .. import style

FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"
SOURCE = "Source: course NASDAQ-100 dataset (3 Jan 2000 – 18 Feb 2026); QQQ from Yahoo Finance."
CATEGORICAL = [style.BLUE, style.ORANGE, style.GREEN, style.VERMILLION, style.SKY, style.PURPLE]
DIVERGING_SCALE = [[0.0, style.LOSS], [0.5, "#F2F2F2"], [1.0, style.GAIN]]
SEQUENTIAL_SCALE = [[0.0, "#F2F7FB"], [0.35, "#9CC3E0"], [0.7, style.BLUE], [1.0, "#003A5C"]]
TEMPLATE_NAME = "nasdaq_story"


def _axis(**kw) -> dict:
    base = dict(showgrid=True, gridcolor=style.GRID, gridwidth=1, zeroline=False, showline=False,
                ticks="", tickfont=dict(color=style.INK_MUTED, size=12),
                title=dict(font=dict(color=style.INK_MUTED, size=12), standoff=8),
                automargin=True)
    base.update(kw)
    return base


def register_template() -> None:
    """Register (once) and activate the project template."""
    if TEMPLATE_NAME not in pio.templates:
        pio.templates[TEMPLATE_NAME] = go.layout.Template(layout=go.Layout(
            font=dict(family=FONT, size=13, color=style.INK),
            paper_bgcolor=style.SURFACE, plot_bgcolor=style.SURFACE,
            colorway=CATEGORICAL,
            title=dict(x=0, xanchor="left", xref="paper", y=0.97, yanchor="top", yref="container",
                       font=dict(size=19, color=style.INK, weight=600),
                       subtitle=dict(font=dict(size=13, color=style.INK_MUTED))),
            xaxis=_axis(showgrid=False, showline=True, linecolor=style.CONTEXT, linewidth=1),
            yaxis=_axis(),
            legend=dict(orientation="h", x=0, xanchor="left", y=1.0, yanchor="bottom",
                        font=dict(size=12, color=style.INK), bgcolor="rgba(0,0,0,0)",
                        itemclick="toggleothers", itemdoubleclick="toggle"),
            hoverlabel=dict(bgcolor=style.SURFACE, bordercolor=style.CONTEXT,
                            font=dict(family=FONT, size=12, color=style.INK), align="left"),
            margin=dict(l=60, r=30, t=110, b=70),
            separators=".,",
            bargap=0.25,
            coloraxis=dict(colorbar=dict(outlinewidth=0, thickness=12, tickfont=dict(size=11, color=style.INK_MUTED))),
        ))
    pio.templates.default = TEMPLATE_NAME


register_template()


# --- Building blocks -------------------------------------------------------------------
_MINUS = re.compile(r"(?<![\w.])-(?=\d)")


def esc(text: str) -> str:
    """Make text safe and consistent for Plotly.

    * Two '$' signs in one string switch Plotly to LaTeX; an HTML entity keeps dollars literal.
    * A hyphen before a number becomes a true minus sign, matching Plotly's axis labels.
    """
    return _MINUS.sub("\u2212", text.replace("$", "&#36;")) if text else text


_SUFFIX = re.compile(r"(,?\s+(Inc\.?|Incorporated|Corporation|Corp\.?|Co\.|plc|PLC|Ltd\.?|Limited|N\.V\.|S\.A\.|Holdings,?)|,)$")


def short_name(company: str) -> str:
    """'Micron Technology, Inc.' -> 'Micron Technology' (for labels a general audience reads)."""
    name, prev = str(company).strip(), None
    while name != prev:
        prev, name = name, _SUFFIX.sub("", name).strip()
    return name.removeprefix("The ")


def new_figure(height: int = 480) -> go.Figure:
    return go.Figure(layout=dict(template=TEMPLATE_NAME, height=height))


SUBTITLE_CHARS = 165     # ~1,200 px at 13 px type; longer subtitles wrap onto a second line


def wrap(text: str, width: int) -> str:
    """Break plain text into <br>-separated lines of at most ``width`` characters (on spaces)."""
    if not text or len(text) <= width:
        return text
    lines, line = [], ""
    for word in text.split(" "):
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}" if line else word
    lines.append(line)
    return "<br>".join(lines)


def finish(fig: go.Figure, title: str, subtitle: str = "", source: str = SOURCE,
           legend: bool | None = None, source_shift: int = -42) -> go.Figure:
    """Title (the message), subtitle (what is plotted, units) and a source note.

    ``source_shift`` is the note's offset (px) below the plot area; charts with
    two-line tick labels need a larger one.
    """
    sub = wrap(esc(subtitle), SUBTITLE_CHARS)
    fig.update_layout(title=dict(text=esc(title), subtitle=dict(text=sub)))
    extra = sub.count("<br>")
    if extra:
        fig.update_layout(margin=dict(t=(fig.layout.margin.t or 110) + 18 * extra))
    if legend is not None:
        fig.update_layout(showlegend=legend)
    if source:
        fig.add_annotation(text=esc(source), name="source", xref="paper", yref="paper", x=0, y=0,
                           xanchor="left", yanchor="top", yshift=source_shift, showarrow=False, align="left",
                           font=dict(size=10.5, color=style.INK_MUTED))
    return fig


def label(fig: go.Figure, x, y, text: str, *, color: str | None = None, xanchor: str = "left",
          yanchor: str = "middle", xshift: int = 6, yshift: int = 0, bold: bool = False, size: int | None = None,
          row: int | None = None, col: int | None = None, **kw) -> go.Figure:
    """A direct label. Text stays in ink; an optional coloured dot carries identity."""
    t = f"<b>{esc(text)}</b>" if bold else esc(text)
    if color:
        t = f"<span style='color:{color}'>●</span> {t}"
    font = dict(color=style.INK, size=size) if size else dict(color=style.INK)
    fig.add_annotation(x=x, y=y, text=t, showarrow=False, xanchor=xanchor, yanchor=yanchor,
                       xshift=xshift, yshift=yshift, align="left", font=font, row=row, col=col, **kw)
    return fig


def callout(fig: go.Figure, x, y, text: str, *, ax: int = 0, ay: int = -40, xanchor: str = "center",
            row: int | None = None, col: int | None = None, **kw) -> go.Figure:
    """An annotation with a thin leader line pointing at (x, y)."""
    fig.add_annotation(x=x, y=y, text=esc(text), showarrow=True, arrowhead=0, arrowwidth=1, arrowcolor=style.INK_MUTED,
                       ax=ax, ay=ay, xanchor=xanchor, align="left", font=dict(color=style.INK, size=12),
                       bgcolor="rgba(255,255,255,0.85)", row=row, col=col, **kw)
    return fig


def shade(fig: go.Figure, x0, x1, text: str | None = None, *, row: int | None = None, col: int | None = None) -> go.Figure:
    """Grey enclosure band (Gestalt common region) for a period such as a bear market."""
    kw = dict(row=row, col=col) if row else {}
    fig.add_vrect(x0=x0, x1=x1, fillcolor=style.SHADE, line_width=0, layer="below", **kw)
    if text:
        fig.add_annotation(x=x0, y=1, yref="paper" if not row else None, text=text, showarrow=False,
                           xanchor="left", yanchor="top", xshift=4, yshift=-2,
                           font=dict(size=11, color=style.INK_MUTED), align="left")
    return fig


# Secondary encoding for sector scatter plots: purple/green are only 7.6 Delta-E apart for
# deuteranopes (validator "6-8 floor band"), so markers also differ in shape.
SECTOR_SYMBOLS = {"Technology": "circle", "Consumer Cyclical": "square", "Healthcare": "diamond",
                  "Industrials": "triangle-up", "Communication Services": "triangle-down",
                  "Consumer Defensive": "pentagon", "Other": "circle-open"}


def log_ticks(lo: float, hi: float, prefix: str = "$") -> dict:
    """Readable 1-2-5 tick values for a log axis (Plotly's default minor labels '2, 5' lack units)."""
    lo, hi = max(lo, 1e-6), max(hi, lo * 1.01)
    for mults in ((1, 2, 5), (1, 3), (1,)):
        vals = [m * 10.0 ** e for e in range(-4, 7) for m in mults if lo / 1.15 <= m * 10.0 ** e <= hi * 1.15]
        if len(vals) <= 9:
            break
    text = [f"{prefix}{v:,.0f}" if v >= 1 else f"{prefix}{v:g}" for v in vals]
    return dict(tickvals=vals, ticktext=text)


def end_labels(fig: go.Figure, items: list[tuple], *, log: bool = False, gap: float = 0.05, size: int = 11) -> go.Figure:
    """Direct labels at line ends, nudged apart vertically so none overlap.

    ``items`` = [(x, y, text, color), ...]. ``gap`` is the minimum spacing as a
    share of the plotted y-range. A coloured dot carries identity; text stays in ink.
    """
    if not items:
        return fig
    tf = (lambda v: np.log10(v)) if log else (lambda v: v)
    ys = [np.asarray(t.y, dtype=float) for t in fig.data if t.y is not None and len(t.y)]
    allv = np.concatenate([y[np.isfinite(y) & ((y > 0) if log else True)] for y in ys])
    span = (tf(allv.max()) - tf(allv.min())) or 1.0
    pos = np.array([tf(y) for _, y, _, _ in items], dtype=float)
    order = np.argsort(pos)
    adj = pos.copy()
    for k in range(1, len(order)):
        a, b = order[k - 1], order[k]
        adj[b] = max(adj[b], adj[a] + gap * span)
    shift = max(0.0, adj.max() - max(pos.max(), tf(allv.max())))        # keep the top label inside the plot
    adj -= min(shift, (adj - pos).min() if len(adj) else 0) if shift else 0
    for (x, _, text, color), y in zip(items, adj):
        label(fig, x, y, text, color=color, size=size)
    return fig


# Per-stock colours skip vermillion: it already means "loss" (drawdowns) and "the point of the chart".
TICKER_PALETTE = [style.BLUE, style.ORANGE, style.GREEN, style.SKY, style.PURPLE]


def ticker_colors(tickers: list[str], fixed: dict[str, str] | None = None) -> dict[str, str]:
    """Stable colour per selected ticker: the fixed categorical order, assigned by selection order.

    Only five hues are available (vermillion is reserved), so extra tickers are
    grey; the dashboard limits comparisons to five stocks.
    """
    out = dict(fixed or {})
    free = [c for c in TICKER_PALETTE if c not in out.values()]
    for t in tickers:
        if t not in out:
            out[t] = free.pop(0) if free else style.CONTEXT
    return out


# --- Re-targeting a complete figure ------------------------------------------------------
def _strip_source(fig: go.Figure) -> None:
    fig.layout.annotations = [a for a in fig.layout.annotations if a.name != "source"]


def for_dashboard(fig: go.Figure, keep_title: bool = False) -> go.Figure:
    """Inside a dashboard card the card header shows the message and the footer the source."""
    fig = go.Figure(fig)
    _strip_source(fig)
    if not keep_title:
        fig.update_layout(title=dict(text="", subtitle=dict(text="")))
    m = fig.layout.margin                       # keep room a chart reserved for end-of-line labels
    fig.update_layout(margin=dict(t=40 if fig.layout.showlegend is not False else 20, b=40,
                                  l=max(m.l or 0, 55), r=max(m.r or 0, 25)), height=None, autosize=True)
    return fig


def for_slide(fig: go.Figure, width: int = 1280, height: int = 560, font_scale: float = 1.3) -> go.Figure:
    """Slides carry the assertion title and source themselves; enlarge type for the back row."""
    fig = go.Figure(fig)
    _strip_source(fig)
    base = fig.layout.font.size or 13
    fig.update_layout(title=dict(text="", subtitle=dict(text="")), width=width, height=height,
                      font=dict(size=round(base * font_scale)),
                      margin=dict(t=50 if fig.layout.showlegend is not False else 20, b=40))
    for a in fig.layout.annotations:
        if a.font and a.font.size:
            a.font.size = round(a.font.size * font_scale)
    for t in fig.data:                                   # value labels printed on bars
        tf = getattr(t, "textfont", None)
        if tf is not None and tf.size:
            tf.size = round(tf.size * font_scale)
    fig.update_xaxes(tickfont_size=round(12 * font_scale), title_font_size=round(12 * font_scale))
    fig.update_yaxes(tickfont_size=round(12 * font_scale), title_font_size=round(12 * font_scale))
    fig.update_layout(legend_font_size=round(12 * font_scale))
    return fig


def money(v: float) -> str:
    """$7.57, $46, $315, $2,090: three significant figures above $100 (prices are rounded to cents,
    so a multiple like NVDA's ~2,090x is only accurate to a few percent)."""
    if v >= 100:
        from math import floor, log10
        v = round(v, -int(floor(log10(v))) + 2)
        return f"${v:,.0f}"
    return f"${v:,.0f}" if v >= 10 else f"${v:,.2f}"
