# %% [markdown]
# # 02 · Feature engineering
#
# **Goal:** turn raw prices into measures that answer questions: *how much did it grow, how bumpy was the ride, how deep did it fall, how did it compare with the market?*
#
# All features are computed in `src/feature_engineering.py` and written to `data/processed/` by `scripts/build_dataset.py`. This notebook explains each one, shows examples, and re-runs the independent correctness checks.
#
# **Rules that apply to every feature**
# - **Total returns.** Returns use `Adj Close`, so dividends count.
# - **No look-ahead.** Every rolling window is trailing. A value on day *t* uses data up to *t*, and relative volume uses only days before *t*. This project makes no predictions, but the same discipline keeps every chart honest.
# - **Trusted returns only.** Volatility, beta and distribution statistics use a daily return only if the previous price is ≥ $1 (see notebook 01).

# %%
import sys
from pathlib import Path

ROOT = Path.cwd().resolve().parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from src import config, style, validation
from src.data_loader import load_raw_prices, load_benchmark, load_sector_map
from src.preprocessing import clean_prices
from src.feature_engineering import (build_stock_features, build_market_daily, build_sector_daily,
                                     build_period_returns, build_stock_summary, build_correlation_monthly)

style.apply_matplotlib_style()
pd.set_option("display.max_columns", 50)

raw, bench, sectors = load_raw_prices(), load_benchmark(), load_sector_map()
clean = clean_prices(raw, sectors)
stock = build_stock_features(clean, bench)
market = build_market_daily(stock, bench)
periods = build_period_returns(stock, market)
summary = build_stock_summary(stock, market, periods, sectors)
print(f"stock_daily: {stock.shape[0]:,} rows × {stock.shape[1]} columns for {stock['Ticker'].nunique()} tickers")

# %% [markdown]
# ## Feature dictionary
#
# | Feature | Definition | Why it is useful |
# |---|---|---|
# | `ret` | Adj Close<sub>t</sub> / Adj Close<sub>t−1</sub> − 1 | The daily total return, the building block for everything else |
# | `ret_valid` | Previous Adj Close ≥ $1 | Marks returns that cent-rounding has not distorted |
# | `log_ret` | ln(1 + `ret`) | Adds up over time; suits statistical tests |
# | `price_change` | Close<sub>t</sub> − Close<sub>t−1</sub> | The daily move in dollars (split-adjusted) |
# | `cum_return` | Adj Close<sub>t</sub> / Adj Close<sub>first day</sub> − 1 | "What did $1 at listing become?" |
# | `ma_7`, `ma_30`, `ma_50`, `ma_200` | Trailing mean of Adj Close over 7/30/50/200 trading days | Smooths the noise to show the trend |
# | `ma50_above_ma200`, `ma_cross` | Trend state; +1 on a *golden cross*, −1 on a *death cross* | A common trend signal; used here only to describe trends, not to forecast |
# | `price_vs_ma200` | Adj Close / MA200 − 1 | How stretched a price is above or below its long-term trend |
# | `vol_21d`, `vol_63d` | Standard deviation of valid returns over ~1 month / ~1 quarter × √252 | Annualised volatility: how bumpy the ride is right now |
# | `hl_range_pct` | (High − Low) / Close | Intraday swing; a second, independent volatility measure |
# | `drawdown` | Adj Close / running peak − 1 | How far below its best price a stock is: the pain an investor feels |
# | `log_volume`, `volume_change` | ln(Volume); daily % change | Volume is very skewed, so the log makes it comparable |
# | `rel_volume` | Volume / median volume of the **previous** 50 days | "Unusual activity": ≥ 3× counts as a spike |
# | `dollar_volume` | Close × Volume | Money traded; comparable across stocks with different prices |
# | `excess_ret_qqq` | `ret` − QQQ return | Daily out- or under-performance vs the real index |
# | `rel_perf_qqq` | (1 + cum_return) / QQQ growth since listing − 1 | Relative-strength line: is the stock beating the index since it listed? |
# | `beta_252d` | Rolling 1-year cov(stock, QQQ) / var(QQQ) | Market sensitivity: 1.5 means it tends to move 1.5× the index |
# | `year`, `quarter`, `month`, `weekday` | Calendar parts of `Date` | For seasonality tests |
#
# **Derived tables**
#
# | Table | Contents |
# |---|---|
# | `market_daily` | QQQ features plus the equal-weight survivor basket, market breadth (share of stocks up, share above MA200), cross-sectional dispersion, dollar volume and volume-spike counts |
# | `sector_daily` | Equal-weight daily return, growth index and drawdown per sector group |
# | `period_returns` | Monthly, quarterly and yearly returns per stock, QQQ and the basket, with flags for partial first and last periods |
# | `stock_summary` | One row per stock: CAGR, volatility, Sharpe and Sortino ratios (risk-free rate = 0), max drawdown with dates and recovery, beta, years beating QQQ, volume–volatility link |
# | `correlation_monthly` | Average pairwise correlation of the stocks over a trailing 6-month window, sampled monthly |
#
# **Risk-free rate note:** no interest-rate data is in scope, so Sharpe and Sortino ratios use a 0% risk-free rate. They rank stocks correctly but overstate absolute values in years when cash paid well.

# %%
cols = ["Ticker", "Date", "Adj Close", "ret", "ret_valid", "cum_return", "ma_50", "ma_200",
        "vol_63d", "drawdown", "rel_volume", "beta_252d", "rel_perf_qqq"]
