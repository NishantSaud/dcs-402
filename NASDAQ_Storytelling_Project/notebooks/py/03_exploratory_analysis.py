# %% [markdown]
# # 03 · Exploratory data analysis
#
# **Goal:** find out what the data really says before choosing a story. Each section asks one question, answers it with one chart, and checks the answer with a statistic. Each finding ends with a plain-language **takeaway**.
#
# Reminder from notebook 01: the 98 stocks are **today's survivors**. "The market" always means **QQQ**, the real NASDAQ-100, which includes the companies that later failed.

# %%
import sys
from pathlib import Path

ROOT = Path.cwd().resolve().parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import seaborn as sns
from scipy import stats

from src import analysis as A, style
from src.data_loader import load_processed

style.apply_matplotlib_style()
pd.set_option("display.max_columns", 30)
pd.set_option("display.float_format", lambda v: f"{v:,.3f}")

stock = load_processed("stock_daily")
market = load_processed("market_daily")
summary = load_processed("stock_summary")
periods = load_processed("period_returns")
corr = load_processed("correlation_monthly")
sector = load_processed("sector_daily")
m = market.set_index("Date")
bears = A.bear_markets(m["qqq_adj_close"])
long_lived = summary[summary["years"] >= 10]
print(f"{summary.shape[0]} stocks; {len(long_lived)} with at least 10 years of history; {len(bears)} QQQ bear markets")

# %% [markdown]
# ## 1 · The big picture: how did the stocks and the market grow?

# %%
yrs = (m.index[-1] - m.index[0]).days / 365.25
cagr_ew = (1 + m["ew_cum_return"].iloc[-1]) ** (1 / yrs) - 1
cagr_q = (1 + m["qqq_cum_return"].iloc[-1]) ** (1 / yrs) - 1

fig, ax = plt.subplots(figsize=(10, 4.8))
style.shade_periods(ax, bears)
ax.plot(m.index, 1 + m["ew_cum_return"], color=style.SURVIVORS, lw=2)
ax.plot(m.index, 1 + m["qqq_cum_return"], color=style.MARKET, lw=2)
ax.set_yscale("log")
ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"${v:,.0f}"))
end = m.index[-1]
ax.text(end, 1 + m["ew_cum_return"].iloc[-1], f"  Today's survivors\n  ${1 + m['ew_cum_return'].iloc[-1]:,.0f} · {cagr_ew:.1%}/yr",
        color=style.SURVIVORS, va="center", fontsize=10, fontweight="bold")
ax.text(end, 1 + m["qqq_cum_return"].iloc[-1], f"  Real index (QQQ)\n  ${1 + m['qqq_cum_return'].iloc[-1]:,.2f} · {cagr_q:.1%}/yr",
        color=style.MARKET, va="center", fontsize=10, fontweight="bold")
ax.set_ylabel("Value of $1 invested on 3 Jan 2000 (log scale)")
ax.set_title("Today's survivors look far better than the market that people actually owned")
style.subtitle(ax, "Equal-weight basket of the 98 stocks vs QQQ, dividends reinvested; grey bands = QQQ bear markets")
ax.legend(loc="upper left")
style.source_note(fig)
style.save_fig(fig, "03_01_growth_survivors_vs_qqq")
plt.show()

# %% [markdown]
# **Takeaway:** $1 in the survivor basket grew to about $127 (20.4% a year), while $1 in the real index grew to about $7.60 (8.1% a year). Most of the gap opens in 2000–2002. The survivors *rose* during the dot-com crash, because the companies that collapsed are not in the file. **This is survivorship bias made visible**: the data remembers only the winners.
#
# ## 2 · When did the market crash, and how long did recovery take?

# %%
b = bears.copy()
b["depth"] = (b["depth"] * 100).round(0).astype(int).astype(str) + "%"
b[["months_down", "months_to_recover"]] = b[["months_down", "months_to_recover"]].round(1)
b[["peak_date", "trough_date", "depth", "months_down", "recovery_date", "months_to_recover"]]

