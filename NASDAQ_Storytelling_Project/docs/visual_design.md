# Visual design: why each chart looks the way it does

Every chart in the project comes from `src/charts/` (Plotly). The **same function** draws a chart for the dashboard, the interactive HTML export and the slide image. Headline numbers come from `src/story.py`, so a figure cannot differ between deliverables. `tests/test_charts.py` checks these rules automatically for all 26 charts.

```bash
.venv/bin/python scripts/export_charts.py     # PNG (full + slide versions) and interactive HTML
.venv/bin/python -m pytest -q                 # 117 checks: builds, palette, no dual axes, numbers match the story
```

| Output | Folder | Use |
|---|---|---|
| Complete chart (title, subtitle, source), 2400 px wide | `exports/charts/final/` | report, README, backup slides |
| Slide version: no title/source (the slide carries them), 1.3× type | `exports/charts/slides/` | the PowerPoint deck |
| Interactive chart (hover, zoom, legend toggles), works offline | `exports/interactive_html/` (open `index.html`) | sharing, presenting live |

## 1. The visual system

### Colour has a job, not a decoration

| Role | Colour | Rule |
|---|---|---|
| **The real market (QQQ)** | near-black `#1A1A1A` | The reference everything is judged against, always the same colour |
| **Today's survivors** (stocks in the dataset) | blue `#0072B2` | The "hindsight" view |
| **The point of the chart** | vermillion `#D55E00` | Only the one thing the audience must see |
| Context | grey `#BDBDBD` | Everything else steps back |
| Gains ↔ losses | blue ↔ grey ↔ vermillion | Never red vs green (unreadable for ~8% of men) |
| Sectors | Okabe-Ito, fixed order | A sector keeps its colour on every chart; small sectors share grey "Other" |
| User-picked stocks (dashboard) | blue, orange, green, sky, purple, in pick order | Vermillion is never a stock colour, so it keeps meaning "the point" / "loss"; a stock keeps its colour while others are added or removed |

**Palette validation** (dataviz validator, light surface):
- lightness band, chroma floor and normal-vision separation all pass (closest pair ΔE 15.6);
- colour-blind separation of adjacent pairs passes (ΔE ≥ 9.6);
- across *all* pairs, purple vs green is 7.6 for deuteranopes, in the 6–8 band that is allowed only with a second cue. So sector scatter points also differ in **shape**, and sector lines and boxes are **directly labelled**;
- orange and sky blue have below 3:1 contrast on white, so they never carry meaning alone. They always have a label, legend or hover text.

### Pre-attentive attributes (what the eye sees before reading)

- **Hue for focus.** Vermillion marks one thing per chart (the top 5 winners, the stocks that lost more than 80%, crash-time correlation). The eye finds it in under a quarter of a second, before any reading.
- **Lightness for de-emphasis.** Grey context and lighter pre-2003 dots in the crash chart say "less important" without hiding the data.
- **Length and position** carry the numbers (bars, dots on a common axis), because they are the most accurately judged encodings.
- **Shape** is a backup for colour in the risk–return map (sector symbols).
- **Enclosure.** Grey bands mark bear markets and the dot-com crash.

### Gestalt principles

- **Proximity:** labels sit at the end of their line or bar, so legends are rarely needed (two lines named at their ends need no legend at all).
- **Similarity:** the same colour means the same entity on every chart and slide (QQQ is always near-black).
- **Common region (enclosure):** shaded crisis periods group "what happened during the crash".
- **Connection:** dumbbell lines join each bear market's *before* and *during* values into one unit.
- **Figure/ground:** a recessive hairline grid, no chart borders and no 3-D, so data is the figure.
- **Continuity:** small multiples share one time axis and one y-scale, so the eye runs straight down from NVIDIA to Amazon to Apple.

### Honesty rules

