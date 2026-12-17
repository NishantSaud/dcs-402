# Hindsight Is 20%: final report

*What 26 years of NASDAQ-100 data reveal, and hide, about winning in the stock market.*

This report is the Phase 8 hand-in. Section 1 maps each required deliverable to its files. Sections 2–8 give the explanations the brief asks for. Every number comes from `src/story.py` (`story_numbers()`, also saved in `exports/story_numbers.json`), and the same numbers feed the notebooks, the dashboard and the slides. To confirm every deliverable is present, run `.venv/bin/python main.py check`.

## 1. Deliverables

| # | Deliverable | Where |
|---|---|---|
| 1 | Thoroughly analysed dataset | `notebooks/01_data_understanding.ipynb`, `data/README.md` (columns, data problems, decisions), `data/processed/data_quality_report.csv` |
| 2 | Complete exploratory data analysis | `notebooks/03_exploratory_analysis.ipynb`; 17 EDA figures in `exports/charts/eda/` |
| 3 | Feature-engineered dataset | `data/processed/*.parquet` (6 tables), built by `src/feature_engineering.py`, explained in `notebooks/02_feature_engineering.ipynb`, checked by 11 validation tests |
| 4 | 5–8 potential insights | Section 3 below (8 candidates, scored and ranked); evidence in `notebooks/04_story_discovery.ipynb` |
| 5 | One central story | *Hindsight Is 20%*: section 4 below and `docs/story_brief.md` |
| 6 | Supporting visualisations | 27 final charts in `exports/charts/final/`, plus slide versions in `exports/charts/slides/`; the reason for each chart is in `docs/visual_design.md` |
| 7 | Interactive Plotly Dash dashboard | `dashboard/` (6 tabs, cross-filtering, table views, downloads); run `main.py dashboard` |
| 8 | Storytelling slides (PPTX) | `presentation/Hindsight_Is_20.pptx` (11 slides, speaker notes) and `presentation/speaker_notes.md` |
| 9 | Organised Python project | `src/` (analysis), `scripts/` (pipeline), `dashboard/`, `presentation/`, `tests/` (154+ tests), `main.py` |
| 10 | requirements.txt | `requirements.txt` (minimum versions), `requirements-lock.txt` (exact tested versions) |
| 11 | README with installation and execution | `README.md` ("How to run") |
| 12 | Interactive HTML charts | `exports/interactive_html/` (27 charts plus `index.html`) |

## 2. Analytical methodology (short version)

The full version is in `docs/methodology.md`.

1. **Inspect before analysing.** The course file holds daily prices for 100 of today's NASDAQ-100 companies (3 Jan 2000 – 18 Feb 2026, 514,075 rows). Two tickers were excluded: AZN (stale prices) and GOOG (a duplicate of GOOGL). That leaves 98.
2. **Add a benchmark.** The file contains only today's members, so QQQ, the fund investors could actually buy, was added from Yahoo Finance as "the real index".
3. **Clean honestly.** Returns use dividend-adjusted prices. Because prices are rounded to the cent, daily returns are used only when the previous price was at least $1.
4. **Engineer features:** returns, moving averages, rolling volatility, drawdowns, relative volume, beta, breadth, rolling correlation and per-stock summaries. 11 automated checks recompute them independently.
5. **Explore, then rank.** EDA produced eight candidate findings, each scored on significance, relevance, clarity and story potential.
6. **Test every claim.** Rank-based tests (sign, Wilcoxon, Spearman, Kruskal–Wallis), because returns have fat tails, plus a robustness check per claim. Results that were not significant are reported, not hidden.
7. **No forecasting and no machine learning.** No question in the story needed them, and the brief warns against decoration.

## 3. The potential insights (ranked)

Each finding is scored 1–5 on significance, relevance, clarity and story potential (maximum 20).

