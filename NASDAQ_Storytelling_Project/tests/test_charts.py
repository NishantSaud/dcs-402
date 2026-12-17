"""Chart tests: every figure builds, follows the visual rules, and quotes the story's numbers.

Run from the project root:  .venv/bin/python -m pytest -q
"""
import re

import numpy as np
import plotly.graph_objects as go
import pytest

from src import style
from src.charts import explore as E, story as S
from src.charts.theme import (CATEGORICAL, end_labels, for_dashboard, for_slide, log_ticks, short_name,
                              ticker_colors)
from src.story import story_numbers

ALL = {**{k: v[0] for k, v in S.STORY_FIGURES.items()}, **E.EXPLORE_FIGURES}
ALLOWED_COLORS = {c.upper() for c in [*CATEGORICAL, *style.SECTOR_COLORS.values(), style.INK, style.INK_MUTED,
                                      style.CONTEXT, style.SURFACE, style.GRID, style.SHADE, "#F2F2F2"]}


@pytest.fixture(scope="module")
def figures():
    return {name: f() for name, f in ALL.items()}


def _colors(fig: go.Figure):
    """Every explicit colour string used by trace marks."""
    out = []
    for t in fig.data:
        for path in ("marker.color", "line.color", "marker.line.color"):
            obj = t
            for part in path.split("."):
                obj = getattr(obj, part, None) if obj is not None else None
            if isinstance(obj, str):
                out.append(obj)
            elif obj is not None and not np.isscalar(obj):
                out.extend(c for c in np.asarray(obj).ravel() if isinstance(c, str))
    return out


def _texts(fig: go.Figure):
    texts = [fig.layout.title.text or "", fig.layout.title.subtitle.text or ""]
    texts += [a.text or "" for a in fig.layout.annotations]
    return texts


@pytest.mark.parametrize("name", ALL)
def test_figure_is_complete(figures, name):
    fig = figures[name]
    assert isinstance(fig, go.Figure)
    assert fig.layout.title.text, "every chart states its message in the title"
    assert any(a.name == "source" for a in fig.layout.annotations), "every chart carries its source"
    fig.to_json()                                                      # serialisable for Dash / HTML export


@pytest.mark.parametrize("name", ALL)
def test_no_dual_axes(figures, name):
    lay = figures[name].layout.to_plotly_json()
    assert not any(k.startswith("yaxis") and v.get("overlaying") for k, v in lay.items() if isinstance(v, dict))


@pytest.mark.parametrize("name", ALL)
def test_colours_come_from_the_palette(figures, name):
    bad = {c for c in _colors(figures[name]) if not c.startswith("rgba") and c.upper() not in ALLOWED_COLORS}
    assert not bad, f"colours outside the validated palette: {bad}"


@pytest.mark.parametrize("name", ALL)
def test_no_unescaped_dollars(figures, name):
    """Two '$' in one Plotly string switch it to LaTeX; text helpers must escape them."""
    assert not [t for t in _texts(figures[name]) if "$" in t]


# --- The charts quote the same numbers as the story --------------------------------------------
def test_hook_chart_matches_story_numbers(figures):
    n = story_numbers()["hook"]
    fig = figures["s01_growth_of_a_dollar"]
    qqq, surv = fig.data[0].y[-1], fig.data[1].y[-1]
    assert round(surv, 2) == n["survivors_final_value"]
    assert round(qqq, 2) == n["qqq_final_value"]


def test_concentration_chart_matches_story_numbers(figures):
    fig = figures["s04_wealth_concentration"]
    top = next(t for t in fig.data if t.name == "Top 5 stocks")
    assert round(top.y[-1] * 100) == story_numbers()["concentration"]["top5_share"]
    assert list(top.customdata[:, 0]) == story_numbers()["concentration"]["top5"]


def _highlighted_count(fig):
    bar = fig.data[0]
    return int(sum(y for y, c in zip(bar.y, bar.marker.color) if c == style.HIGHLIGHT))


def test_histograms_match_story_numbers(figures):
    assert _highlighted_count(figures["s06_worst_falls"]) == story_numbers()["price_of_winning"]["n_fell_80"]
    assert _highlighted_count(figures["s09_distance_from_peak"]) == story_numbers()["narrow_market"]["n_stocks_20_below_peak"]
    assert sum(figures["s09_distance_from_peak"].data[0].y) == story_numbers()["meta"]["n_tickers_analysis"]


def test_crash_chart_covers_every_bear_market(figures):
    fig = figures["s08_crash_correlation"]
    during = [t for t in fig.data if t.name == "During the fall"]
    assert sum(len(t.x) for t in during) == story_numbers()["crash_correlation"]["n_bear_markets"]


# --- Helpers ---------------------------------------------------------------------------------------
def test_ticker_colours_are_stable_when_selection_grows():
    a = ticker_colors(["AAPL", "MSFT"])
    b = ticker_colors(["AAPL", "MSFT", "NVDA"], fixed=a)
    assert b["AAPL"] == a["AAPL"] and b["MSFT"] == a["MSFT"] and b["NVDA"] not in a.values()


def test_empty_windows_do_not_crash():
    fig = E.price_history(ticker="ARM", end="2010-01-01")              # ARM listed in 2023
    assert "No data" in fig.layout.annotations[0].text
    assert E.correlation_matrix(tickers=["AAPL"]).layout.annotations[0].text.startswith("Pick")


def test_retargeting_strips_title_and_source(figures):
    for fig in (for_dashboard(figures["s05_underwater"]), for_slide(figures["s05_underwater"])):
        assert not fig.layout.title.text
        assert not any(a.name == "source" for a in fig.layout.annotations)


def test_log_ticks_are_few_and_in_range():
    t = log_ticks(0.3, 2500)
    assert 3 <= len(t["tickvals"]) <= 9
    assert min(t["tickvals"]) >= 0.3 / 1.15 and max(t["tickvals"]) <= 2500 * 1.15
    assert t["ticktext"][-1].startswith("$")


def test_end_labels_do_not_overlap():
    fig = go.Figure(go.Scatter(x=[0, 1], y=[1, 100]))
    end_labels(fig, [(1, 10.0, "a", None), (1, 10.5, "b", None), (1, 11.0, "c", None)], log=True)
    ys = sorted(a.y for a in fig.layout.annotations)
    assert all(b - a >= 0.05 * 2 - 1e-9 for a, b in zip(ys, ys[1:]))


@pytest.mark.parametrize("raw, short", [("Micron Technology, Inc.", "Micron Technology"),
                                        ("Texas Instruments Incorporated", "Texas Instruments"),
                                        ("KLA Corporation", "KLA"), ("ASML Holding N.V.", "ASML Holding")])
def test_short_name(raw, short):
    assert short_name(raw) == short
