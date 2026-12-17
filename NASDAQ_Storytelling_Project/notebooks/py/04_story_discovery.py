# %% [markdown]
# # 04 · Story discovery
#
# **Goal:** decide *which* story the data supports best, prove it is robust, and lay out the narrative that the dashboard and slides will tell.
#
# Steps:
# 1. List the candidate findings from the EDA (notebook 03).
# 2. Score each on four criteria and rank them.
# 3. Stress-test the strongest findings with robustness checks.
# 4. Select one central story with supporting findings, and explain why.
# 5. Lay out the narrative arc and a slide-by-slide storyboard.
#
# Every number comes from `src/story.py` (`story_numbers()`). The dashboard and the slide builder use the same function, so all three deliverables quote identical figures.

# %%
import sys
from pathlib import Path

ROOT = Path.cwd().resolve().parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib as mpl
import matplotlib.ticker as mtick

from src import analysis as A, style
from src.data_loader import load_processed
from src.story import story_numbers, save_story_numbers, STORY_TITLE, STORY_SUBTITLE, CENTRAL_QUESTION, CLOSING_LINE

style.apply_matplotlib_style()
pd.set_option("display.max_colwidth", 120)

stock, market, summary, periods = (load_processed(n) for n in ["stock_daily", "market_daily", "stock_summary", "period_returns"])
N = story_numbers()

# %% [markdown]
# ## 1 · Candidate findings

# %%
h, sv, c, pw, cc, nm = N["hook"], N["survivorship"], N["concentration"], N["price_of_winning"], N["crash_correlation"], N["narrow_market"]
candidates = pd.DataFrame([
    ("F1", "Survivorship illusion", "Today's leaders grew far faster than the market investors actually owned",
     f"{h['survivors_cagr']}%/yr vs {h['qqq_cagr']}%/yr; survivors rose in 2000–01 while QQQ fell {sv['qqq_fall_from_2000_peak']:.0f}% peak to trough"),
    ("F2", "Winners are rare", "A handful of stocks created most of the wealth",
     f"{c['top5_share']:.0f}% of final value from 5 of {c['cohort_size']} stocks; median {c['median_multiple']:.0f}× vs mean {c['mean_multiple']:.0f}×"),
    ("F3", "The price of winning", "Nearly every big winner first suffered a devastating crash",
     f"Median worst fall {pw['median_max_drawdown']:.0f}%; NVDA {pw['drawdowns']['NVDA']:.0f}%, AMZN {pw['drawdowns']['AMZN']:.0f}%; {pw['n_fell_80']}/98 lost > 80%"),
    ("F4", "No place to hide", "In crashes, stocks fall together, so diversification weakens",
     f"Correlation rose in {cc['since_2003_rose']}/{cc['since_2003_n']} bear markets since 2003; COVID {cc['covid_before']} → {cc['covid_during']}"),
    ("F5", "The long road back", "Recovering from a crash can take decades",
     f"QQQ {sv['qqq_years_to_regain_2000_peak']} yrs to regain its 2000 peak; MU {pw['dotcom_years_to_recover']['MU']}, AMD {pw['dotcom_years_to_recover']['AMD']}"),
    ("F6", "Narrow leadership now", "The index is near a record while most stocks lag",
     f"QQQ {nm['qqq_below_peak']:.0f}% from peak but {nm['n_stocks_20_below_peak']}/98 stocks > 20% below theirs; 2024 QQQ +{nm['by_year'][2024]['qqq']}% vs median stock +{nm['by_year'][2024]['median_stock']}%"),
    ("F7", "Volume signals size, not direction", "Heavy trading marks big moves, not up-moves",
     "Positive volume–|return| link in 98/98 stocks; up-day share ≈ 50% in every volume decile"),
    ("F8", "Fat tails", "Extreme days are far more common than a bell curve predicts",
     "45 days beyond ±4 SD vs 0.4 expected"),
], columns=["id", "finding", "claim", "evidence"])
candidates

