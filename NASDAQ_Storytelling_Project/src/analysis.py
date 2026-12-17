"""Statistical analyses used in the EDA and story-discovery notebooks.

Each function answers one analytical question and returns plain DataFrames
or dicts, so the same numbers feed the notebooks, dashboard and slides.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.diagnostic import acorr_ljungbox

from . import config


# --- Market episodes --------------------------------------------------------------
def bear_markets(prices: pd.Series, threshold: float = -config.BEAR_MARKET_THRESHOLD) -> pd.DataFrame:
    """Bear markets dated with the symmetric 20% rule.

    A bear market starts at a peak once the price has fallen ``threshold``
    (20%) below it, and ends at the trough once the price has risen 20%
    above that trough. Unlike measuring from the all-time high, this also
    catches crashes that happen while an index is still below an old record
    (for example 2008, when QQQ had not yet regained its 2000 peak).
    """
    px = prices.dropna()
    episodes = []
    state, peak_d, trough_d = "bull", px.index[0], None
    for d, p in px.items():
        if state == "bull":
            if p > px[peak_d]:
                peak_d = d
            elif p <= px[peak_d] * (1 - threshold):
                state, trough_d = "bear", d
        else:
            if p < px[trough_d]:
                trough_d = d
            elif p >= px[trough_d] * (1 + threshold):
                episodes.append((peak_d, trough_d))
                state, peak_d = "bull", d
    if state == "bear":
        episodes.append((peak_d, trough_d))

    rows = []
    for peak_d, trough_d in episodes:
        after = px.loc[trough_d:]
        rec = after[after >= px[peak_d]]
        rows.append({
            "peak_date": peak_d,
            "trough_date": trough_d,
            "recovery_date": rec.index[0] if len(rec) else pd.NaT,
            "depth": px[trough_d] / px[peak_d] - 1,
        })
    out = pd.DataFrame(rows)
    out["months_down"] = (out["trough_date"] - out["peak_date"]).dt.days / 30.44
    out["months_to_recover"] = (out["recovery_date"] - out["trough_date"]).dt.days / 30.44
    return out


def label_period(dates: pd.Series, episodes: pd.DataFrame) -> pd.Series:
    """'Bear market' for dates between an episode's peak and trough, else 'Normal'."""
    lab = pd.Series("Normal", index=dates.index)
    for e in episodes.itertuples():
        lab[(dates >= e.peak_date) & (dates <= e.trough_date)] = "Bear market"
    return lab


# --- Return distribution ----------------------------------------------------------
def distribution_stats(returns: pd.Series) -> dict:
    """Shape of a daily-return distribution compared with a normal curve."""
    r = returns.dropna()
    sd = r.std()
    return {
        "n_days": len(r),
        "mean_daily": r.mean(),
        "std_daily": sd,
        "skewness": stats.skew(r),
        "excess_kurtosis": stats.kurtosis(r),
        "jarque_bera_p": stats.jarque_bera(r).pvalue,
        "days_beyond_4sd": int((r.abs() > 4 * sd).sum()),
        "expected_beyond_4sd_if_normal": len(r) * 2 * stats.norm.sf(4),
    }


def volatility_clustering(returns: pd.Series, lags: int = 10) -> dict:
    """Ljung-Box tests: raw returns barely autocorrelate, absolute returns do.

    Significant autocorrelation in |returns| means calm and turbulent days
    come in clusters (volatility clustering).
    """
    r = returns.dropna()
    lb_r = acorr_ljungbox(r, lags=[lags])
    lb_abs = acorr_ljungbox(r.abs(), lags=[lags])
    return {
        "acf1_returns": r.autocorr(1),
        "acf1_abs_returns": r.abs().autocorr(1),
        "ljung_box_p_returns": float(lb_r["lb_pvalue"].iloc[0]),
        "ljung_box_p_abs_returns": float(lb_abs["lb_pvalue"].iloc[0]),
    }


# --- Wealth concentration ------------------------------------------------------------
def wealth_concentration(summary: pd.DataFrame, cohort_start: str = "2000-01-03") -> dict:
    """If $1 were put in each stock listed on ``cohort_start``, who made the money?"""
    c = summary[summary["first_date"] == pd.Timestamp(cohort_start)].sort_values("total_multiple", ascending=False)
    total = c["total_multiple"].sum()
    share = c["total_multiple"].cumsum() / total
    return {
        "n": len(c),
        "median_multiple": c["total_multiple"].median(),
        "mean_multiple": c["total_multiple"].mean(),
        "top5": c["Ticker"].head(5).tolist(),
        "top5_share": share.iloc[4],
        "stocks_for_half_the_wealth": int((share < 0.5).sum() + 1),
        "n_below_qqq": int((c["cagr"] < c["qqq_cagr_same_period"]).sum()),
        "cumulative_share": share.reset_index(drop=True),
    }


