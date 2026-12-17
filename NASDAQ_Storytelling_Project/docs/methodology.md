# Methodology, design choices and limitations

This document explains how *Hindsight Is 20%* was built: the data work, the analysis behind each claim, why the visuals look the way they do, and what the project cannot tell you. Every number quoted here is produced by `src/story.py` (`story_numbers()`), and the same function feeds the dashboard and the slide deck.

## 1. Data

| Item | Detail |
|---|---|
| Main file | `data/raw/NASDAQ100_Historical_Data.csv`: daily Open/High/Low/Close/Adj Close/Volume for 100 tickers, 3 Jan 2000 – 18 Feb 2026, 514,075 rows, 6,571 trading days. Never edited. |
| Benchmark | QQQ (the ETF that tracks the NASDAQ-100) from Yahoo Finance, same days, dividends included in Adj Close. It stands in for "the index investors could actually buy". |
| Sector labels | Yahoo Finance sectors for all 100 tickers (Nasdaq ICB kept only as a cross-reference). |
| Analysis universe | 98 tickers: **AZN** dropped (stale, mostly zero-volume prices), **GOOG** dropped (same company as GOOGL, correlation 0.997). |

Full column conventions and data issues are in `data/README.md`.

## 2. Cleaning and feature engineering (`src/`, `scripts/build_dataset.py`)

1. **Returns use `Adj Close`** (split- and dividend-adjusted).
2. **The $1 rule.** The file rounds prices to the cent, so below $1 a single tick is a 1–10% "move" and 41% of returns are exactly zero. Daily returns are used only when the previous Adj Close is at least $1. Long-run multiples that start below $1 (NVDA, MNST) are reported as approximate.
3. **Features per stock and day:** daily and log returns; 7/30/50/200-day moving averages; 21- and 63-day rolling volatility; drawdown from the running peak; relative volume against the trailing 50-day median (≥ 3× = a volume spike); 252-day rolling beta against QQQ.
4. **Market features:** QQQ returns and drawdown; an **equal-weight survivor basket** that holds every available stock in equal amounts, rebalanced daily; breadth (share of stocks that rose, and share above their 200-day average); 126-day average pairwise correlation.
5. **Summary per stock:** total return, CAGR, annualised volatility, Sharpe and Sortino (risk-free rate 0), maximum drawdown, time spent more than 20% below peak, recovery times.
6. **Validation.** `scripts/build_dataset.py` runs 11 independent checks (row counts, no infinite values, compounded returns, drawdowns never above zero, and direct recomputation of moving averages, volatility, relative volume and beta on a sample) and stops if any fails. The QQQ file passes 10 checks of its own.

## 3. How each claim was tested

The story makes five claims. Each was checked with the simplest method that answers the question, plus at least one robustness check.

| Claim | Method | Result | Robustness check |
|---|---|---|---|
| 1. The data only remembers survivors | Growth of $1 in the survivor basket vs QQQ, 3 Jan 2000 → 18 Feb 2026; returns by calendar year | $127 (20.4%/yr) vs $7.57 (8.1%/yr). In 2000: +14.1% vs −38.4% | The gap shrinks steadily as the start year moves later (12.3 → 3.2 points a year from 2000 to 2020), which is what survivorship bias predicts |
| 2. A few stocks made most of the money | Buy $1 of each of the 55 stocks listed on 3 Jan 2000; rank by final value; cumulative share | Top 5 = 78% of the money; 2 stocks = half; median 16× vs mean 118× | Same pattern for later cohorts: top-5 share 60% from 2005, 46% from 2010 |
| 3. Every big winner nearly died first | Maximum drawdown from the running peak per stock | Median worst fall −76%; 42 of 98 fell more than 80%; NVDA −89%, AMZN −93%, AAPL −81% | Cent-rounding error on these drawdowns is at most ±1 point (NVDA) |
| 4. In a crash, there is no place to hide | Bear markets in QQQ dated with the symmetric 20% rule (13 episodes). For each, average pairwise correlation of daily returns during the fall vs the same number of days just before it (a paired design) | Rose in 7 of 7 since 2003 (one-sided sign test p = 0.008); COVID 0.31 → 0.79; 9 of 13 overall (Wilcoxon p = 0.016) | Counting the near-tie in Oct 2007 as a tie still gives 6 of 6 (p = 0.016). It does **not** hold in the dot-com waves (2 of 6), which is reported |
| Twist: a narrow market today | Distance of each stock from its own record high on the last day; index vs median-stock return by year | QQQ 5% below its peak; 54 of 98 stocks more than 20% below theirs; 2024: index +25.6% vs median stock +9.0% | Shown for 2023, 2024 and 2025 |