stock.loc[stock["Ticker"] == "NVDA", cols].tail(5)

# %% [markdown]
# ## Example 1 · Trend: moving averages and crossovers
#
# The 50-day and 200-day averages smooth daily noise. A **golden cross** (50 moves above 200) marks the start of an up-trend, and a **death cross** marks a down-trend.

# %%
a = stock[(stock["Ticker"] == "AAPL") & (stock["Date"] >= "2021-01-01")].set_index("Date")
fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(a.index, a["Adj Close"], color=style.CONTEXT, lw=1.2, label="Adjusted price")
ax.plot(a.index, a["ma_50"], color=style.BLUE, lw=1.8, label="50-day average")
ax.plot(a.index, a["ma_200"], color=style.INK, lw=1.8, label="200-day average")
gc, dc = a[a["ma_cross"] == 1], a[a["ma_cross"] == -1]
ax.scatter(gc.index, gc["ma_50"], marker="^", s=70, color=style.BLUE, edgecolor="white", lw=1.5, zorder=5, label="Golden cross")
ax.scatter(dc.index, dc["ma_50"], marker="v", s=70, color=style.HIGHLIGHT, edgecolor="white", lw=1.5, zorder=5, label="Death cross")
ax.set_ylabel("USD (adjusted)")
ax.set_title("Apple: moving averages turn a noisy price into a readable trend")
style.subtitle(ax, "Triangles mark crossovers of the 50-day and 200-day averages; shape and colour both encode direction")
ax.legend(loc="upper left", ncols=3)
style.source_note(fig)
style.save_fig(fig, "02_moving_averages")
plt.show()

# %% [markdown]
# ## Example 2 · Drawdown: the pain an investor feels
#
# `drawdown` measures the distance below the best price so far. It shows something cumulative returns hide: **how long you would have had to wait, deep in the red.**

# %%
n = stock[stock["Ticker"] == "NVDA"].set_index("Date")
fig, ax = plt.subplots(figsize=(10, 3.6))
ax.fill_between(n.index, n["drawdown"] * 100, 0, color=style.HIGHLIGHT, alpha=0.25, lw=0)
ax.plot(n.index, n["drawdown"] * 100, color=style.HIGHLIGHT, lw=1)
low = n["drawdown"].idxmin()
ax.annotate(f"{n['drawdown'].min():.0%} ({low:%b %Y})", (low, n["drawdown"].min() * 100),
            xytext=(26, -10), textcoords="offset points", fontsize=10,
            arrowprops=dict(arrowstyle="-", color=style.INK_MUTED, lw=0.8))
ax.set_ylabel("% below previous peak")
ax.set_ylim(-105, 3)
ax.set_title("NVIDIA spent most of its history well below a previous peak")
s = summary.set_index("Ticker").loc["NVDA"]
style.subtitle(ax, f"Share of trading days more than 20% below the peak: {s['pct_time_deep_drawdown']:.0%}")
style.source_note(fig)
style.save_fig(fig, "02_drawdown_nvda")
plt.show()

# %% [markdown]
# ## Example 3 · Rolling volatility and relative volume

# %%
fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"hspace": 0.35})
m = market.set_index("Date")
axes[0].plot(m.index, m["qqq_vol_63d"] * 100, color=style.MARKET, lw=1.4)
axes[0].axhline(m["qqq_vol_63d"].median() * 100, color=style.INK_MUTED, lw=0.8)
axes[0].text(m.index[0], m["qqq_vol_63d"].median() * 100 - 7, f"median {m['qqq_vol_63d'].median():.0%}", ha="left", fontsize=9, color=style.INK_MUTED)
axes[0].set_ylabel("Annualised %")
axes[0].set_title("QQQ volatility (63-day) comes in bursts")
axes[1].bar(m.index, m["volume_spikes"], width=3, color=style.BLUE)
axes[1].set_ylabel("Stocks")
axes[1].set_title("Stocks trading ≥ 3× their usual volume, per day")
style.source_note(fig)
style.save_fig(fig, "02_volatility_volume")
plt.show()

# %% [markdown]
# ## Correctness checks
#
# Each check recomputes a feature independently, the slow and obvious way, on a random sample and compares the results. These are the same checks `scripts/build_dataset.py` runs on every build.

# %%
for c in validation.run_all(raw, stock, market, periods):
    print(c)

# %% [markdown]
# ## Feature distributions: sanity check

# %%
num = ["ret", "vol_63d", "drawdown", "rel_volume", "hl_range_pct", "beta_252d", "price_vs_ma200"]
stock.loc[stock["ret_valid"], num].describe(percentiles=[0.01, 0.5, 0.99]).T

# %% [markdown]
# The values are plausible. The average daily return is 0.09% (median 0.05%). The median 63-day volatility is about 31% a year, roughly 1.7× QQQ's median of 18%, which is typical for single stocks against a diversified index. The median rolling beta is 0.89, and drawdowns are never positive.
#
# ## Per-stock summary (first rows)

# %%
summary[["Ticker", "company", "sector_group", "years", "total_multiple", "cagr", "qqq_cagr_same_period",
         "ann_volatility", "max_drawdown", "beta_qqq", "sharpe_rf0"]].sort_values("cagr", ascending=False).head(10)

# %% [markdown]
# Next notebook: **03 · Exploratory analysis**.
