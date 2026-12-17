"""Build the storytelling deck: presentation/Hindsight_Is_20.pptx and presentation/speaker_notes.md.

Run from the project root:
    .venv/bin/python -m presentation.build_deck

Every number on the slides comes from ``src.story.story_numbers()`` or from the
same Plotly story figures the dashboard shows, so the slides and the dashboard
cannot disagree. Charts are native PowerPoint charts: editable, sharp at any size,
and readable by screen readers through their alt text.
"""
from __future__ import annotations

import re
import sys
import uuid
from pathlib import Path

import numpy as np
import pandas as pd
from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import (XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE,
                             XL_TICK_LABEL_POSITION, XL_TICK_MARK)
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import analysis as A  # noqa: E402
from src.charts.story import STORY_FIGURES  # noqa: E402
from src.charts.theme import money, short_name  # noqa: E402
from src.data_loader import load_processed  # noqa: E402
from src.story import CENTRAL_QUESTION, CLOSING_LINE, STORY_SUBTITLE, STORY_TITLE, story_numbers  # noqa: E402

OUT = ROOT / "presentation" / "Hindsight_Is_20.pptx"
NOTES_MD = ROOT / "presentation" / "speaker_notes.md"

# --- Visual system (same roles as src/style.py and the dashboard) ------------------------------------
INK, MUTED, CONTEXT, GRID, SOFT = "1A1A1A", "5F5F5F", "BDBDBD", "E6E6E6", "F4F4F4"
BLUE, VERMILLION, SKY, WHITE = "0072B2", "D55E00", "56B4E9", "FFFFFF"
VERMILLION_TINT = "F5D7BF"          # vermillion at 25% on white: the "underwater" fill
ON_DARK_MUTED = "C8C8C8"            # secondary text on the near-black slides (contrast 10:1)
FONT = "Arial"                      # ships with Office and Keynote; renders true-to-width everywhere
SOURCE = "Source: course NASDAQ-100 dataset (3 Jan 2000 – 18 Feb 2026); QQQ from Yahoo Finance."

W, H, M = 13.333, 7.5, 0.6          # 16:9 slide, 0.6" side margins
CONTENT_W = W - 2 * M
EYEBROW_Y, TITLE_Y, SUB_Y, BODY_Y, BODY_BOTTOM, FOOT_Y = 0.45, 0.8, 1.55, 2.2, 6.75, 6.95
MINUS = "−"


def rgb(hex_: str) -> RGBColor:
    return RGBColor.from_string(hex_)


def signed(v: float, digits: int = 0, unit: str = "%") -> str:
    """+14% / −38%: true minus sign, as in the charts."""
    s = f"{v:+.{digits}f}{unit}"
    return s.replace("-", MINUS)


def key(d: dict, k):
    """story_numbers() uses int keys in memory and str keys in JSON; accept both."""
    for cand in (k, str(k), int(k) if str(k).lstrip("-").isdigit() else None):
        if cand in d:
            return d[cand]
    raise KeyError(k)


# --- Theme, layout and structure -------------------------------------------------------------------
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
THEME_COLORS = {"dk1": INK, "lt1": WHITE, "dk2": MUTED, "lt2": SOFT, "accent1": BLUE, "accent2": VERMILLION,
                "accent3": "009E73", "accent4": "E69F00", "accent5": SKY, "accent6": "CC79A7",
                "hlink": BLUE, "folHlink": "7A3E9D"}


def apply_theme(prs: Presentation) -> None:
    """Write the palette and Arial into the deck's theme, so new slides and charts added in
    PowerPoint pick up the same colours and font."""
    part = prs.slide_master.part.part_related_by(RT.THEME)
    root = etree.fromstring(part.blob)
    ns = {"a": A_NS}
    root.set("name", "Hindsight Is 20%")
    scheme = root.find(".//a:clrScheme", ns)
    scheme.set("name", "Hindsight Is 20%")
    for name, hex_ in THEME_COLORS.items():
        slot = scheme.find(f"a:{name}", ns)
        for child in list(slot):
            slot.remove(child)
        etree.SubElement(slot, f"{{{A_NS}}}srgbClr", val=hex_)
    fonts = root.find(".//a:fontScheme", ns)
    fonts.set("name", "Arial")
    for which in ("majorFont", "minorFont"):
        fonts.find(f"a:{which}/a:latin", ns).set("typeface", FONT)
    part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def setup_layout(prs: Presentation):
    """16:9, and one 'Title Only' layout whose title placeholder carries the deck's title style."""
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    master = prs.slide_master
    lvl1 = master.element.find(qn("p:txStyles")).find(qn("p:titleStyle")).find(qn("a:lvl1pPr"))
    lvl1.set("algn", "l")
    rpr = lvl1.find(qn("a:defRPr"))
    rpr.set("sz", "3600")
    rpr.set("b", "1")
    layout = next(l for l in prs.slide_layouts if l.name == "Title Only")
    for shape in list(master.placeholders) + list(layout.placeholders):
        if shape.placeholder_format.type == 1:                     # TITLE
            shape.left, shape.top, shape.width, shape.height = Inches(M), Inches(TITLE_Y), Inches(CONTENT_W), Inches(0.75)
            tf = shape.text_frame
            tf.vertical_anchor = MSO_ANCHOR.TOP
            tf.word_wrap = True
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0   # align with eyebrow and subtitle
    return layout


def add_sections(prs: Presentation, sections: list[tuple[str, list[int]]]) -> None:
    """PowerPoint sections (Opening, The four layers, ...), so the deck is easy to navigate and reorder."""
    p14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
    ids = [s.get("id") for s in prs.slides._sldIdLst]
    pres = prs.part._element
    ext_lst = pres.find(qn("p:extLst"))
    if ext_lst is None:
        ext_lst = etree.SubElement(pres, qn("p:extLst"))           # extLst is always the last child
    ext = etree.SubElement(ext_lst, qn("p:ext"), uri="{521415D9-36F7-43E2-AB2F-B90AF26B5E84}")
    lst = etree.SubElement(ext, f"{{{p14}}}sectionLst", nsmap={"p14": p14})
    for name, slides in sections:
        sec = etree.SubElement(lst, f"{{{p14}}}section", name=name, id="{" + str(uuid.uuid4()).upper() + "}")
        sld_lst = etree.SubElement(sec, f"{{{p14}}}sldIdLst")
        for i in slides:
            etree.SubElement(sld_lst, f"{{{p14}}}sldId", id=ids[i])


# --- Text and shape helpers --------------------------------------------------------------------------
def _style_run(run, size=None, color=None, bold=None, italic=None, spacing=None):
    f = run.font
    f.name = FONT
    if size is not None:
        f.size = Pt(size)
    if color is not None:
        f.color.rgb = rgb(color)
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic
    if spacing is not None:
        run._r.get_or_add_rPr().set("spc", str(spacing))