**Why rank-based tests?** Daily returns have fat tails (45 days beyond ±4 standard deviations, against 0.4 expected under a normal distribution), so the project uses sign, Wilcoxon, Spearman and Kruskal–Wallis tests rather than t-tests or Pearson correlation.

**Results that were not significant are reported too:**
- More risk did not reliably mean more return (Spearman ρ = 0.18, p = 0.10, 82 stocks with 10+ years).
- There is no "best month" to invest (Kruskal–Wallis p = 0.37).
- Sectors do not differ significantly in long-run growth (p = 0.15), though they do differ in volatility (p < 0.001).

These results are in the dashboard and the deck's appendix, not in the main story.

**What was deliberately not done:** no price forecasting and no machine learning. The brief warns against using them for decoration, and none of the questions needed them. Every finding is descriptive and historical.

## 4. Design choices

**Story structure.** A classic arc: a hook (two hero numbers), a question ("why 20% vs 8%?"), four layers that each explain part of the gap, a present-day twist, an answer that recaps the four layers, and three takeaways. The dashboard's Story tab and the deck follow the same beats, so they tell the same story.

**Visual system** (details in `docs/visual_design.md`):
- **Colour has a job, not a decoration.** Near-black = the real index (QQQ), blue = today's survivors, vermillion = the one thing the viewer should look at (losses, the top 5, the crash period), grey = context. Colours come from the Okabe–Ito colour-blind-safe palette.
- **Preattentive highlighting.** Each chart greys out everything except the point of the chart, so the eye finds it first.
- **Gestalt grouping.** Direct labels replace legends where possible (proximity); small multiples share axes (similarity); cards group related numbers (enclosure).
- **Titles state the finding** ("A few stocks made most of the money"), not the chart type.
- **Log scales** are used for growth over 26 years and explained on the slide ("each step up the axis is ten times more money").
- **Plain language for non-finance readers:** drawdown is "how far below its previous high", correlation is "how much stocks move together (0 = independently, 1 = in lockstep)".

**Dashboard (Plotly Dash).** One Story tab for the guided narrative, plus five exploration tabs (Performance, Risk, Volume, Compare, Data). Filters sit in one sticky bar and drive every chart, and clicking a chart or a table row sets the focus stock (cross-filtering). Every chart has a table view and a CSV download. Processed data is cached in memory. Bad inputs show a message instead of crashing.

**Deck (python-pptx).** Native PowerPoint charts, not images, so values stay inspectable and editable. A dark title and closing slide frame white content slides; the numbered-circle motif marks the four layers. Every chart has alt text, and every slide has speaker notes with an "if asked" answer for each caveat.

## 5. Limitations

1. **Survivorship is the subject and the main weakness.** Only companies in the index today are in the file. Every single-stock figure (multiples, drawdowns, recovery times) describes winners, and the ones that went to zero are missing, so real drawdown statistics would be worse.
2. **Survivorship and weighting are mixed together.** The survivor basket is equal-weighted; QQQ is weighted by company size. There is no market-cap data to separate the two effects exactly. The 2000–02 years and the shrinking gap point to survivorship, but the split cannot be measured.
3. **Price rounding.** Prices are rounded to the cent. Daily moves below $1 are ignored, and early multiples for NVDA and MNST are approximate (roughly ±6% and ±13%).
4. **Correlation is not causation.** The crash finding shows that stocks fell together, not why. It also fails for the dot-com waves, possibly because the stocks that fell together then are the missing ones.
5. **Sectors are today's labels.** Companies get reclassified (Google and Meta were "technology" before Communication Services existed), so sector comparisons use a present-day grouping.
6. **The file is not an exact membership list.** CSCO, a current member, is missing; treat the tickers as "large NASDAQ-listed companies".
7. **Sharpe and Sortino assume a 0% risk-free rate** and are comparable only within this project.
8. **Bear-market dating depends on the rule.** A 20% threshold gives 13 episodes; a different threshold would give a different count (the headline uses the standard 20%).
9. **Small samples.** Seven post-2003 bear markets is a small number; the p-values are exact tests, but the evidence is suggestive rather than conclusive.
10. **History, not advice.** Nothing here forecasts prices or recommends investments. "A narrow market today" describes 18 Feb 2026 only.

## 6. Reproducibility

```bash
.venv/bin/python main.py all
```

This rebuilds the processed data, all charts, the deck, and runs the test suite (154 tests: charts, dashboard callbacks over HTTP, and deck content).