# %% [markdown]
# Bear markets are dated with the standard **20% rule**: a bear market starts when the price falls 20% from a peak and ends when it rises 20% from the trough. The 2000–2002 collapse breaks into six waves, each separated by a 20%+ rally that failed. QQQ's 2000 peak was not regained until **February 2015, almost 15 years later**. The 2008 crisis happened while the index was still under that old peak.

# %%
dc = A.dotcom_recovery(stock, market)
show = dc.dropna().head(12).iloc[::-1]
fig, ax = plt.subplots(figsize=(9, 4.6))
colors = [style.MARKET if t == "QQQ" else (style.HIGHLIGHT if y > 15 else style.CONTEXT)
          for t, y in zip(show["Ticker"], show["years_to_recover"])]
ax.barh(show["Ticker"], show["years_to_recover"], color=colors, height=0.65)
for i, (y, f) in enumerate(zip(show["years_to_recover"], show["fall_from_2000_peak"])):
    ax.text(y + 0.2, i, f"{y:.1f} yrs  (fell {f:.0%})", va="center", fontsize=9)
ax.set_xlim(0, 27)
ax.set_xlabel("Years from 2000 peak until the price was regained")
ax.grid(axis="y", visible=False)
ax.set_title("Even the survivors needed up to two decades to recover from 2000")
med = dc[dc["Ticker"] != "QQQ"]["years_to_recover"].median()
style.subtitle(ax, f"Slowest 12 of the 55 stocks listed in 2000, plus QQQ (black). Median recovery: {med:.1f} years")
style.source_note(fig)
style.save_fig(fig, "03_02_dotcom_recovery")
plt.show()
stocks_dc = dc[dc["Ticker"] != "QQQ"]
print(f"Stocks listed in 2000: {len(stocks_dc)}; fell > 80% from their 2000 peak: {(stocks_dc['fall_from_2000_peak'] < -0.8).sum()}; "
      f"median fall {stocks_dc['fall_from_2000_peak'].median():.0%}; median years to recover {stocks_dc['years_to_recover'].median():.1f}")

# %% [markdown]
# **Takeaway:** chip makers had the longest road back: Micron took 21.5 years, AMD 19.5 and Intel 17.5. Microsoft needed 14.5 years. Even among the companies that *survived*, 15 of 55 fell more than 80% from their 2000 high (median fall: −60%).
#
# ## 3 · What do daily returns look like? Fat tails and volatility clustering

# %%
q = m["qqq_ret"].dropna()
ds = A.distribution_stats(q)
vc = A.volatility_clustering(q)

fig, axes = plt.subplots(1, 2, figsize=(13, 4.4), gridspec_kw={"wspace": 0.3})
ax = axes[0]
bins = np.linspace(-0.13, 0.17, 121)
ax.hist(q, bins=bins, color=style.MARKET, alpha=0.85, density=True, label="QQQ daily returns")
x = np.linspace(-0.13, 0.17, 400)
ax.plot(x, stats.norm.pdf(x, q.mean(), q.std()), color=style.HIGHLIGHT, lw=2, label="Normal curve, same mean & SD")
ax.set_yscale("log")
ax.set_ylim(1e-3, 60)
ax.xaxis.set_major_formatter(mtick.PercentFormatter(1, decimals=0))
ax.set_xlabel("Daily return")
ax.set_ylabel("Density (log scale)")
ax.set_title("Extreme days: far more than a bell curve predicts")
style.subtitle(ax, f"{ds['days_beyond_4sd']} days beyond ±4 SD vs {ds['expected_beyond_4sd_if_normal']:.1f} expected if normal")
ax.legend(loc="upper right", fontsize=8.5)

ax = axes[1]
ax.plot(m.index, m["qqq_vol_21d"] * 100, color=style.MARKET, lw=1)
ax.set_ylabel("Annualised volatility, 21-day (%)")
ax.set_title("Turbulent days arrive in clusters")
style.subtitle(ax, f"Autocorrelation of |return| at lag 1 = {vc['acf1_abs_returns']:.2f} (of return itself: {vc['acf1_returns']:.2f})")
style.source_note(fig)
style.save_fig(fig, "03_03_fat_tails_clustering")
plt.show()
pd.Series({**ds, **vc}).to_frame("QQQ")