# --- Risk and return ----------------------------------------------------------------
def risk_return_test(summary: pd.DataFrame, min_years: float = 10) -> dict:
    """Spearman rank correlation between volatility and CAGR for long-lived stocks."""
    s = summary[summary["years"] >= min_years]
    rho, p = stats.spearmanr(s["ann_volatility"], s["cagr"])
    rho_dd, p_dd = stats.spearmanr(s["max_drawdown"], s["cagr"])
    return {"n": len(s), "rho_vol_cagr": rho, "p_vol_cagr": p, "rho_mdd_cagr": rho_dd, "p_mdd_cagr": p_dd}


# --- Correlation regimes -------------------------------------------------------------
def _avg_pairwise_corr(rets: pd.DataFrame, min_coverage: float = 0.9) -> float:
    r = rets.loc[:, rets.notna().mean() >= min_coverage]
    c = r.corr().to_numpy()
    n = c.shape[0]
    return (np.nansum(c) - n) / (n * n - n)


def episode_correlation(stock: pd.DataFrame, episodes: pd.DataFrame, min_days: int = 15) -> pd.DataFrame:
    """Average pairwise correlation during each bear market vs the same-length window just before it.

    A paired before/during design, so each crisis is compared with its own
    preceding calm period. Tested with a one-sided Wilcoxon signed-rank test
    (stored in ``.attrs``).
    """
    rv = stock.assign(rv=stock["ret"].where(stock["ret_valid"])).pivot(index="Date", columns="Ticker", values="rv")
    rows = []
    for e in episodes.itertuples():
        during = rv.loc[e.peak_date:e.trough_date].iloc[1:]
        if len(during) < min_days:
            continue
        before = rv.loc[:e.peak_date].tail(len(during))
        rows.append({"peak_date": e.peak_date, "trough_date": e.trough_date, "days": len(during),
                     "corr_before": _avg_pairwise_corr(before), "corr_during": _avg_pairwise_corr(during)})
    out = pd.DataFrame(rows)
    out["change"] = out["corr_during"] - out["corr_before"]
    out.attrs["wilcoxon_p"] = stats.wilcoxon(out["corr_during"], out["corr_before"], alternative="greater").pvalue
    return out


def correlation_vs_volatility(corr: pd.DataFrame) -> dict:
    """Spearman correlation between market volatility and average stock correlation.

    Both are measured over the same trailing window, so there is no timing
    mismatch. (Monthly windows overlap, so the p-value is optimistic; the
    paired test in ``episode_correlation`` is the stricter evidence.)
    """
    rho, p = stats.spearmanr(corr["qqq_vol_window"], corr["avg_pairwise_corr"])
    return {"rho": rho, "p": p, "n_months": len(corr)}


# --- Volume and volatility ------------------------------------------------------------
def volume_volatility_deciles(stock: pd.DataFrame) -> pd.DataFrame:
    """Average absolute return by relative-volume decile (pooled across stocks)."""
    d = stock.loc[stock["ret_valid"] & stock["rel_volume"].notna() & (stock["rel_volume"] > 0),
                  ["rel_volume", "ret"]].copy()
    d["decile"] = pd.qcut(d["rel_volume"], 10, labels=range(1, 11))
    out = d.groupby("decile", observed=True).agg(
        median_rel_volume=("rel_volume", "median"),
        mean_abs_return=("ret", lambda r: r.abs().mean()),
        share_up=("ret", lambda r: (r > 0).mean()),
        n=("ret", "size"),
    )
    return out.reset_index()


