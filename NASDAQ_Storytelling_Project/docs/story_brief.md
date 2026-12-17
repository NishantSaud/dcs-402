# Story brief: *Hindsight Is 20%*

> **Subtitle:** What 26 years of NASDAQ-100 data reveal, and hide, about winning in the stock market.

This is the reference for the dashboard's Story tab and the slide deck. Every number below comes from `src/story.py` (also saved in `exports/story_numbers.json`). Evidence and robustness checks are in `notebooks/04_story_discovery.ipynb`.

## The story in one paragraph

Look at today's NASDAQ-100 companies and investing in them since 2000 looks like a sure thing: **$1 became $127, or 20.4% a year**. But the NASDAQ-100 that people could actually buy in January 2000 turned **$1 into $7.57, or 8.1% a year**. The difference is hindsight. The dataset only contains the companies that survived to become giants, and the ones that collapsed after the dot-com bubble have vanished. Even among the survivors, wealth came from a handful of stocks, nearly every winner first lost most of its value, and when crashes came the stocks fell together, so spreading money around helped least when it was needed most. The same pattern is visible today: the index sits near a record while most of its stocks do not.

**Central question:** *Today's NASDAQ-100 companies grew about 20% a year since 2000. Why did the NASDAQ-100 that investors actually owned grow only 8%?*

**Answer:** the 20% is a hindsight illusion built from four layers: survivors only, rare winners, painful crashes, and no place to hide.

## Narrative beats

| Beat | Assertion | Key evidence | Visual |
|---|---|---|---|
| Hook | $1 → $127 in today's stocks; $1 → $7.57 in the real index | 20.4% vs 8.1% per year; 16.8× more money | Two hero numbers |
| Question | Everyone remembers the winners | Central question | Question slide |
| Data | 26 years, 100 companies, half a million rows | 514,075 rows, 98 analysis tickers, QQQ benchmark, $1 return rule | Pipeline diagram |
| **1 · Survivors** | The data only remembers the survivors | 2000/01/02: survivors +14% / +23% / −17% vs QQQ −38% / −33% / −37%. QQQ fell 83% and needed 14.9 years to recover. The gap shrinks from 12.3 pp to 3.2 pp as the start year moves from 2000 to 2020 | Log line chart, dot-com annotated |
| **2 · Rare winners** | A handful of stocks created most of the wealth | 5 of 55 stocks = 78% of final value; 2 stocks = half. Median 16× vs mean 118×. Holds for later cohorts (60% from 2005, 46% from 2010) | Cumulative wealth-share curve |
| **3 · Price of winning** | Every big winner nearly died first | Median worst fall −76%; NVDA −89%, AMZN −93%, AAPL −81%; 42/98 lost > 80%; NVDA was > 20% below its peak on 62% of days; MU needed 21.5 years to regain its 2000 peak | Small-multiple underwater charts |
| **4 · No place to hide** | In a crash, stocks fall together | Correlation rose in all 7 bear markets since 2003 (sign test p = 0.008); COVID 0.31 → 0.79 | Before/during dumbbell chart |
| **Twist · Now** | The index is near a record, yet most stocks are not | 18 Feb 2026: QQQ 5% below its peak, while 54/98 stocks are > 20% below theirs. 2024: QQQ +26% vs median stock +9% | Distance-from-peak histogram, QQQ vs median bars |
| Synthesis | Hindsight adds four illusions to reality | 20.4% (hindsight) vs 8.1% (reality) | Four-part recap |
| Close | Ask who is missing | Three takeaways | Text |

## Takeaways (for a non-finance audience)

1. **Ask who is missing from the data.** Success stories are usually survivor stories.
2. **Big winners are rare and look obvious only in hindsight.** A few stocks did almost all the work.
3. **Winning required surviving the losses.** Every star stock crashed, and diversification helped least in the crashes.

**Closing line:** *"Hindsight returns 20%. Reality returned 8%, and demanded a lot of nerve."*

## Why this story

- **Counter-intuitive.** It uses the dataset that seems to say "tech made everyone rich" to show why that impression is misleading.
- **A data-literacy lesson.** The key insight is about how the data was built, which suits a data-storytelling course.
- **Human.** Every drawdown number asks the audience, "Would you have held on?"
- **Timely.** Today's concentrated market is a live example.
- **Robust.** Every headline survived alternative methods (notebook 04, section 3).

## Caveats to state openly

- The survivor-vs-QQQ gap mixes **survivorship** and **weighting** (equal-weight vs market-cap-weight). There is no market-cap data to split them exactly. The gap *behaves* like survivorship bias, shrinking with shorter look-backs, and 2000–02 cannot be explained by weighting.
- NVDA and MNST started below $1, so their ~2,000× multiples are approximate (±6% and ±13%).
- The crash-correlation finding is an **association**: it shows *that* stocks fall together, not *why*. It does not hold for the 2000–02 dot-com waves, possibly because the stocks that crashed together are the ones missing from the file.
- "Narrow leadership" **describes** the present; it is **not** a forecast.
- Sharpe and Sortino ratios in the dashboard assume a 0% risk-free rate.

## Left out of the story on purpose (dashboard context only)

- More risk did **not** reliably mean more return (ρ = 0.18, p = 0.10).
- The "September effect" is not statistically significant (p = 0.37).
- Sectors differ in volatility (p < 0.001) but not significantly in long-run return (p = 0.15).
- Volume signals the size of a move, not its direction. This is strong, but it doesn't connect to the story.
- Fat tails: 45 days beyond ±4 SD vs 0.4 expected. This is used as context in the risk section.

## Visual language (shared by the dashboard and slides)

- **Near-black = the real market (QQQ)**, **blue = today's survivors**, **vermillion = the point of the slide**, grey = context.
- The six named sector groups use validated Okabe-Ito colours, plus a grey "Other".
- Gains and losses use blue ↔ vermillion, never red vs green.
- Slide titles are assertions (the message), not topics.
