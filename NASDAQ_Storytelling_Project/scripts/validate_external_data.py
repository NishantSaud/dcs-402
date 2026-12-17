"""Sanity-check the external data against the main dataset.

Run from the project root after fetch_external_data.py:
    .venv/bin/python scripts/validate_external_data.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
main_df = pd.read_csv(ROOT / "data" / "raw" / "NASDAQ100_Historical_Data.csv", parse_dates=["Date"])
qqq = pd.read_csv(ROOT / "data" / "external" / "qqq_benchmark.csv", parse_dates=["Date"])
sectors = pd.read_csv(ROOT / "data" / "external" / "sector_map.csv")

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"[{'PASS' if ok else 'FAIL'}] {name}{' — ' + detail if detail else ''}")
    if not ok:
        failures.append(name)


# --- QQQ benchmark -----------------------------------------------------------
main_dates = pd.Index(main_df["Date"].unique()).sort_values()
qqq_dates = pd.Index(qqq["Date"]).sort_values()
check("QQQ has no duplicate dates", not qqq["Date"].duplicated().any())
check("QQQ has no missing values", not qqq.isna().any().any())
missing = main_dates.difference(qqq_dates)
extra = qqq_dates.difference(main_dates)
check("QQQ calendar matches main dataset", len(missing) == 0 and len(extra) == 0,
      f"{len(qqq_dates):,} QQQ days vs {len(main_dates):,} main days; missing {len(missing)}, extra {len(extra)}")
check("QQQ OHLC is internally consistent",
      bool(((qqq.High >= qqq.Low) & qqq.Close.between(qqq.Low, qqq.High) & qqq.Open.between(qqq.Low, qqq.High)).all()))
check("QQQ Adj Close <= Close (dividend-adjusted)", bool((qqq["Adj Close"] <= qqq["Close"] + 1e-6).all()))
qret = qqq.set_index("Date")["Adj Close"].pct_change()
# An unadjusted 2:1 split would show as a ~-50% day. The largest genuine QQQ move
# is +16.8% on 2001-01-03 (surprise Fed rate cut), so 25% separates the two.
big = qret[qret.abs() > 0.25]
check("QQQ has no unadjusted split jumps (|daily ret| > 25%)", big.empty, f"{len(big)} days" if len(big) else "")
check("QQQ split on 2000-03-20 is adjusted (no jump around it)", qret["2000-03-17":"2000-03-21"].abs().max() < 0.1)

# --- Sector map ----------------------------------------------------------------
tickers = set(main_df["Ticker"].unique())
check("Sector map covers every ticker", set(sectors["Ticker"]) == tickers,
      f"{len(set(sectors['Ticker']) & tickers)}/{len(tickers)}")
check("Every ticker has a sector", sectors["sector"].notna().all(),
      f"missing: {sectors.loc[sectors['sector'].isna(), 'Ticker'].tolist()}")
check("Every ticker has a company name", sectors["company"].notna().all())
print("\nTickers per sector (Yahoo Finance taxonomy):\n" + sectors["sector"].value_counts().to_string())
print("\nCountry of listing company:", sectors["country"].value_counts().to_dict())
left = sectors[~sectors["in_index_at_fetch"].astype(bool)]
print(f"\nTickers no longer in the NASDAQ-100 on {sectors['fetched_on'].iloc[0]} "
      f"({len(left)}): {left['Ticker'].tolist()}")
print("\nYahoo sector vs Nasdaq ICB industry (tickers still in the index):")
print(pd.crosstab(sectors["sector"], sectors["icb_industry"]).to_string())

# --- What the benchmark reveals: survivors vs the real index --------------------
px = (main_df[~main_df["Ticker"].isin(["AZN", "GOOG"])]
      .pivot(index="Date", columns="Ticker", values="Adj Close"))
# Same rule as the pipeline: trust a daily return only if the previous price >= $1.
ew = px.pct_change(fill_method=None).where(px.shift(1) >= 1.0).mean(axis=1).fillna(0)
q = qret.reindex(ew.index).fillna(0)
yearly = pd.DataFrame({
    "survivors_equal_weight_%": ((1 + ew).groupby(ew.index.year).prod() - 1) * 100,
    "QQQ_%": ((1 + q).groupby(q.index.year).prod() - 1) * 100,
})
yearly["gap_pp"] = yearly.iloc[:, 0] - yearly.iloc[:, 1]
print("\nCalendar-year returns, survivors vs QQQ (indicative only, see data/README.md):")
print(yearly.round(1).to_string())
yrs = (ew.index[-1] - ew.index[0]).days / 365.25
cagr = lambda r: (np.prod(1 + r) ** (1 / yrs) - 1) * 100
print(f"\nCAGR {ew.index[0].date()} -> {ew.index[-1].date()}: survivors {cagr(ew):.1f}% vs QQQ {cagr(q):.1f}%")

print(f"\n{len(failures)} check(s) failed{': ' + ', '.join(failures) if failures else ''}")
raise SystemExit(1 if failures else 0)