def text(slide, x, y, w, h, paragraphs, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, space_after=0, line_spacing=None, name=None):
    """A text box. `paragraphs` is a string, or a list whose items are strings or lists of
    (text, {size, color, bold, italic}) runs."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    paras = [paragraphs] if isinstance(paragraphs, str) else paragraphs
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if space_after:
            p.space_after = Pt(space_after)
        if line_spacing:
            p.line_spacing = line_spacing
        runs = [(para, {})] if isinstance(para, str) else para
        for t, opts in runs:
            r = p.add_run()
            r.text = t
            _style_run(r, size=opts.get("size", size), color=opts.get("color", color),
                       bold=opts.get("bold", bold), italic=opts.get("italic", False))
    return box


def shape(slide, kind, x, y, w, h, fill=None, line=None, name=None):
    sp = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    sp.shadow.inherit = False                                      # no theme shadow
    if fill:
        sp.fill.solid()
        sp.fill.fore_color.rgb = rgb(fill)
    else:
        sp.fill.background()
    if line:
        sp.line.color.rgb = rgb(line)
        sp.line.width = Pt(1)
    else:
        sp.line.fill.background()
    if name:
        sp.name = name
    return sp


def badge(slide, x, y, label, d=0.34, fill=INK, color=WHITE, size=13, name=None):
    """The deck's motif: a numbered circle, as on the dashboard's story beats."""
    c = shape(slide, MSO_SHAPE.OVAL, x, y, d, d, fill=fill, name=name or f"Badge {label}")
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    _style_run(r, size=size, color=color, bold=True)
    return c


def eyebrow(slide, label, num=None, dark=False):
    color = ON_DARK_MUTED if dark else MUTED
    x = M
    if num is not None:
        badge(slide, M, EYEBROW_Y - 0.03, num, d=0.3, size=12)
        x = M + 0.42
    box = text(slide, x, EYEBROW_Y, 8, 0.3, label.upper(), size=12, color=color, bold=True, name="Eyebrow")
    _style_run(box.text_frame.paragraphs[0].runs[0], spacing=120)


def set_title(slide, title, dark=False, size=None):
    t = slide.shapes.title
    t.text_frame.text = title
    for r in t.text_frame.paragraphs[0].runs:
        r.font.name = FONT
        if dark:
            r.font.color.rgb = rgb(WHITE)
        if size:
            r.font.size = Pt(size)
    return t


def footer(slide, n, dark=False, source=True):
    color = ON_DARK_MUTED if dark else MUTED
    if source:
        text(slide, M, FOOT_Y, 10.5, 0.3, SOURCE, size=10, color=color, name="Source")
    box = text(slide, W - M - 0.8, FOOT_Y, 0.8, 0.3, "", size=10, color=color, align=PP_ALIGN.RIGHT, name="Slide number")
    p = box.text_frame.paragraphs[0]
    fld = etree.SubElement(p._p, qn("a:fld"), id="{" + str(uuid.uuid4()).upper() + "}", type="slidenum")
    rpr = etree.SubElement(fld, qn("a:rPr"), lang="en-GB", sz="1000")
    fill = etree.SubElement(rpr, qn("a:solidFill"))
    etree.SubElement(fill, qn("a:srgbClr"), val=color)
    etree.SubElement(rpr, qn("a:latin"), typeface=FONT)
    etree.SubElement(fld, qn("a:t")).text = str(n)


def stat(slide, x, y, w, number, label, color=INK, num_size=40, label_size=14, name=None):
    """A large number with a short plain-language label under it."""
    num_h = num_size * 1.17 / 72
    text(slide, x, y, w, num_h, number, size=num_size, color=color, bold=True, name=name or f"Stat {number}")
    text(slide, x, y + num_h + 0.05, w, 0.5, label, size=label_size, color=INK, name=f"Stat label: {label[:24]}")


def alt_text(shape_, description: str) -> None:
    shape_._element.xpath("./*[1]/p:cNvPr")[0].set("descr", description)


def pval(v: float) -> str:
    """p < 0.001 / p = 0.008 / p = 0.016 / p = 0.37: three decimals below 0.05, two above."""
    return "p < 0.001" if v < 0.001 else f"p = {v:.3f}" if v < 0.05 else f"p = {v:.2f}"


def notes(slide, paragraphs: list[str]) -> None:
    slide.notes_slide.notes_text_frame.text = "\n".join(p for p in paragraphs if p)


# --- Chart helpers -------------------------------------------------------------------------------------
def _chart(slide, kind, data, x, y, w, h, alt, name):
    gf = slide.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), data)
    gf.name = name
    alt_text(gf, alt)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = False
    ch.font.name = FONT
    ch.font.size = Pt(12)
    ch.font.color.rgb = rgb(MUTED)
    return ch


def style_axis(axis, fmt=None, labels=True, grid=False, line=False, label_color=MUTED, size=12):
    axis.major_tick_mark = XL_TICK_MARK.NONE
    axis.minor_tick_mark = XL_TICK_MARK.NONE
    axis.has_major_gridlines = grid
    if grid:
        gl = axis.major_gridlines.format.line
        gl.color.rgb = rgb(GRID)
        gl.width = Pt(0.75)
    if line:
        axis.format.line.color.rgb = rgb(CONTEXT)
        axis.format.line.width = Pt(1)
    else:
        axis.format.line.fill.background()
    tl = axis.tick_labels
    tl.font.size = Pt(size)
    tl.font.name = FONT
    tl.font.color.rgb = rgb(label_color)
    if fmt:
        tl.number_format = fmt
        tl.number_format_is_linked = False
    if not labels:
        axis.tick_label_position = XL_TICK_LABEL_POSITION.NONE


def axis_title(axis, title, size=12):
    axis.has_title = True
    tf = axis.axis_title.text_frame
    tf.text = title
    for r in tf.paragraphs[0].runs:
        _style_run(r, size=size, color=MUTED, bold=False)


def log_axis(axis) -> None:
    """python-pptx has no log-scale switch; add <c:logBase> as the first child of <c:scaling>."""
    scaling = axis._element.find(qn("c:scaling"))
    lb = etree.Element(qn("c:logBase"), val="10")
    scaling.insert(0, lb)


def point_label(series, idx, runs, position, size=12):
    """A direct label on one data point, e.g. the end of a line."""
    dl = series.points[idx].data_label
    dl.has_text_frame = True
    tf = dl.text_frame
    paras = runs if isinstance(runs[0], list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        for t, opts in para:
            r = p.add_run()
            r.text = t
            _style_run(r, size=opts.get("size", size), color=opts.get("color", INK), bold=opts.get("bold", False))
    dl.position = position


def line_series(series, color, width=2.25, dash=False, markers=False, marker_size=7, marker_color=None):
    series.smooth = False
    ln = series.format.line
    if color:
        ln.color.rgb = rgb(color)
        ln.width = Pt(width)
        if dash:
            ln.dash_style = 4                                  # MSO_LINE_DASH_STYLE.DASH
    else:
        ln.fill.background()
    if markers:
        series.marker.style = XL_MARKER_STYLE.CIRCLE
        series.marker.size = marker_size
        series.marker.format.fill.solid()
        series.marker.format.fill.fore_color.rgb = rgb(marker_color or color)
        series.marker.format.line.color.rgb = rgb(WHITE)
        series.marker.format.line.width = Pt(0.75)
    else:
        series.marker.style = XL_MARKER_STYLE.NONE


def bar_series(series, color):
    series.invert_if_negative = False
    series.format.fill.solid()
    series.format.fill.fore_color.rgb = rgb(color)
    series.format.line.fill.background()


def series_labels(series, fmt, color=INK, size=12, bold=True, position=XL_LABEL_POSITION.OUTSIDE_END):
    dls = series.data_labels
    dls.show_value = True
    dls.number_format = fmt
    dls.number_format_is_linked = False
    dls.position = position
    dls.font.size = Pt(size)
    dls.font.name = FONT
    dls.font.bold = bold
    dls.font.color.rgb = rgb(color)


def category_skip(axis, label_skip=1, mark_skip=1) -> None:
    """Show every category label we gave (blank ones stay blank) instead of PowerPoint's auto-skip."""
    el = axis._element
    for tag in ("c:tickLblSkip", "c:tickMarkSkip"):
        old = el.find(qn(tag))
        if old is not None:
            el.remove(old)
    anchor = el.find(qn("c:noMultiLvlLbl"))
    for tag, val in (("c:tickLblSkip", label_skip), ("c:tickMarkSkip", mark_skip)):
        node = etree.Element(qn(tag), val=str(val))
        if anchor is not None:
            anchor.addprevious(node)
        else:
            el.append(node)


# --- Data, read from the same figures the dashboard and exported charts use -------------------------------
def decimal_year(ts: pd.Timestamp) -> float:
    days = 366 if ts.is_leap_year else 365
    return ts.year + (ts.day_of_year - 1) / days


def monthly(series: pd.Series, keep=()) -> pd.Series:
    """Last trading day of each month, plus the first/last day and any dates we label."""
    s = series.dropna()
    last = s.groupby(s.index.to_period("M")).tail(1)
    idx = last.index.union(pd.DatetimeIndex([s.index[0], s.index[-1], *keep]))
    return s.loc[idx]