# %% [markdown]
# Findings that the statistics did **not** support are excluded from the story, but they stay in the dashboard as honest context:
# - more volatility → more return (Spearman ρ = 0.18, p = 0.10);
# - the "September effect" (p = 0.37) and weekday effects (p = 0.26);
# - sector differences in long-run return (p = 0.15). Volatility *does* differ by sector, but that is not story-worthy on its own.
#
# ## 2 · Scoring and ranking
#
# Each candidate gets a score from 1 to 5 on four criteria:
# - **Significance:** effect size and statistical strength, after robustness checks.
# - **Relevance:** does it matter to a general audience (students, future investors)?
# - **Clarity:** can a non-finance audience grasp it from one chart in under 30 seconds?
# - **Story potential:** surprise, emotion, and how well it connects to the other findings.

# %%
scores = pd.DataFrame({
    "id": ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"],
    "significance": [5, 5, 5, 4, 4, 4, 5, 5],
    "relevance":    [5, 5, 5, 4, 4, 5, 3, 3],
    "clarity":      [4, 5, 5, 3, 5, 4, 4, 2],
    "story":        [5, 5, 5, 4, 4, 4, 2, 2],
    "why": [
        "Huge, directly measured gap; robust to every method change. Needs a short explanation of 'survivorship'.",
        "Holds for every cohort (78% / 60% / 46%). One curve says it all.",
        "Robust to rounding (≤ 1 pp). Relatable: 'would you have held on through −89%?'",
        "7/7 since 2003 (p = 0.008), but only 13 episodes, and 'correlation' needs explaining.",
        "Descriptive and vivid, but it overlaps with F3, so it is best merged into it.",
        "Timely and a strong contradiction; partly reflects QQQ's market-cap weighting.",
        "Statistically strong but unsurprising; does not connect to the other findings.",
        "Important but technical; works as context, not as a headline.",
    ],
})
ranked = candidates[["id", "finding"]].merge(scores, on="id")
ranked["total"] = ranked[["significance", "relevance", "clarity", "story"]].sum(axis=1)
ranked = ranked.sort_values(["total", "significance"], ascending=False).reset_index(drop=True)
ranked.index += 1
ranked

# %%
fig, ax = plt.subplots(figsize=(9, 3.8))
r = ranked.iloc[::-1]
role = {"F1": "Central frame", "F2": "Supporting", "F3": "Supporting", "F5": "Merged into F3", "F4": "Supporting", "F6": "Twist"}
colors = [style.HIGHLIGHT if role.get(i) == "Central frame" else (style.BLUE if i in role else style.CONTEXT) for i in r["id"]]
ax.barh(r["finding"], r["total"], color=colors, height=0.62)
for y, (t, i) in enumerate(zip(r["total"], r["id"])):
    ax.text(t + 0.2, y, f"{t}  ·  {role.get(i, 'Dashboard only')}", va="center", fontsize=9.5)
ax.set_xlim(0, 25)
ax.set_xlabel("Total score (max 20)")
ax.grid(axis="y", visible=False)
ax.set_title("Three findings stand out, and they fit into one story")
style.subtitle(ax, "Vermillion = central story · blue = supporting / twist · grey = dashboard only")
style.save_fig(fig, "04_story_ranking", folder="story")
plt.show()

# %% [markdown]
# F2 and F3 score highest (20/20). F1 is just behind (19), losing a point on clarity because "survivorship" needs a sentence of explanation. All three **answer the same question from different angles**, so they form one story rather than competing.
#
# **F1 is chosen as the frame**, not because it has the top score, but because it poses the question the others answer. It explains the hook (why $127 vs $7.57) and turns F2 and F3 from isolated facts into layers of one explanation. F5 (long recovery) is merged into F3, because both describe the cost of holding winners. F4 and F6 add the "no place to hide" and "it's happening now" beats.
#
# ## 3 · Robustness checks
#
# A story is only as strong as its weakest number. Each headline is re-computed under reasonable alternative methods.
#
# ### 3a · Survivorship gap: does it behave like survivorship bias?
#
# If the gap is really caused by missing failed companies, it should **shrink as we look back less far**, because fewer failures happen in a shorter window.

