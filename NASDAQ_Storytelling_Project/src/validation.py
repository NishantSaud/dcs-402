"""Independent checks that the engineered features are computed correctly.

Each check recomputes a feature a different way (usually the slow, obvious
way) on a sample and compares it with the pipeline's value.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import config


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""

    def __str__(self) -> str:
        return f"[{'PASS' if self.passed else 'FAIL'}] {self.name}" + (f" — {self.detail}" if self.detail else "")


def _sample(stock: pd.DataFrame, n: int = 300, seed: int = 7) -> pd.DataFrame:
    return stock.sample(n=n, random_state=seed)


def run_all(raw: pd.DataFrame, stock: pd.DataFrame, market: pd.DataFrame,
            periods: pd.DataFrame) -> list[Check]:
    checks: list[Check] = []
    by_t = {t: g.set_index("Date") for t, g in stock.groupby("Ticker")}

    # 1. Row count: only the excluded tickers were removed.
    expected = int((~raw["Ticker"].isin(config.EXCLUDED_TICKERS)).sum())
    checks.append(Check("Row count = raw rows minus excluded tickers", len(stock) == expected,
                        f"{len(stock):,} vs {expected:,}"))

    # 2. No infinite values anywhere.
    num = stock.select_dtypes("number")
    n_inf = int(np.isinf(num.to_numpy(dtype=float, na_value=np.nan)).sum())
    checks.append(Check("No infinite values in numeric features", n_inf == 0, f"{n_inf} found"))

    # 3. Cumulative return equals compounding every daily return since listing.
    errs = []
    for t, g in by_t.items():
        comp = (1 + g["ret"].fillna(0)).cumprod() - 1
        errs.append(float(((comp - g["cum_return"]).abs() / (1 + g["cum_return"])).max()))
    checks.append(Check("cum_return matches compounded daily returns", max(errs) < 1e-9,
                        f"max relative error {max(errs):.1e}"))

    # 4. Drawdown is never positive and is 0 on new highs.
    dd_ok = bool((stock["drawdown"] <= 1e-12).all())
    checks.append(Check("drawdown <= 0 everywhere", dd_ok))

    # 5. Rolling features recomputed directly on a random sample of rows.
    ma_err, vol_err, rel_err, beta_err = [], [], [], []
    qqq_ret = market.set_index("Date")["qqq_ret"]
    for _, row in _sample(stock).iterrows():
        g = by_t[row["Ticker"]]
        hist = g.loc[: row["Date"]]
        if len(hist) >= 200:
            ma_err.append(abs(hist["Adj Close"].tail(200).mean() - row["ma_200"]) / row["ma_200"])
        rv = hist["ret"].where(hist["ret_valid"]).tail(21)
        if rv.notna().sum() == 21:
            vol_err.append(abs(rv.std() * np.sqrt(config.TRADING_DAYS) - row["vol_21d"]))
        prior = hist["Volume"].iloc[:-1].replace(0, np.nan).tail(config.REL_VOLUME_WINDOW)
        if prior.notna().sum() >= 20 and prior.median() > 0:
            rel_err.append(abs(row["Volume"] / prior.median() - row["rel_volume"]))
        rv252 = hist["ret"].where(hist["ret_valid"]).tail(config.BETA_WINDOW)
        q252 = qqq_ret.reindex(rv252.index)
        ok = rv252.notna() & q252.notna()
        if ok.sum() == config.BETA_WINDOW:
            beta_err.append(abs(np.cov(rv252[ok], q252[ok], ddof=0)[0, 1] / q252[ok].var(ddof=0) - row["beta_252d"]))
    for name, errs_, tol in [("ma_200", ma_err, 1e-9), ("vol_21d", vol_err, 1e-9),
                             ("rel_volume (uses only prior days)", rel_err, 1e-9), ("beta_252d", beta_err, 1e-6)]:
        checks.append(Check(f"{name} matches direct recomputation", len(errs_) > 0 and max(errs_) < tol,
                            f"{len(errs_)} sampled rows, max error {max(errs_) if errs_ else float('nan'):.1e}"))

    # 6. Return validity rule is respected.
    prev = stock.groupby("Ticker")["Adj Close"].shift(1)
    bad = int((stock["ret_valid"] & prev.lt(config.MIN_VALID_PRICE)).sum())
    checks.append(Check(f"No valid return uses a previous price < ${config.MIN_VALID_PRICE:.0f}", bad == 0,
                        f"{bad} violations"))

    # 7. Equal-weight basket = plain average of valid returns that day.
    rv = stock.assign(rv=stock["ret"].where(stock["ret_valid"])).groupby("Date")["rv"].mean()
    ew_err = float((market.set_index("Date")["ew_ret"] - rv).abs().max())
    checks.append(Check("ew_ret equals the cross-sectional mean of valid returns", ew_err < 1e-12,
                        f"max error {ew_err:.1e}"))

    # 8. Yearly QQQ return (price-based) equals compounding its daily returns.
    q = market.set_index("Date")["qqq_ret"].fillna(0)
    comp = (1 + q).groupby(q.index.year).prod() - 1
    py = periods[(periods["Ticker"] == "QQQ") & (periods["freq"] == "Y")].set_index("year")["ret"]
    yr_err = float((comp.reindex(py.index) - py).abs().max())
    checks.append(Check("Yearly returns agree with compounded daily returns (QQQ)", yr_err < 1e-9,
                        f"max error {yr_err:.1e}"))
    return checks