def load_inputs() -> dict:
    figs = {name: fn() for name, (fn, _slide, _beat) in STORY_FIGURES.items()
            if name in {"s01_growth_of_a_dollar", "s02_dotcom_years", "s04_wealth_concentration", "s05_underwater",
                        "s08_crash_correlation", "s09_distance_from_peak", "s10_index_vs_typical_stock"}}
    summary = load_processed("stock_summary").set_index("Ticker")
    periods = load_processed("period_returns")
    market = load_processed("market_daily")
    tests = {
        "risk_return": A.risk_return_test(summary.reset_index()),
        "sectors": A.sector_comparison(summary.reset_index()).attrs,
        "month_p": A.calendar_effects(market, periods)["month_kruskal_p"],
    }
    return {"N": story_numbers(), "figs": figs, "summary": summary, "tests": tests}


def _series(trace) -> pd.Series:
    return pd.Series(np.asarray(trace.y, dtype=float), index=pd.to_datetime(trace.x))


# --- Slides ------------------------------------------------------------------------------------------
def growth_chart(slide, fig, N, x, y, w, h, dark=False):
    """Growth of $1 (log scale): survivors vs the real index, with direct labels."""
    sv = N["survivorship"]
    qqq, surv = _series(fig.data[0]), _series(fig.data[1])
    trough = qqq[:"2005"].idxmin()
    recovery = pd.Timestamp(sv["qqq_recovery_date"])
    q_m = monthly(qqq, keep=(trough, recovery))
    s_m = monthly(surv)
    data = XyChartData()
    sq = data.add_series("QQQ (the real NASDAQ-100)")
    for d, v in q_m.items():
        sq.add_data_point(round(decimal_year(d), 4), round(float(v), 4))
    ss = data.add_series("Today's 98 stocks (equal-weight)")
    for d, v in s_m.items():
        ss.add_data_point(round(decimal_year(d), 4), round(float(v), 4))
    alt = (f"Line chart, log scale: $1 invested on 3 Jan 2000 grew to ${N['hook']['survivors_final_value']:.0f} in today's "
           f"98 stocks but to ${N['hook']['qqq_final_value']:.2f} in QQQ, the real index, which fell "
           f"{abs(sv['qqq_fall_from_2000_peak']):.0f}% by Oct 2002 and regained its 2000 peak only in Feb 2015.")
    ch = _chart(slide, XL_CHART_TYPE.XY_SCATTER_LINES_NO_MARKERS, data, x, y, w, h, alt,
                "Chart: growth of $1" + (" (title slide)" if dark else ""))
    q_color, s_color = (WHITE, SKY) if dark else (INK, BLUE)
    label_color = ON_DARK_MUTED if dark else MUTED
    s_qqq, s_surv = ch.series[0], ch.series[1]
    line_series(s_qqq, q_color, 2.25)
    line_series(s_surv, s_color, 2.75 if dark else 2.25)
    xa, ya = ch.category_axis, ch.value_axis
    xa.minimum_scale, xa.maximum_scale, xa.major_unit = 2000, 2026.5, 5
    style_axis(xa, fmt="0", labels=not dark, line=not dark, label_color=label_color)
    ya.minimum_scale, ya.maximum_scale, ya.major_unit = 0.1, 400, 10
    log_axis(ya)
    style_axis(ya, fmt='"$"General', labels=not dark, grid=not dark, label_color=label_color)
    if not dark:
        axis_title(ya, "Value of $1 (log scale)")
    n_q, n_s = len(q_m) - 1, len(s_m) - 1
    point_label(s_surv, n_s, [(f"${N['hook']['survivors_final_value']:.0f} ", {"bold": True, "color": s_color}),
                              ("today's survivors", {"color": s_color})], XL_LABEL_POSITION.ABOVE)
    point_label(s_qqq, n_q, [(f"${N['hook']['qqq_final_value']:.2f} ", {"bold": True, "color": q_color}),
                             ("the real index", {"color": q_color})], XL_LABEL_POSITION.BELOW)
    if not dark:
        i_tr = list(q_m.index).index(trough)
        i_rec = list(q_m.index).index(recovery)
        point_label(s_qqq, i_tr, [(f"{MINUS}{abs(sv['qqq_fall_from_2000_peak']):.0f}% ", {"bold": True, "color": VERMILLION}),
                                  (f"by {trough:%b %Y}", {"color": INK})], XL_LABEL_POSITION.BELOW)
        point_label(s_qqq, i_rec, [[("Back to its 2000 peak only in", {"color": INK})],
                                   [(f"{recovery:%b %Y}, {sv['qqq_years_to_regain_2000_peak']} years later", {"color": INK})]],
                    XL_LABEL_POSITION.ABOVE)
    return ch


def slide_1_title(prs, layout, I):
    N = I["N"]
    s = prs.slides.add_slide(layout)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(INK)
    t = set_title(s, STORY_TITLE, dark=True, size=60)
    t.left, t.top, t.width, t.height = Inches(M), Inches(0.95), Inches(CONTENT_W), Inches(1.05)
    text(s, M, 2.05, CONTENT_W, 0.45, STORY_SUBTITLE, size=22, color=ON_DARK_MUTED, name="Subtitle")
    growth_chart(s, I["figs"]["s01_growth_of_a_dollar"], N, M - 0.1, 2.85, CONTENT_W + 0.2, 3.55, dark=True)
    text(s, M, 6.6, CONTENT_W, 0.35,
         f"NASDAQ-100 daily prices, 3 Jan 2000 – 18 Feb 2026  ·  {N['meta']['n_tickers_analysis']} stocks and the QQQ index fund",
         size=14, color=ON_DARK_MUTED, name="Data range")
    notes(s, [
        "(About 30 seconds.)",
        "Hello everyone. This talk is about one number, 20%, and why it is an illusion.",
        "I analysed 26 years of daily prices for the companies in the NASDAQ-100, the index of the 100 largest "
        "non-financial companies on the Nasdaq stock exchange, from January 2000 to February 2026. You don't need a "
        "finance background: whenever I use a market term, I'll explain it in plain words.",
        "The two lines on this slide are the whole story in miniature. The light-blue line is what today's companies "
        "did; the white line is what people who bought the index actually got. The next fifteen minutes explain the gap "
        "between them.",
    ])
    return s


def slide_2_puzzle(prs, layout, I, n):
    N = I["N"]
    h = N["hook"]
    s = prs.slides.add_slide(layout)
    eyebrow(s, "The puzzle")
    set_title(s, "Two answers to the same question")
    text(s, M, SUB_Y, CONTENT_W, 0.45,
         "$1 invested in the NASDAQ-100 on 3 January 2000, dividends reinvested, valued on 18 February 2026",
         size=16, color=MUTED, name="Subtitle")
    col_w, gap = 5.9, 0.33
    for i, (num, color, who, rate) in enumerate([
        (f"${h['survivors_final_value']:.0f}", BLUE, [("Today's companies", {"bold": True}),
                                                      (": the 98 stocks in the index now, traced back to 2000", {})],
         f"{h['survivors_cagr']}% a year"),
        (f"${h['qqq_final_value']:.2f}", INK, [("The index people could actually buy", {"bold": True}),
                                               (": QQQ, the fund that tracks the NASDAQ-100", {})],
         f"{h['qqq_cagr']}% a year"),
    ]):
        x = M + i * (col_w + gap)
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, BODY_Y, col_w, 2.85, fill=SOFT, name=f"Card {i + 1}").adjustments[0] = 0.06
        text(s, x + 0.4, BODY_Y + 0.2, col_w - 0.8, 1.32, num, size=80, color=color, bold=True, name=f"Hero number {i + 1}")
        text(s, x + 0.4, BODY_Y + 1.55, col_w - 0.8, 0.55, [who], size=16, name=f"Hero label {i + 1}")
        text(s, x + 0.4, BODY_Y + 2.2, col_w - 0.8, 0.4, rate, size=18, color=color, bold=True, name=f"Hero rate {i + 1}")
    text(s, M, 5.3, CONTENT_W, 0.3, "THE QUESTION", size=12, color=MUTED, bold=True, name="Question label")
    text(s, M, 5.62, CONTENT_W, 1.0, CENTRAL_QUESTION, size=24, bold=True, line_spacing=1.05, name="Central question")
    footer(s, n)
    notes(s, [
        "(About 1.5 minutes.)",
        "Imagine you put one dollar into the NASDAQ-100 on the first trading day of 2000.",
        f"If you check that today with the companies that are in the index now, your dollar became "
        f"{h['survivors_final_value']:.0f} dollars. That is {h['survivors_cagr']}% a year, for 26 years.",
        f"But if you had actually bought the index as it existed back then, through QQQ, the fund that tracks it, "
        f"your dollar became {h['qqq_final_value']:.2f} dollars: {h['qqq_cagr']}% a year. Same index name, same 26 years, "
        f"and about {h['money_ratio']:.0f} times less money.",
        "So the question for this talk is on the slide: why did the index that investors actually owned grow only 8% a "
        "year, when today's companies grew 20%? The short answer is hindsight. I'll show it in four layers.",
    ])
    return s