# %%
gap = A.survivorship_gap_by_start(market)
fig, ax = plt.subplots(figsize=(9, 3.8))
bars = ax.bar(gap["start"].dt.year.astype(str), gap["gap_pp"], color=[style.HIGHLIGHT] + [style.CONTEXT] * (len(gap) - 1), width=0.6)
for b_, v, s_, q_ in zip(bars, gap["gap_pp"], gap["survivor_cagr"], gap["qqq_cagr"]):
    ax.text(b_.get_x() + b_.get_width() / 2, v + 0.3, f"+{v:.1f} pp", ha="center", fontsize=10, fontweight="bold")
    ax.text(b_.get_x() + b_.get_width() / 2, 0.4, f"{s_:.0%} vs\n{q_:.0%}", ha="center", fontsize=8,
            color="white" if b_.get_facecolor()[:3] != mpl.colors.to_rgb(style.CONTEXT) else style.INK)
ax.set_ylim(0, gap["gap_pp"].max() * 1.18)
ax.set_ylabel("Survivors' CAGR minus QQQ's (pp)")
ax.set_xlabel("Comparison starts in…")
ax.grid(axis="x", visible=False)
ax.set_title("The further back you look, the bigger the illusion")
style.subtitle(ax, "Annual growth of today's survivors vs QQQ, from each start year to Feb 2026")
style.source_note(fig)
style.save_fig(fig, "04_gap_by_start_year", folder="story")
plt.show()
gap.set_index("start").round(3)

# %%
floor = A.survivor_cagr_by_price_floor(stock)
floor.assign(gap_vs_qqq_pp=(floor["survivor_cagr"] - h["qqq_cagr"] / 100) * 100).round(3)

# %% [markdown]
# **Result: robust.** The gap falls steadily from +12.3 pp (start 2000) to +3.2 pp (start 2020), which is the signature of survivorship bias. Whatever price floor is used for trusted returns (none, $1 or $5), the survivors still beat QQQ by 9.7–13.8 pp a year.
#
# **Honest caveat:** part of the gap comes from **weighting**, not survivorship. Our basket holds each stock equally, while QQQ weights by company size. We have no market-cap data to separate the two exactly. The 2000–2002 period, when the survivors *gained* while QQQ lost a third each year, cannot be explained by weighting alone.
#
# ### 3b · Concentration: is it an artefact of the 2000 start or of rounding?

# %%
coh = A.concentration_by_cohort(stock)
coh.set_index("cohort_start").round(3)

# %% [markdown]
# **Result: robust.** For stocks held from 2005, the top 5 hold 60% of the wealth, and from 2010, 46% (5 of 71 stocks). Concentration is weaker over shorter horizons, because compounding needs time to separate winners from the rest, but it is always extreme: the mean multiple is two to seven times the median. The 2010 cohort has only 2 stocks priced below $1, so rounding cannot drive the result.
#
# Including the companies that *failed* would make concentration **even stronger**: their multiples would be near zero, which adds to the denominator but not to the winners.
#
# ### 3c · Drawdowns: can cent-rounding explain the deep falls?

# %%
bounds = A.drawdown_rounding_bounds(stock, summary)
print(f"Largest possible rounding error in any stock's max drawdown: {bounds['max_abs_error_pp'].max():.2f} pp ({bounds.loc[bounds['max_abs_error_pp'].idxmax(), 'Ticker']})")
print(f"Stocks with max drawdown worse than -80%: {(bounds['mdd_low'] < -0.8).sum()} (worst case) / {(bounds['mdd_high'] < -0.8).sum()} (best case)")
bounds.sort_values("max_abs_error_pp", ascending=False).head(5).round(4)

# %% [markdown]
# **Result: robust.** Even for NVIDIA (trough price $0.06), the worst-case rounding error is about 1 percentage point, so −89% could be anywhere from −88% to −90%. The count of stocks that lost more than 80% is 42 under both bounds.
#
# ### 3d · Crash correlation: does it hold beyond one test?

# %%
bears = A.bear_markets(market.set_index("Date")["qqq_adj_close"])
ec = A.episode_correlation(stock, bears)
pd.DataFrame(A.episode_correlation_tests(ec)).T.round(4)