- **One y-scale per panel.** There are no dual-axis charts; measures with different units go in stacked panels (price + volume).
- **Log scales for growth**, where equal distances mean equal *percentage* changes. Without one, the 2000–2002 crash would be invisible next to later dollar gains. Each log chart says "log scale" on its axis.
- **Bars start at zero.** Histograms use fixed 5-point bins, so bar heights are comparable.
- **Titles state the finding** ("5 of 55 stocks created 78% of the wealth"); subtitles say exactly what is plotted and its units.
- **Non-significant results are labelled as such**, in the title or subtitle (sectors' returns, risk vs return, calendar months).
- **Rounded honestly:** large multiples are shown to 3 significant figures ($2,090, not $2,089), because prices below $1 are only accurate to a few percent.
- Every chart carries its source.

### Typography and layout

- Helvetica Neue / Arial. The title is 19 px semibold, left-aligned (where reading starts); the subtitle is 13 px grey; tick labels are 12 px grey.
- Slides scale every text element by 1.3× so it is readable from the back row.
- Dollar signs are HTML-escaped (Plotly otherwise turns `$…$` into maths), and negative numbers use a true minus sign "−" to match the axes.

## 2. Story charts: one per beat

| # | Question it answers | Chart and why | Focus (pre-attentive) | Slide |
|---|---|---|---|---|
| s01 | What did $1 become in today's stocks vs the index people could buy? | **Line, log scale.** Shows the whole 26-year path; the log scale keeps the 83% crash visible | Two series only, labelled at their ends ($127 vs $7.57); dot-com crash enclosed in grey; callouts for "fell 83%" and "back to its peak in Feb 2015" | 4 |
| s02 | How could today's stocks rise while the index crashed? | **Grouped bars** per year: a direct side-by-side of two numbers per year | Blue up vs black down is the whole message; the zero line is emphasised | 4 |
| s03 | Does the gap behave like survivorship bias? | **Bars by start year** (categorical axis) | 2000 in vermillion, later years grey: the gap shrinks as the look-back shortens | backup |
| s04 | How much of the money came from a few winners? | **Cumulative-share curve** with an "everyone equal" diagonal. The gap between the curve and the line *is* the concentration | Top 5 points in vermillion; two callouts: "top 5 = 78%", "2 stocks made more than half" | 5 |
| s05 | What did holding a winner actually feel like? | **Small multiples** of "underwater" area charts, shared axes | Filled depth = the loss sitting in your account; trough labelled (−89%, −93%, −81%); each panel says what $1 became, linking the pain to the reward | 6 |
| s06 | Were deep crashes rare or normal? | **Histogram** of each stock's worst fall | Bins beyond −80% in vermillion (42 of 98); median marked (−76%); hover lists the stocks in each bar | 6 |
| s07 | How long did investors wait to break even after 2000? | **Horizontal bars** (long names read easily), sorted | QQQ in near-black among the blue stocks; labels give years and depth of fall | backup |
| s08 | In a crash, do stocks still move independently? | **Dumbbell** per bear market: before vs during | Vermillion "during" dots far right of grey "before" dots since 2003; dot-com rows in light grey; a rule separates the two eras | 7 |
| s09 | Is today's index high shared by most stocks? | **Histogram** of distance from each stock's peak, plus a QQQ line | Vermillion = 20%+ below peak (54 of 98), against a black line for QQQ at −5% | 8 |
| s10 | Did the typical stock share the index's gains? | **Grouped bars** QQQ vs median stock, 2023–25 | Black vs blue; tick labels add the share of stocks that beat the index | 8 |

**Why these forms and not others.**
- A **pie chart** of wealth concentration would hide the ranking and make 55 slices unreadable; the cumulative curve shows "how few stocks it takes".
- A **candlestick** chart answers trading questions this story does not ask.
- **Animated** or 3-D charts would add motion without adding meaning.
- **Forecasts** were deliberately left out: the story is about what hindsight hides, not about predicting prices.

## 3. Exploration charts (dashboard)

They follow the same rules. Each takes the user's choices (stocks, dates, metric) and handles empty selections with a readable message instead of an error.

| # | Question | Form | Notes |
|---|---|---|---|
| e01 | How has the price trended, and when did its trend turn? | Line + moving averages over a volume panel | MA colours are fixed per window; ▲/▼ mark 50/200-day crosses; vermillion volume bars = 3× normal activity |
| e02 | From the same $1, how did these stocks do vs the index? | Rebased lines, log scale | Up to 5 stocks; a stock keeps its colour when others are added; labels nudged apart so none overlap |
| e03 | How deep and long were the losses? | Underwater area vs QQQ line | Drawdown is recomputed from the chosen window's start |
| e04 | When was a stock turbulent? | Rolling volatility lines + bear-market bands | Notes gaps where the price was below $1 (unreliable returns) |
| e05 | Are extreme days as rare as a bell curve says? | Histogram + same-mean/same-spread normal curve | QQQ: 45 days beyond ±4 SD vs 0.4 expected |
| e06 | Which months and years were good or bad? | Calendar heatmap, diverging blue/vermillion | Colour capped at ±20% so one extreme month does not wash out the rest |
| e07 | Did more risk bring more return? | Scatter, sector colour + shape | Not significant (ρ = 0.18, p = 0.10), and the title says so |
| e08 | Which stocks move together? | Lower-triangle correlation heatmap | Each pair once, no diagonal; diverging around 0 |
| e09 | When do stocks move together most? | Line + bear-market bands | ρ = 0.50 with market volatility |
| e10 | Does heavy volume predict direction? | Two panels: size of move / share of up-days by volume decile | Size rises 3.4×, direction stays ~50% |
| e11 | How much more money trades today? | Bars by year | Partial 2026 excluded |
| e12–13 | Do sectors differ in growth or risk? | Box + all points, sector colours | Growth: not significant (p = 0.15); volatility: significant (p < 0.001) |
| e14 | Which sectors' survivors grew fastest? | Rebased lines, log scale, end labels | Subtitle warns that survivorship inflates every line |
| e15 | Are most stocks in an uptrend? | Share above 200-day average | 50% reference line; the title names the window's last date (it only says "latest day" for the full history) |
| e16 | Is there a "September effect"? | Mean monthly return ± 95% CI | Not significant (p = 0.37); the subtitle notes the one interval (July) that excludes zero, as chance would predict |
| e17 | When was trading unusually heavy, and what happened to the price? | Volume ÷ 50-day median, log scale, spike markers | Spikes (≥ 3×) in vermillion; hover shows that day's price move; the dashboard lists the busiest days in a table |

## 4. Known limitations of the visuals

- Interactive HTML files are fixed at 1,200 px wide, so subtitles never clip. On narrow screens they scroll sideways.
- Static PNGs lose hover detail. Each one therefore states its key numbers in its title, labels or subtitle.
- Sector colours rely on labels and shapes for colour-blind readers; every dashboard chart also has a table view.

## 5. The dashboard (Stage 5)

The dashboard (`dashboard/`) reuses the same chart functions, re-targeted by `for_dashboard()`: the title and subtitle move
into the card header as HTML text (selectable and screen-reader friendly), and the source note goes to the card footer.

- **Story first.** The opening tab tells the story beat by beat: hero numbers → survivors → rare winners → price of winning →
  crash correlation → today's narrow market → three takeaways. Each beat's text is built from `story_numbers()`, so the
  dashboard and the slides cannot disagree. Caveats sit under the charts they qualify.
- **Explore second.** Four analysis tabs (performance, risk, volume, compare) share one filter bar above the charts (focus stock,
  up to 4 comparison stocks, period preset or custom dates). It stays visible while scrolling (sticky).
- **Cross-filtering.** Clicking a stock on the risk-return map or a row in the screener makes it the focus stock everywhere.
  Clicking a dot on the wealth-concentration curve adds that stock to the story's underwater chart. "Explore …" links jump
  from a story beat to the matching tab.
- **Accessibility.** Every chart has a "Table view" (sortable, filterable, CSV download); KPI cards have plain-language
  tooltips; numbers use true minus signs; the colours are the validated palette above.
- **Honest KPIs.** Every KPI is shown next to QQQ over the same days. Yearly growth (CAGR) is hidden for windows under a
  year. Volatility, Sharpe and best/worst day are hidden while the price was below $1, with a note saying why.

## 6. The slide deck (Stage 6)

`presentation/build_deck.py` builds an 11-slide, 16:9 deck that follows the storyboard in `docs/story_brief.md`:

| # | Slide (title = the message) | Visual |
|---|---|---|
| 1 | Hindsight Is 20% | Dark title slide; the growth-of-$1 lines in miniature |
| 2 | Two answers to the same question | Two hero numbers ($127 vs $7.57) and the central question |
| 3 | 26 years of daily prices, 98 companies | Four-step data pipeline; "the catch" (survivors only) in a vermillion frame |
| 4 | The data only remembers the survivors | Growth of $1 (log scale, direct labels) and the 2000–02 yearly bars |
| 5 | A few stocks made most of the money | Cumulative-wealth curve with the top 5 in vermillion, plus key stats |
| 6 | Every big winner nearly died first | Three small-multiple "underwater" charts, plus key stats |
| 7 | In a crash, there is no place to hide | Before/during correlation bars for the 7 bear markets since 2003 |
| 8 | Today, a few giants carry the index | Distance-from-peak histogram and index vs typical stock bars |
| 9 | Four things the 20% leaves out | Four numbered cards, one per layer |
| 10 | What to take away | Dark closing slide: three takeaways and the closing line |
| 11 | How we know: tests and limits | Appendix: test table, including results that were *not* significant, plus limitations |

Design decisions:
- **The same visual system as the charts and dashboard:** near-black for the real index, blue for survivors, vermillion for the point
  of the slide, grey for context; Arial throughout, written into the deck's theme so slides added in PowerPoint match.
- **A dark–light–dark "sandwich":** the title and closing slides are dark, and content slides are white.
- **One motif:** the numbered circle from the dashboard's story beats marks each layer (1–4) and the synthesis cards.
- **Native, editable charts** with direct labels on the points that matter: line ends, the QQQ trough, the top-5 point.
  Every chart has alt text. Monthly points are used for the long time series. Labelled dates (trough, recovery, last day)
  are always kept exactly.
- **For a non-finance audience:** each term (log scale, correlation, bear market, drawdown) is explained on the slide where it
  first appears; speaker notes give a spoken script with timings and "if asked" answers for the caveats.
- **No forecasts:** slide 8 describes the market on the last day of data and says so in the notes.

Checks: the pptx skill's OOXML validator, `presentation/layout_check.py` (text fit and overlaps measured with Arial's
metrics), and `tests/test_deck.py`, which confirms that the numbers in every chart and text block match `story_numbers()`.
Charts were not rendered to images on this machine, so open the deck once in PowerPoint or Keynote before presenting.