def slide_3_data(prs, layout, I, n):
    N = I["N"]
    m = N["meta"]
    s = prs.slides.add_slide(layout)
    eyebrow(s, "The data")
    set_title(s, "26 years of daily prices, 98 companies")
    text(s, M, SUB_Y, CONTENT_W, 0.45, "What went into the analysis, and the one catch that shapes the whole story",
         size=16, color=MUTED, name="Subtitle")
    steps = [
        (f"{m['n_rows_raw']:,}", "rows in the course file", f"one per company per trading day: {m['n_tickers_raw']} companies, "
                                                             f"{m['n_trading_days']:,} trading days"),
        (f"{m['n_tickers_analysis']}", "stocks analysed", "AZN dropped (price stale for years), GOOG dropped (same company as GOOGL)"),
        ("QQQ", "the benchmark", "the fund that tracks the real NASDAQ-100: what investors could actually buy"),
        ("$1", "price rule", "prices are rounded to the cent, so daily moves are ignored while a share cost under $1"),
    ]
    box_w, gap = 2.75, 0.375
    for i, (big, label, detail) in enumerate(steps):
        x = M + i * (box_w + gap)
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, BODY_Y, box_w, 2.35, fill=SOFT, name=f"Step {i + 1}").adjustments[0] = 0.08
        text(s, x + 0.25, BODY_Y + 0.22, box_w - 0.5, 0.6, big, size=30, bold=True, color=INK)
        text(s, x + 0.25, BODY_Y + 0.82, box_w - 0.5, 0.35, label, size=14, bold=True)
        text(s, x + 0.25, BODY_Y + 1.2, box_w - 0.5, 1.05, detail, size=13, color=INK)
        if i < len(steps) - 1:
            arrow = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x + box_w + 0.06), Inches(BODY_Y + 1.17),
                                           Inches(x + box_w + gap - 0.06), Inches(BODY_Y + 1.17))
            arrow.line.color.rgb = rgb(MUTED)
            arrow.line.width = Pt(1.5)
            arrow.line._get_or_add_ln().append(etree.Element(qn("a:tailEnd"), type="triangle", w="med", len="med"))
            arrow.name = f"Arrow {i + 1}"
    y = BODY_Y + 2.7
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, M, y, CONTENT_W, 1.55, fill=WHITE, line=VERMILLION, name="The catch").adjustments[0] = 0.08
    badge(s, M + 0.35, y + 0.3, "!", d=0.42, fill=VERMILLION, size=18, name="Catch badge")
    text(s, M + 1.0, y + 0.25, CONTENT_W - 1.4, 1.1, [
        [("The catch: ", {"bold": True, "color": VERMILLION}),
         ("the file contains only the 100 companies in the index today.", {"bold": True})],
        "Companies that fell out of the index or went bust since 2000 are not in it. Real investors owned them; "
        "our data has forgotten them.",
    ], size=16, space_after=4)
    footer(s, n)
    notes(s, [
        "(About 1.5 minutes.)",
        f"Here is what I worked with. The course file has {m['n_rows_raw']:,} rows: one row per company per trading day, "
        f"{m['n_tickers_raw']} companies, from January 2000 to February 2026. That is {m['n_trading_days']:,} trading days.",
        "I removed two tickers. AstraZeneca, because its price barely changes for years, which means the data is stale; "
        "and GOOG, which is the same company as GOOGL. That leaves 98 stocks.",
        "To know what investors really earned, I added QQQ, the fund that tracks the actual index, as a benchmark.",
        "One technical rule: prices are rounded to the cent. When a share costs ten cents, a one-cent move looks like a "
        "10% jump, so I ignore daily moves while a price was below one dollar.",
        "And here is the catch that drives the whole story: the file contains only the 100 companies that are in the "
        "index today. Everything that fell out of the index or went bust since 2000 is missing.",
    ])
    return s


def slide_4_survivors(prs, layout, I, n):
    N = I["N"]
    sv = N["survivorship"]
    yr = sv["yearly_2000_2002"]
    s = prs.slides.add_slide(layout)
    eyebrow(s, "Layer 1 of 4 · Only survivors", num="1")
    set_title(s, "The data only remembers the survivors")
    text(s, M, SUB_Y, CONTENT_W, 0.45,
         "Growth of $1 invested on 3 Jan 2000. Log scale: each step up the axis is ten times more money",
         size=16, color=MUTED, name="Subtitle")
    growth_chart(s, I["figs"]["s01_growth_of_a_dollar"], N, M - 0.1, BODY_Y, 7.9, BODY_BOTTOM - BODY_Y)
    rx, rw = 8.75, W - M - 8.75
    text(s, rx, BODY_Y, rw, 0.35, "Return in each year of the dot-com crash", size=14, bold=True, name="Right heading")
    years = ["2000", "2001", "2002"]
    data = CategoryChartData()
    data.categories = years
    data.add_series("Today's survivors", [round(key(yr, y)["survivors"] / 100, 4) for y in years])
    data.add_series("QQQ, the real index", [round(key(yr, y)["qqq"] / 100, 4) for y in years])
    alt = "Bar chart: " + "; ".join(f"{y}: survivors {signed(key(yr, y)['survivors'])}, QQQ {signed(key(yr, y)['qqq'])}"
                                    for y in years)
    ch = _chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, data, rx - 0.1, BODY_Y + 0.4, rw + 0.2, 2.75, alt, "Chart: dot-com years")
    bar_series(ch.series[0], BLUE)
    bar_series(ch.series[1], INK)
    for ser, color in zip(ch.series, (BLUE, INK)):
        series_labels(ser, '+0%;"−"0%', color=color)
    ch.plots[0].gap_width, ch.plots[0].overlap = 60, -5
    ch.value_axis.minimum_scale, ch.value_axis.maximum_scale = -0.5, 0.35
    style_axis(ch.value_axis, labels=False)
    ch.value_axis.visible = False
    style_axis(ch.category_axis, line=True, size=12)
    ch.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(12)
    ch.legend.font.name = FONT
    text(s, rx, 5.35, rw, 1.4, [
        [("Why? ", {"bold": True}), ("Companies that collapsed in the dot-com bust left the index, so they are not in "
                                     "today's data. Survivors could rise while the real index lost a third a year.", {})],
    ], size=14, name="Why")
    footer(s, n)
    gaps = sv["gap_by_start_year"]
    notes(s, [
        "(About 2 minutes.)",
        "Layer one: the data only remembers the survivors.",
        "The blue line is an equal investment in today's 98 stocks; the black line is the real index, QQQ. The scale is "
        "logarithmic, so each step up means ten times more money.",
        f"Look at 2000 to 2002, the dot-com crash. The real index fell {abs(sv['qqq_fall_from_2000_peak']):.0f}% from its "
        f"2000 peak and only got back there in February 2015, {sv['qqq_years_to_regain_2000_peak']} years later.",
        f"Today's survivors barely noticed. On the right: they rose {key(yr, 2000)['survivors']:.0f}% in 2000 and "
        f"{key(yr, 2001)['survivors']:.0f}% in 2001, while the real index fell {abs(key(yr, 2000)['qqq']):.0f}% and "
        f"{abs(key(yr, 2001)['qqq']):.0f}%. No real investor could have had that; it only appears because the companies that "
        "crashed are missing from the file.",
        "An honest caveat: our basket gives every stock the same weight, while QQQ gives big companies more weight. Both "
        "effects feed the gap, and without company-size data I can't split them exactly. But weighting cannot explain "
        "survivors rising while the index lost a third of its value each year.",
        f"If asked for more proof: the gap shrinks the shorter we look back, from {key(gaps, 2000)} percentage points a year "
        f"starting in 2000 to {key(gaps, 2020)} starting in 2020. That is the fingerprint of survivorship bias.",
    ])
    return s


