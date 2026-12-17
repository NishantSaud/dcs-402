"""Fetch the external reference data that the main dataset lacks.

Outputs (written to data/external/):
    qqq_benchmark.csv  Daily QQQ OHLCV in the same layout as the main file.
                       QQQ tracks the real NASDAQ-100, including companies that
                       later left the index, so it serves as a survivorship-free
                       benchmark.
    sector_map.csv     One row per ticker: company name, sector and industry
                       (Yahoo Finance, one consistent taxonomy for all tickers),
                       country, and Nasdaq's official ICB classification for
                       tickers that are still index members today.

Run from the project root:
    .venv/bin/python scripts/fetch_external_data.py
"""
from __future__ import annotations

import io
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
RAW_FILE = ROOT / "data" / "raw" / "NASDAQ100_Historical_Data.csv"
EXT_DIR = ROOT / "data" / "external"

ICB_URL = "https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies"
HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (educational data-analysis script)"}


def load_main_dataset() -> pd.DataFrame:
    return pd.read_csv(RAW_FILE, parse_dates=["Date"])


def fetch_qqq(start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Daily QQQ bars over [start, end], matching the main file's columns.

    auto_adjust=False keeps both Close (split-adjusted) and Adj Close
    (split- and dividend-adjusted), the same convention as the main file.
    """
    hist = yf.Ticker("QQQ").history(
        start=start.strftime("%Y-%m-%d"),
        end=(end + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),  # end is exclusive
        auto_adjust=False,
        actions=False,
    )
    if hist.empty:
        raise RuntimeError("Yahoo Finance returned no QQQ data")
    hist.index = hist.index.tz_localize(None).normalize()
    out = (
        hist.reset_index()
        .rename(columns={"index": "Date"})
        .assign(Ticker="QQQ")[["Ticker", "Date", "Open", "High", "Low", "Close", "Adj Close", "Volume"]]
    )
    return out


def fetch_icb_table() -> pd.DataFrame:
    """Nasdaq's ICB industry / subsector for the *current* NASDAQ-100 members."""
    resp = requests.get(ICB_URL, headers=HTTP_HEADERS, timeout=30)
    resp.raise_for_status()
    for table in pd.read_html(io.StringIO(resp.text)):
        table = table.rename(columns=lambda c: str(c).split("[")[0].strip())  # drop footnote markers
        if {"Ticker", "ICB Industry", "ICB Subsector"} <= set(table.columns):
            return table[["Ticker", "ICB Industry", "ICB Subsector"]].rename(columns={
                "ICB Industry": "icb_industry",
                "ICB Subsector": "icb_subsector",
            })
    raise RuntimeError("No table with Ticker / ICB Industry / ICB Subsector columns found")


def fetch_yahoo_profiles(tickers: list[str]) -> pd.DataFrame:
    """Company name, sector, industry and country for each ticker (Yahoo Finance)."""
    rows = []
    for t in tickers:
        info: dict = {}
        for attempt in range(3):
            try:
                info = yf.Ticker(t).info or {}
                break
            except Exception as exc:  # network hiccup or rate limit: back off and retry
                print(f"  {t}: attempt {attempt + 1} failed ({exc})", file=sys.stderr)
                time.sleep(2 * (attempt + 1))
        rows.append({
            "Ticker": t,
            "company": info.get("longName") or info.get("shortName"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "country": info.get("country"),
        })
        time.sleep(0.25)
    return pd.DataFrame(rows)


def build_sector_map(tickers: list[str]) -> pd.DataFrame:
    m = fetch_yahoo_profiles(tickers)
    try:
        icb = fetch_icb_table()
        m = m.merge(icb, on="Ticker", how="left")
        m["in_index_at_fetch"] = m["Ticker"].isin(icb["Ticker"])
    except Exception as exc:  # the cross-reference is optional; the Yahoo columns are not
        print(f"ICB table unavailable ({exc}); continuing without it", file=sys.stderr)
        m["icb_industry"] = m["icb_subsector"] = pd.NA
        m["in_index_at_fetch"] = pd.NA
    m["fetched_on"] = date.today().isoformat()
    return m.sort_values("Ticker").reset_index(drop=True)


def main() -> None:
    EXT_DIR.mkdir(parents=True, exist_ok=True)
    main_df = load_main_dataset()
    start, end = main_df["Date"].min(), main_df["Date"].max()
    tickers = sorted(main_df["Ticker"].unique())

    print(f"Fetching QQQ {start.date()} -> {end.date()} ...")
    qqq = fetch_qqq(start, end)
    qqq.to_csv(EXT_DIR / "qqq_benchmark.csv", index=False)
    print(f"  saved {len(qqq):,} rows ({qqq['Date'].min().date()} -> {qqq['Date'].max().date()})")

    print(f"Building sector map for {len(tickers)} tickers ...")
    sectors = build_sector_map(tickers)
    sectors.to_csv(EXT_DIR / "sector_map.csv", index=False)
    print(f"  saved {len(sectors)} rows; sector missing for {sectors['sector'].isna().sum()}, "
          f"ICB available for {sectors['icb_industry'].notna().sum()}")


if __name__ == "__main__":
    main()
