"""Load raw, external and processed data with consistent types.

All loaders return tidy (long) DataFrames sorted by Ticker and Date.
"""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from . import config

PRICE_COLUMNS = ["Open", "High", "Low", "Close", "Adj Close"]
EXPECTED_COLUMNS = ["Ticker", "Date", *PRICE_COLUMNS, "Volume"]


def _read_ohlcv(path) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["Date"])
    missing = set(EXPECTED_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"{path.name} is missing columns: {sorted(missing)}")
    df["Ticker"] = df["Ticker"].astype("string")
    df["Volume"] = df["Volume"].astype("int64")
    return df[EXPECTED_COLUMNS].sort_values(["Ticker", "Date"]).reset_index(drop=True)


def load_raw_prices() -> pd.DataFrame:
    """The course dataset exactly as provided (100 tickers, daily OHLCV)."""
    return _read_ohlcv(config.RAW_PRICES_FILE)


def load_benchmark() -> pd.DataFrame:
    """Daily QQQ OHLCV (downloaded by scripts/fetch_external_data.py)."""
    if not config.BENCHMARK_FILE.exists():
        raise FileNotFoundError("Run scripts/fetch_external_data.py first to download QQQ")
    return _read_ohlcv(config.BENCHMARK_FILE)


def load_sector_map() -> pd.DataFrame:
    """Company name, sector, industry and country for every ticker."""
    if not config.SECTOR_FILE.exists():
        raise FileNotFoundError("Run scripts/fetch_external_data.py first to build the sector map")
    return pd.read_csv(config.SECTOR_FILE)


@lru_cache(maxsize=None)
def _load_parquet(path_str: str) -> pd.DataFrame:
    return pd.read_parquet(path_str)


def load_processed(name: str) -> pd.DataFrame:
    """Load one processed table by short name, e.g. ``load_processed("stock_daily")``.

    Results are cached, so repeated calls (for example from dashboard
    callbacks) do not re-read the file. Callers must not mutate the result
    in place; use ``.copy()`` first if needed.
    """
    files = {
        "stock_daily": config.STOCK_DAILY_FILE,
        "market_daily": config.MARKET_DAILY_FILE,
        "sector_daily": config.SECTOR_DAILY_FILE,
        "period_returns": config.PERIOD_RETURNS_FILE,
        "stock_summary": config.STOCK_SUMMARY_FILE,
        "correlation_monthly": config.CORRELATION_MONTHLY_FILE,
    }
    if name not in files:
        raise KeyError(f"Unknown table {name!r}; choose from {sorted(files)}")
    path = files[name]
    if not path.exists():
        raise FileNotFoundError(f"{path.name} not found; run scripts/build_dataset.py first")
    return _load_parquet(str(path))