def slide_5_rare_winners(prs, layout, I, n):
    N = I["N"]
    c = N["concentration"]
    fig = I["figs"]["s04_wealth_concentration"]
    curve, top5 = fig.data[1], fig.data[2]
    xs, ys = list(np.asarray(curve.x, float)), list(np.asarray(curve.y, float))
    s = prs.slides.add_slide(layout)
    eyebrow(s, "Layer 2 of 4 · Rare winners", num="2")
    set_title(s, "A few stocks made most of the money")
    text(s, M, SUB_Y, CONTENT_W, 0.45,
         f"$1 in each of the {c['cohort_size']} stocks listed in Jan 2000: share of the final money, adding stocks from "
         "the biggest winner down", size=16, color=MUTED, name="Subtitle")
    data = XyChartData()
    eq = data.add_series("If every stock had grown equally")
    for xv, yv in ((0, 0), (xs[-1] / 2, 0.5), (xs[-1], 1)):
        eq.add_data_point(xv, yv)
    cur = data.add_series("All stocks, biggest winner first")
    for xv, yv in zip(xs, ys):
        cur.add_data_point(xv, round(yv, 4))
    t5 = data.add_series("Top 5 stocks")
    for xv, yv in zip(np.asarray(top5.x, float), np.asarray(top5.y, float)):
        t5.add_data_point(xv, round(float(yv), 4))
    tickers = list(np.asarray(top5.customdata)[:, 0])
    alt = (f"Cumulative share of final wealth across {c['cohort_size']} stocks ranked by growth. The top 5 "
           f"({', '.join(tickers)}) produced {c['top5_share']:.0f}% of the money and {c['stocks_for_half']} stocks more than half; "
           "equal growth would be a straight diagonal.")
    ch = _chart(s, XL_CHART_TYPE.XY_SCATTER_LINES, data, M - 0.1, BODY_Y, 7.9, BODY_BOTTOM - BODY_Y, alt, "Chart: wealth concentration")
    s_eq, s_cur, s_t5 = ch.series
    line_series(s_eq, CONTEXT, 1.5, dash=True)
    line_series(s_cur, MUTED, 1.75, markers=True, marker_size=5, marker_color=CONTEXT)
    line_series(s_t5, None, markers=True, marker_size=10, marker_color=VERMILLION)
    xa, ya = ch.category_axis, ch.value_axis
    xa.minimum_scale, xa.maximum_scale, xa.major_unit = 0, xs[-1], 5
    style_axis(xa, fmt="0", line=True)
    axis_title(xa, "Number of stocks, biggest winner first")
    ya.minimum_scale, ya.maximum_scale, ya.major_unit = 0, 1, 0.25
    style_axis(ya, fmt="0%", grid=True)
    axis_title(ya, "Share of all the final money")
    point_label(s_t5, len(tickers) - 1, [[(f"Top 5: {c['top5_share']:.0f}% of all the money", {"bold": True, "color": VERMILLION})],
                                         [(", ".join(tickers), {"color": INK})]], XL_LABEL_POSITION.RIGHT)
    point_label(s_t5, c["stocks_for_half"] - 1, [(f"{c['stocks_for_half']} stocks: more than half", {"color": INK})],
                XL_LABEL_POSITION.RIGHT)
    point_label(s_eq, 1, [("If every stock had grown equally", {"color": MUTED})], XL_LABEL_POSITION.RIGHT)
    rx, rw = 8.85, W - M - 8.85
    by = c["top5_share_by_cohort"]
    stat(s, rx, BODY_Y, rw, f"{c['top5_share']:.0f}%", f"of the money came from 5 of the {c['cohort_size']} stocks",
         color=VERMILLION)
    stat(s, rx, BODY_Y + 1.55, rw, f"{c['median_multiple']:.0f}× vs {c['mean_multiple']:.0f}×",
         "growth of the typical stock vs the average: a few giants pull the average up")
    text(s, rx, BODY_Y + 3.3, rw, 1.2, [
        [("Not just a 2000 effect. ", {"bold": True}),
         (f"Starting in 2005 the top 5 made {key(by, 2005):.0f}%; starting in 2010, {key(by, 2010):.0f}%.", {})],
    ], size=14, name="Robustness")
    footer(s, n)
    names = {"NVDA": "NVIDIA", "MNST": "Monster Beverage", "ODFL": "Old Dominion Freight Line", "AAPL": "Apple", "IDXX": "IDEXX"}
    notes(s, [
        "(About 1.5 minutes.)",
        "Layer two: even among the survivors, winners were rare.",
        f"Take the {c['cohort_size']} stocks that were already listed in January 2000 and put one dollar into each. This "
        "curve ranks them from the biggest winner to the smallest and adds up their share of the final money. If every "
        "stock had grown equally, we would follow the dashed diagonal.",
        f"Instead, the curve shoots straight up. Five stocks, {', '.join(names.get(t, t) for t in tickers[:-1])} and "
        f"{names.get(tickers[-1], tickers[-1])}, produced "
        f"{c['top5_share']:.0f}% of all the money, and just {c['stocks_for_half']} produced more than half.",
        f"The typical stock grew {c['median_multiple']:.0f}-fold, which is good, but the average is "
        f"{c['mean_multiple']:.0f}-fold, because a few giants pull it up.",
        f"Starting later weakens the effect, to {key(by, 2005):.0f}% from 2005 and {key(by, 2010):.0f}% from 2010, but it "
        "never disappears. The hard part is that nobody knew in 2000 which five these would be.",
        "If asked: NVIDIA and Monster started below one dollar, so their roughly 2,000-fold multiples are approximate, "
        "within about 6% and 13%.",
    ])
    return s


def slide_6_price_of_winning(prs, layout, I, n):
    N = I["N"]
    pw = N["price_of_winning"]
    fig = I["figs"]["s05_underwater"]
    summary = I["summary"]
    s = prs.slides.add_slide(layout)
    eyebrow(s, "Layer 3 of 4 · The price of winning", num="3")
    set_title(s, "Every big winner nearly died first")
    text(s, M, SUB_Y, CONTENT_W, 0.45,
         "How far each stock sat below its own previous high. The shaded depth is the loss an investor was sitting on",
         size=16, color=MUTED, name="Subtitle")
    panels = [(0, "NVDA"), (2, "AMZN"), (4, "AAPL")]
    block_h, chart_h = 1.48, 1.08
    for k, (ti, ticker) in enumerate(panels):
        dd = _series(fig.data[ti])
        trough_day = dd.idxmin()
        m_low = dd.groupby(dd.index.to_period("M")).min()
        cats = [str(p.year) if (p.month == 1 and p.year % 5 == 0) else "" for p in m_low.index]
        data = CategoryChartData()
        data.categories = cats
        data.add_series(ticker, [round(float(v), 4) for v in m_low.values])
        y0 = BODY_Y + k * block_h
        company = short_name(summary.loc[ticker, "company"])
        mult = money(summary.loc[ticker, "total_multiple"])
        text(s, M, y0, 7.7, 0.3, [[(f"{company} ({ticker})", {"bold": True}),
                                   ("  ·  worst fall ", {"color": MUTED}),
                                   (f"{MINUS}{abs(dd.min()) * 100:.0f}%", {"bold": True, "color": VERMILLION}),
                                   (f" by {trough_day:%b %Y}", {"color": MUTED}),
                                   (f"  ·  $1 still became {mult} overall", {"color": MUTED})]],
             size=14, name=f"{ticker} label")
        last = k == len(panels) - 1
        alt = (f"Area chart of {company}'s distance below its previous high, 2000–2026; deepest point "
               f"{MINUS}{abs(dd.min()) * 100:.0f}% in {trough_day:%b %Y}.")
        ch = _chart(s, XL_CHART_TYPE.AREA, data, M - 0.1, y0 + 0.3, 7.9, chart_h + (0.25 if last else 0), alt,
                    f"Chart: {ticker} underwater")
        ser = ch.series[0]
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = rgb(VERMILLION_TINT)
        ser.format.line.color.rgb = rgb(VERMILLION)
        ser.format.line.width = Pt(1)
        ya, xa = ch.value_axis, ch.category_axis
        ya.minimum_scale, ya.maximum_scale, ya.major_unit = -1, 0, 0.5
        style_axis(ya, fmt='0%;"−"0%', grid=True, size=11)
        style_axis(xa, labels=last, line=True, size=11)
        xa.tick_label_position = XL_TICK_LABEL_POSITION.LOW if last else XL_TICK_LABEL_POSITION.NONE
        category_skip(xa, 1, 12)
    rx, rw = 8.85, W - M - 8.85
    stat(s, rx, BODY_Y, rw, f"{MINUS}{abs(pw['median_max_drawdown']):.0f}%", "the typical stock's worst fall", color=VERMILLION)
    stat(s, rx, BODY_Y + 1.5, rw, f"{pw['n_fell_80']} of 98", "stocks lost more than 80% at some point")
    mu = key(pw["dotcom_years_to_recover"], "MU")
    stat(s, rx, BODY_Y + 3.0, rw, f"{mu} years", "for Micron to get back to its 2000 price")
    footer(s, n)
    dd_ = pw["drawdowns"]
    notes(s, [
        "(About 1.5 minutes.)",
        "Layer three: the price of winning.",
        "These charts show how far each stock sat below its own previous high. The deeper the shading, the bigger the "
        "loss an investor was sitting on at that moment.",
        f"NVIDIA fell {abs(key(dd_, 'NVDA')):.0f}% by October 2002. Amazon fell {abs(key(dd_, 'AMZN')):.0f}%. Apple fell "
        f"{abs(key(dd_, 'AAPL')):.0f}%. These are today's biggest winners, and holding them meant watching almost all of "
        f"your money disappear first. NVIDIA spent {pw['nvda_pct_days_20_below_peak']:.0f}% of all trading days more than "
        "20% below its peak.",
        f"It is not just these three. The typical stock's worst fall was {abs(pw['median_max_drawdown']):.0f}%, and "
        f"{pw['n_fell_80']} of the 98 stocks lost more than 80% at some point. Some recoveries took decades: Micron needed "
        f"{mu} years to get back to its 2000 price.",
        "So even if you had picked the winners, you would have needed nerves of steel to keep them.",
        "If asked: some prices before 2005 are below a dollar and rounded to the cent, so the deepest falls are accurate "
        "to about one percentage point (at most ±1.0 for NVIDIA).",
    ])
    return s


