"""Build every processed table from the raw and external data.

Run from the project root:
    .venv/bin/python scripts/build_dataset.py

Writes Parquet files to data/processed/ and exits non-zero if any
validation check fails.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config, validation  # noqa: E402
from src.data_loader import load_benchmark, load_raw_prices, load_sector_map  # noqa: E402
from src.feature_engineering import (  # noqa: E402
    build_correlation_monthly,
    build_market_daily,
    build_period_returns,
    build_sector_daily,
    build_stock_features,
    build_stock_summary,
)
from src.preprocessing import clean_prices, quality_report  # noqa: E402


def main() -> int:
    t0 = time.perf_counter()
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    raw, bench, sectors = load_raw_prices(), load_benchmark(), load_sector_map()
    quality_report(raw).to_csv(config.QUALITY_REPORT_FILE, index=False)

    clean = clean_prices(raw, sectors)
    stock = build_stock_features(clean, bench)
    market = build_market_daily(stock, bench)
    sector = build_sector_daily(stock)
    periods = build_period_returns(stock, market)
    summary = build_stock_summary(stock, market, periods, sectors)
    corr = build_correlation_monthly(stock, market)

    outputs = {
        config.STOCK_DAILY_FILE: stock,
        config.MARKET_DAILY_FILE: market,
        config.SECTOR_DAILY_FILE: sector,
        config.PERIOD_RETURNS_FILE: periods,
        config.STOCK_SUMMARY_FILE: summary,
        config.CORRELATION_MONTHLY_FILE: corr,
    }
    for path, df in outputs.items():
        df.to_parquet(path, index=False, compression="zstd")
        print(f"wrote {path.relative_to(config.ROOT)}: {len(df):,} rows x {df.shape[1]} cols")
    summary.to_csv(config.PROCESSED_DIR / "stock_summary.csv", index=False)

    print("\nValidation:")
    checks = validation.run_all(raw, stock, market, periods)
    for c in checks:
        print(" ", c)
    failed = [c for c in checks if not c.passed]
    print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed in {time.perf_counter() - t0:.1f}s")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