# %% [markdown]
# **Result: robust since 2003, and the exception is informative.** Across all 13 bear markets, the Wilcoxon test is significant (p = 0.016), but a plain sign test (9 of 13) is not (p = 0.13). Splitting by era makes the picture clear:
# - **Since 2003: correlation rose in all 7 bear markets** (sign test p = 0.008), with a median rise of +0.21.
# - **2000–2002 (6 dot-com waves): no rise.**
#
# A plausible explanation, *not proven* by this data, links back to F1. The stocks that crashed *together* in the dot-com bust are largely the ones that disappeared, so the survivors left in the file are the ones that did *not* move with the crowd. The story therefore says *"in every bear market of the last two decades"*, which is precise and true.
#
# ### 3e · Narrow leadership: what is the fair comparison?

# %%
recent = A.equal_weight_vs_qqq_recent(periods)
fig, ax = plt.subplots(figsize=(8.5, 3.8))
x = np.arange(len(recent))
ax.bar(x - 0.2, recent["qqq"] * 100, width=0.38, color=style.MARKET, label="QQQ (index)")
ax.bar(x + 0.2, recent["median_stock"] * 100, width=0.38, color=style.BLUE, label="Median stock in the file")
for xi, (q_, md) in enumerate(zip(recent["qqq"], recent["median_stock"])):
    ax.text(xi - 0.2, q_ * 100 + 1, f"{q_:.0%}", ha="center", fontsize=9.5, fontweight="bold")
    ax.text(xi + 0.2, md * 100 + 1, f"{md:.0%}", ha="center", fontsize=9.5, fontweight="bold", color=style.BLUE)
ax.set_xticks(x, recent.index.astype(str))
ax.set_ylabel("Calendar-year return (%)")
ax.grid(axis="x", visible=False)
ax.legend(loc="upper right")
ax.set_title("Recently, the index has run far ahead of its typical stock")
style.subtitle(ax, "QQQ return vs the median stock's return, by year")
style.source_note(fig)
style.save_fig(fig, "04_narrow_market", folder="story")
plt.show()
recent.round(3)

# %% [markdown]
# **Result: robust, with a weighting caveat.** In 2024 QQQ returned 26%, but the median stock in the file returned 9%, and only 24% of stocks beat the index. The gap exists *because* QQQ is weighted by size: a few giant companies drove its return. That is exactly the claim. "Narrow leadership" means a few companies carry the index. It is a description of the market, **not** a forecast.
#
# ## 4 · The selected story

# %%
print(STORY_TITLE)
print(STORY_SUBTITLE)
print("\nCentral question:", CENTRAL_QUESTION)
print("\nClosing line:", CLOSING_LINE)

# %% [markdown]
# ### Central story: *"Hindsight Is 20%"*
#
# **The surface claim** in the data is that NASDAQ-100 companies grew 20.4% a year for 26 years: $1 became $127.
# **The reality:** the NASDAQ-100 that people could actually buy in January 2000 grew 8.1% a year, and $1 became $7.57.
#
# **The answer the data gives:** the 20% is a *hindsight illusion* with four layers:
#
# | Layer | Finding | Role in the story |
# |---|---|---|
# | 1 | **The data only remembers survivors** (F1) | Big picture: the gap and its cause |
# | 2 | **Winners are rare**: 5 of 55 stocks made 78% of the wealth (F2) | Even among survivors, success was concentrated and hard to pick in advance |
# | 3 | **Winners nearly died first**: median worst fall −76%; NVDA −89%; up to 21 years to recover (F3 + F5) | Holding a winner took enormous patience |
# | 4 | **No place to hide**: in every bear market since 2003, stocks fell together (F4) | Spreading your bets helped least when you needed it most |
# | Twist | **It's happening right now**: the index sits near a record while 54 of 98 stocks are more than 20% below their peak (F6) | Today's winners are tomorrow's "obvious" hindsight |
#
# ### Why this story is worth presenting
# 1. **It is counter-intuitive.** It challenges a belief most people hold ("tech stocks made everyone rich") using the very dataset that seems to confirm it.
# 2. **It is a data-literacy lesson, which suits a data-storytelling course.** The most important insight is about *how the data was built*. Asking "who is missing?" applies to any dataset, whether about startups, hospitals or college admissions.
# 3. **It has a human element.** Every number about drawdowns is really a question to the audience: *"Would you have held on?"*
# 4. **It is timely.** Today's concentrated, AI-driven market is a live example, so the audience can connect the past to the present.
# 5. **It is robust.** Every headline survived the checks in section 3, and its limits are stated openly.
#
# ### What the story does *not* claim
# - It does **not** say NASDAQ investing is bad. QQQ still multiplied money 7.6× in 26 years, despite starting at the worst possible moment.
# - It does **not** forecast anything. "Narrow leadership" describes the present, not a coming crash.
# - It does **not** separate survivorship from weighting exactly (no market-cap data). It shows the gap behaves like survivorship bias (3a).
# - Correlation in crashes is **association**: the data shows *that* stocks fall together, not *why*.
#
# ## 5 · Narrative arc and storyboard
#
# **Arc:** *a promise* (the $127 hook) → *a doubt* (QQQ's $7.57) → *an explanation* (survivors) → *deeper truths* (rare, painful, no hiding place) → *a mirror* (it's happening now) → *a lesson* (ask who is missing).