# --- Calendar effects -----------------------------------------------------------------
def calendar_effects(market: pd.DataFrame, periods: pd.DataFrame, series: str = "QQQ") -> dict:
    """Kruskal-Wallis tests for month-of-year and day-of-week effects."""
    m = periods[(periods["Ticker"] == series) & (periods["freq"] == "M") & ~periods["incomplete_period"]]
    by_month = [g["ret"].to_numpy() for _, g in m.groupby("month")]
    mk = market.dropna(subset=["qqq_ret"])
    by_dow = [g["qqq_ret"].to_numpy() for _, g in mk.groupby(mk["Date"].dt.day_of_week)]
    return {
        "monthly_mean": m.groupby("month")["ret"].mean(),
        "monthly_share_positive": m.groupby("month")["ret"].apply(lambda r: (r > 0).mean()),
        "month_kruskal_p": stats.kruskal(*by_month).pvalue,
        "weekday_mean": mk.groupby(mk["Date"].dt.day_of_week)["qqq_ret"].mean(),
        "weekday_kruskal_p": stats.kruskal(*by_dow).pvalue,
        "n_months": len(m),
    }


# --- Recovery after the dot-com peak ---------------------------------------------------
def dotcom_recovery(stock: pd.DataFrame, market: pd.DataFrame) -> pd.DataFrame:
    """Years each 2000-listed stock (and QQQ) needed to regain its 2000 peak."""
    rows = []
    series = {t: g.set_index("Date")["Adj Close"] for t, g in stock.groupby("Ticker")
              if g["Date"].min() == pd.Timestamp("2000-01-03")}
    series["QQQ"] = market.set_index("Date")["qqq_adj_close"]
    for t, px in series.items():
        y2000 = px.loc["2000"]
        peak_date, peak = y2000.idxmax(), y2000.max()
        later = px.loc["2001":]
        rec = later[later >= peak]
        rec_date = rec.index[0] if len(rec) else pd.NaT
        window = px.loc[peak_date:rec_date] if len(rec) else px.loc[peak_date:]
        rows.append({
            "Ticker": t, "peak_2000_date": peak_date,
            "fall_from_2000_peak": window.min() / peak - 1,
            "recovery_date": rec_date,
            "years_to_recover": (rec_date - peak_date).days / 365.25 if len(rec) else np.nan,
        })
    return pd.DataFrame(rows).sort_values("years_to_recover", ascending=False)


# --- Sector comparison ---------------------------------------------------------------
def sector_comparison(summary: pd.DataFrame, min_years: float = 10) -> pd.DataFrame:
    """Median performance and risk by sector group (stocks with >= min_years history)."""
    s = summary[summary["years"] >= min_years]
    out = s.groupby("sector_group").agg(
        n=("Ticker", "size"),
        median_cagr=("cagr", "median"),
        median_volatility=("ann_volatility", "median"),
        median_max_drawdown=("max_drawdown", "median"),
        median_beta=("beta_qqq", "median"),
        median_excess_cagr=("excess_cagr_vs_qqq", "median"),
    ).sort_values("median_cagr", ascending=False)
    kw = stats.kruskal(*[g["cagr"] for _, g in s.groupby("sector_group") if len(g) >= 3])
    kw_v = stats.kruskal(*[g["ann_volatility"] for _, g in s.groupby("sector_group") if len(g) >= 3])
    out.attrs["kruskal_p_cagr"] = kw.pvalue
    out.attrs["kruskal_p_volatility"] = kw_v.pvalue
    return out.reset_index()


# =====================================================================================
# Robustness checks (Stage 3): does each headline finding survive reasonable changes
# to the method?
# =====================================================================================
def survivorship_gap_by_start(market: pd.DataFrame, start_years=(2000, 2003, 2005, 2010, 2015, 2020)) -> pd.DataFrame:
    """Survivor-basket vs QQQ CAGR when the comparison starts in different years.

    Survivorship bias should be largest for the longest look-back, because
    the further back we start, the more since-failed companies are missing.
    """
    m = market.set_index("Date")
    end = m.index[-1]
    rows = []
    for y in start_years:
        seg = m.loc[str(y):]
        start = seg.index[0]
        yrs = (end - start).days / 365.25
        ew = (1 + seg["ew_ret"].iloc[1:].fillna(0)).prod()
        q = seg["qqq_adj_close"].iloc[-1] / seg["qqq_adj_close"].iloc[0]
        rows.append({"start": start, "years": yrs, "survivor_cagr": ew ** (1 / yrs) - 1,
                     "qqq_cagr": q ** (1 / yrs) - 1})
    out = pd.DataFrame(rows)
    out["gap_pp"] = (out["survivor_cagr"] - out["qqq_cagr"]) * 100
    return out


