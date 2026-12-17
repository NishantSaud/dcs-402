"""Export every Plotly chart as static images and stand-alone interactive HTML.

Outputs
-------
exports/charts/final/<name>.png      complete chart (title, subtitle, source), 1200 px wide @2x
exports/charts/slides/<name>.png     slide version: no title/source (the slide carries them), larger type
exports/interactive_html/<name>.html interactive chart (hover, zoom, legend toggles); works offline
exports/interactive_html/index.html  gallery linking every chart, grouped by story beat

Run from the project root:
    .venv/bin/python scripts/export_charts.py            # everything
    .venv/bin/python scripts/export_charts.py --no-png   # HTML only (fast)
"""
from __future__ import annotations

import argparse
import html
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import plotly  # noqa: E402
import plotly.graph_objects as go  # noqa: E402

from src import config  # noqa: E402
from src.charts import explore as E, story as S  # noqa: E402
from src.charts.theme import for_slide  # noqa: E402

FINAL_DIR = config.CHART_DIR / "final"
SLIDE_DIR = config.CHART_DIR / "slides"
HTML_DIR = config.HTML_DIR


def _plotly_js(target: Path) -> None:
    """One shared copy of plotly.min.js next to the HTML files, so they work offline and stay small."""
    src = Path(plotly.__file__).parent / "package_data" / "plotly.min.js"
    shutil.copyfile(src, target / "plotly.min.js")


def export(png: bool = True) -> list[dict]:
    for d in (FINAL_DIR, SLIDE_DIR, HTML_DIR):
        d.mkdir(parents=True, exist_ok=True)
    _plotly_js(HTML_DIR)
    entries = [(name, f, beat, slide) for name, (f, slide, beat) in S.STORY_FIGURES.items()]
    entries += [(name, f, "Explore", None) for name, f in E.EXPLORE_FIGURES.items()]
    rows = []
    for name, build, beat, slide in entries:
        t0 = time.time()
        fig = build()
        height = fig.layout.height or 480
        # Fixed 1,200 px width: Plotly cannot re-wrap titles to a narrow window, so the HTML keeps the
        # reviewed layout (wide screens centre it, narrow ones scroll) instead of clipping subtitles.
        page = go.Figure(fig).update_layout(width=1200, height=height)
        page.write_html(HTML_DIR / f"{name}.html", include_plotlyjs="directory", full_html=True,
                        config={"displaylogo": False, "responsive": False,
                                "toImageButtonOptions": {"format": "png", "filename": name, "scale": 2}})
        if png:
            fig.write_image(FINAL_DIR / f"{name}.png", width=1200, height=height, scale=2)
            if slide is not None:
                for_slide(fig).write_image(SLIDE_DIR / f"{name}.png", scale=2)
        rows.append({"name": name, "beat": beat, "slide": slide, "title": fig.layout.title.text})
        print(f"{name:32s} {time.time() - t0:5.1f}s")
    _gallery(rows)
    return rows


def _gallery(rows: list[dict]) -> None:
    items = []
    for beat in dict.fromkeys(r["beat"] for r in rows):
        items.append(f"<h2>{html.escape(beat)}</h2><ul>")
        for r in (r for r in rows if r["beat"] == beat):
            slide = f" <span class='tag'>slide {r['slide']}</span>" if r["slide"] else ""
            items.append(f"<li><a href='{r['name']}.html'>{r['title']}</a>{slide}</li>")
        items.append("</ul>")
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Hindsight Is 20% · interactive charts</title>
<style>
body {{ font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; color: #1A1A1A; max-width: 860px; margin: 40px auto; padding: 0 20px; line-height: 1.5; }}
h1 {{ font-size: 26px; margin-bottom: 4px; }} h2 {{ font-size: 17px; margin-top: 28px; border-bottom: 1px solid #E6E6E6; padding-bottom: 4px; }}
p {{ color: #5F5F5F; margin-top: 0; }} a {{ color: #0072B2; text-decoration: none; }} a:hover {{ text-decoration: underline; }}
li {{ margin: 6px 0; }} .tag {{ font-size: 12px; color: #5F5F5F; background: #F2F2F2; border-radius: 4px; padding: 1px 6px; margin-left: 6px; }}
</style></head><body>
<h1>Hindsight Is 20%</h1>
<p>Interactive charts from the NASDAQ-100 storytelling project. Hover for exact values, drag to zoom, double-click to reset,
click legend entries to show or hide series. Data: course NASDAQ-100 dataset (3 Jan 2000 – 18 Feb 2026); QQQ from Yahoo Finance.</p>
{''.join(items)}
</body></html>"""
    (HTML_DIR / "index.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-png", action="store_true", help="skip static images (HTML only)")
    args = ap.parse_args()
    export(png=not args.no_png)
