# %% [markdown]
# # 01 · Data understanding
#
# **Goal:** learn what the NASDAQ dataset actually contains, and what could mislead us, before any analysis.
#
# This notebook answers four questions:
# 1. What is in the file (rows, columns, types, units, coverage)?
# 2. Is the data internally consistent?
# 3. Which data problems could distort the results?
# 4. What external data do we need, and does it line up with the main file?
#
# Every check here is reproducible. `src/preprocessing.py` holds the cleaning rules, and `data/README.md` documents the sources.

# %%
import sys
from pathlib import Path

ROOT = Path.cwd().resolve().parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from src import config, style
from src.data_loader import load_raw_prices, load_benchmark, load_sector_map
from src.preprocessing import dataset_checks, quality_report

style.apply_matplotlib_style()
pd.set_option("display.max_columns", 30)
pd.set_option("display.float_format", lambda v: f"{v:,.4f}")

raw = load_raw_prices()
bench = load_benchmark()
sectors = load_sector_map()

# %% [markdown]
# ## 1 · What is in the file?

# %%
print(f"Rows: {len(raw):,}   Columns: {raw.shape[1]}")
print(f"Tickers: {raw['Ticker'].nunique()}   Trading days: {raw['Date'].nunique():,}")
print(f"Date range: {raw['Date'].min().date()} → {raw['Date'].max().date()}")
raw.dtypes.to_frame("dtype")

# %%
raw.head()

# %% [markdown]
# | Column | Type | Meaning | Unit |
# |---|---|---|---|
# | `Ticker` | categorical | Stock symbol (100 unique) | – |
# | `Date` | temporal | Trading day (weekdays only, exchange holidays absent) | day |
# | `Open`, `High`, `Low`, `Close` | numerical | Daily prices, **adjusted for splits** (Apple shows $1.00 on 3 Jan 2000) | USD per share |
# | `Adj Close` | numerical | Close **adjusted for splits and dividends**, so its changes are *total* returns | USD per share |
# | `Volume` | numerical | Shares traded that day, split-adjusted | shares |
#
# **What the file does not contain:** index levels, company names, sectors, market capitalisation or fundamentals. It is a **panel of individual stocks**: one row per stock per trading day, in long format.

# %%
raw.describe().T

# %% [markdown]
# ## 2 · Is the data internally consistent?
#
# Each check below counts violations, so every value should be **0**.

# %%
pd.Series(dataset_checks(raw), name="violations").to_frame()

# %% [markdown]
# There are no missing values and no duplicates. The high/low/open/close logic always holds, and no price is zero or negative. `Adj Close` is never above `Close`, which fits dividend adjustment.

# %% [markdown]
# ## 3 · Coverage: the panel is unbalanced

# %%
qr = quality_report(raw)
n_per_day = raw.groupby("Date").size()
full = (qr["first_date"] == raw["Date"].min()).sum()

fig, ax = plt.subplots(figsize=(10, 3.6))
ax.plot(n_per_day.index, n_per_day.values, color=style.BLUE)
ax.set_ylim(0, 105)
ax.set_ylabel("Stocks with data")
ax.set_title("The dataset grows from 55 to 100 stocks as companies list")
style.subtitle(ax, f"{full} stocks have the full history from 2000; the newest listing is ARM (Sept 2023)")
ax.annotate("55 stocks", (n_per_day.index[0], 55), xytext=(10, -14), textcoords="offset points", color=style.INK_MUTED)
ax.annotate("100 stocks", (n_per_day.index[-1], 100), xytext=(-60, -16), textcoords="offset points", color=style.INK_MUTED)
style.source_note(fig, "Source: course NASDAQ-100 dataset.")
style.save_fig(fig, "01_coverage")
plt.show()

# %%
late = qr[qr["first_date"] > raw["Date"].min()].sort_values("first_date")
print(f"{len(late)} tickers start after 2000-01-03. No ticker has gaps inside its own date range "
      f"(max missing days in span = {qr['missing_days_in_span'].max()}).")
late[["Ticker", "first_date", "rows"]].tail(10)

# %% [markdown]
# **Implication:** stocks have different history lengths. Comparisons must use annualised measures (such as CAGR) or a common time window. Ranking raw total returns would unfairly favour the old stocks.

# %% [markdown]
# ## 4 · Data problems that could distort the results
#
# ### 4a · Stale prices: AstraZeneca (AZN)

# %%
qr.sort_values("zero_volume_days", ascending=False)[
    ["Ticker", "rows", "zero_volume_days", "flat_bar_days", "low_price_days", "max_abs_daily_return"]].head(6)

# %%
azn = raw[raw["Ticker"] == "AZN"]
azn.groupby(azn["Date"].dt.year)["Volume"].median().to_frame("median daily volume").T

# %% [markdown]
# Before 2026, AZN's median volume is between 0 and 2,600 shares a day, while a typical stock in this file trades millions. It also has 2,565 days where open = high = low = close. The AZN series is effectively stale quotes, so **AZN is excluded** from return, volatility and correlation analysis.
#
# ### 4b · The same company twice: GOOG and GOOGL

