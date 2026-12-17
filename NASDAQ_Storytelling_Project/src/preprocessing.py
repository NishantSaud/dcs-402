"""Data-quality checks and cleaning.

Cleaning never edits prices. It (1) removes tickers that are unreliable or
duplicated, (2) attaches company metadata, and (3) adds boolean quality flags
that later steps use to decide which observations to trust.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config

MIN_SECTOR_SIZE = 5  # sectors with fewer analysis tickers are grouped as "Other"
                     # -> six named groups, matching the six validated categorical colours


def quality_report(raw: pd.DataFrame) -> pd.DataFrame:
    """One row per ticker describing coverage and data-quality issues."""
    df = raw.sort_values(["Ticker", "Date"])
    all_dates = pd.Index(np.sort(df["Date"].unique()))
    ret = df.groupby("Ticker")["Adj Close"].pct_change()
    flat = (df["Open"] == df["High"]) & (df["High"] == df["Low"]) & (df["Low"] == df["Close"])

    g = df.assign(
        zero_volume=df["Volume"].eq(0),
        flat_bar=flat,
        low_price=df["Adj Close"].lt(config.MIN_VALID_PRICE),
        abs_ret=ret.abs(),
    ).groupby("Ticker")
    report = g.agg(
        first_date=("Date", "min"),
        last_date=("Date", "max"),
        rows=("Date", "size"),
        zero_volume_days=("zero_volume", "sum"),
        flat_bar_days=("flat_bar", "sum"),
        low_price_days=("low_price", "sum"),
        max_abs_daily_return=("abs_ret", "max"),
    )
    span_days = [
        int(((all_dates >= r.first_date) & (all_dates <= r.last_date)).sum()) for r in report.itertuples()
    ]
    report["missing_days_in_span"] = np.array(span_days) - report["rows"].to_numpy()
    report["excluded_reason"] = report.index.map(config.EXCLUDED_TICKERS).fillna("")
    return report.reset_index()


def dataset_checks(raw: pd.DataFrame) -> dict[str, int]:
    """Dataset-level integrity checks; every value should be 0."""
    return {
        "missing_values": int(raw.isna().sum().sum()),
        "duplicate_ticker_dates": int(raw.duplicated(["Ticker", "Date"]).sum()),
        "high_below_low": int((raw["High"] < raw["Low"]).sum()),
        "close_outside_range": int((~raw["Close"].between(raw["Low"], raw["High"])).sum()),
        "open_outside_range": int((~raw["Open"].between(raw["Low"], raw["High"])).sum()),
        "non_positive_prices": int((raw[["Open", "High", "Low", "Close", "Adj Close"]] <= 0).sum().sum()),
        "negative_volume": int((raw["Volume"] < 0).sum()),
        "adj_close_above_close": int((raw["Adj Close"] > raw["Close"] + 1e-9).sum()),
    }


def add_sector_groups(sectors: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
    """Add ``sector_group``: small sectors (< MIN_SECTOR_SIZE tickers) become "Other".

    Keeps colour encodings readable: a handful of large groups plus one
    grey "Other" category instead of eleven competing colours.
    """
    s = sectors[sectors["Ticker"].isin(tickers)].copy()
    counts = s["sector"].value_counts()
    small = counts[counts < MIN_SECTOR_SIZE].index
    s["sector_group"] = s["sector"].where(~s["sector"].isin(small), "Other")
    return s


def clean_prices(raw: pd.DataFrame, sectors: pd.DataFrame) -> pd.DataFrame:
    """Return the analysis universe with metadata and quality flags.

    Raises if the dataset-level integrity checks fail, so problems surface
    immediately instead of propagating into charts.
    """
    failed = {k: v for k, v in dataset_checks(raw).items() if v}
    if failed:
        raise ValueError(f"Raw data failed integrity checks: {failed}")

    df = raw[~raw["Ticker"].isin(config.EXCLUDED_TICKERS)].copy()
    tickers = sorted(df["Ticker"].unique())
    meta = add_sector_groups(sectors, tickers)[
        ["Ticker", "company", "sector", "sector_group", "industry", "country"]
    ]
    missing_meta = set(tickers) - set(meta["Ticker"])
    if missing_meta:
        raise ValueError(f"No sector metadata for: {sorted(missing_meta)}")

    df = df.merge(meta, on="Ticker", how="left", validate="many_to_one")
    df["flag_zero_volume"] = df["Volume"].eq(0)
    df["flag_flat_bar"] = (df["Open"] == df["High"]) & (df["High"] == df["Low"]) & (df["Low"] == df["Close"])
    df["flag_low_price"] = df["Adj Close"].lt(config.MIN_VALID_PRICE)
    return df.sort_values(["Ticker", "Date"]).reset_index(drop=True)
