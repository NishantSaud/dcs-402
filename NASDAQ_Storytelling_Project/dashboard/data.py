"""Data access for the dashboard: load once, index by ticker, cache every figure.

All charts come from ``src.charts`` (the same, tested functions that produce the
HTML exports and slide images), so the dashboard can never disagree with the
deck. Figures are memoised with ``lru_cache``: the first request for a
(chart, stock, window) combination is computed, repeats are instant.
"""
from __future__ import annotations

import html
import logging
import re
from functools import lru_cache

import pandas as pd
import plotly.graph_objects as go

from src import analysis as A, config
from src.charts import explore as E, story as S
from src.charts.theme import TICKER_PALETTE, for_dashboard, short_name, ticker_colors
from src.data_loader import load_processed
from src.story import story_numbers

log = logging.getLogger("dashboard")

# --- Data, loaded once at start-up ---------------------------------------------------------
STOCK = load_processed("stock_daily")
MARKET = load_processed("market_daily")
SUMMARY = load_processed("stock_summary")
PERIODS = load_processed("period_returns")
SECTOR = load_processed("sector_daily")
CORR = load_processed("correlation_monthly")
N = story_numbers()

BY_TICKER = {str(t): g.reset_index(drop=True) for t, g in STOCK.groupby("Ticker", sort=True)}
TICKERS = sorted(BY_TICKER)
COMPANY = SUMMARY.set_index("Ticker")["company"].map(short_name).to_dict()
SECTOR_OF = SUMMARY.set_index("Ticker")["sector_group"].to_dict()
FIRST_DATE, LAST_DATE = MARKET["Date"].min(), MARKET["Date"].max()
TICKER_OPTIONS = [{"label": f"{t} · {COMPANY.get(t, t)}", "value": t} for t in TICKERS]

DEFAULT_FOCUS = "NVDA"
DEFAULT_COMPARE = ["AAPL", "MSFT", "AMZN"]
MAX_SERIES = 5                                   # five validated hues for stocks (vermillion is reserved)

PERIODS_PRESETS = {
    "all": ("Full history", FIRST_DATE, LAST_DATE),
    "dotcom": ("Dot-com crash 2000–02", pd.Timestamp("2000-01-03"), pd.Timestamp("2002-12-31")),
    "gfc": ("Financial crisis 2007–09", pd.Timestamp("2007-01-02"), pd.Timestamp("2009-12-31")),
    "2010": ("Since 2010", pd.Timestamp("2010-01-04"), LAST_DATE),
    "5y": ("Last 5 years", LAST_DATE - pd.DateOffset(years=5), LAST_DATE),
    "1y": ("Last 12 months", LAST_DATE - pd.DateOffset(years=1), LAST_DATE),
}


def stock_subset(tickers) -> pd.DataFrame:
    frames = [BY_TICKER[t] for t in tickers if t in BY_TICKER]
    return pd.concat(frames, ignore_index=True) if frames else STOCK.iloc[0:0]


def series_list(focus: str | None, compare) -> list[str]:
    """Focus stock first, then the comparison stocks, at most six, no duplicates."""
    out = [t for t in [focus, *(compare or [])] if t in BY_TICKER]
    return list(dict.fromkeys(out))[:MAX_SERIES]


def assign_colors(tickers: list[str], previous: dict | None) -> dict:
    """Keep each still-selected ticker's colour; give new tickers the free hues (colour follows the entity)."""
    keep, used = {}, set()
    for t, c in (previous or {}).items():                  # ignore stale or duplicate colours (e.g. an old session)
        if t in tickers and c in TICKER_PALETTE and c not in used:
            keep[t] = c
            used.add(c)
    return ticker_colors(tickers, fixed=keep)


# --- Figure payloads: (dashboard figure, title, subtitle, height) -----------------------------
_TAGS = re.compile(r"<[^>]+>")


def _plain(text: str | None) -> str:
    return html.unescape(_TAGS.sub(" ", text or "")).replace("  ", " ").strip()


def payload(fig: go.Figure) -> tuple[go.Figure, str, str, int]:
    """Split a complete figure: the card header shows title and subtitle, the graph shows the data."""
    height = int(fig.layout.height or 460)
    title, sub = _plain(fig.layout.title.text), _plain(fig.layout.title.subtitle.text)
    dash_fig = for_dashboard(fig)
    dash_fig.update_layout(height=height - 60)
    return dash_fig, title, sub, height - 60


def error_payload(message: str) -> tuple[go.Figure, str, str, int]:
    fig = E._empty("This chart could not be drawn. " + message)
    return for_dashboard(fig), "Chart unavailable", message, 300


def render(build, *args):
    """Build a chart payload; a failure becomes a readable message instead of a broken page."""
    try:
        return build(*args)
    except Exception as exc:                                   # noqa: BLE001 - shown to the user, logged in full
        log.exception("chart %s%s failed", getattr(build, "__name__", build), args)
        return error_payload(f"({type(exc).__name__}: {exc})")