def slide_7_no_place_to_hide(prs, layout, I, n):
    N = I["N"]
    cc = N["crash_correlation"]
    fig = I["figs"]["s08_crash_correlation"]
    befores = [t for t in fig.data if t.name == "Before the fall"]
    durings = [t for t in fig.data if t.name == "During the fall"]
    before, during = befores[0], durings[0]                         # since 2003 (the dot-com waves come second)
    dot_b, dot_d = np.asarray(befores[1].x, float), np.asarray(durings[1].x, float)
    dot_rose, dot_n = int((dot_d > dot_b).sum()), len(dot_b)
    labels = list(before.y)
    b_vals, d_vals = list(np.asarray(before.x, float)), list(np.asarray(during.x, float))
    s = prs.slides.add_slide(layout)
    eyebrow(s, "Layer 4 of 4 · No place to hide", num="4")
    set_title(s, "In a crash, there is no place to hide")
    text(s, M, SUB_Y, CONTENT_W, 0.45,
         "Average correlation between stocks just before and during each bear market (a fall of 20% or more) since 2003",
         size=16, color=MUTED, name="Subtitle")
    data = CategoryChartData()
    data.categories = labels
    data.add_series("Before the fall", [round(v, 4) for v in b_vals])
    data.add_series("During the fall", [round(v, 4) for v in d_vals])
    alt = "Bar chart of average correlation before vs during each bear market since 2003: " + "; ".join(
        f"{l}: {b:.2f} to {d:.2f}" for l, b, d in zip(labels, b_vals, d_vals))
    ch = _chart(s, XL_CHART_TYPE.BAR_CLUSTERED, data, M - 0.1, BODY_Y, 7.9, BODY_BOTTOM - BODY_Y, alt, "Chart: crash correlation")
    bar_series(ch.series[0], CONTEXT)
    bar_series(ch.series[1], VERMILLION)
    series_labels(ch.series[0], "0.00", color=MUTED, bold=False)
    series_labels(ch.series[1], "0.00", color=INK)
    ch.plots[0].gap_width, ch.plots[0].overlap = 55, 0
    ch.category_axis.reverse_order = True                      # newest bear market at the top, as on the dashboard
    style_axis(ch.category_axis, line=True)
    ch.value_axis.minimum_scale, ch.value_axis.maximum_scale = 0, 0.9
    ch.value_axis.visible = False
    style_axis(ch.value_axis, labels=False)
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(12)
    ch.legend.font.name = FONT
    rx, rw = 8.85, W - M - 8.85
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, rx, BODY_Y, rw, 1.25, fill=SOFT, name="Correlation explainer").adjustments[0] = 0.08
    text(s, rx + 0.2, BODY_Y + 0.15, rw - 0.4, 1.0, [
        [("Correlation", {"bold": True}), (" measures how much stocks move together:", {})],
        "0 = independently, 1 = in lockstep.",
    ], size=14, space_after=2)
    stat(s, rx, BODY_Y + 1.5, rw, f"{cc['covid_before']:.2f} → {cc['covid_during']:.2f}",
         "COVID crash, Feb–Mar 2020: almost everything fell together", color=VERMILLION)
    stat(s, rx, BODY_Y + 2.95, rw, f"{cc['since_2003_rose']} of {cc['since_2003_n']}",
         f"bear markets since 2003 where stocks moved more together (sign test, {pval(cc['since_2003_sign_p'])})")
    footer(s, n)
    oct07 = labels.index("Oct 2007 · Financial crisis") if "Oct 2007 · Financial crisis" in labels else None
    notes(s, [
        "(About 2 minutes.)",
        "Layer four: in a crash, there is no place to hide.",
        "The standard advice is to spread your money over many stocks, because they rarely all fall at once. Correlation "
        "measures that: zero means stocks move independently, one means they move in lockstep.",
        "For each bear market since 2003, meaning a fall of 20% or more, the grey bar is the average correlation between "
        "stocks just before the fall, and the vermillion bar is during the fall.",
        f"In all {cc['since_2003_n']}, stocks moved more together during the fall. In the COVID crash it jumped from "
        f"{cc['covid_before']:.2f} to {cc['covid_during']:.2f}: almost everything fell at once. Seven out of seven is unlikely "
        f"to be chance: a one-sided sign test gives {pval(cc['since_2003_sign_p'])}.",
        "Two honest notes. First, this shows that stocks fell together, not why. Second, it does not hold for the "
        f"dot-com waves of 2000 to 2002 (it rose in only {dot_rose} of {dot_n}), possibly because the stocks that crashed together then are "
        "exactly the ones missing from our data.",
        (f"If asked: in October 2007 the change was tiny ({b_vals[oct07]:.3f} to {d_vals[oct07]:.3f}). Counting it as a tie, "
         f"{cc['since_2003_n'] - 1} of {cc['since_2003_n'] - 1} still gives "
         f"{pval(binomtest(cc['since_2003_n'] - 1, cc['since_2003_n'] - 1, 0.5, alternative='greater').pvalue)}. "
         f"Across all {cc['n_bear_markets']} bear markets, including the dot-com ones, correlation rose in "
         f"{cc['rose_all']} (Wilcoxon {pval(cc['wilcoxon_p_all'])}).") if oct07 is not None else "",
    ])
    return s


