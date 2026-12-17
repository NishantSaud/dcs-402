"""Project-wide paths and analysis constants.

Every threshold used in the analysis lives here, so a reader can see (and
change) the analytical choices in one place.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# --- Paths --------------------------------------------------------------------
DATA_DIR = ROOT / "data"
RAW_PRICES_FILE = DATA_DIR / "raw" / "NASDAQ100_Historical_Data.csv"
BENCHMARK_FILE = DATA_DIR / "external" / "qqq_benchmark.csv"
SECTOR_FILE = DATA_DIR / "external" / "sector_map.csv"
PROCESSED_DIR = DATA_DIR / "processed"

EXPORT_DIR = ROOT / "exports"
CHART_DIR = EXPORT_DIR / "charts"
HTML_DIR = EXPORT_DIR / "interactive_html"

# Processed outputs written by scripts/build_dataset.py
STOCK_DAILY_FILE = PROCESSED_DIR / "stock_daily.parquet"
MARKET_DAILY_FILE = PROCESSED_DIR / "market_daily.parquet"
SECTOR_DAILY_FILE = PROCESSED_DIR / "sector_daily.parquet"
PERIOD_RETURNS_FILE = PROCESSED_DIR / "period_returns.parquet"
STOCK_SUMMARY_FILE = PROCESSED_DIR / "stock_summary.parquet"
CORRELATION_MONTHLY_FILE = PROCESSED_DIR / "correlation_monthly.parquet"
QUALITY_REPORT_FILE = PROCESSED_DIR / "data_quality_report.csv"

# --- Universe -----------------------------------------------------------------
BENCHMARK = "QQQ"
EXCLUDED_TICKERS = {
    "AZN": "Stale, illiquid price series before 2026 (1,459 zero-volume days, 2,565 flat bars)",
    "GOOG": "Duplicate share class of GOOGL (daily return correlation 0.997)",
}

# --- Analytical thresholds ------------------------------------------------------
TRADING_DAYS = 252          # trading days per year, used to annualise
MIN_VALID_PRICE = 1.0       # daily returns are trusted only when the previous Adj Close >= $1
                            # (prices are rounded to 2 decimals; below $1 one cent is >= 1%)
MA_WINDOWS = (7, 30, 50, 200)          # moving-average windows, in trading days
VOL_WINDOWS = {"vol_21d": 21, "vol_63d": 63}   # rolling volatility (~1 month, ~1 quarter)
REL_VOLUME_WINDOW = 50      # baseline for relative volume (trailing, excludes the current day)
VOLUME_SPIKE_THRESHOLD = 3.0  # relative volume >= 3x the trailing median = unusual activity
BETA_WINDOW = 252           # rolling beta vs QQQ (~1 year)
CORR_WINDOW = 126           # trailing window for average pairwise correlation (~6 months)
BEAR_MARKET_THRESHOLD = -0.20  # a fall of 20% from a peak defines a bear-market episode
DEEP_DRAWDOWN_THRESHOLD = -0.20  # "underwater" = more than 20% below the running peak
