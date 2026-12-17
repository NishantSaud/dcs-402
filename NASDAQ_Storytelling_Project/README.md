# NASDAQ-100 Storytelling Project

An evidence-based data story about 26 years of NASDAQ-100 stocks (2000–2026), delivered as an interactive Plotly Dash dashboard and a slide presentation.

> **Status:** complete (all 8 phases). The central story is *"Hindsight Is 20%"*. **Start with [`FINAL_REPORT.md`](FINAL_REPORT.md)**: it lists every deliverable and where it is, the ranked insights, why this story, the preattentive, Gestalt and colour-accessibility choices, and the limitations and future improvements. Further detail: `docs/story_brief.md`, `docs/methodology.md`, `docs/visual_design.md`.

## How to run

### 1. One-time setup

You need **Python 3.12** (check with `python3.12 --version`) and an internet connection for the install. Open a terminal **in this project folder**, then create a virtual environment:

```bash
python3.12 -m venv .venv
```

Install the exact package versions the project was tested with (takes a few minutes):

```bash
.venv/bin/pip install -r requirements-lock.txt
```

The course dataset must be at `data/raw/NASDAQ100_Historical_Data.csv`; it is already there in this copy. The QQQ benchmark and sector labels are already in `data/external/`.

> **Windows:** use `py -3.12 -m venv .venv`, then replace `.venv/bin/python` with `.venv\Scripts\python` (and `.venv/bin/pip` with `.venv\Scripts\pip`) in every command below.

### 2. Open the dashboard (the main deliverable)

```bash
.venv/bin/python main.py dashboard
```

Open <http://127.0.0.1:8050> in a browser. Start with **The story** tab, then explore the other tabs. Press `Ctrl+C` in the terminal to stop it.

### 3. Open the other outputs (no command needed)

| What | Where |
|---|---|
| Slide deck (open in PowerPoint, Keynote or Google Slides) | `presentation/Hindsight_Is_20.pptx`; the speaker notes are inside it and in `presentation/speaker_notes.md` |
| Dashboard demo script (about 4 min) | `presentation/dashboard_speaker_notes.md` |
| Interactive charts (open in any browser) | `exports/interactive_html/index.html` |
| Static charts | `exports/charts/final/` (report) and `exports/charts/slides/` |
| Analysis notebooks | `notebooks/01–04_*.ipynb` (open with `.venv/bin/jupyter lab`) |
| Written report | `FINAL_REPORT.md` |

### 4. Rebuild everything from the raw data (optional)

The outputs are already built. To regenerate them and run all tests (about 2–3 minutes):

```bash
.venv/bin/python main.py all
```

This runs `data` → `charts` → `deck` → `test` → `check` and stops at the first failure.

| Command | What it does |
|---|---|
| `main.py data` | Cleans the raw CSV, engineers features, writes `data/processed/`, runs 11 validation checks |
| `main.py notebooks` | Re-executes the four analysis notebooks |
| `main.py charts` | Exports the 27 charts as PNG and interactive HTML |
| `main.py deck` | Rebuilds the slide deck and speaker notes |
| `main.py test` | Runs the test suite |
| `main.py story` | Prints every headline number the story uses |
| `main.py check` | Confirms every Phase 8 deliverable is present |
| `main.py package` | Zips the project for submission into `dist/` (adds `--no-data` to leave out the 100 MB of data) |
| `main.py dashboard` | Starts the dashboard |

**Troubleshooting**
- *Port 8050 is in use:* another dashboard is still running; stop it with `Ctrl+C` in its terminal.
- *The dashboard looks unstyled:* the styling loads from a CDN; connect to the internet and reload.
- *`main.py charts` fails on PNG export:* Plotly's image export (Kaleido 1.x) needs Google Chrome. Install Chrome, or run `.venv/bin/kaleido_get_chrome`.

`requirements.txt` lists the direct dependencies with minimum versions; `requirements-lock.txt` pins the exact versions the project was tested with.

## The slide deck

`presentation/Hindsight_Is_20.pptx` has 11 slides (16:9): 10 for a talk of about 15 minutes, plus a backup appendix with the statistical tests and limitations. Speaker notes are inside the deck and also in `presentation/speaker_notes.md`. All charts are native PowerPoint charts, so they stay editable. Their data is read from the same story figures the dashboard shows. Rebuild the deck after any data change:

```bash
.venv/bin/python -m presentation.build_deck
```

```bash
.venv/bin/python -m presentation.layout_check      # measures text fit and overlaps with Arial's real metrics
```

## Run the dashboard

```bash
.venv/bin/python -m dashboard.app
```

Then open <http://127.0.0.1:8050>. The dashboard starts in about 3 seconds. Charts are cached after their first view.
Styling (Bootstrap 5) loads from the jsDelivr CDN, so without internet the dashboard still works but looks unstyled.