# %%
nb = N["narrow_market"]["by_year"]
storyboard = pd.DataFrame([
    (1, "Hindsight Is 20%", "$1 in today's NASDAQ-100 stocks → $127. $1 in the real index → $7.57.",
     "Two hero numbers, side by side", f"${h['survivors_final_value']:.0f} vs ${h['qqq_final_value']:.2f}"),
    (2, "Everyone remembers the winners", "Why do the stocks show 20%/yr when investors got 8%?",
     "Question slide with the central question", f"{h['survivors_cagr']}% vs {h['qqq_cagr']}% per year"),
    (3, "26 years, 100 companies, half a million rows", "What the data is, and how it was cleaned",
     "Pipeline diagram + 3 data-quality call-outs", "514,075 rows · 98 tickers · QQQ benchmark · $1 rule"),
    (4, "The data only remembers the survivors", "The gap is survivorship: the losers vanished from the file",
     "Log line chart: survivors vs QQQ, dot-com annotated", f"2000–02: +14%, +23%, −17% vs −38%, −33%, −37%; gap 12.3 → 3.2 pp by start year"),
    (5, "A handful of stocks created most of the wealth", "Even among survivors, winners were rare",
     "Cumulative wealth-share curve, top 5 highlighted", f"5 of 55 = {c['top5_share']:.0f}%; median {c['median_multiple']:.0f}× vs mean {c['mean_multiple']:.0f}×"),
    (6, "Every big winner nearly died first", "Holding a winner meant surviving brutal crashes and long waits",
     "Small-multiple 'underwater' charts: NVDA, AMZN, AAPL", f"−89%, −93%, −81%; {pw['n_fell_80']}/98 lost > 80%; recovery up to {pw['dotcom_years_to_recover']['MU']} yrs"),
    (7, "In a crash, there is no place to hide", "Stocks fall together, so diversification fails when needed",
     "Dumbbell chart: correlation before vs during each bear market", f"{cc['since_2003_rose']}/{cc['since_2003_n']} since 2003; COVID {cc['covid_before']} → {cc['covid_during']}"),
    (8, "The index is near a record, yet most stocks are not", "Today's concentration repeats the pattern",
     "Histogram of distance from peak + QQQ marker; QQQ vs median stock bars", f"{nm['n_stocks_20_below_peak']}/98 > 20% below peak; 2024: QQQ +{nb[2024]['qqq']:.0f}% vs median +{nb[2024]['median_stock']:.0f}%"),
    (9, "Hindsight adds four illusions to reality", "Survivors + rare winners + pain + no hiding place = the 20% illusion",
     "Four-part recap graphic linking slides 4–8", "20.4% (hindsight) vs 8.1% (reality)"),
    (10, "Ask who is missing", "Three takeaways and the closing line",
     "Three numbered takeaways", CLOSING_LINE),
], columns=["slide", "assertion title", "message", "visual", "key numbers"])
storyboard.set_index("slide")

# %% [markdown]
# **Dashboard alignment.** The dashboard's *Story* tab walks through the same five beats (slides 4–8) with interactive versions of these charts. Its analytical tabs (performance, risk, volume, comparison) let the audience explore the evidence behind each beat, for example by picking any stock to see its own drawdown history.
#
# ## 6 · Save the story numbers

# %%
saved = save_story_numbers()
print(f"Saved {sum(len(v) for v in saved.values() if isinstance(v, dict))} values to exports/story_numbers.json")