# %% [markdown]
# **Takeaway:** QQQ's daily returns have an excess kurtosis of 7.6, so the bell curve badly underestimates extreme days: there were 45 days beyond ±4 standard deviations where a normal model expects 0.4, about a hundred times fewer. The Jarque–Bera test rejects normality (p < 0.001). Volatility also *clusters*. Today's size of move predicts tomorrow's (ACF of |return| = 0.30), even though today's *direction* does not (ACF = −0.06). Ljung–Box tests on both are significant at p < 0.001.
#
# ## 4 · Who created the wealth? Winners are extremely concentrated

# %%
wc = A.wealth_concentration(summary)
cohort = summary[summary["first_date"] == "2000-01-03"].sort_values("total_multiple", ascending=False).reset_index(drop=True)
share = wc["cumulative_share"]

fig, ax = plt.subplots(figsize=(9, 4.4))
ax.plot(np.arange(1, len(share) + 1), share * 100, color=style.CONTEXT, lw=2, marker="o", ms=4, mec="white")
ax.plot(np.arange(1, 6), share.iloc[:5] * 100, color=style.HIGHLIGHT, lw=2.5, marker="o", ms=7, mec="white", mew=1.5)
ax.annotate("NVDA", (1, share.iloc[0] * 100), xytext=(8, -4), textcoords="offset points", fontsize=9.5)
ax.annotate("MNST", (2, share.iloc[1] * 100), xytext=(8, -6), textcoords="offset points", fontsize=9.5)
ax.annotate(" · ".join(cohort.loc[2:4, "Ticker"]), (5, share.iloc[4] * 100), xytext=(10, -16),
            textcoords="offset points", fontsize=9.5)
ax.axhline(50, color=style.INK_MUTED, lw=0.8)
ax.set_xlabel("Number of stocks, from biggest winner to smallest")
ax.set_ylabel("Share of final wealth (%)")
ax.set_ylim(0, 102)
ax.set_title(f"5 of 55 stocks produced {wc['top5_share']:.0%} of the wealth")
style.subtitle(ax, f"$1 in each of the 55 stocks listed on 3 Jan 2000. Median stock grew {wc['median_multiple']:.0f}×, the average {wc['mean_multiple']:.0f}×")
style.source_note(fig, "Source: course NASDAQ-100 dataset. NVDA and MNST start below $1, so their multiples are approximate.")
style.save_fig(fig, "03_04_wealth_concentration")
plt.show()

# %% [markdown]
# **Takeaway:** wealth creation is extremely lopsided. NVIDIA and Monster Beverage alone hold more than half of the final value, and the top five hold 78%. The *average* stock grew 118× but the *typical* (median) stock grew 16×, because a few giants pull the average up. NVIDIA's and Monster's starting prices were $0.09 and $0.04, so their ~2,000× multiples are approximate (±6% and ±13% from rounding).

# %%
top = long_lived.nlargest(8, "cagr")[["Ticker", "company", "years", "cagr", "qqq_cagr_same_period", "ann_volatility", "max_drawdown"]]
bottom = long_lived.nsmallest(8, "cagr")[["Ticker", "company", "years", "cagr", "qqq_cagr_same_period", "ann_volatility", "max_drawdown"]]
print("Highest CAGR (≥ 10 years of data)"); display(top)
print("Lowest CAGR (≥ 10 years of data)"); display(bottom)

# %% [markdown]
# ## 5 · How deep did stocks fall? Every winner went through a crash

# %%
fig, axes = plt.subplots(1, 2, figsize=(12, 4.4), gridspec_kw={"wspace": 0.3})
ax = axes[0]
ax.hist(summary["max_drawdown"] * 100, bins=np.arange(-100, -30, 5), color=style.CONTEXT, edgecolor="white", lw=2)
deep = (summary["max_drawdown"] < -0.8).sum()
ax.hist(summary.loc[summary["max_drawdown"] < -0.8, "max_drawdown"] * 100, bins=np.arange(-100, -30, 5),
        color=style.HIGHLIGHT, edgecolor="white", lw=2)
ax.set_xlabel("Worst fall from a peak (max drawdown, %)")
ax.set_ylabel("Number of stocks")
ax.set_title(f"{deep} of 98 stocks lost more than 80% at some point")
style.subtitle(ax, f"Median max drawdown: {summary['max_drawdown'].median():.0%}")