def survivor_cagr_by_price_floor(stock: pd.DataFrame, floors=(0.0, 1.0, 5.0)) -> pd.DataFrame:
    """Survivor-basket CAGR under different 'trusted return' price floors."""
    prev = stock.groupby("Ticker")["Adj Close"].shift(1)
    dates = np.sort(stock["Date"].unique())
    yrs = (pd.Timestamp(dates[-1]) - pd.Timestamp(dates[0])).days / 365.25
    rows = []
    for f in floors:
        r = stock["ret"].where(prev >= f) if f > 0 else stock["ret"]
        ew = r.groupby(stock["Date"]).mean().fillna(0)
        rows.append({"price_floor": f, "returns_used": int(r.notna().sum()),
                     "survivor_cagr": (1 + ew).prod() ** (1 / yrs) - 1})
    return pd.DataFrame(rows)


def cohort_multiples(stock: pd.DataFrame, start: str | pd.Timestamp, px: pd.DataFrame | None = None) -> pd.Series:
    """What $1 in each stock already listed on ``start`` grew to by the last date (sorted, largest first)."""
    if px is None:
        px = stock.pivot(index="Date", columns="Ticker", values="Adj Close")
    start_px = px.loc[pd.Timestamp(start)].dropna()
    return (px.iloc[-1][start_px.index] / start_px).sort_values(ascending=False).rename("multiple")


def concentration_by_cohort(stock: pd.DataFrame, start_dates=("2000-01-03", "2005-01-03", "2010-01-04")) -> pd.DataFrame:
    """Wealth concentration for cohorts formed at different start dates.

    Each cohort holds every stock already listed on the start date, with $1
    in each from that date to the end of the data.
    """
    px = stock.pivot(index="Date", columns="Ticker", values="Adj Close")
    rows = []
    for d in start_dates:
        d = pd.Timestamp(d)
        start_px = px.loc[d].dropna()
        mult = cohort_multiples(stock, d, px=px)
        share = mult.cumsum() / mult.sum()
        rows.append({
            "cohort_start": d, "n_stocks": len(mult),
            "n_start_below_1": int((start_px < 1).sum()),
            "median_multiple": mult.median(), "mean_multiple": mult.mean(),
            "top5_share": share.iloc[4], "top10pct_share": share.iloc[max(int(np.ceil(len(mult) * 0.1)) - 1, 0)],
            "stocks_for_half": int((share < 0.5).sum() + 1),
            "top5": ", ".join(mult.index[:5]),
        })
    return pd.DataFrame(rows)


def drawdown_rounding_bounds(stock: pd.DataFrame, summary: pd.DataFrame, tick: float = 0.005) -> pd.DataFrame:
    """Worst-case effect of cent rounding on each stock's max drawdown.

    True prices lie within ±half a cent of the stored ones, so the true
    drawdown lies between (trough - tick)/(peak + tick) - 1 and
    (trough + tick)/(peak - tick) - 1.
    """
    px = stock.set_index(["Ticker", "Date"])["Adj Close"]
    s = summary.set_index("Ticker")
    rows = []
    for t, r in s.iterrows():
        peak, trough = px.loc[(t, r["mdd_peak_date"])], px.loc[(t, r["mdd_trough_date"])]
        rows.append({"Ticker": t, "max_drawdown": r["max_drawdown"], "peak_price": peak, "trough_price": trough,
                     "mdd_low": (trough - tick) / (peak + tick) - 1, "mdd_high": (trough + tick) / (peak - tick) - 1})
    out = pd.DataFrame(rows)
    out["max_abs_error_pp"] = np.maximum(out["max_drawdown"] - out["mdd_low"], out["mdd_high"] - out["max_drawdown"]) * 100
    return out


def episode_correlation_tests(ec: pd.DataFrame, split: str = "2003-01-01") -> dict:
    """Sign test and Wilcoxon test, overall and for bear markets before/after ``split``."""
    def tests(d):
        k, n = int((d["change"] > 0).sum()), len(d)
        return {"n": n, "rose": k, "sign_test_p": stats.binomtest(k, n, 0.5, alternative="greater").pvalue,
                "wilcoxon_p": stats.wilcoxon(d["corr_during"], d["corr_before"], alternative="greater").pvalue if n >= 5 else np.nan,
                "median_change": d["change"].median()}
    early, late = ec[ec["peak_date"] < split], ec[ec["peak_date"] >= split]
    return {"all": tests(ec), "before_2003": tests(early), "since_2003": tests(late)}