def slide_8_today(prs, layout, I, n):
    N = I["N"]
    nm = N["narrow_market"]
    f9, f10 = I["figs"]["s09_distance_from_peak"], I["figs"]["s10_index_vs_typical_stock"]
    s = prs.slides.add_slide(layout)
    eyebrow(s, "Today", num="!")
    set_title(s, "Today, a few giants carry the index")
    text(s, M, SUB_Y, CONTENT_W, 0.45,
         f"On {pd.Timestamp(nm['as_of']):%-d %b %Y} the index was {abs(nm['qqq_below_peak']):.0f}% below its record high. "
         "Most of its stocks were much further below theirs",
         size=16, color=MUTED, name="Subtitle")
    # left: distance from peak histogram
    t = f9.data[0]
    centres, counts, colours = np.asarray(t.x, float), np.asarray(t.y, int), list(t.marker.color)
    cats = [f"{MINUS}{abs(c - 2.5):.0f}" for c in centres]               # bin's far edge: −95 … −5
    lw = 7.2
    text(s, M, BODY_Y, lw, 0.35, "Number of stocks by how far they are below their own record high", size=14, bold=True,
         name="Left heading")
    data = CategoryChartData()
    data.categories = cats
    data.add_series("Stocks", [int(v) for v in counts])
    deep = int(sum(v for v, col in zip(counts, colours) if col.upper() == "#" + VERMILLION))
    alt = (f"Histogram of 98 stocks by % below their record high on {nm['as_of']}: {deep} are 20% or more below; "
           f"the index is {abs(nm['qqq_below_peak']):.0f}% below.")
    ch = _chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, data, M - 0.1, BODY_Y + 0.4, lw + 0.2, 3.55, alt, "Chart: distance from peak")
    ser = ch.series[0]
    bar_series(ser, CONTEXT)
    for i, col in enumerate(colours):
        pt = ser.points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(col.lstrip("#").upper())
    series_labels(ser, "0", color=INK, size=11, bold=False)
    ch.plots[0].gap_width = 25
    ch.value_axis.visible = False
    style_axis(ch.value_axis, labels=False)
    style_axis(ch.category_axis, line=True, size=11)
    category_skip(ch.category_axis, 1, 1)
    axis_title(ch.category_axis, "% below record high (each bar = a 5-point band)")
    ky = BODY_Y + 4.05
    shape(s, MSO_SHAPE.RECTANGLE, M, ky + 0.06, 0.2, 0.2, fill=VERMILLION, name="Key: deep")
    text(s, M + 0.3, ky, 3.4, 0.35, [[(f"{deep} stocks", {"bold": True}), (" 20% or more below their record", {})]], size=13)
    shape(s, MSO_SHAPE.RECTANGLE, M + 3.9, ky + 0.06, 0.2, 0.2, fill=CONTEXT, name="Key: near")
    text(s, M + 4.2, ky, 3.2, 0.35, [[(f"{98 - deep} stocks", {"bold": True}), (" within 20% of it", {})]], size=13)
    # right: index vs typical stock by year
    rx, rw = 8.4, W - M - 8.4
    text(s, rx, BODY_Y, rw, 0.35, "Yearly return: the index vs its typical stock", size=14, bold=True, name="Right heading")
    years = list(f10.data[0].x)
    data = CategoryChartData()
    data.categories = years
    data.add_series("QQQ (the index)", [round(v / 100, 4) for v in np.asarray(f10.data[0].y, float)])
    data.add_series("Typical (median) stock", [round(v / 100, 4) for v in np.asarray(f10.data[1].y, float)])
    by = nm["by_year"]
    alt = "Bar chart: " + "; ".join(f"{y}: index {signed(key(by, int(y))['qqq'])}, median stock "
                                     f"{signed(key(by, int(y))['median_stock'])}" for y in years)
    ch = _chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, data, rx - 0.1, BODY_Y + 0.4, rw + 0.2, 3.55, alt, "Chart: index vs typical stock")
    bar_series(ch.series[0], INK)
    bar_series(ch.series[1], BLUE)
    series_labels(ch.series[0], '+0%;"−"0%', color=INK)
    series_labels(ch.series[1], '+0%;"−"0%', color=BLUE)
    ch.plots[0].gap_width, ch.plots[0].overlap = 60, -5
    ch.value_axis.minimum_scale, ch.value_axis.maximum_scale = 0, 0.65
    ch.value_axis.visible = False
    style_axis(ch.value_axis, labels=False)
    style_axis(ch.category_axis, line=True)
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(12)
    ch.legend.font.name = FONT
    share = " · ".join(f"{key(by, int(y))['share_beating_qqq']:.0f}% in {y}" for y in years)
    text(s, rx, ky, rw, 0.6, [[("Stocks that beat the index: ", {"bold": True}), (share, {})]], size=13, name="Share beating")
    footer(s, n)
    b24 = key(by, 2024)
    notes(s, [
        "(About 1.5 minutes.)",
        f"This is not just history. On the last day of our data, {pd.Timestamp(nm['as_of']):%-d %B %Y}, the index was only "
        f"{abs(nm['qqq_below_peak']):.0f}% below its record high.",
        f"But look at the left chart. Each bar counts stocks by how far they are below their own record. {deep} of the 98, "
        "more than half, were 20% or more below their peak. That is the usual definition of a bear market.",
        "How can the index be near a record while most of its stocks are in a slump? Because the index gives the biggest "
        "companies the most weight, and a few giants carried it.",
        f"The right chart shows the same thing year by year. In 2024 the index rose {b24['qqq']:.0f}% while the typical stock "
        f"rose only {b24['median_stock']:.0f}%, and only {b24['share_beating_qqq']:.0f}% of stocks beat the index.",
        "This describes the present; it is not a forecast. But it means that today's winners will also look obvious in "
        "hindsight.",
    ])
    return s


def slide_9_answer(prs, layout, I, n):
    N = I["N"]
    h, sv, c, pw, cc = N["hook"], N["survivorship"], N["concentration"], N["price_of_winning"], N["crash_correlation"]
    y00 = key(sv["yearly_2000_2002"], 2000)
    s = prs.slides.add_slide(layout)
    eyebrow(s, "The answer")
    set_title(s, "Four things the 20% leaves out")
    text(s, M, SUB_Y, CONTENT_W, 0.45,
         f"{h['survivors_cagr']}% a year in hindsight vs {h['qqq_cagr']}% in reality: each layer makes the past look easier "
         "than it was", size=16, color=MUTED, name="Subtitle")
    cards = [
        ("1", "Only survivors", signed(y00["survivors"]),
         f"for today's survivors in 2000, while the real index fell {abs(y00['qqq']):.0f}%. The losers are missing "
         "from the data."),
        ("2", "Rare winners", f"{c['top5_share']:.0f}%", f"of the money came from 5 of {c['cohort_size']} stocks. "
                                                          "Nobody knew which five in advance."),
        ("3", "Painful crashes", f"{MINUS}{abs(pw['median_max_drawdown']):.0f}%",
         "was the typical stock's worst fall. Every big winner first lost most of its value."),
        ("4", "No place to hide", f"{cc['since_2003_rose']} of {cc['since_2003_n']}",
         "bear markets since 2003 saw stocks fall more in step. Spreading bets helped least when it mattered."),
    ]
    cw, gap = 2.8, (CONTENT_W - 4 * 2.8) / 3
    for i, (num, head, big, body) in enumerate(cards):
        x = M + i * (cw + gap)
        shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, BODY_Y, cw, 4.35, fill=SOFT, name=f"Layer card {num}").adjustments[0] = 0.06
        badge(s, x + 0.3, BODY_Y + 0.3, num, d=0.42, size=16)
        text(s, x + 0.3, BODY_Y + 0.95, cw - 0.6, 0.4, head, size=18, bold=True)
        text(s, x + 0.3, BODY_Y + 1.45, cw - 0.6, 0.75, big, size=34, bold=True,
             color=VERMILLION if i else BLUE)
        text(s, x + 0.3, BODY_Y + 2.35, cw - 0.6, 1.85, body, size=14)
    footer(s, n)
    notes(s, [
        "(About 1.5 minutes.)",
        f"So, back to the question: why {h['survivors_cagr']}% in hindsight but {h['qqq_cagr']}% in reality? Four layers.",
        "One: the data only contains survivors. The dot-com losers vanished, and the survivors even rose while the index "
        "crashed.",
        "Two: among the survivors, a handful of stocks made most of the money, and nobody could have known which ones.",
        "Three: even those winners first lost most of their value.",
        "Four: when crashes came, stocks fell together, so diversification helped least.",
        "I can't put an exact number on each layer: they overlap, and I don't have company-size data to separate them. "
        "But each one makes the past look easier than it was.",
    ])
    return s