ax = axes[1]
ll = long_lived
ax.scatter(ll["max_drawdown"] * 100, ll["cagr"] * 100, s=40, color=style.CONTEXT, edgecolor="white", lw=1.5)
for t in ["NVDA", "AAPL", "AMZN", "MNST", "AVGO", "TSLA"]:
    r = ll.set_index("Ticker").loc[t]
    ax.scatter(r["max_drawdown"] * 100, r["cagr"] * 100, s=60, color=style.HIGHLIGHT, edgecolor="white", lw=1.5, zorder=3)
    ax.annotate(t, (r["max_drawdown"] * 100, r["cagr"] * 100), xytext=(6, 2), textcoords="offset points", fontsize=9)
ax.set_xlabel("Max drawdown (%)")
ax.set_ylabel("CAGR (%)")
ax.set_title("The biggest winners all suffered deep falls")
style.subtitle(ax, "Stocks with ≥ 10 years of data; highlighted = top performers")
style.source_note(fig)
style.save_fig(fig, "03_05_drawdowns")
plt.show()
summary[["max_drawdown", "pct_time_deep_drawdown", "mdd_years_to_recover"]].describe().T

# %% [markdown]
# **Takeaway:** a deep crash was the norm, not the exception. The median stock's worst fall was −76%. NVIDIA (−89%), Amazon (−93%) and Apple (−81%) each lost most of their value at some point, yet all became top performers. The typical stock spent 48% of its trading days more than 20% below a previous peak. **Holding a winner meant living through long periods of loss.**
#
# ## 6 · Does higher risk bring higher return?

# %%
rr = A.risk_return_test(summary)
fig, ax = plt.subplots(figsize=(9.5, 5))
for sg in style.SECTOR_ORDER:
    d = long_lived[long_lived["sector_group"] == sg]
    ax.scatter(d["ann_volatility"] * 100, d["cagr"] * 100, s=55, color=style.SECTOR_COLORS[sg],
               edgecolor="white", lw=1.5, label=f"{sg} ({len(d)})")
qrow = m["qqq_ret"].std() * np.sqrt(252) * 100
ax.scatter([qrow], [cagr_q * 100], marker="D", s=80, color=style.MARKET, edgecolor="white", lw=1.5, zorder=4)
ax.annotate("QQQ", (qrow, cagr_q * 100), xytext=(8, -4), textcoords="offset points", fontweight="bold")
for t in ["NVDA", "TSLA", "AVGO", "INTC", "KHC", "PEP"]:
    r = long_lived.set_index("Ticker").loc[t]
    ax.annotate(t, (r["ann_volatility"] * 100, r["cagr"] * 100), xytext=(6, 3), textcoords="offset points", fontsize=8.5,
                color=style.INK_MUTED)
ax.set_xlabel("Annualised volatility (%)")
ax.set_ylabel("CAGR (%)")
ax.set_title("More volatility did not reliably mean more return")
style.subtitle(ax, f"Stocks with ≥ 10 years of data (n = {rr['n']}). Spearman ρ = {rr['rho_vol_cagr']:.2f}, p = {rr['p_vol_cagr']:.2f}: not significant at 5%")
ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=9, title="Sector group (n)", title_fontsize=9, alignment="left")
style.source_note(fig)
style.save_fig(fig, "03_06_risk_return")
plt.show()
rr

# %% [markdown]
# **Takeaway:** among stocks with at least 10 years of data, the link between volatility and long-run growth is weak (Spearman ρ = 0.18, p = 0.10). Tesla (58% volatility) and NVIDIA (50%) were wild *and* rewarding, but Intel (40%) returned only 2.4% a year. Survivorship flatters this picture too: the volatile companies that failed are missing, and they would pull the "high-risk" side down.
#
# ## 7 · Do stocks move together in a crisis?

# %%
cv = A.correlation_vs_volatility(corr)
ec = A.episode_correlation(stock, bears)

fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1.6, 1], "wspace": 0.25})
ax = axes[0]
style.shade_periods(ax, bears)
ax.plot(corr["Date"], corr["avg_pairwise_corr"], color=style.BLUE, lw=1.8)
ax.set_ylabel("Average pairwise correlation")
ax.set_title("How much stocks move together, over time")
style.subtitle(ax, f"Trailing 6-month window, sampled monthly. Correlation vs market volatility: Spearman ρ = {cv['rho']:.2f}")
ax.legend(loc="upper left")

ax = axes[1]
e = ec.sort_values("peak_date").reset_index(drop=True)
lab = e["peak_date"].dt.strftime("%b %Y")
y = np.arange(len(e))[::-1]
for yi, b0, b1 in zip(y, e["corr_before"], e["corr_during"]):
    ax.plot([b0, b1], [yi, yi], color=style.HIGHLIGHT if b1 > b0 + 0.1 else style.CONTEXT, lw=2, zorder=1)
ax.scatter(e["corr_before"], y, s=45, color="white", edgecolor=style.INK_MUTED, lw=1.5, zorder=2, label="Before (same length)")
ax.scatter(e["corr_during"], y, s=55, color=style.HIGHLIGHT, edgecolor="white", lw=1.5, zorder=3, label="During")
ax.set_yticks(y, lab)
ax.grid(axis="y", visible=False)
ax.set_xlabel("Average pairwise correlation")
ax.set_title("Before vs during each bear market")
style.subtitle(ax, f"Rose in {(e['change'] > 0).sum()} of {len(e)}; Wilcoxon p = {ec.attrs['wilcoxon_p']:.3f}")
ax.legend(loc="upper right", fontsize=8.5)
style.source_note(fig)
style.save_fig(fig, "03_07_correlation_regimes")
plt.show()
ec.round({"corr_before": 3, "corr_during": 3, "change": 3})

# %% [markdown]
# **Takeaway:** stocks move together more when the market is turbulent (ρ = 0.50 between market volatility and average correlation). In a paired before/during comparison, correlation rose in **9 of 13** bear markets (Wilcoxon p = 0.016). The shock-driven crashes stand out: in COVID (Feb–Mar 2020) average correlation jumped from 0.31 to **0.79**, and it rose by about 0.2 or more in 2008, 2018, 2022 and 2025. **Diversification across these stocks weakens exactly when it is needed.** The exception is instructive: in the dot-com bust correlation stayed low (≈ 0.15), because a tech-specific crash hit some stocks while others rose.
#
# The monthly correlation windows overlap, so the ρ = 0.50 p-value is optimistic. The paired episode test is the stricter evidence.

# %%
recent = stock[stock["Date"] >= stock["Date"].max() - pd.Timedelta(days=3 * 365)]
rv = recent.assign(rv=recent["ret"].where(recent["ret_valid"])).pivot(index="Date", columns="Ticker", values="rv")
order = summary.assign(o=summary["sector_group"].map({s: i for i, s in enumerate(style.SECTOR_ORDER)})).sort_values(["o", "Ticker"])
order = [t for t in order["Ticker"] if t in rv.columns]
cm = rv[order].corr()

fig, ax = plt.subplots(figsize=(10, 9))
sns.heatmap(cm, cmap=style.SEQUENTIAL, vmin=0, vmax=1, square=True, xticklabels=False, yticklabels=False,
            cbar_kws={"shrink": 0.6, "label": "Correlation of daily returns"}, ax=ax)
groups = summary.set_index("Ticker").loc[order, "sector_group"]
pos = 0
for sg in style.SECTOR_ORDER:
    k = (groups == sg).sum()
    if k == 0:
        continue
    ax.add_patch(plt.Rectangle((pos, pos), k, k, fill=False, edgecolor=style.SECTOR_COLORS[sg], lw=2.2))
    ax.text(-1.5, pos + k / 2, f"{sg} ({k})", ha="right", va="center", fontsize=9, color=style.INK)
    pos += k
ax.set_xlabel("")
ax.set_ylabel("")
ax.set_title("Stocks correlate most with their own sector (last 3 years)")
style.subtitle(ax, "98 stocks ordered by sector group; outlined squares = within-sector pairs")
style.save_fig(fig, "03_07b_correlation_heatmap")
plt.show()

