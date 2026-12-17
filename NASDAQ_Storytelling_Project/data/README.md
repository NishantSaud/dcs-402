# Data

## Files

| Path | What it is | Source |
|---|---|---|
| `raw/NASDAQ100_Historical_Data.csv` | Main dataset. Daily OHLCV for the 100 NASDAQ-100 tickers that were members as of early 2026, 2000-01-03 → 2026-02-18 (514,075 rows). Never edited. | Provided for the course |
| `external/qqq_benchmark.csv` | Daily OHLCV for the Invesco QQQ ETF, which tracks the NASDAQ-100. Same columns and date range as the main file. | Yahoo Finance via `yfinance` (`auto_adjust=False`) |
| `external/sector_map.csv` | One row per ticker: `company`, `sector`, `industry`, `country` (Yahoo Finance, for all 100 tickers) plus `icb_industry` / `icb_subsector` (Nasdaq's official ICB classification), `in_index_at_fetch` and `fetched_on`. | Yahoo Finance company profiles; Wikipedia "List of NASDAQ-100 companies" (ICB) |
| `processed/` | Cleaned, feature-engineered data (Parquet), written by the pipeline. | Derived |

To regenerate the external files, run these from the project root:

```bash
.venv/bin/python scripts/fetch_external_data.py
```

```bash
.venv/bin/python scripts/validate_external_data.py
```

## Column conventions (main file and QQQ)

- `Close`: USD per share, **adjusted for splits** (e.g. AAPL shows $1.00 on 2000-01-03).
- `Adj Close`: USD per share, **adjusted for splits and dividends**. Use this column for returns.
- `Volume`: shares traded, split-adjusted.
- Main-file prices are rounded to 2 decimals. QQQ is stored at full precision.

## Sector labels: which taxonomy and why

- **`sector` (used in the analysis) comes from Yahoo Finance's taxonomy**, with 11 sectors such as Technology, Consumer Cyclical and Healthcare. It is the only source that covers **all 100 tickers** under a single classification.
- **`icb_industry` is a cross-reference only.** It is Nasdaq's own ICB classification, but it exists only for the **80 tickers still in the index** when the data was fetched (2026-12-14). Twenty tickers have left the index since the main file was built: AZN, BIIB, CDW, CHTR, COIN, CSGP, CTSH, DLTR, EA, GFS, KHC, LULU, MDB, ON, SMCI, TEAM, TTD, VRSK, WBD, ZS.
- **The two taxonomies disagree on internet platforms.** GOOGL, META and APP are "Communication Services" in Yahoo but "Technology" in ICB, and NFLX and TTWO are "Consumer Discretionary" in ICB. The slides should name the taxonomy when comparing sectors.
- **The file is not an exact index snapshot.** CSCO, a member in the current list, is absent from the main file, so treat the 100 tickers as "large NASDAQ-listed companies", not an official membership list.

## Validation results (`scripts/validate_external_data.py`)

All 10 checks pass. QQQ's 6,571 trading days match the main file exactly, and its 2000-03-20 split is properly adjusted. Its largest daily move, +16.8% on 2001-01-03 (surprise Fed rate cut), is genuine: 79% of the stocks in the main file also rose that day.

**Size of the survivorship gap.** The equal-weight survivor basket is compared with QQQ, whose Adj Close includes dividends. The basket excludes AZN and GOOG and uses only daily returns whose previous price is ≥ $1, the same rules as the pipeline:

| Period | Survivor basket | QQQ (real index) |
|---|---|---|
| 2000 | +14.1% | −38.4% |
| 2001 | +22.8% | −33.3% |
| 2002 | −16.6% | −37.4% |
| CAGR 2000-01-03 → 2026-02-18 | 20.4% | 8.1% |

The gap mixes two effects: **survivorship** (failed companies are missing) and **weighting** (equal-weight vs QQQ's market-cap weighting). In 2023–2025 QQQ beats the survivor basket, which reflects mega-cap concentration, not survivorship.

## Known issues and how the pipeline handles them

| Issue | Evidence | Handling |
|---|---|---|
| **Survivorship bias.** Only large companies that survived to 2026 are included, so companies that failed or were removed are missing. | An equal-weight basket of the file's stocks gains 14.1% and 22.8% in 2000–2001, while QQQ falls 38.4% and 33.3% (see the validation table above). | Use QQQ as the "real market" benchmark. Present the survivor basket explicitly as "today's winners, traced backwards". |
| **AZN is stale and illiquid until 2026.** | 1,459 zero-volume days; 2,565 days with Open = High = Low = Close; median volume 0–2,600 shares a day. | Exclude AZN from return, volatility and correlation analysis. |
| **GOOG and GOOGL are the same company.** | Daily return correlation 0.997. | Keep GOOGL; drop GOOG from cross-sectional analysis. |
| **2-decimal rounding below $1.** | 12,433 rows (16 tickers, mostly before 2005) are below $1; 41% of their daily returns are exactly 0, against 1.5% above $5. | Daily-return statistics use only days where the previous Adj Close was ≥ $1. Long-run multiples from those early prices are reported as approximate. |
| **Unbalanced panel.** | 55 tickers start on 2000-01-03; 45 start later (the latest is ARM, 2023-09-14). | Compare stocks over common windows, or use annualised metrics. |
| **`FANG` ticker.** | `FANG` is Diamondback Energy, not the "FAANG" big-tech acronym. | Label it by company name in all charts. |
| **Sector labels are current, not historical.** | Companies get reclassified over time; GOOGL and META, for example, were "technology" companies before Communication Services existed. | Treat sector as a present-day grouping, and say so wherever sectors are compared. |
| **No market cap, index level or company names in the main file.** | None of these columns exist. | Company names come from `sector_map.csv`. The index level comes from QQQ. A cap-weighted basket cannot be built from this file. |