| Rank | Finding | Evidence | Score | Use |
|---|---|---|---|---|
| 1 | **Winners are rare.** A handful of stocks created most of the wealth | Top 5 of 55 stocks = 78% of the final money; median 16× vs mean 118× | 20 | Story layer 2 |
| 2 | **The price of winning.** Nearly every big winner first crashed | Median worst fall −76%; NVDA −89%, AMZN −93%; 42 of 98 lost more than 80% | 20 | Story layer 3 |
| 3 | **Survivorship illusion.** Today's leaders grew far faster than the market investors owned | 20.4%/yr vs 8.1%/yr; in 2000, survivors +14% while QQQ fell 38% | 19 | **The frame of the story** (layer 1) |
| 4 | **The long road back.** Recovery can take decades | QQQ took 14.9 years to regain its 2000 peak; MU 21.5 years, AMD 19.5 | 17 | Merged into layer 3 |
| 5 | **Narrow leadership now.** The index is near a record while most stocks lag | QQQ 5% below its peak; 54 of 98 stocks more than 20% below theirs | 17 | The twist |
| 6 | **No place to hide.** In crashes, stocks fall together | Correlation rose in 7 of 7 bear markets since 2003 (p = 0.008); COVID 0.31 → 0.79 | 15 | Story layer 4 |
| 7 | **Volume signals size, not direction.** | Heavy trading goes with big moves in 98 of 98 stocks, but up-days stay at about 50% at every volume level | 14 | Dashboard only |
| 8 | **Fat tails.** Extreme days are far more common than a bell curve predicts | 45 days beyond ±4 standard deviations vs 0.4 expected | 12 | Dashboard context; the reason for rank-based tests |

Three popular ideas were tested and **not** supported, so they stay out of the story:
- riskier stocks earned more (p = 0.10);
- there is a best month to invest (p = 0.37);
- some sectors grow faster over the long run (p = 0.15).

## 4. Why this story

**Central question:** *Today's NASDAQ-100 companies grew about 20% a year since 2000. Why did the NASDAQ-100 that investors actually owned grow only 8%?*

**Answer:** the 20% is a hindsight illusion built from four layers: survivors only, rare winners, painful crashes, and no place to hide.

- **It ties the top findings into one explanation.** Survivorship ranked third, not first, but it was chosen as the frame because it poses the question the other findings answer. Rare winners and painful crashes then become layers of one story rather than separate facts.
- **It is counter-intuitive.** It uses a dataset that seems to say "tech made everyone rich" to show why that impression misleads.
- **It is a data-literacy lesson,** which suits a data-storytelling course: the key insight is about *how the data was built*, and "who is missing?" applies to any dataset.
- **It is human.** Every drawdown asks the audience, "Would you have held on?"
- **It is timely.** Today's concentrated market is a live example.
- **It is robust.** Every headline survived an alternative method or cohort.

## 5. Preattentive attributes used

Preattentive attributes are what the eye picks up before conscious reading, in roughly a quarter of a second.

| Attribute | How it is used | Example |
|---|---|---|
| **Colour hue** | One vermillion highlight per chart marks "the point"; everything else is grey or the two fixed series colours | The top 5 stocks on the wealth curve; crash-time correlation bars |
| **Lightness (intensity)** | Grey context recedes, so the highlight stands out without hiding data | Light grey for the 50 other stocks; pale pre-2003 dots |
| **Position and length** | Numbers are carried by positions on a common axis and by bar lengths, the encodings people judge most accurately | Before/during correlation bars; index vs median-stock bars |
| **Size** | Hero numbers are 80 pt on the slides and the largest text in the dashboard, so the hook is read first | $127 vs $7.57 |
| **Shape** | A second cue besides colour in the risk-return map (one symbol per sector) | Dashboard Compare tab |
| **Enclosure** | Shaded bands mark bear markets and the dot-com crash | Growth and drawdown charts |

## 6. Gestalt principles used