def equal_weight_vs_qqq_recent(periods: pd.DataFrame, years=(2023, 2024, 2025)) -> pd.DataFrame:
    """Calendar-year returns: equal-weight basket, median stock and QQQ."""
    y = periods[(periods["freq"] == "Y") & periods["year"].isin(years)]
    stocks = y[~y["Ticker"].isin(["QQQ", "EW_UNIVERSE"]) & ~y["first_period"]]
    out = pd.DataFrame({
        "equal_weight": y[y["Ticker"] == "EW_UNIVERSE"].set_index("year")["ret"],
        "median_stock": stocks.groupby("year")["ret"].median(),
        "qqq": y[y["Ticker"] == "QQQ"].set_index("year")["ret"],
    })
    out["share_beating_qqq"] = stocks.assign(q=stocks["year"].map(out["qqq"])).pipe(
        lambda d: (d["ret"] > d["q"]).groupby(d["year"]).mean())
    return out


# --- Dashboard: headline numbers for any stock and date window --------------------------
def window_kpis(stock_t: pd.DataFrame, market: pd.DataFrame, start=None, end=None) -> dict | None:
    """Headline numbers for one stock over a date window, next to QQQ over the same days.

    Definitions match ``build_stock_summary`` (valid returns only, rf = 0), so the
    full-history values equal the summary table. Growth is annualised only for
    windows of at least one year; shorter windows report the plain return.
    """
    d = stock_t
    if start is not None:
        d = d[d["Date"] >= pd.Timestamp(start)]
    if end is not None:
        d = d[d["Date"] <= pd.Timestamp(end)]
    if len(d) < 2:
        return None
    first, last = d["Date"].iloc[0], d["Date"].iloc[-1]
    m = market[(market["Date"] >= first) & (market["Date"] <= last)]
    years = (last - first).days / 365.25
    px, qpx = d["Adj Close"], m["qqq_adj_close"]
    rv = d.loc[d["ret_valid"] & (d["Date"] > first), "ret"]      # the first day's return belongs to the day before the window
    qr = m["qqq_ret"].iloc[1:]
    total, q_total = px.iloc[-1] / px.iloc[0] - 1, qpx.iloc[-1] / qpx.iloc[0] - 1
    ann = (lambda t: (1 + t) ** (1 / years) - 1) if years >= 1 else (lambda t: np.nan)
    sd = rv.std()
    best_i, worst_i = (rv.idxmax(), rv.idxmin()) if len(rv) else (None, None)
    return {
        "ticker": d["Ticker"].iloc[0], "start": first, "end": last, "years": years, "n_days": len(d),
        "total_return": total, "cagr": ann(total),
        "ann_volatility": sd * np.sqrt(config.TRADING_DAYS) if len(rv) > 20 else np.nan,
        "sharpe_rf0": rv.mean() / sd * np.sqrt(config.TRADING_DAYS) if len(rv) > 20 and sd > 0 else np.nan,
        "max_drawdown": (px / px.cummax() - 1).min(),
        "best_day": rv.max() if len(rv) else np.nan, "best_day_date": d.loc[best_i, "Date"] if best_i is not None else None,
        "worst_day": rv.min() if len(rv) else np.nan, "worst_day_date": d.loc[worst_i, "Date"] if worst_i is not None else None,
        "valid_return_share": len(rv) / max(len(d) - 1, 1),
        "qqq_total_return": q_total, "qqq_cagr": ann(q_total),
        "qqq_ann_volatility": qr.std() * np.sqrt(config.TRADING_DAYS),
        "qqq_sharpe_rf0": qr.mean() / qr.std() * np.sqrt(config.TRADING_DAYS) if len(qr) > 20 and qr.std() > 0 else np.nan,
        "qqq_max_drawdown": (qpx / qpx.cummax() - 1).min(),
    }


def volume_spike_days(stock_t: pd.DataFrame, start=None, end=None, n: int = 15) -> pd.DataFrame:
    """The days with the most unusual trading activity (relative volume), with that day's price move."""
    d = stock_t
    if start is not None:
        d = d[d["Date"] >= pd.Timestamp(start)]
    if end is not None:
        d = d[d["Date"] <= pd.Timestamp(end)]
    d = d.dropna(subset=["rel_volume"]).nlargest(n, "rel_volume")
    return pd.DataFrame({
        "Date": d["Date"].dt.strftime("%Y-%m-%d"), "rel_volume": d["rel_volume"].round(1),
        "volume": d["Volume"], "dollar_volume": d["dollar_volume"],
        "return": d["ret"].where(d["ret_valid"]), "close": d["Adj Close"],
    }).reset_index(drop=True)