within, across = [], []
g = groups.to_dict()
for i, a in enumerate(order):
    for b2 in order[i + 1:]:
        (within if g[a] == g[b2] else across).append(cm.loc[a, b2])
print(f"Median correlation within sector: {np.median(within):.2f}; across sectors: {np.median(across):.2f}; "
      f"Mann–Whitney p = {stats.mannwhitneyu(within, across, alternative='greater').pvalue:.1e}")

# %% [markdown]
# **Takeaway:** the outlined blocks are darker. Over the last three years, two stocks from the same sector had a median correlation of 0.33, against 0.21 for stocks from different sectors (Mann–Whitney p < 0.001). Spreading money across sectors does reduce how much holdings move together, but section 7 shows this benefit shrinks in a crash.
#
# ## 8 · Trading volume: what does heavy trading tell us?

# %%
vd = A.volume_volatility_deciles(stock)
dv = market.groupby(market["Date"].dt.year)["total_dollar_volume"].sum() / 1e12
dv = dv[dv.index < 2026]

fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.3), gridspec_kw={"wspace": 0.28})
ax = axes[0]
ax.bar(dv.index, dv.values, color=style.BLUE, width=0.75)
ax.set_ylabel("Dollar volume traded ($ trillions)")
ax.set_title(f"Money traded in these stocks grew {dv.iloc[-1] / dv.iloc[0]:.0f}× since 2000")
style.subtitle(ax, f"\\${dv.iloc[0]:.1f}T in 2000 vs \\${dv.iloc[-1]:.1f}T in 2025 (2026 partial, excluded)")
ax.grid(axis="x", visible=False)

ax = axes[1]
ax.plot(vd["decile"].astype(int), vd["mean_abs_return"] * 100, color=style.HIGHLIGHT, marker="o", ms=7, mec="white", mew=1.5, label="Average size of move |return|")
ax.set_xlabel("Relative-volume decile (1 = quietest days, 10 = busiest)")
ax.set_ylabel("Average absolute daily return (%)")
ax.set_xticks(range(1, 11))
ax.set_ylim(0, 4)
ax2_vals = vd["share_up"] * 100
for x_, v in zip(vd["decile"].astype(int), ax2_vals):
    ax.text(x_, 0.25, f"{v:.0f}%", ha="center", fontsize=8, color=style.INK_MUTED)
ax.text(0.6, 0.6, "Share of days that closed up:", fontsize=8, color=style.INK_MUTED)
ax.set_title("Busy days are big-move days, but not more often up")
style.subtitle(ax, f"Pooled over 98 stocks. Per-stock Spearman(volume, |return|) > 0 for all 98 (median {summary['volume_volatility_spearman'].median():.2f})")
style.source_note(fig)
style.save_fig(fig, "03_08_volume")
plt.show()
vd

# %% [markdown]
# **Takeaway:** on a stock's busiest 10% of days (about 2.3× its normal volume), the average move is 3.5%, against 1.0% on its quietest days. The positive volume–volatility link holds for **every one of the 98 stocks**. But the share of up-days is about 50% in every decile, so **heavy volume signals that something big is happening, not which way it will go.** Total trading value grew about 15×, from $3.7T to $53.9T a year.
#
# ## 9 · Are there calendar patterns (seasonality)?

# %%
ce = A.calendar_effects(market, periods)
mm = ce["monthly_mean"] * 100
fig, ax = plt.subplots(figsize=(9.5, 3.8))
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
ax.bar(months, mm.values, color=[style.LOSS if v < 0 else style.CONTEXT for v in mm.values], width=0.65)
ax.axhline(0, color=style.INK_MUTED, lw=0.8)
ax.set_ylabel("Average QQQ monthly return (%)")
ax.grid(axis="x", visible=False)
ax.set_title("September looks weak, but the month-to-month differences are not significant")
style.subtitle(ax, f"{ce['n_months']} months, 2000–2026. Kruskal–Wallis p = {ce['month_kruskal_p']:.2f} (month); "
                   f"p = {ce['weekday_kruskal_p']:.2f} (weekday)")
style.source_note(fig, "Source: QQQ (Yahoo Finance).")
style.save_fig(fig, "03_09_seasonality")
plt.show()