| Principle | How it is used |
|---|---|
| **Proximity** | Labels sit at line ends and next to bars, so most charts need no legend; each stat sits directly above its label |
| **Similarity** | The same colour means the same thing everywhere: QQQ is always near-black, survivors always blue, vermillion always "the point" |
| **Common region (enclosure)** | Cards group related numbers on slides and in the dashboard; shaded periods group "during the crash" |
| **Connection** | Lines join each bear market's before and during values; connector arrows link the data-pipeline steps on slide 3 |
| **Continuity** | Small multiples (NVIDIA, Amazon, Apple) share one time axis and scale, so the eye runs straight down them |
| **Figure/ground** | Hairline grids, no borders, no 3-D and no shadows, so the data is the figure |
| **Common fate / ordering** | Story beats are numbered 1–4 with the same circle motif in the dashboard and the deck, so they read as one sequence |

## 7. Colour accessibility decisions

- **Colour-blind-safe palette.** All colours come from the Okabe–Ito palette, designed to stay distinguishable for the common forms of colour blindness.
- **No red vs green.** Gains and losses use blue ↔ grey ↔ vermillion, because red/green is unreadable for about 8% of men.
- **Validated, not eyeballed.** The palette was run through a colour validator (lightness band, chroma, normal-vision and colour-blind separation, contrast). One pair, purple vs green, is too close for deuteranopes (ΔE 7.6), so wherever both appear, a second cue is added: shape or a direct label.
- **Colour never works alone.** Orange and sky blue have under 3:1 contrast on white, so they always come with a label, legend or hover text. Every dashboard chart has a table view, and every deck chart has alt text for screen readers.
- **One accent, reserved.** Vermillion is never given to a stock, so it keeps a single meaning: "look here" or "loss".
- **Readable sizes.** Slide body text is 13–16 pt and labels and sources 10–12 pt, on high-contrast backgrounds. Charts made for slides use 1.3× larger text.

## 8. Limitations and future improvements

### Limitations

1. **Survivorship is the subject and the main weakness.** Only today's members are in the data, so every single-stock figure describes winners; failed companies are missing.
2. **Survivorship and weighting are mixed.** The survivor basket is equal-weighted while QQQ is size-weighted. Without market-cap data the two effects can't be separated exactly.
3. **Rounded prices.** Early prices below $1 are imprecise, so the NVDA and MNST multiples are approximate (about ±6% and ±13%).
4. **Correlation is not causation.** The crash finding shows that stocks fell together, not why, and it does not hold for the dot-com waves.
5. **Sector labels are today's,** not the ones that applied in 2000.
6. **Small samples.** Seven bear markets since 2003 is a small number; the evidence is suggestive, not conclusive.
7. **Sharpe and Sortino ratios assume a 0% risk-free rate.**
8. **History, not advice.** Nothing here forecasts prices; "a narrow market today" describes 18 Feb 2026 only.
9. **The deck was not rendered to images during development.** Text fit was measured with font metrics, but chart interiors still need a look in PowerPoint or Keynote.

### Future improvements

1. **Point-in-time index membership,** including delisted companies (e.g. CRSP data), to measure survivorship bias exactly instead of through the QQQ comparison.
2. **Market-cap data,** to build a size-weighted survivor basket and split the 12-point gap into its survivorship and weighting parts.
3. **Unrounded prices** for the early years, to make sub-$1 returns and early multiples exact.
4. **A risk-free rate series** (e.g. 3-month Treasury bills) for proper Sharpe and Sortino ratios.
5. **Out-of-sample checks** of the crash-correlation result on other markets (S&P 500, European indices), to get more bear markets than 13.
6. **Historical sector classifications,** so sector comparisons reflect what companies were at the time.
7. **Deploying the dashboard** (e.g. on Render with gunicorn) with a scheduled data refresh, so it does not need a local Python setup.
8. **Automated visual tests** that render the deck and dashboard to images (LibreOffice and a headless browser) on every change.
9. **A full accessibility audit** of the dashboard: keyboard navigation and screen-reader testing.