# %%
g = raw[raw["Ticker"].isin(["GOOG", "GOOGL"])].pivot(index="Date", columns="Ticker", values="Adj Close").pct_change().dropna()
print(f"Daily-return correlation GOOG vs GOOGL: {g.corr().iloc[0, 1]:.4f}")

# %% [markdown]
# These are two share classes of Alphabet. Keeping both would count Alphabet twice in averages and correlations, so **GOOG is dropped** and GOOGL kept.
#
# ### 4c · Rounding: prices are stored to whole cents
#
# NVIDIA's split-adjusted price in 2000 is about **$0.09**. At that level a one-cent tick is an 11% "return", and an unchanged price is a 0% return. How much does this distort daily returns?

# %%
r = raw.sort_values(["Ticker", "Date"]).copy()
r["prev"] = r.groupby("Ticker")["Adj Close"].shift(1)
r["ret"] = r["Adj Close"] / r["prev"] - 1
r = r.dropna(subset=["ret"])
r["price_bucket"] = pd.cut(r["prev"], [0, 1, 5, 20, np.inf], labels=["< $1", "$1–5", "$5–20", "> $20"], right=False)
bucket = r.groupby("price_bucket", observed=True).agg(
    days=("ret", "size"), share_zero_return=("ret", lambda s: (s == 0).mean()))
bucket

# %%
fig, ax = plt.subplots(figsize=(7.5, 3.4))
colors = [style.HIGHLIGHT, style.CONTEXT, style.CONTEXT, style.CONTEXT]
bars = ax.barh(bucket.index.astype(str)[::-1], bucket["share_zero_return"][::-1] * 100, color=colors[::-1], height=0.6)
for b, v in zip(bars, bucket["share_zero_return"][::-1] * 100):
    ax.text(v + 0.8, b.get_y() + b.get_height() / 2, f"{v:.0f}%", va="center", fontsize=10)
ax.set_xlabel("Share of days with exactly 0% return")
ax.set_title("Below $1, rounding turns 41% of days into fake 'no change' days")
style.subtitle(ax, "Daily returns grouped by the previous day's adjusted price")
ax.grid(axis="y", visible=False)
style.source_note(fig, "Source: course NASDAQ-100 dataset.")
style.save_fig(fig, "01_rounding_problem")
plt.show()

# %% [markdown]
# **Rule adopted:** daily-return statistics (volatility, distributions, beta, correlation) use a return only when the previous price is **≥ $1**. This removes 12,433 of about 514,000 rows (2.4%), mostly before 2005. Long-run growth multiples from very low starting prices (NVDA, MNST) are reported as **approximate**.
#
# ### 4d · Survivorship bias: the most important caveat
#
# The file contains only companies that are **large NASDAQ stocks today**. Companies that collapsed or were removed after the dot-com bubble are missing. We measure the effect against **QQQ**, an ETF that tracks the real NASDAQ-100, including the companies that later failed.

# %%
from src.data_loader import load_processed
periods = load_processed("period_returns")
yr = (periods[(periods["freq"] == "Y") & periods["Ticker"].isin(["QQQ", "EW_UNIVERSE"])]
      .pivot(index="year", columns="Ticker", values="ret").rename(columns={"EW_UNIVERSE": "Survivor basket", "QQQ": "QQQ (real index)"}))
(yr.loc[2000:2002] * 100).round(1)

# %% [markdown]
# An equal-weight basket of the file's stocks **gained** in 2000 and 2001, while the real index **lost more than a third** in each year. The file tells the story of the winners, not of the market. Every chart that shows the "market" uses QQQ, and every claim about the stocks is framed as *"what happened to today's leaders"*.
#
# ## 5 · External data: the benchmark and sector labels

# %%
print(f"QQQ rows: {len(bench):,}; same trading calendar as the main file: "
      f"{set(bench['Date']) == set(raw['Date'])}")
print(f"Sector map: {sectors['Ticker'].nunique()} tickers, sector missing for {sectors['sector'].isna().sum()}")
sectors["sector"].value_counts().to_frame("tickers")

# %% [markdown]
# Sector labels come from Yahoo Finance, the only source covering all 100 tickers. Nasdaq's own ICB classification is kept as a cross-reference, but 20 of the tickers are no longer index members, so it covers only 80. Sectors with fewer than 5 analysis stocks (Utilities, Energy, Financial Services, Real Estate, Basic Materials) are grouped as **"Other"**. That leaves six named groups, which matches the six colour-blind-safe colours.
#
# One naming trap: **`FANG` is Diamondback Energy**, an oil producer, not the "FAANG" big-tech nickname.

# %%
sectors.loc[sectors["Ticker"] == "FANG", ["Ticker", "company", "sector", "industry"]]

# %% [markdown]
# ## Summary of decisions
#
# | Issue | Decision |
# |---|---|
# | AZN stale prices | Excluded (98 analysis tickers remain) |
# | GOOG duplicates GOOGL | GOOG excluded |
# | Rounding below $1 | Daily-return statistics use only returns whose previous price is ≥ $1 |
# | Unbalanced panel | Annualised metrics and common windows |
# | Survivorship bias | QQQ is the market benchmark; findings are framed as "today's leaders" |
# | No sectors or names | Added from `sector_map.csv` (Yahoo Finance) |
#
# Next notebook: **02 · Feature engineering**.