# --- Story charts (fixed content) ----------------------------------------------------------------
@lru_cache(maxsize=None)
def story(name: str):
    fn = S.STORY_FIGURES[name][0]
    kwargs = {"stock": STOCK, "market": MARKET, "summary": SUMMARY, "periods": PERIODS}
    import inspect
    params = inspect.signature(fn).parameters
    return payload(fn(**{k: v for k, v in kwargs.items() if k in params}))


@lru_cache(maxsize=16)
def wealth(cohort: str):
    return payload(S.wealth_concentration(STOCK, cohort_start=cohort, summary=SUMMARY))


@lru_cache(maxsize=64)
def underwater(tickers: tuple):
    tickers = tickers or ("NVDA",)
    return payload(S.underwater(stock_subset(tickers), tickers=tickers, summary=SUMMARY))


# --- Exploration charts (parameterised) ----------------------------------------------------------
@lru_cache(maxsize=256)
def price(ticker, start, end, mas: tuple, log_scale: bool):
    return payload(E.price_history(BY_TICKER[ticker], ticker, start, end, mas=mas, log=log_scale))


@lru_cache(maxsize=256)
def growth(tickers: tuple, start, end, colors: tuple, log_scale: bool):
    return payload(E.growth_comparison(stock_subset(tickers), MARKET, tickers, start, end, log=log_scale, colors=dict(colors)))


@lru_cache(maxsize=256)
def heatmap(ticker, start, end):
    return payload(E.monthly_returns_heatmap(PERIODS, ticker, pd.Timestamp(start).year, pd.Timestamp(end).year))


@lru_cache(maxsize=256)
def drawdown(ticker, start, end):
    return payload(E.drawdown_history(BY_TICKER[ticker], MARKET, ticker, start, end))


@lru_cache(maxsize=256)
def volatility(tickers: tuple, start, end, window: str, colors: tuple):
    return payload(E.rolling_volatility(stock_subset(tickers), MARKET, tickers, start, end, window=window, colors=dict(colors)))


@lru_cache(maxsize=256)
def distribution(ticker, start, end):
    src = BY_TICKER.get(ticker, STOCK.iloc[0:0])
    return payload(E.return_distribution(src, MARKET, ticker, start, end))


@lru_cache(maxsize=256)
def corr_matrix(tickers: tuple, start, end):
    return payload(E.correlation_matrix(stock_subset(tickers), tickers, start, end))


@lru_cache(maxsize=256)
def volume(ticker, start, end):
    return payload(E.volume_history(BY_TICKER[ticker], ticker, start, end))


@lru_cache(maxsize=256)
def risk_return(min_years: float, sectors: tuple, highlight: tuple):
    return payload(E.risk_return_map(SUMMARY, MARKET, min_years, highlight=highlight, sectors=list(sectors) or None))


@lru_cache(maxsize=32)
def sector_box(metric: str, min_years: float):
    return payload(E.sector_box(SUMMARY, metric, min_years))


@lru_cache(maxsize=64)
def sector_growth(start, end, log_scale: bool):
    return payload(E.sector_growth(SECTOR, start, end, log=log_scale))


@lru_cache(maxsize=64)
def breadth(start, end):
    return payload(E.market_breadth(MARKET, start, end))


@lru_cache(maxsize=128)
def seasonality(ticker: str):
    return payload(E.seasonality(PERIODS, ticker))


@lru_cache(maxsize=None)
def static(name: str):
    builders = {
        "corr_time": lambda: E.correlation_over_time(CORR, MARKET),
        "volume_move": lambda: E.volume_vs_move(STOCK),
        "dollar_volume": lambda: E.dollar_volume_by_year(MARKET),
    }
    return payload(builders[name]())


@lru_cache(maxsize=256)
def kpis(ticker, start, end):
    return A.window_kpis(BY_TICKER[ticker], MARKET, start, end)


@lru_cache(maxsize=256)
def spikes(ticker, start, end):
    return A.volume_spike_days(BY_TICKER[ticker], start, end)


# --- Screener table --------------------------------------------------------------------------------
def screener_rows() -> list[dict]:
    cols = ["Ticker", "company", "sector_group", "first_date", "years", "cagr", "qqq_cagr_same_period", "excess_cagr_vs_qqq",
            "ann_volatility", "max_drawdown", "mdd_years_to_recover", "current_drawdown", "sharpe_rf0", "beta_qqq",
            "pct_years_beating_qqq", "total_multiple"]
    t = SUMMARY[cols].copy()
    t["company"] = t["company"].map(short_name)
    t["first_date"] = t["first_date"].dt.strftime("%Y-%m-%d")
    return t.round(4).to_dict("records")
