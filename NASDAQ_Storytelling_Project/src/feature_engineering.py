"""Derived features for stocks, the market and sectors.

Design rules
------------
* Returns use ``Adj Close`` (split- and dividend-adjusted), so they are total
  returns. Range and dollar-volume features use the split-adjusted OHLC.
* Every rolling window is trailing: a value on day t only uses data up to t
  (relative volume uses data up to t-1). Nothing looks into the future.
* Daily-return statistics (volatility, beta, distributions) only use
  "valid" returns, where the previous Adj Close is at least
  ``config.MIN_VALID_PRICE``, because prices are rounded to whole cents.
* Computations are done on wide (date x ticker) matrices for speed, then
  stacked back into a long table.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import config

SQRT_YEAR = np.sqrt(config.TRADING_DAYS)


def _wide(df: pd.DataFrame, col: str) -> pd.DataFrame:
    return df.pivot(index="Date", columns="Ticker", values=col).sort_index()


def _first_valid(wide: pd.DataFrame) -> pd.Series:
    """First non-missing value of each column (the listing-day value)."""
    return wide.bfill().iloc[0]


def benchmark_returns(bench: pd.DataFrame) -> pd.Series:
    return bench.set_index("Date")["Adj Close"].sort_index().pct_change().rename("qqq_ret")


# --------------------------------------------------------------------------------
# Stock-level daily features
# --------------------------------------------------------------------------------
def build_stock_features(clean: pd.DataFrame, bench: pd.DataFrame) -> pd.DataFrame:
    """Add return, trend, risk, volume and relative-performance features."""
    adj, close = _wide(clean, "Adj Close"), _wide(clean, "Close")
    high, low = _wide(clean, "High"), _wide(clean, "Low")
    vol = _wide(clean, "Volume").astype(float)
    dates = adj.index

    qqq_px = bench.set_index("Date")["Adj Close"].reindex(dates)
    qqq_ret = qqq_px.pct_change()

    ret = adj.pct_change(fill_method=None)
    valid = adj.shift(1).ge(config.MIN_VALID_PRICE) & ret.notna()
    ret_v = ret.where(valid)

    f: dict[str, pd.DataFrame] = {}
    # Returns
    f["ret"] = ret
    f["ret_valid"] = valid.astype(float)
    f["log_ret"] = np.log1p(ret)
    f["price_change"] = close.diff()
    first_px = _first_valid(adj)
    f["cum_return"] = adj.div(first_px) - 1

    # Trend
    for w in config.MA_WINDOWS:
        f[f"ma_{w}"] = adj.rolling(w, min_periods=w).mean()
    trend = (f["ma_50"] > f["ma_200"]).astype(float).where(f["ma_200"].notna())
    f["ma50_above_ma200"] = trend
    f["ma_cross"] = trend.diff()  # +1 = golden cross, -1 = death cross, 0 = no change
    f["price_vs_ma200"] = adj / f["ma_200"] - 1

    # Risk
    for name, w in config.VOL_WINDOWS.items():
        f[name] = ret_v.rolling(w, min_periods=int(w * 0.8)).std() * SQRT_YEAR
    f["hl_range_pct"] = (high - low) / close
    f["drawdown"] = adj / adj.cummax() - 1

    # Volume
    vol_pos = vol.where(vol > 0)
    f["log_volume"] = np.log(vol_pos)
    f["volume_change"] = vol.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan)
    baseline = vol_pos.rolling(config.REL_VOLUME_WINDOW, min_periods=20).median().shift(1)
    f["rel_volume"] = vol / baseline
    f["dollar_volume"] = close * vol

    # Relative to the benchmark
    f["excess_ret_qqq"] = ret_v.sub(qqq_ret, axis=0)
    qqq_at_listing = pd.Series(
        {t: qqq_px.loc[adj[t].first_valid_index()] for t in adj.columns}
    )
    qqq_growth = pd.DataFrame(
        np.outer(qqq_px.to_numpy(), 1 / qqq_at_listing.to_numpy()), index=dates, columns=adj.columns
    )
    f["rel_perf_qqq"] = (1 + f["cum_return"]) / qqq_growth - 1

    y = pd.DataFrame(np.repeat(qqq_ret.to_numpy()[:, None], adj.shape[1], axis=1),
                     index=dates, columns=adj.columns).where(ret_v.notna())
    x = ret_v.where(y.notna())
    roll = dict(window=config.BETA_WINDOW, min_periods=int(config.BETA_WINDOW * 0.8))
    mx, my = x.rolling(**roll).mean(), y.rolling(**roll).mean()
    cov = (x * y).rolling(**roll).mean() - mx * my
    var_y = (y * y).rolling(**roll).mean() - my**2
    f["beta_252d"] = cov / var_y

    panel = pd.concat(f, axis=1, names=["feature", "Ticker"])
    long = panel.stack(level="Ticker", future_stack=True).reset_index()
    out = clean.merge(long, on=["Date", "Ticker"], how="left", validate="one_to_one")
    out["ret_valid"] = out["ret_valid"].fillna(0).astype(bool)

    # Calendar
    out["year"] = out["Date"].dt.year
    out["quarter"] = out["Date"].dt.quarter
    out["month"] = out["Date"].dt.month
    out["weekday"] = out["Date"].dt.day_of_week  # 0 = Monday
    return out.sort_values(["Ticker", "Date"]).reset_index(drop=True)


# --------------------------------------------------------------------------------
# Market-level daily series
# --------------------------------------------------------------------------------
def build_market_daily(stock: pd.DataFrame, bench: pd.DataFrame) -> pd.DataFrame:
    """QQQ benchmark features plus an equal-weight basket of the analysis universe.

    The equal-weight ("survivor") basket holds every stock available that day
    in equal amounts, rebalanced daily, using valid returns only.
    """
    b = bench.set_index("Date").sort_index()
    m = pd.DataFrame(index=b.index)
    m["qqq_close"] = b["Close"]
    m["qqq_adj_close"] = b["Adj Close"]
    m["qqq_volume"] = b["Volume"]
    m["qqq_ret"] = b["Adj Close"].pct_change()
    m["qqq_cum_return"] = b["Adj Close"] / b["Adj Close"].iloc[0] - 1
    m["qqq_drawdown"] = b["Adj Close"] / b["Adj Close"].cummax() - 1
    for w in (50, 200):
        m[f"qqq_ma_{w}"] = b["Adj Close"].rolling(w, min_periods=w).mean()
    for name, w in config.VOL_WINDOWS.items():
        m[f"qqq_{name}"] = m["qqq_ret"].rolling(w, min_periods=int(w * 0.8)).std() * SQRT_YEAR

    rv = stock["ret"].where(stock["ret_valid"])
    by_day = stock.assign(
        rv=rv,
        up=rv.gt(0).astype(float).where(rv.notna()),
        above200=(stock["Adj Close"] > stock["ma_200"]).astype(float).where(stock["ma_200"].notna()),
        spike=stock["rel_volume"].ge(config.VOLUME_SPIKE_THRESHOLD),
    )
    g = by_day.groupby("Date")
    m["n_stocks"] = g["Ticker"].size()
    m["n_valid_returns"] = g["rv"].count()
    m["ew_ret"] = g["rv"].mean()
    ew_index = (1 + m["ew_ret"].fillna(0)).cumprod()
    m["ew_cum_return"] = ew_index - 1
    m["ew_drawdown"] = ew_index / ew_index.cummax() - 1
    m["ew_vol_63d"] = m["ew_ret"].rolling(63, min_periods=50).std() * SQRT_YEAR
    m["ew_minus_qqq"] = m["ew_ret"] - m["qqq_ret"]
    m["breadth_up"] = g["up"].mean()                 # share of stocks that rose
    m["pct_above_ma200"] = g["above200"].mean()      # share of stocks in a long-term uptrend
    m["dispersion"] = g["rv"].std()                  # cross-sectional spread of returns
    m["total_dollar_volume"] = g["dollar_volume"].sum()
    m["volume_spikes"] = g["spike"].sum()            # stocks trading >= 3x their usual volume
    m.index.name = "Date"
    return m.reset_index()


def build_sector_daily(stock: pd.DataFrame) -> pd.DataFrame:
    """Equal-weight daily return and growth index for each sector group."""
    rv = stock["ret"].where(stock["ret_valid"])
    s = (stock.assign(rv=rv).groupby(["sector_group", "Date"])
         .agg(sector_ret=("rv", "mean"), n_stocks=("Ticker", "size")).reset_index())
    s["sector_ret"] = s["sector_ret"].fillna(0)
    s["sector_index"] = s.groupby("sector_group")["sector_ret"].transform(lambda r: (1 + r).cumprod())
    s["sector_drawdown"] = s["sector_index"] / s.groupby("sector_group")["sector_index"].cummax() - 1
    return s


# --------------------------------------------------------------------------------
# Period (monthly / quarterly / yearly) returns
# --------------------------------------------------------------------------------
_FREQS = {"M": "ME", "Q": "QE", "Y": "YE"}


def _period_returns_wide(px: pd.DataFrame, freq: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    rule = _FREQS[freq]
    last = px.resample(rule).last()
    ret = last.pct_change(fill_method=None)
    first_period = pd.DataFrame(False, index=ret.index, columns=ret.columns)
    for t in px.columns:
        start = px[t].first_valid_index()
        p = last.index[last.index >= start][0]  # the period containing the listing day
        ret.loc[p, t] = last.loc[p, t] / px.loc[start, t] - 1
        first_period.loc[p, t] = True
    return ret, first_period


def build_period_returns(stock: pd.DataFrame, market: pd.DataFrame) -> pd.DataFrame:
    """Long table of monthly, quarterly and yearly returns.

    Includes every stock plus two reference series: ``QQQ`` and
    ``EW_UNIVERSE`` (the equal-weight basket). Price-based (Adj Close at
    period ends), so it is not affected by the daily-return validity filter.
    """
    px = _wide(stock, "Adj Close")
    mk = market.set_index("Date")
    px["QQQ"] = mk["qqq_adj_close"]
    px["EW_UNIVERSE"] = 1 + mk["ew_cum_return"]
    last_date = px.index.max()

    frames = []
    for freq in _FREQS:
        ret, first = _period_returns_wide(px, freq)
        long = (ret.stack(future_stack=True).rename("ret").to_frame()
                .join(first.stack(future_stack=True).rename("first_period")).reset_index())
        long.columns = ["period_end", "Ticker", "ret", "first_period"]
        long = long.dropna(subset=["ret"])
        long["freq"] = freq
        # The final period is incomplete because the data stops mid-period.
        long["incomplete_period"] = long["period_end"] > last_date
        frames.append(long)
    out = pd.concat(frames, ignore_index=True)
    out["year"] = out["period_end"].dt.year
    out["quarter"] = out["period_end"].dt.quarter
    out["month"] = out["period_end"].dt.month
    return out[["Ticker", "freq", "period_end", "year", "quarter", "month", "ret",
                "first_period", "incomplete_period"]]


# --------------------------------------------------------------------------------
# Per-stock summary
# --------------------------------------------------------------------------------
def _max_drawdown_details(px: pd.Series) -> dict:
    px = px.dropna()
    dd = px / px.cummax() - 1
    trough = dd.idxmin()
    peak = px.loc[:trough].idxmax()
    after = px.loc[trough:]
    rec = after[after >= px.loc[peak]]
    rec_date = rec.index[0] if len(rec) else pd.NaT
    return {
        "max_drawdown": dd.min(),
        "mdd_peak_date": peak,
        "mdd_trough_date": trough,
        "mdd_recovery_date": rec_date,
        "mdd_years_to_recover": (rec_date - trough).days / 365.25 if len(rec) else np.nan,
        "pct_time_deep_drawdown": (dd < config.DEEP_DRAWDOWN_THRESHOLD).mean(),
        "current_drawdown": dd.iloc[-1],
    }


def build_stock_summary(stock: pd.DataFrame, market: pd.DataFrame,
                        periods: pd.DataFrame, sectors: pd.DataFrame) -> pd.DataFrame:
    """One row per ticker with performance, risk, drawdown and volume metrics."""
    mk = market.set_index("Date")
    qqq_px = mk["qqq_adj_close"]
    yearly = periods[(periods["freq"] == "Y") & ~periods["first_period"] & ~periods["incomplete_period"]]
    qqq_yearly = yearly[yearly["Ticker"] == "QQQ"].set_index("year")["ret"]

    rows = []
    for t, g in stock.groupby("Ticker", sort=True):
        g = g.set_index("Date")
        px = g["Adj Close"]
        rv = g["ret"].where(g["ret_valid"]).dropna()
        first, last = px.index[0], px.index[-1]
        years = (last - first).days / 365.25
        multiple = px.iloc[-1] / px.iloc[0]
        qqq_mult = qqq_px.loc[last] / qqq_px.loc[first]
        down = np.sqrt(np.mean(np.minimum(rv, 0) ** 2))
        q = mk["qqq_ret"].reindex(rv.index)
        ok = q.notna()
        lv = g["log_volume"].reindex(rv.index)
        both = lv.notna()
        sy = yearly[yearly["Ticker"] == t].set_index("year")["ret"]
        common = sy.index.intersection(qqq_yearly.index)
        meta = g.iloc[0]
        rows.append({
            "Ticker": t, "company": meta["company"], "sector": meta["sector"],
            "sector_group": meta["sector_group"], "industry": meta["industry"], "country": meta["country"],
            "first_date": first, "last_date": last, "years": years,
            "start_price": px.iloc[0], "end_price": px.iloc[-1],
            "start_price_below_min": bool(px.iloc[0] < config.MIN_VALID_PRICE),
            "total_multiple": multiple,
            "cagr": multiple ** (1 / years) - 1,
            "qqq_cagr_same_period": qqq_mult ** (1 / years) - 1,
            "ann_mean_return": rv.mean() * config.TRADING_DAYS,
            "ann_volatility": rv.std() * SQRT_YEAR,
            "sharpe_rf0": rv.mean() / rv.std() * SQRT_YEAR,
            "sortino_rf0": rv.mean() / down * SQRT_YEAR if down > 0 else np.nan,
            **_max_drawdown_details(px),
            "best_day": rv.max(), "best_day_date": rv.idxmax(),
            "worst_day": rv.min(), "worst_day_date": rv.idxmin(),
            "skewness": stats.skew(rv), "excess_kurtosis": stats.kurtosis(rv),
            "beta_qqq": np.cov(rv[ok], q[ok])[0, 1] / q[ok].var(),
            "corr_qqq": rv[ok].corr(q[ok]),
            "years_vs_qqq": len(common),
            "pct_years_beating_qqq": (sy[common] > qqq_yearly[common]).mean() if len(common) else np.nan,
            "volume_volatility_spearman": stats.spearmanr(lv[both], rv[both].abs()).statistic,
            "avg_dollar_volume_1y": g["dollar_volume"].iloc[-config.TRADING_DAYS:].mean(),
            "volume_spike_days": int((g["rel_volume"] >= config.VOLUME_SPIKE_THRESHOLD).sum()),
            "valid_return_days": len(rv),
            "low_price_days": int(g["flag_low_price"].sum()),
            "zero_volume_days": int(g["flag_zero_volume"].sum()),
        })
    out = pd.DataFrame(rows)
    out["excess_cagr_vs_qqq"] = out["cagr"] - out["qqq_cagr_same_period"]
    out = out.merge(sectors[["Ticker", "in_index_at_fetch"]], on="Ticker", how="left")
    return out


# --------------------------------------------------------------------------------
# Correlation regime
# --------------------------------------------------------------------------------
def build_correlation_monthly(stock: pd.DataFrame, market: pd.DataFrame) -> pd.DataFrame:
    """Average pairwise correlation of daily returns over a trailing window, sampled monthly.

    A high value means stocks move together (diversification helps less).
    Only stocks with at least 90% valid returns in the window are included.
    """
    rv = _wide(stock.assign(rv=stock["ret"].where(stock["ret_valid"])), "rv")
    month_ends = pd.Series(rv.index, index=rv.index).groupby(rv.index.to_period("M")).max()
    qvol = market.set_index("Date")["qqq_ret"]
    rows = []
    for d in month_ends:
        win = rv.loc[:d].tail(config.CORR_WINDOW)
        if len(win) < config.CORR_WINDOW:
            continue
        win = win.loc[:, win.notna().mean() >= 0.9]
        c = win.corr().to_numpy()
        n = c.shape[0]
        rows.append({
            "Date": d,
            "avg_pairwise_corr": (np.nansum(c) - n) / (n * n - n),
            "n_stocks": n,
            "qqq_vol_window": qvol.loc[win.index].std() * SQRT_YEAR,
        })
    return pd.DataFrame(rows)
