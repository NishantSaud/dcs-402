"""Deck tests: structure, speaker notes, accessibility, and that every number on the slides
matches the story numbers the dashboard and notebooks use."""
from __future__ import annotations

import re

import pytest
from pptx import Presentation
from pptx.oxml.ns import qn

from presentation import build_deck as B
from presentation import layout_check
from src.story import story_numbers

N = story_numbers()


@pytest.fixture(scope="module")
def deck(tmp_path_factory):
    path = tmp_path_factory.mktemp("deck") / "deck.pptx"
    notes = path.with_suffix(".md")
    B.build(path, notes)
    return path, Presentation(str(path)), notes.read_text(encoding="utf-8")


def _all_text(slide) -> str:
    parts = []
    for sh in slide.shapes:
        if sh.has_text_frame:
            parts.append(sh.text_frame.text)
        if sh.has_table:
            parts += [c.text_frame.text for row in sh.table.rows for c in row.cells]
    return "\n".join(parts)


def _charts(slide):
    return [sh for sh in slide.shapes if sh.has_chart]


def test_eleven_slides_with_short_assertive_titles(deck):
    _, prs, _ = deck
    titles = [s.shapes.title.text_frame.text for s in prs.slides]
    assert len(titles) == 11
    assert all(t and not t.endswith(".") and len(t) <= 45 for t in titles), titles


def test_every_slide_has_speaker_notes(deck):
    _, prs, md = deck
    for i, s in enumerate(prs.slides, 1):
        body = s.notes_slide.notes_text_frame.text
        assert len(body) > 250, (i, len(body))
    assert md.count("## Slide ") == 11


def test_no_placeholder_text(deck):
    _, prs, _ = deck
    text = "\n".join(_all_text(s) + s.notes_slide.notes_text_frame.text for s in prs.slides)
    assert not re.search(r"\bx{3,}\b|lorem|ipsum|\bTODO\b|\[insert", text, re.I)


def test_hook_numbers(deck):
    _, prs, _ = deck
    t = _all_text(prs.slides[1])
    h = N["hook"]
    for s in (f"${h['survivors_final_value']:.0f}", f"${h['qqq_final_value']:.2f}",
              f"{h['survivors_cagr']}% a year", f"{h['qqq_cagr']}% a year"):
        assert s in t


def test_growth_chart_ends_at_the_story_values(deck):
    _, prs, _ = deck
    for idx in (0, 3):                                       # title slide sparkline and the layer-1 chart
        ch = _charts(prs.slides[idx])[0].chart
        q, s = ch.series[0].values, ch.series[1].values
        assert q[-1] == pytest.approx(N["hook"]["qqq_final_value"], abs=0.01)
        assert s[-1] == pytest.approx(N["hook"]["survivors_final_value"], abs=0.01)


def test_dotcom_bars_match_story(deck):
    _, prs, _ = deck
    ch = next(sh.chart for sh in _charts(prs.slides[3]) if sh.name == "Chart: dot-com years")
    yr = N["survivorship"]["yearly_2000_2002"]
    for i, y in enumerate((2000, 2001, 2002)):
        row = B.key(yr, y)
        assert ch.series[0].values[i] == pytest.approx(row["survivors"] / 100)
        assert ch.series[1].values[i] == pytest.approx(row["qqq"] / 100)


def test_distance_from_peak_counts(deck):
    _, prs, _ = deck
    ch = next(sh.chart for sh in _charts(prs.slides[7]) if sh.name == "Chart: distance from peak")
    vals = ch.series[0].values
    assert sum(vals) == 98
    deep = 0
    for i, pt_val in enumerate(vals):
        fill = ch.series[0].points[i].format.fill
        if str(fill.fore_color.rgb) == B.VERMILLION:
            deep += pt_val
    assert deep == N["narrow_market"]["n_stocks_20_below_peak"]


def test_crash_chart_all_rose_since_2003(deck):
    _, prs, _ = deck
    ch = _charts(prs.slides[6])[0].chart
    before, during = ch.series[0].values, ch.series[1].values
    assert len(before) == N["crash_correlation"]["since_2003_n"]
    assert sum(d > b for b, d in zip(before, during)) == N["crash_correlation"]["since_2003_rose"]


def test_charts_and_tables_have_alt_text(deck):
    _, prs, _ = deck
    for i, s in enumerate(prs.slides, 1):
        for sh in s.shapes:
            if sh.has_chart or sh.has_table:
                descr = sh._element.xpath("./*[1]/p:cNvPr")[0].get("descr")
                assert descr and len(descr) > 30, (i, sh.name)


def test_sections_cover_every_slide_once(deck):
    _, prs, _ = deck
    p14 = "{http://schemas.microsoft.com/office/powerpoint/2010/main}"
    sections = prs.part._element.findall(f".//{p14}section")
    assert [s.get("name") for s in sections] == ["Opening", "The four layers", "Today and the answer", "Appendix"]
    ids = [x.get("id") for s in sections for x in s.iter(f"{p14}sldId")]
    assert sorted(ids) == sorted(s.get("id") for s in prs.slides._sldIdLst)


def test_one_font_everywhere(deck):
    _, prs, _ = deck
    for s in prs.slides:
        for sh in s.shapes:
            if not sh.has_text_frame:
                continue
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    assert r.font.name == B.FONT, (sh.name, r.text)
    theme = prs.slide_master.part.part_related_by(
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme").blob.decode()
    assert 'typeface="Arial"' in theme and B.BLUE in theme and B.VERMILLION in theme


def test_p_value_formatting():
    assert B.pval(0.0003) == "p < 0.001"
    assert B.pval(0.0078) == "p = 0.008"
    assert B.pval(0.016) == "p = 0.016"
    assert B.pval(0.0969) == "p = 0.10"


@pytest.mark.skipif(not layout_check.fonts_available(), reason="needs macOS Arial font files")
def test_layout_has_no_overflow_or_collisions(deck):
    path, _, _ = deck
    assert layout_check.check(path) == []


def test_title_placeholders_have_a_real_position(deck):
    """Regression: setting only top/height on the title slide left it at x = 0, width 0."""
    _, prs, _ = deck
    t = prs.slides[0].shapes.title
    assert t.left is not None and t.width is not None and t.width > 0
    assert t._element.find(qn("p:spPr")) is not None