| Tab | What it answers |
|---|---|
| The story | The full *Hindsight Is 20%* narrative: hero numbers, four beats, the twist, three takeaways |
| Performance | KPIs vs QQQ, price with moving averages, growth of $1 vs other stocks, monthly heatmap |
| Risk | Drawdowns, rolling volatility, extreme days, correlation between the chosen stocks and over time |
| Volume | Unusual-volume days (chart + table), volume vs size of moves, money traded per year |
| Compare & sectors | Risk-return map (click a stock to focus it), sector comparisons, market breadth, seasonality |
| Data & method | Sortable screener of all 98 stocks, downloads (CSV/JSON), methodology and limitations |

## Reproduce the data pipeline

Run these from the project root:

```bash
.venv/bin/python scripts/fetch_external_data.py      # downloads QQQ + sector labels (already done; data/external/)
```

```bash
.venv/bin/python scripts/validate_external_data.py   # 10 checks on the external data
```

```bash
.venv/bin/python scripts/build_dataset.py            # cleans, engineers features, writes data/processed/*.parquet, runs 11 checks
```

```bash
.venv/bin/python scripts/build_notebooks.py          # regenerates + executes notebooks from notebooks/py/*.py
```

```bash
.venv/bin/python scripts/export_charts.py            # 27 charts -> exports/charts/{final,slides}/*.png + exports/interactive_html/
```

```bash
.venv/bin/python -m pytest -q                        # chart, dashboard and deck tests (charts, palette, numbers, callbacks, slides)
```

## Project layout

```
main.py                   one entry point: data, notebooks, charts, deck, test, story, dashboard, all
data/
  raw/            course dataset (never modified)
  external/       QQQ benchmark, sector map (see data/README.md for sources & caveats)
  processed/      Parquet tables produced by build_dataset.py
notebooks/
  01_data_understanding.ipynb   structure, integrity checks, data problems and decisions
  02_feature_engineering.ipynb  feature dictionary, examples, correctness checks
  03_exploratory_analysis.ipynb 12 analytical questions, each with a chart and a statistical test
  04_story_discovery.ipynb      candidate ranking, robustness checks, selected story, storyboard
  py/                           plain-Python sources of the notebooks (edit these, then build_notebooks.py)
docs/
  story_brief.md          the central story, beats, numbers, caveats (reference for dashboard + slides)
  visual_design.md        colour, pre-attentive and Gestalt choices, and the reasoning for every chart
  methodology.md          data work, how each claim was tested, design choices, limitations
src/
  config.py               paths and every analytical threshold in one place
  data_loader.py          typed loaders (processed tables are cached)
  preprocessing.py        integrity checks, exclusions, quality flags, sector groups
  feature_engineering.py  stock, market, sector, period and summary features
  analysis.py             statistical analyses used by notebooks, dashboard and slides
  validation.py           independent recomputation checks for features
  story.py                single source of truth for every headline number in the story
  charts/
    theme.py              Plotly template, palette roles, labelling helpers, dashboard/slide re-targeting
    story.py              the 10 story charts (one function per beat)
    explore.py            17 parameterised analytical charts for the dashboard
  style.py                one colour-blind-safe visual system for every chart
dashboard/
  app.py                  entry point (python -m dashboard.app); exposes `server` for a WSGI host
  data.py                 loads the tables once, caches every figure, turns chart errors into messages
  layout.py               header, filter bar, the story tab and the five analysis tabs
  components.py           chart card (title, controls, table view, source), KPI card
  callbacks.py            all interactivity and cross-filtering
  assets/style.css        dashboard styling (same palette roles as the charts)
scripts/                  pipeline entry points
presentation/
  build_deck.py           builds Hindsight_Is_20.pptx + speaker_notes.md (python-pptx, native charts)
  layout_check.py         text-fit and overlap check using Arial's font metrics
  Hindsight_Is_20.pptx    the deck (11 slides, speaker notes, alt text on every chart)
  speaker_notes.md        the talk script, slide by slide
tests/                    pytest suite (test_charts.py, test_dashboard.py, test_deck.py)
exports/charts/eda/       PNG charts saved by the notebooks (matplotlib)
exports/charts/final/     complete Plotly charts, PNG @2x
exports/charts/slides/    slide versions (no title/source, larger type)
exports/interactive_html/ interactive charts; open index.html (works offline)
exports/story_numbers.json  every headline number, as used by notebooks, charts and slides
```

## Key data decisions

- **Analysis universe: 98 tickers.** AZN is excluded because its price series is stale (1,459 zero-volume days). GOOG is excluded because it duplicates GOOGL.
- **Daily-return statistics use only returns whose previous price is ≥ $1.** Prices are rounded to whole cents, so below $1 about 41% of daily returns show as exactly zero.
- **QQQ is the market benchmark.** The file holds only today's survivors, which would otherwise make the market look like it grew 20.4% a year instead of 8.1%.

The full rationale and evidence are in `data/README.md` and notebook 01.
