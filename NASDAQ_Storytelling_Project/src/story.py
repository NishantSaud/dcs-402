"""Single source of truth for every number quoted in the story.

The story-discovery notebook, the dashboard's Story section and the slide
builder all call :func:`story_numbers`, so a headline figure can never
differ between deliverables. ``save_story_numbers`` also writes them to
``exports/story_numbers.json`` for reference.
"""
from __future__ import annotations

import json
from functools import lru_cache

import numpy as np
import pandas as pd

from . import analysis as A, config
from .data_loader import load_processed

STORY_TITLE = "Hindsight Is 20%"
STORY_SUBTITLE = "What 26 years of NASDAQ-100 data reveal, and hide, about winning in the stock market"
CENTRAL_QUESTION = ("Today's NASDAQ-100 companies grew about 20% a year since 2000. "
                    "Why did the NASDAQ-100 that investors actually owned grow only 8%?")
CLOSING_LINE = "Hindsight returns 20%. Reality returned 8%, and demanded a lot of nerve."


@lru_cache(maxsize=1)
def story_numbers() -> dict:
    stock = load_processed("stock_daily")
    market = load_processed("market_daily")
    summary = load_processed("stock_summary")
    periods = load_processed("period_returns")
    m = market.set_index("Date")
    s = summary.set_index("Ticker")
    start, end = m.index[0], m.index[-1]
    years = (end - start).days / 365.25

    # 1. Hook / survivorship
    surv_final = 1 + m["ew_cum_return"].iloc[-1]
    qqq_final = 1 + m["qqq_cum_return"].iloc[-1]
    yr = (periods[(periods["freq"] == "Y") & periods["Ticker"].isin(["QQQ", "EW_UNIVERSE"])]
          .pivot(index="year", columns="Ticker", values="ret"))
    dc = A.dotcom_recovery(stock, market)
    q_dc = dc.set_index("Ticker").loc["QQQ"]
    gap_by_start = A.survivorship_gap_by_start(market)

    # 2. Concentration
    wc = A.wealth_concentration(summary)
    cohorts = A.concentration_by_cohort(stock).set_index(pd.Index(["2000", "2005", "2010"]))

    # 3. Price of winning
    stocks_dc = dc[dc["Ticker"] != "QQQ"].set_index("Ticker")

    # 4. Correlation in crashes
    bears = A.bear_markets(m["qqq_adj_close"])
    ec = A.episode_correlation(stock, bears)
    ect = A.episode_correlation_tests(ec)
    covid = ec[ec["peak_date"] == pd.Timestamp("2020-02-19")].iloc[0]

    # 5. Narrow leadership today
    recent = A.equal_weight_vs_qqq_recent(periods)

    n = {
        "meta": {
            "start": start.date().isoformat(), "end": end.date().isoformat(), "years": round(years, 1),
            "n_rows_raw": 514_075, "n_tickers_raw": 100, "n_tickers_analysis": int(len(summary)),
            "n_trading_days": int(len(m)), "n_long_lived": int((summary["years"] >= 10).sum()),
        },
        "hook": {
            "survivors_final_value": round(surv_final, 2), "qqq_final_value": round(qqq_final, 2),
            "survivors_cagr": round((surv_final ** (1 / years) - 1) * 100, 1),
            "qqq_cagr": round((qqq_final ** (1 / years) - 1) * 100, 1),
            "money_ratio": round(surv_final / qqq_final, 1),
        },
        "survivorship": {
            "yearly_2000_2002": {int(y): {"survivors": round(yr.loc[y, "EW_UNIVERSE"] * 100, 1),
                                          "qqq": round(yr.loc[y, "QQQ"] * 100, 1)} for y in (2000, 2001, 2002)},
            "qqq_fall_from_2000_peak": round(q_dc["fall_from_2000_peak"] * 100, 0),
            "qqq_years_to_regain_2000_peak": round(q_dc["years_to_recover"], 1),
            "qqq_recovery_date": q_dc["recovery_date"].date().isoformat(),
            "gap_by_start_year": {int(r.start.year): round(r.gap_pp, 1) for r in gap_by_start.itertuples()},
        },
        "concentration": {
            "cohort_size": wc["n"], "top5": wc["top5"], "top5_share": round(wc["top5_share"] * 100, 0),
            "stocks_for_half": wc["stocks_for_half_the_wealth"],
            "median_multiple": round(wc["median_multiple"], 0), "mean_multiple": round(wc["mean_multiple"], 0),
            "nvda_multiple": round(s.loc["NVDA", "total_multiple"], -1),
            "top5_share_by_cohort": {k: round(v * 100, 0) for k, v in cohorts["top5_share"].items()},
        },
        "price_of_winning": {
            "median_max_drawdown": round(summary["max_drawdown"].median() * 100, 0),
            "n_fell_80": int((summary["max_drawdown"] < -0.8).sum()),
            "drawdowns": {t: round(s.loc[t, "max_drawdown"] * 100, 0) for t in ["NVDA", "AMZN", "AAPL", "NFLX", "MELI"]},
            "nvda_pct_days_20_below_peak": round(s.loc["NVDA", "pct_time_deep_drawdown"] * 100, 0),
            "median_pct_days_20_below_peak": round(summary["pct_time_deep_drawdown"].median() * 100, 0),
            "dotcom_years_to_recover": {t: round(stocks_dc.loc[t, "years_to_recover"], 1) for t in ["MU", "AMD", "INTC", "MSFT"]},
            "dotcom_n_fell_80": int((stocks_dc["fall_from_2000_peak"] < -0.8).sum()),
            "dotcom_cohort": int(len(stocks_dc)),
        },
        "crash_correlation": {
            "n_bear_markets": ect["all"]["n"], "rose_all": ect["all"]["rose"],
            "wilcoxon_p_all": round(ect["all"]["wilcoxon_p"], 3),
            "since_2003_n": ect["since_2003"]["n"], "since_2003_rose": ect["since_2003"]["rose"],
            "since_2003_sign_p": round(ect["since_2003"]["sign_test_p"], 4),
            "since_2003_median_change": round(ect["since_2003"]["median_change"], 2),
            "covid_before": round(covid["corr_before"], 2), "covid_during": round(covid["corr_during"], 2),
        },
        "narrow_market": {
            "as_of": end.date().isoformat(),
            "qqq_below_peak": round(m["qqq_drawdown"].iloc[-1] * 100, 0),
            "n_stocks_20_below_peak": int((summary["current_drawdown"] < config.DEEP_DRAWDOWN_THRESHOLD).sum()),
            "by_year": {int(y): {"qqq": round(r.qqq * 100, 1), "median_stock": round(r.median_stock * 100, 1),
                                 "share_beating_qqq": round(r.share_beating_qqq * 100, 0)}
                        for y, r in recent.iterrows()},
        },
    }
    return n


def _to_builtin(o):
    if isinstance(o, dict):
        return {str(k): _to_builtin(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_to_builtin(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    return o


def save_story_numbers() -> dict:
    n = _to_builtin(story_numbers())
    config.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    (config.EXPORT_DIR / "story_numbers.json").write_text(json.dumps(n, indent=2))
    return n