# %% [markdown]
# **Takeaway:** September has the lowest average (−1.9%) and October the highest (+2.8%), which matches the popular "September effect". But with only about 26 Septembers the variation is far too large to call it real (Kruskal–Wallis p = 0.37). Weekday differences are not significant either (p = 0.26). **This is a pattern the eye sees but the statistics do not support**, so it will not be presented as a finding.
#
# ## 10 · Do sectors differ?

# %%
sc = A.sector_comparison(summary)
fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6), sharey=True, gridspec_kw={"wspace": 0.08})
order_sg = [s for s in style.SECTOR_ORDER if s in long_lived["sector_group"].unique()]
for ax, col, title, p in [
    (axes[0], "ann_volatility", "Volatility differs by sector…", sc.attrs["kruskal_p_volatility"]),
    (axes[1], "cagr", "…long-run growth does not (significantly)", sc.attrs["kruskal_p_cagr"])]:
    for i, sg in enumerate(order_sg):
        d = long_lived.loc[long_lived["sector_group"] == sg, col] * 100
        jitter = np.random.default_rng(i).uniform(-0.18, 0.18, len(d))
        ax.scatter(d, np.full(len(d), i) + jitter, s=34, color=style.SECTOR_COLORS[sg], edgecolor="white", lw=1.2)
        ax.plot([d.median()] * 2, [i - 0.3, i + 0.3], color=style.INK, lw=2.2)
    ax.set_title(title)
    style.subtitle(ax, f"Kruskal–Wallis p = {p:.4f}" if p < 0.01 else f"Kruskal–Wallis p = {p:.2f}")
    ax.grid(axis="y", visible=False)
axes[0].set_yticks(range(len(order_sg)), order_sg)
axes[0].invert_yaxis()
axes[0].set_xlabel("Annualised volatility (%)")
axes[1].set_xlabel("CAGR (%)")
style.source_note(fig, "Stocks with ≥ 10 years of data. Black bar = sector median. Sector = Yahoo Finance; small sectors grouped as Other.")
style.save_fig(fig, "03_10_sectors")
plt.show()
sc

# %% [markdown]
# **Takeaway:** sector decides **how bumpy the ride is**, not how far it goes. Volatility differs strongly by sector (Kruskal–Wallis p < 0.001): Consumer Defensive is the calmest (median volatility 27%, beta 0.40) and Healthcare (47%) and Consumer Cyclical (43%) the wildest. Median CAGRs range from 10% to 17%, but the differences are not statistically significant (p = 0.15). With 7–33 stocks per group, small real differences could go undetected, so this is "no evidence of a difference", not proof of none.
#
# ## 11 · Has the market become more concentrated recently?

# %%
yy = periods[(periods["freq"] == "Y") & ~periods["first_period"] & ~periods["incomplete_period"]
             & ~periods["Ticker"].isin(["QQQ", "EW_UNIVERSE"])]
qy = periods[(periods["freq"] == "Y") & (periods["Ticker"] == "QQQ")].set_index("year")["ret"]
beat = yy.assign(beat=yy["ret"] > yy["year"].map(qy)).groupby("year")["beat"].mean()

fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.2), gridspec_kw={"width_ratios": [1.6, 1], "wspace": 0.25})
ax = axes[0]
ax.bar(beat.index, beat.values * 100, color=[style.HIGHLIGHT if y >= 2023 else style.CONTEXT for y in beat.index], width=0.75)
ax.axhline(50, color=style.INK_MUTED, lw=0.8)
ax.set_ylabel("% of stocks beating QQQ that year")
ax.grid(axis="x", visible=False)
ax.set_title("Fewer stocks keep up with the index")
style.subtitle(ax, f"2024: {beat.loc[2024]:.0%}, 2025: {beat.loc[2025]:.0%}, the lowest shares in the data")

