"""One entry point for the whole project.

    .venv/bin/python main.py all          # data -> charts -> deck -> tests (no dashboard)
    .venv/bin/python main.py data         # rebuild data/processed/ from the raw CSV (+ 11 validation checks)
    .venv/bin/python main.py notebooks    # execute notebooks/py/*.py into notebooks/*.ipynb
    .venv/bin/python main.py charts       # export the 27 charts (PNG + interactive HTML) to exports/
    .venv/bin/python main.py deck         # build presentation/Hindsight_Is_20.pptx + speaker_notes.md
    .venv/bin/python main.py test         # run the pytest suite
    .venv/bin/python main.py story        # print the headline numbers the story rests on
    .venv/bin/python main.py dashboard    # start the Dash app on http://127.0.0.1:8050
    .venv/bin/python main.py check        # confirm every Phase 8 deliverable is present
    .venv/bin/python main.py package      # zip the project for submission into dist/ (no .venv)

The external QQQ / sector files are already in data/external/; refresh them with
scripts/fetch_external_data.py (needs internet) only if you want newer data.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def step_data() -> int:
    import build_dataset
    return build_dataset.main()


def step_notebooks() -> int:
    import build_notebooks
    return build_notebooks.main()


def step_charts() -> int:
    import export_charts
    export_charts.export(png=True)
    return 0


def step_deck() -> int:
    from presentation.build_deck import build
    build()
    return 0


def step_test() -> int:
    return subprocess.call([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=ROOT)


def step_story() -> int:
    from src.story import story_numbers
    print(json.dumps(story_numbers(), indent=2, default=str))
    return 0


def step_dashboard() -> int:
    from dashboard.app import app
    print("Dashboard: http://127.0.0.1:8050  (Ctrl+C to stop)")
    app.run(host="127.0.0.1", port=8050, debug=False)
    return 0


# Phase 8: each required deliverable and the files (or folder + minimum file count) that prove it exists.
DELIVERABLES = [
    ("Thoroughly analysed dataset", ["notebooks/01_data_understanding.ipynb", "data/README.md",
                                     "data/processed/data_quality_report.csv"]),
    ("Complete exploratory data analysis", ["notebooks/03_exploratory_analysis.ipynb", ("exports/charts/eda", 10)]),
    ("Feature-engineered dataset", ["data/processed/stock_daily.parquet", "data/processed/market_daily.parquet",
                                    "data/processed/stock_summary.parquet", "notebooks/02_feature_engineering.ipynb"]),
    ("5-8 potential insights", ["notebooks/04_story_discovery.ipynb", "FINAL_REPORT.md"]),
    ("One central story", ["docs/story_brief.md", "exports/story_numbers.json"]),
    ("Supporting visualisations", [("exports/charts/final", 27), "docs/visual_design.md"]),
    ("Interactive Plotly Dash dashboard", ["dashboard/app.py", "dashboard/layout.py", "dashboard/callbacks.py"]),
    ("Storytelling slides (PPTX)", ["presentation/Hindsight_Is_20.pptx", "presentation/speaker_notes.md"]),
    ("Organised Python project", ["main.py", "src/analysis.py", "src/story.py", ("tests", 3)]),
    ("requirements.txt", ["requirements.txt", "requirements-lock.txt"]),
    ("README with installation and execution", ["README.md"]),
    ("Interactive HTML charts", [("exports/interactive_html", 27)]),
    ("Methodology, story reasoning, design, accessibility, limitations",
     ["FINAL_REPORT.md", "docs/methodology.md"]),
]


def missing_deliverables() -> list[str]:
    missing = []
    for _, items in DELIVERABLES:
        for item in items:
            if isinstance(item, tuple):
                folder, n = ROOT / item[0], item[1]
                found = len([f for f in folder.glob("*") if f.is_file()]) if folder.is_dir() else 0
                if found < n:
                    missing.append(f"{item[0]}/ ({found} files, expected at least {n})")
            elif not (ROOT / item).is_file() or (ROOT / item).stat().st_size == 0:
                missing.append(item)
    return missing


def step_check() -> int:
    missing = set(missing_deliverables())
    for i, (name, items) in enumerate(DELIVERABLES, 1):
        bad = [m for m in missing if any(str(it if isinstance(it, str) else it[0]) in m for it in items)]
        print(f"{'✗' if bad else '✓'} {i:2d}. {name}" + (f"  — missing: {', '.join(bad)}" if bad else ""))
    if missing:
        print("\nSome deliverables are missing: run `main.py all` (and `main.py notebooks`) to rebuild them.")
    return 1 if missing else 0


SKIP_DIRS = {".venv", "__pycache__", ".pytest_cache", ".ipynb_checkpoints", "dist", ".git"}


def step_package(include_data: bool = True) -> int:
    """Zip the project (code, docs, outputs, data) into dist/ for submission; the venv is left out."""
    if step_check():
        return 1
    out = ROOT / "dist" / f"{ROOT.name}.zip"
    out.parent.mkdir(exist_ok=True)
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(ROOT.rglob("*")):
            rel = f.relative_to(ROOT)
            if not f.is_file() or SKIP_DIRS & set(rel.parts) or f.name == ".DS_Store":
                continue
            if not include_data and rel.parts[:2] in {("data", "raw"), ("data", "processed")}:
                continue
            z.write(f, Path(ROOT.name) / rel)
            n += 1
    print(f"\nwrote {out.relative_to(ROOT)}: {n} files, {out.stat().st_size / 1e6:.0f} MB")
    return 0


STEPS = {"data": step_data, "notebooks": step_notebooks, "charts": step_charts, "deck": step_deck,
         "test": step_test, "story": step_story, "dashboard": step_dashboard, "check": step_check,
         "package": step_package}
PIPELINE = ["data", "charts", "deck", "test", "check"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=[*STEPS, "all"], help="what to run")
    ap.add_argument("--no-data", action="store_true",
                    help="package: leave out data/raw and data/processed (100 MB); rebuild them with `main.py data`")
    args = ap.parse_args(argv)
    for name in PIPELINE if args.command == "all" else [args.command]:
        t0 = time.time()
        print(f"\n== {name} ==")
        code = step_package(include_data=not args.no_data) if name == "package" else STEPS[name]()
        if code:
            print(f"== {name} failed (exit {code}) ==")
            return code
        print(f"== {name} done in {time.time() - t0:.1f}s ==")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