def slide_10_close(prs, layout, n):
    s = prs.slides.add_slide(layout)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(INK)
    set_title(s, "What to take away", dark=True)
    items = [
        ("1", "Ask who is missing from the data", "Success stories are usually survivor stories."),
        ("2", "Big winners are rare", "A few stocks did almost all the work, and they look obvious only in hindsight."),
        ("3", "Winning meant surviving the losses", "Every star stock crashed, and spreading bets helped least in the crashes."),
    ]
    cw, gap = 3.75, (CONTENT_W - 3 * 3.75) / 2
    for i, (num, head, body) in enumerate(items):
        x = M + i * (cw + gap)
        badge(s, x, BODY_Y - 0.2, num, d=0.5, fill=SKY, color=INK, size=18)
        text(s, x, BODY_Y + 0.5, cw, 0.8, head, size=20, bold=True, color=WHITE)
        text(s, x, BODY_Y + 1.35, cw, 1.0, body, size=16, color=ON_DARK_MUTED)
    text(s, M, 4.75, CONTENT_W, 1.1, CLOSING_LINE.strip("“”\""), size=30, bold=True, color=WHITE, name="Closing line")
    text(s, M, 6.15, CONTENT_W, 0.4, "Thank you. Every chart here can be explored in the interactive dashboard.",
         size=16, color=ON_DARK_MUTED, name="Thanks")
    footer(s, n, dark=True, source=False)
    notes(s, [
        "(About 1 minute, then questions.)",
        "Three takeaways.",
        "First: when you see a success story, whether it's a fund, a list of startups or a stock index, ask who is missing "
        "from the data.",
        "Second: big winners are rare, and they only look obvious in hindsight.",
        "Third: winning required surviving the losses. Every star stock crashed, and spreading your bets helped least in "
        "the crashes.",
        "Or in one line: hindsight returns 20%; reality returned 8%, and demanded a lot of nerve.",
        "Thank you. I'm happy to take questions, and everything in this talk can be explored, stock by stock, in the "
        "interactive dashboard.",
    ])
    return s


def slide_11_appendix(prs, layout, I, n):
    N, T = I["N"], I["tests"]
    cc, sv = N["crash_correlation"], N["survivorship"]
    gaps = sv["gap_by_start_year"]
    rr, sec = T["risk_return"], T["sectors"]
    s = prs.slides.add_slide(layout)
    eyebrow(s, "Appendix")
    set_title(s, "How we know: tests and limits")
    text(s, M, SUB_Y, CONTENT_W, 0.45,
         "Rank-based tests throughout, because daily returns are far from a bell curve. Results that failed are reported too",
         size=16, color=MUTED, name="Subtitle")

    rows = [
        ("Question", "Test", "Result"),
        ("Does the survivor gap shrink with a shorter look-back?", "Gap by start year",
         f"{key(gaps, 2000)} → {key(gaps, 2020)} points a year (2000 → 2020)"),
        ("Do stocks fall together in crashes (since 2003)?", "Sign test, 7 bear markets",
         f"{cc['since_2003_rose']} of {cc['since_2003_n']} rose, {pval(cc['since_2003_sign_p'])}"),
        ("… across all 13 bear markets?", "Wilcoxon signed-rank", f"{cc['rose_all']} of {cc['n_bear_markets']} rose, "
                                                                   f"{pval(cc['wilcoxon_p_all'])}"),
        ("Did more risk bring more return?", f"Spearman, {rr['n']} stocks",
         f"ρ = {rr['rho_vol_cagr']:.2f}, {pval(rr['p_vol_cagr'])}: not significant"),
        ("Is there a best month to invest?", "Kruskal–Wallis", f"{pval(T['month_p'])}: not significant"),
        ("Do sectors differ in long-run growth?", "Kruskal–Wallis", f"{pval(sec['kruskal_p_cagr'])}: not significant"),
    ]
    tw = 8.0
    gf = s.shapes.add_table(len(rows), 3, Inches(M), Inches(BODY_Y), Inches(tw), Inches(0.5 * len(rows)))
    gf.name = "Table: statistical tests"
    alt_text(gf, "Table of the statistical tests behind the story and their results.")
    tbl = gf.table
    tbl._tbl.tblPr.find(qn("a:tableStyleId")).text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"   # No Style, No Grid
    tbl.first_row = True
    tbl.horz_banding = False
    for j, wdt in enumerate((3.4, 2.1, 2.5)):
        tbl.columns[j].width = Inches(wdt)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(INK if i == 0 else (SOFT if i % 2 == 0 else WHITE))
            cell.margin_left = cell.margin_right = Inches(0.1)
            cell.margin_top = cell.margin_bottom = Inches(0.05)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            tf.text = val
            weak = "not significant" in val
            for r in tf.paragraphs[0].runs:
                _style_run(r, size=12, color=WHITE if i == 0 else (MUTED if weak else INK), bold=(i == 0))
    rx, rw = 9.0, W - M - 9.0
    text(s, rx, BODY_Y, rw, 0.35, "Limitations", size=16, bold=True, name="Limitations heading")
    lim = [
        "Only today's members are in the data: the subject of the story, and it inflates every single-stock figure.",
        "Equal weighting and survivorship both feed the survivor-vs-QQQ gap; without company-size data they can't be split.",
        "Prices are rounded to the cent: daily moves below $1 are ignored, and early multiples (NVDA, MNST) are approximate.",
        "Correlation shows that stocks fell together, not why.",
        "History only: no forecasts and no investment advice.",
    ]
    box = text(s, rx, BODY_Y + 0.45, rw, 3.9, lim, size=13, space_after=6, name="Limitations")
    for para in box.text_frame.paragraphs:
        pPr = para._p.get_or_add_pPr()
        pPr.set("marL", str(int(Inches(0.2))))
        pPr.set("indent", str(-int(Inches(0.2))))
        etree.SubElement(pPr, qn("a:buChar"), char="•")
    footer(s, n)
    notes(s, [
        "Backup slide for questions about method.",
        "Every headline number comes from one script (src/story.py), which the notebooks, the dashboard and this deck "
        "all read, so they cannot disagree.",
        "I used rank-based tests because daily returns have fat tails. I also report what did not hold: more risk did not "
        "reliably bring more return, there is no reliable best month, and sectors did not differ significantly in long-run "
        f"growth, although they do differ in volatility ({pval(sec['kruskal_p_volatility'])}).",
        "Nothing in this project is a forecast or investment advice. The dashboard runs with: python -m dashboard.app",
    ])
    return s


# --- Build -------------------------------------------------------------------------------------------
def build(path: Path = OUT, notes_path: Path | None = NOTES_MD) -> Path:
    I = load_inputs()
    prs = Presentation()
    layout = setup_layout(prs)
    apply_theme(prs)
    prs.core_properties.title = STORY_TITLE
    prs.core_properties.subject = STORY_SUBTITLE
    prs.core_properties.author = ""
    prs.core_properties.last_modified_by = ""
    prs.core_properties.keywords = "NASDAQ-100; survivorship bias; data storytelling"

    slide_1_title(prs, layout, I)
    slide_2_puzzle(prs, layout, I, 2)
    slide_3_data(prs, layout, I, 3)
    slide_4_survivors(prs, layout, I, 4)
    slide_5_rare_winners(prs, layout, I, 5)
    slide_6_price_of_winning(prs, layout, I, 6)
    slide_7_no_place_to_hide(prs, layout, I, 7)
    slide_8_today(prs, layout, I, 8)
    slide_9_answer(prs, layout, I, 9)
    slide_10_close(prs, layout, 10)
    slide_11_appendix(prs, layout, I, 11)
    add_sections(prs, [("Opening", [0, 1, 2]), ("The four layers", [3, 4, 5, 6]),
                       ("Today and the answer", [7, 8, 9]), ("Appendix", [10])])
    path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(path)
    if notes_path:
        write_notes(prs, notes_path)
    return path


def write_notes(prs, path: Path) -> None:
    out = ["# Speaker notes: *Hindsight Is 20%*", "",
           "Generated by `presentation/build_deck.py` from the notes inside the deck. About 15 minutes plus questions.", ""]
    for i, slide in enumerate(prs.slides, 1):
        out += [f"## Slide {i}: {slide.shapes.title.text_frame.text}", ""]
        body = slide.notes_slide.notes_text_frame.text
        out += [para + "\n" for para in body.split("\n") if para]
    path.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    p = build()
    print(f"wrote {p.relative_to(ROOT)} and {NOTES_MD.relative_to(ROOT)}")