ax = axes[1]
cd = summary["current_drawdown"] * 100
ax.hist(cd, bins=np.arange(-100, 5, 5), color=style.CONTEXT, edgecolor="white", lw=2)
ax.hist(cd[cd < -20], bins=np.arange(-100, 5, 5), color=style.HIGHLIGHT, edgecolor="white", lw=2)
ax.axvline(m["qqq_drawdown"].iloc[-1] * 100, color=style.MARKET, lw=2)
ax.text(m["qqq_drawdown"].iloc[-1] * 100 - 2, ax.get_ylim()[1] * 0.92, f"QQQ {m['qqq_drawdown'].iloc[-1]:.0%}",
        ha="right", fontsize=9, fontweight="bold")
ax.set_xlabel("Distance below own all-time high (%)")
ax.set_ylabel("Stocks")
ax.set_title(f"{(cd < -20).sum()} of 98 stocks sit > 20% below their peak")
style.subtitle(ax, f"As of {m.index[-1]:%d %b %Y}, while QQQ is just {abs(m['qqq_drawdown'].iloc[-1]):.0%} below its own")
style.source_note(fig)
style.save_fig(fig, "03_11_concentration")
plt.show()

# %% [markdown]
# **Takeaway:** in 2024 only 24% of these stocks beat QQQ, and in 2025 only 29%, the lowest shares in 25 years. On the last day of data the index was only 5% below its record, yet **54 of 98 stocks were more than 20% below their own peaks**. A handful of giants carry the index while most of the stocks lag. This is the same concentration pattern as section 4, now visible in real time. QQQ is weighted by market cap while our comparison counts each stock equally, so part of this reflects how the index is built.
#
# ## 12 · Anomalies: the most extreme days

# %%
ext = stock.loc[stock["ret_valid"]].assign(abs_ret=lambda d: d["ret"].abs()).nlargest(12, "abs_ret")
ext[["Date", "Ticker", "company", "ret", "rel_volume", "Close"]].reset_index(drop=True)

# %%
pd.concat([m["qqq_ret"].nsmallest(5), m["qqq_ret"].nlargest(5)]).to_frame("QQQ daily return")

# %% [markdown]
# Biotech dominates the list (REGN, VRTX, BIIB), where a single trial result or regulatory decision can move a stock 40–75% in a day. Every one of these days traded at **5–62× normal volume**, so they are real trading events. An unadjusted stock split would show a huge 'move' with ordinary volume, and none appears, which confirms the split adjustment. QQQ's worst day was 16 March 2020 (−12.0%, COVID), and its best was 3 January 2001 (+16.8%, a surprise Fed rate cut).
#
# ## Summary: candidate findings for story selection
#
# | # | Finding | Evidence | Strength |
# |---|---|---|---|
# | 1 | **Survivorship:** today's leaders rose through the dot-com crash while the real index lost 83% | Basket 20.4%/yr vs QQQ 8.1%/yr; 2000–02 gap | Very strong, and the data's biggest trap |
# | 2 | **Concentration:** a few stocks create most of the wealth | 5 of 55 = 78% of final value; median 16× vs mean 118× | Very strong |
# | 3 | **The price of winning:** nearly every winner crashed hard | Median max drawdown −76%; NVDA −89%, AMZN −94%; 48% of days > 20% under peak | Very strong |
# | 4 | **Diversification fails in crises** | Correlation rose in 9/13 bear markets (p = 0.016); COVID 0.31 → 0.79 | Strong |
# | 5 | **Recovery can take decades**, even for survivors | QQQ 14.9 yrs; MU 21.5, AMD 19.5, INTC 17.5 | Strong |
# | 6 | **Narrow leadership today** | 24–29% of stocks beat QQQ in 2024–25; 54/98 > 20% below peak | Strong (partly an index-weighting effect) |
# | 7 | **Volume signals size, not direction** | Positive in 98/98 stocks; up-day share flat at ≈ 50% | Strong but less surprising |
# | 8 | **Extreme days are ~100× more common than a bell curve predicts** | 45 vs 0.4 days beyond ±4 SD | Strong; supporting context |
# | – | Risk was not reliably rewarded | ρ = 0.18, p = 0.10 | Weak (no significant relationship) |
# | – | "September effect", weekday effects | p = 0.37, p = 0.26 | Not supported; myth-busting only |
# | – | Sectors differ in return | p = 0.15 | Not supported (volatility differs, p < 0.001) |
#
# Stage 3 (`04_story_discovery.ipynb`) will rank these and choose the central story.
