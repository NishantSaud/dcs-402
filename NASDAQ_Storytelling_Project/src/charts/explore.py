"""Analytical charts for the dashboard's exploration tabs.

Unlike the story charts, these take user choices (tickers, date window,
metric) as arguments. Each function's docstring states the question it
answers. Every chart follows the same rules as the story charts:

* one y-scale per panel (two measures of different units -> stacked panels);
* colour follows the entity: QQQ is always near-black, a sector always has its
  own colour, a selected ticker keeps its colour while others are added;
* gains/losses use the blue <-> vermillion diverging scale, never red/green;
* a statistical result that was *not* significant is labelled as such.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats

from .. import analysis as A, config, style
from ..data_loader import load_processed
from .theme import (DIVERGING_SCALE, SECTOR_SYMBOLS, TEMPLATE_NAME, end_labels, esc, finish, label, log_ticks, money,
                    new_figure, shade, short_name, ticker_colors)

MA_COLORS = {7: style.SKY, 30: style.PURPLE, 50: style.ORANGE, 200: style.GREEN}
METRIC_LABELS = {
    "cagr": ("Yearly growth (CAGR)", ".0%"),
    "ann_volatility": ("Volatility (annualised)", ".0%"),
    "max_drawdown": ("Worst fall (max drawdown)", ".0%"),
    "sharpe_rf0": ("Return per unit of risk (Sharpe, rf = 0)", ".2f"),
    "beta_qqq": ("Sensitivity to QQQ (beta)", ".2f"),
    "pct_years_beating_qqq": ("Share of years beating QQQ", ".0%"),
}


def _load(name: str, df: pd.DataFrame | None) -> pd.DataFrame:
    return load_processed(name) if df is None else df


def _window(df: pd.DataFrame, start=None, end=None, col: str = "Date") -> pd.DataFrame:
    if start is not None:
        df = df[df[col] >= pd.Timestamp(start)]
    if end is not None:
        df = df[df[col] <= pd.Timestamp(end)]
    return df


def _period_text(dates: pd.Series) -> str:
    return f"{dates.min():%b %Y} – {dates.max():%b %Y}" if len(dates) else "no data"


def _empty(message: str, height: int = 420) -> go.Figure:
    """A readable placeholder instead of an error when a filter leaves no data."""
    fig = new_figure(height)
    fig.add_annotation(text=esc(message), x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
                       font=dict(size=14, color=style.INK_MUTED))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def _bear_episodes(market: pd.DataFrame) -> pd.DataFrame:
    return A.bear_markets(market.set_index("Date")["qqq_adj_close"])


# --- Performance -------------------------------------------------------------------------
def price_history(stock: pd.DataFrame | None = None, ticker: str = "AAPL", start=None, end=None,
                  mas=(50, 200), log: bool = False, show_crosses: bool = True) -> go.Figure:
    """Q: How has this stock's price trended, and when did its trend turn (moving-average crosses)?"""
    d = _window(_load("stock_daily", stock).query("Ticker == @ticker"), start, end)
    if d.empty:
        return _empty(f"No data for {ticker} in this window")
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.74, 0.26], vertical_spacing=0.05)
    fig.update_layout(template=TEMPLATE_NAME, height=560)
    fig.add_trace(go.Scatter(x=d["Date"], y=d["Adj Close"], name="Price (adjusted)", line=dict(color=style.BLUE, width=1.6),
                             hovertemplate="$%{y:,.2f}"), row=1, col=1)
    for w in mas:
        fig.add_trace(go.Scatter(x=d["Date"], y=d[f"ma_{w}"], name=f"{w}-day average", line=dict(color=MA_COLORS[w], width=1.3),
                                 hovertemplate="$%{y:,.2f}"), row=1, col=1)
    if show_crosses and {50, 200} <= set(mas):
        for kind, sym, name in [(1, "triangle-up", "50-day crosses above 200-day"), (-1, "triangle-down", "50-day crosses below 200-day")]:
            c = d[d["ma_cross"] == kind]
            fig.add_trace(go.Scatter(x=c["Date"], y=c["ma_200"], mode="markers", name=name,
                                     marker=dict(symbol=sym, size=10, color=style.INK, line=dict(color=style.SURFACE, width=1)),
                                     hovertemplate=name + "<extra></extra>"), row=1, col=1)
    spike = d["rel_volume"] >= config.VOLUME_SPIKE_THRESHOLD
    fig.add_trace(go.Bar(x=d["Date"], y=d["Volume"], name="Volume", marker=dict(color=np.where(spike, style.HIGHLIGHT, style.CONTEXT)),
                         marker_line_width=0, showlegend=False, customdata=d["rel_volume"],
                         hovertemplate="Volume %{y:,.0f} (%{customdata:.1f}× its 50-day median)<extra></extra>"), row=2, col=1)
    fig.update_yaxes(title_text="Price ($)", tickprefix="$", type="log" if log else "linear", row=1, col=1)
    fig.update_yaxes(title_text="Shares traded", row=2, col=1)
    fig.update_xaxes(hoverformat="%d %b %Y")
    fig.update_xaxes(rangeselector=dict(buttons=[dict(count=1, step="year", stepmode="backward", label="1Y"),
                                                 dict(count=5, step="year", stepmode="backward", label="5Y"),
                                                 dict(step="all", label="All")],
                                        x=1, xanchor="right", y=1.0, yanchor="bottom", font=dict(size=11),
                                        bgcolor="#F4F4F4", activecolor="#DADADA"), row=1, col=1)
    fig.update_layout(hovermode="x unified", bargap=0)
    name = short_name(d["company"].iloc[0])
    chg = d["Adj Close"].iloc[-1] / d["Adj Close"].iloc[0] - 1
    change = f"$1 became {money(1 + chg)}" if chg >= 1 else f"{chg:+.0%}"
    return finish(fig, f"{name} ({ticker}): {change} over {_period_text(d['Date'])}",
                  "Adjusted close with moving averages; ▲/▼ = 50-day average crossing the 200-day. "
                  f"Vermillion volume bars = trading at least {config.VOLUME_SPIKE_THRESHOLD:.0f}× the usual amount")


def growth_comparison(stock: pd.DataFrame | None = None, market: pd.DataFrame | None = None, tickers=("AAPL", "MSFT", "NVDA"),
                      start=None, end=None, log: bool = True, colors: dict | None = None) -> go.Figure:
    """Q: Starting from the same $1, how did these stocks grow compared with the real index?"""
    stock, market = _load("stock_daily", stock), _load("market_daily", market)
    tickers = list(tickers)[:6]
    s = _window(stock[stock["Ticker"].isin(tickers)], start, end)
    m = _window(market, start, end)
    if m.empty:
        return _empty("No data in this window")
    colors = ticker_colors(tickers, colors)
    fig = new_figure(500)
    q = m["qqq_adj_close"] / m["qqq_adj_close"].iloc[0]
    fig.add_trace(go.Scatter(x=m["Date"], y=q, name="QQQ (the index)", line=dict(color=style.MARKET, width=2.2),
                             hovertemplate="$%{y:,.2f}"))
    ends = [(m["Date"].iloc[-1], q.iloc[-1], f"QQQ {money(q.iloc[-1])}", style.MARKET)]
    for t in tickers:
        d = s[s["Ticker"] == t]
        if d.empty:
            continue
        v = d["Adj Close"] / d["Adj Close"].iloc[0]
        fig.add_trace(go.Scatter(x=d["Date"], y=v, name=t, line=dict(color=colors[t], width=1.6), hovertemplate="$%{y:,.2f}"))
        ends.append((d["Date"].iloc[-1], v.iloc[-1], f"{t} {money(v.iloc[-1])}", colors[t]))
    end_labels(fig, ends, log=log)
    allv = np.concatenate([np.asarray(t.y, float) for t in fig.data])
    if log:
        fig.update_yaxes(type="log", **log_ticks(np.nanmin(allv), np.nanmax(allv)))
    else:
        fig.update_yaxes(tickprefix="$")
    fig.update_yaxes(title_text="Value of $1 invested at the start" + (" (log scale)" if log else ""))
    fig.update_xaxes(hoverformat="%d %b %Y", range=[m["Date"].iloc[0], m["Date"].iloc[-1]])
    fig.update_layout(hovermode="x unified", margin=dict(r=120), showlegend=False)
    later = [t for t in tickers if not s[s["Ticker"] == t].empty and s.loc[s["Ticker"] == t, "Date"].min() > m["Date"].min() + pd.Timedelta(days=7)]
    note = f" {', '.join(later)} listed later, so their line starts at their first trading day." if later else ""
    return finish(fig, f"Growth of $1, {_period_text(m['Date'])}",
                  "Adjusted for splits and dividends. QQQ (near-black) is the benchmark an investor could actually buy." + note)


def drawdown_history(stock: pd.DataFrame | None = None, market: pd.DataFrame | None = None, ticker: str = "NVDA",
                     start=None, end=None) -> go.Figure:
    """Q: How deep and how long were this stock's losses, compared with the index?"""
    d = _window(_load("stock_daily", stock).query("Ticker == @ticker"), start, end)
    m = _window(_load("market_daily", market), start, end)
    if d.empty:
        return _empty(f"No data for {ticker} in this window")
    dd = d["Adj Close"] / d["Adj Close"].cummax() - 1           # measured from the window's own start
    qd = m["qqq_adj_close"] / m["qqq_adj_close"].cummax() - 1
    fig = new_figure(440)
    fig.add_trace(go.Scatter(x=d["Date"], y=dd, name=ticker, fill="tozeroy", line=dict(color=style.HIGHLIGHT, width=1.2),
                             fillcolor="rgba(213,94,0,0.22)", hovertemplate="%{y:.0%}"))
    fig.add_trace(go.Scatter(x=m["Date"], y=qd, name="QQQ (the index)", line=dict(color=style.MARKET, width=1.4),
                             hovertemplate="%{y:.0%}"))
    i = dd.idxmin()
    label(fig, d.loc[i, "Date"], dd[i], f"<b>{dd[i]:.0%}</b> ({d.loc[i, 'Date']:%b %Y})", yanchor="top", xshift=6)
    fig.update_yaxes(tickformat=".0%", title_text="Below previous high in this window", range=[min(dd.min(), qd.min()) * 1.08, 0.03])
    fig.update_xaxes(hoverformat="%d %b %Y")
    fig.update_layout(hovermode="x unified")
    under = (dd < config.DEEP_DRAWDOWN_THRESHOLD).mean()
    return finish(fig, f"{ticker} spent {under:.0%} of days more than 20% below a previous high",
                  f"Drawdown: % below the highest price so far, {_period_text(d['Date'])}. QQQ for comparison")


def rolling_volatility(stock: pd.DataFrame | None = None, market: pd.DataFrame | None = None, tickers=("NVDA", "AAPL"),
                       start=None, end=None, window: str = "vol_63d", colors: dict | None = None) -> go.Figure:
    """Q: When were these stocks calm or turbulent, and how do they compare with the index?"""
    stock, market = _load("stock_daily", stock), _load("market_daily", market)
    tickers = list(tickers)[:6]
    s = _window(stock[stock["Ticker"].isin(tickers)], start, end)
    m = _window(market, start, end)
    colors = ticker_colors(tickers, colors)
    fig = new_figure(440)
    fig.add_trace(go.Scatter(x=m["Date"], y=m[f"qqq_{window}"], name="QQQ (the index)", line=dict(color=style.MARKET, width=2),
                             hovertemplate="%{y:.0%}"))
    for t in tickers:
        d = s[s["Ticker"] == t]
        fig.add_trace(go.Scatter(x=d["Date"], y=d[window], name=t, line=dict(color=colors[t], width=1.3), hovertemplate="%{y:.0%}"))
    for e in _bear_episodes(market).itertuples():
        if (start is None or e.trough_date >= pd.Timestamp(start)) and (end is None or e.peak_date <= pd.Timestamp(end)):
            shade(fig, e.peak_date, e.trough_date)
    days = config.VOL_WINDOWS[window]
    fig.update_yaxes(tickformat=".0%", title_text=f"Volatility, {days}-day window (annualised)", rangemode="tozero")
    fig.update_xaxes(hoverformat="%d %b %Y")
    fig.update_layout(hovermode="x unified")
    gaps = [t for t in tickers if (s.loc[s["Ticker"] == t, "flag_low_price"]).any()]
    note = (f" {', '.join(gaps)}: no line while the adjusted price was below ${config.MIN_VALID_PRICE:.0f} "
            "(cent rounding makes those returns unreliable)." if gaps else "")
    return finish(fig, "Turbulence comes in waves, and peaks in crashes",
                  f"Rolling {days}-day standard deviation of daily returns, ×√252. Grey bands = QQQ bear markets (falls of 20%+)." + note)


def return_distribution(stock: pd.DataFrame | None = None, market: pd.DataFrame | None = None, ticker: str = "QQQ",
                        start=None, end=None) -> go.Figure:
    """Q: Are extreme days as rare as a bell curve suggests?"""
    if ticker == "QQQ":
        m = _window(_load("market_daily", market), start, end)
        r = m["qqq_ret"].dropna() * 100
    else:
        d = _window(_load("stock_daily", stock).query("Ticker == @ticker"), start, end)
        r = d.loc[d["ret_valid"], "ret"].dropna() * 100
    if len(r) < 30:
        return _empty("Too few trading days in this window")
    mu, sd = r.mean(), r.std()
    lim = max(5 * sd, 4)
    fig = new_figure(440)
    fig.add_trace(go.Histogram(x=r.clip(-lim, lim), histnorm="probability density", name="Actual daily returns",
                               xbins=dict(start=-lim, end=lim, size=lim / 40), marker=dict(color=style.BLUE, line=dict(color=style.SURFACE, width=0.5)),
                               hovertemplate="%{x:.1f}%: density %{y:.3f}<extra></extra>"))
    x = np.linspace(-lim, lim, 400)
    fig.add_trace(go.Scatter(x=x, y=stats.norm.pdf(x, mu, sd), name="Bell curve with the same mean and spread",
                             line=dict(color=style.INK, width=1.6, dash="dash"), hoverinfo="skip"))
    k = 4
    actual = int((np.abs(r - mu) > k * sd).sum())
    expected = len(r) * 2 * stats.norm.sf(k)
    fig.update_xaxes(title_text="Daily return (%)", ticksuffix="%", range=[-lim, lim])
    fig.update_yaxes(title_text="Density")
    fig.update_layout(bargap=0, barmode="overlay")
    return finish(fig, f"{actual} days beyond ±{k} standard deviations; a bell curve expects {expected:.1f}",
                  f"{ticker}: distribution of {len(r):,} daily returns, {_period_text(m['Date'] if ticker == 'QQQ' else d['Date'])}. "
                  f"Returns beyond ±{lim:.0f}% are stacked at the edges")


def monthly_returns_heatmap(periods: pd.DataFrame | None = None, ticker: str = "QQQ", start_year: int | None = None,
                            end_year: int | None = None) -> go.Figure:
    """Q: Which months and years were good or bad, at a glance?"""
    p = _load("period_returns", periods)
    p = p[(p["Ticker"] == ticker) & (p["freq"] == "M")]
    if start_year:
        p = p[p["year"] >= start_year]
    if end_year:
        p = p[p["year"] <= end_year]
    if p.empty:
        return _empty(f"No monthly data for {ticker}")
    grid = p.pivot(index="year", columns="month", values="ret").reindex(columns=range(1, 13)) * 100
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    cap = 20
    fig = new_figure(max(360, 22 * len(grid) + 170))
    fig.add_trace(go.Heatmap(z=grid.clip(-cap, cap).values, x=months, y=grid.index.astype(str), zmid=0, zmin=-cap, zmax=cap,
                             colorscale=DIVERGING_SCALE, xgap=2, ygap=2, customdata=grid.values,
                             text=grid.round(0).map(lambda v: "" if pd.isna(v) else ("0" if v == 0 else f"{v:+.0f}")).values, texttemplate="%{text}",
                             textfont=dict(size=10),
                             colorbar=dict(title=dict(text="Return", side="right"), ticksuffix="%", tickvals=[-20, -10, 0, 10, 20],
                                           ticktext=["≤ −20%", "−10%", "0%", "+10%", "≥ +20%"]),
                             hovertemplate="%{x} %{y}: %{customdata:+.1f}%<extra></extra>"))
    fig.update_yaxes(autorange="reversed", showgrid=False, type="category", dtick=1)
    fig.update_xaxes(showgrid=False, showline=False, side="top")
    name = "the equal-weight survivor basket" if ticker == "EW_UNIVERSE" else ticker
    return finish(fig, f"Monthly returns of {name}",
                  "Blue = gain, vermillion = loss, colour capped at ±20%. Partial first/last months included")


# --- Risk vs return and comparison -------------------------------------------------------------
def risk_return_map(summary: pd.DataFrame | None = None, market: pd.DataFrame | None = None, min_years: float = 10,
                    highlight=(), sectors=None) -> go.Figure:
    """Q: Did taking more risk (volatility) reliably bring more return?"""
    s = _load("stock_summary", summary)
    m = _load("market_daily", market)
    s = s[s["years"] >= min_years]
    if sectors:
        s = s[s["sector_group"].isin(sectors)]
    if s.empty:
        return _empty("No stocks match these filters")
    fig = new_figure(540)
    for sec in style.SECTOR_ORDER:
        g = s[s["sector_group"] == sec]
        if g.empty:
            continue
        fig.add_trace(go.Scatter(x=g["ann_volatility"], y=g["cagr"], mode="markers", name=sec,
                                 marker=dict(color=style.SECTOR_COLORS[sec], symbol=SECTOR_SYMBOLS[sec], size=10, opacity=0.9,
                                             line=dict(color=style.SURFACE if sec != "Other" else style.SECTOR_COLORS[sec], width=1.2)),
                                 customdata=np.c_[g["Ticker"], g["company"].map(short_name), g["max_drawdown"], g["years"]],
                                 hovertemplate="<b>%{customdata[0]}</b> %{customdata[1]}<br>Growth %{y:.1%}/yr · volatility %{x:.0%}"
                                               "<br>Worst fall %{customdata[2]:.0%} · %{customdata[3]:.0f} years of data<extra></extra>"))
    yrs = (m["Date"].iloc[-1] - m["Date"].iloc[0]).days / 365.25
    q_cagr = (1 + m["qqq_cum_return"].iloc[-1]) ** (1 / yrs) - 1
    q_vol = m["qqq_ret"].std() * np.sqrt(config.TRADING_DAYS)
    fig.add_trace(go.Scatter(x=[q_vol], y=[q_cagr], mode="markers", name="QQQ (the index, 2000–2026)",
                             marker=dict(symbol="diamond", size=14, color=style.MARKET, line=dict(color=style.SURFACE, width=1.5)),
                             hovertemplate="QQQ: %{y:.1%}/yr · volatility %{x:.0%}<extra></extra>"))
    label(fig, q_vol, q_cagr, "QQQ", bold=True, xshift=10)
    for t in highlight:
        r = s[s["Ticker"] == t]
        if not r.empty:
            fig.add_trace(go.Scatter(x=r["ann_volatility"], y=r["cagr"], mode="markers", showlegend=False, hoverinfo="skip",
                                     marker=dict(size=18, color="rgba(0,0,0,0)", line=dict(color=style.INK, width=2))))
            label(fig, r["ann_volatility"].iloc[0], r["cagr"].iloc[0], t, bold=True, xshift=12)
    fig.add_hline(y=0, line=dict(color=style.INK_MUTED, width=1))
    fig.update_xaxes(title_text="Volatility (annualised standard deviation of daily returns)", tickformat=".0%", showgrid=True)
    fig.update_yaxes(title_text="Yearly growth (CAGR)", tickformat=".0%")
    fig.update_layout(hovermode="closest", legend=dict(itemclick="toggle"))
    rho, p = stats.spearmanr(s["ann_volatility"], s["cagr"])
    verdict = "not statistically significant" if p >= 0.05 else "statistically significant"
    return finish(fig, "More risk did not reliably mean more reward",
                  f"{len(s)} stocks with at least {min_years:g} years of data, each over its own period. "
                  f"Rank correlation ρ = {rho:.2f} (p = {p:.2f}, {verdict})")


def correlation_matrix(stock: pd.DataFrame | None = None, tickers=("AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "COST", "PEP"),
                       start=None, end=None) -> go.Figure:
    """Q: Which of these stocks move together (and therefore diversify each other poorly)?"""
    tickers = list(dict.fromkeys(tickers))
    if len(tickers) < 2:
        return _empty("Pick at least two stocks")
    s = _window(_load("stock_daily", stock), start, end)
    s = s[s["Ticker"].isin(tickers) & s["ret_valid"]]
    rv = s.pivot(index="Date", columns="Ticker", values="ret").reindex(columns=tickers).dropna(how="all", axis=1)
    c = rv.corr(min_periods=60)
    n = len(c)
    if n < 2:
        return _empty("Not enough overlapping data for these stocks in this window")
    fig = new_figure(max(420, 34 * n + 200))
    z = c.where(np.tril(np.ones((n, n), dtype=bool), k=-1)).iloc[1:, :-1]   # each pair once, no diagonal
    fig.add_trace(go.Heatmap(z=z.values, x=z.columns, y=z.index, zmin=-1, zmax=1, zmid=0, colorscale=[[0, style.LOSS], [0.5, "#F2F2F2"], [1, style.BLUE]],
                             xgap=2, ygap=2, text=z.round(2).map(lambda v: "" if pd.isna(v) else f"{v:.2f}").values,
                             texttemplate="%{text}" if n <= 14 else None, textfont=dict(size=11),
                             colorbar=dict(title=dict(text="Correlation", side="right"), tickvals=[-1, -0.5, 0, 0.5, 1]),
                             hovertemplate="%{y} vs %{x}: %{z:.2f}<extra></extra>"))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showgrid=False, showline=False)
    off = c.values[np.tril_indices(n, k=-1)]
    return finish(fig, f"Average correlation between these stocks: {np.nanmean(off):.2f}",
                  f"Correlation of daily returns, {_period_text(rv.index.to_series())}. 1 = always move together, "
                  "0 = unrelated. Higher = less protection from spreading money across them")


def correlation_over_time(corr_monthly: pd.DataFrame | None = None, market: pd.DataFrame | None = None) -> go.Figure:
    """Q: Do stocks move together more at some times than others?"""
    c = _load("correlation_monthly", corr_monthly)
    m = _load("market_daily", market)
    fig = new_figure(440)
    for e in _bear_episodes(m).itertuples():
        shade(fig, e.peak_date, e.trough_date)
    fig.add_trace(go.Scatter(x=c["Date"], y=c["avg_pairwise_corr"], name="Average correlation", line=dict(color=style.BLUE, width=2),
                             customdata=c["n_stocks"], hovertemplate="%{x|%b %Y}: %{y:.2f} (%{customdata} stocks)<extra></extra>"))
    i = c["avg_pairwise_corr"].idxmax()
    label(fig, c.loc[i, "Date"], c.loc[i, "avg_pairwise_corr"], f"<b>{c.loc[i, 'avg_pairwise_corr']:.2f}</b> ({c.loc[i, 'Date']:%b %Y})",
          yanchor="bottom", xshift=6)
    rho, _ = stats.spearmanr(c["qqq_vol_window"], c["avg_pairwise_corr"])
    fig.update_yaxes(title_text="Average pairwise correlation", range=[0, 1])
    fig.update_layout(showlegend=False)
    return finish(fig, "Stocks move together most when markets are turbulent",
                  f"Average correlation of daily returns between stocks, trailing {config.CORR_WINDOW} trading days, month-ends. "
                  f"Grey bands = QQQ bear markets. Rank correlation with market volatility: ρ = {rho:.2f}")


# --- Volume ------------------------------------------------------------------------------------
def volume_vs_move(stock: pd.DataFrame | None = None) -> go.Figure:
    """Q: Does heavy trading signal the direction of a move, or just its size?"""
    v = A.volume_volatility_deciles(_load("stock_daily", stock))
    fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.12,
                        subplot_titles=("Average size of the day's move", "Share of days that closed up"))
    fig.update_layout(template=TEMPLATE_NAME, height=440)
    x = v["decile"].astype(str)
    size_col = [c for c in v.columns if "abs" in c][0]
    up_col = [c for c in v.columns if "up" in c][0]
    fig.add_trace(go.Bar(x=x, y=v[size_col], marker=dict(color=[style.CONTEXT] * 9 + [style.HIGHLIGHT], cornerradius=3),
                         hovertemplate="Volume decile %{x}: average move %{y:.2%}<extra></extra>", showlegend=False), row=1, col=1)
    fig.add_trace(go.Bar(x=x, y=v[up_col], marker=dict(color=style.CONTEXT, cornerradius=3),
                         hovertemplate="Volume decile %{x}: %{y:.0%} of days closed up<extra></extra>", showlegend=False), row=1, col=2)
    fig.add_hline(y=0.5, line=dict(color=style.INK, width=1, dash="dot"), row=1, col=2)
    fig.update_yaxes(tickformat=".1%", row=1, col=1)
    fig.update_yaxes(tickformat=".0%", range=[0, 1], row=1, col=2)
    fig.update_xaxes(title_text="Relative-volume decile (1 = quietest, 10 = busiest)", dtick=1)
    for a in fig.layout.annotations:
        a.update(x=0 if "size" in a.text else 0.56, xanchor="left", font=dict(size=13, color=style.INK))
    return finish(fig, "Heavy trading signals big moves, not which way they go",
                  "All stocks pooled; days grouped by volume relative to each stock's own 50-day median. "
                  f"Busiest decile: {v[size_col].iloc[-1]:.1%} average move vs {v[size_col].iloc[0]:.1%} on the quietest")


def volume_history(stock: pd.DataFrame | None = None, ticker: str = "NVDA", start=None, end=None) -> go.Figure:
    """Q: When did trading in this stock suddenly surge, and what was the price doing?"""
    d = _window(_load("stock_daily", stock).query("Ticker == @ticker"), start, end).dropna(subset=["rel_volume"])
    if d.empty:
        return _empty(f"No volume data for {ticker} in this window")
    spike = d["rel_volume"] >= config.VOLUME_SPIKE_THRESHOLD
    move = d["ret"].where(d["ret_valid"]) * 100
    fig = new_figure(420)
    fig.add_trace(go.Scatter(x=d["Date"], y=d["rel_volume"], mode="lines", line=dict(color=style.CONTEXT, width=1),
                             customdata=np.c_[d["Volume"], move],
                             hovertemplate="%{x|%d %b %Y}: %{y:.1f}× usual volume (%{customdata[0]:,.0f} shares)"
                                           "<br>Price move that day: %{customdata[1]:+.1f}%<extra></extra>"))
    sp = d[spike]
    fig.add_trace(go.Scatter(x=sp["Date"], y=sp["rel_volume"], mode="markers",
                             marker=dict(color=style.HIGHLIGHT, size=8, line=dict(color=style.SURFACE, width=1)),
                             customdata=np.c_[sp["Volume"], move[spike]],
                             hovertemplate="<b>%{x|%d %b %Y}: %{y:.1f}× usual volume</b> (%{customdata[0]:,.0f} shares)"
                                           "<br>Price move that day: %{customdata[1]:+.1f}%<extra></extra>"))
    fig.add_hline(y=config.VOLUME_SPIKE_THRESHOLD, line=dict(color=style.INK, width=1, dash="dot"))
    fig.add_hline(y=1, line=dict(color=style.INK_MUTED, width=1))
    label(fig, 1, np.log10(config.VOLUME_SPIKE_THRESHOLD), f"{config.VOLUME_SPIKE_THRESHOLD:.0f}× = unusual", xref="paper",
          xanchor="right", yanchor="bottom", xshift=0)
    lo, hi = max(d["rel_volume"].min(), 0.1), max(d["rel_volume"].max(), config.VOLUME_SPIKE_THRESHOLD * 1.5)
    ticks = [v for v in (0.1, 0.25, 0.5, 1, 2, 3, 5, 10, 20, 50) if lo / 1.3 <= v <= hi * 1.3]
    fig.update_yaxes(type="log", range=[np.log10(lo / 1.15), np.log10(hi * 1.25)], title_text="Volume ÷ usual volume (log scale)",
                     tickvals=ticks, ticktext=[f"{v:g}×" for v in ticks])
    fig.update_xaxes(hoverformat="%d %b %Y")
    fig.update_layout(showlegend=False, hovermode="closest")
    return finish(fig, f"{ticker} traded at {config.VOLUME_SPIKE_THRESHOLD:.0f}× its usual volume on {int(spike.sum())} days",
                  f"Daily volume relative to the previous 50 trading days' median, {_period_text(d['Date'])}. "
                  "Vermillion = unusual activity; hover a point for that day's price move")


def dollar_volume_by_year(market: pd.DataFrame | None = None) -> go.Figure:
    """Q: How much more money changes hands in these stocks today than in 2000?"""
    m = _load("market_daily", market)
    y = m.assign(year=m["Date"].dt.year).groupby("year")["total_dollar_volume"].sum() / 1e12
    y = y[y.index < m["Date"].iloc[-1].year]                     # drop the partial current year
    fig = new_figure(420)
    fig.add_trace(go.Bar(x=y.index, y=y.values, marker=dict(color=style.BLUE, cornerradius=3),
                         hovertemplate="%{x}: $%{y:.1f} trillion<extra></extra>"))
    label(fig, y.index[-1], y.iloc[-1], f"<b>{money(y.iloc[-1])}T</b>", xanchor="center", yanchor="bottom", xshift=0, yshift=4)
    label(fig, y.index[0], y.iloc[0], f"{money(y.iloc[0])}T", xanchor="center", yanchor="bottom", xshift=0, yshift=4)
    fig.update_yaxes(title_text="Value traded ($ trillion)", tickprefix="$")
    return finish(fig, f"Trading in these stocks grew {y.iloc[-1] / y.iloc[0]:.0f}-fold since {y.index[0]}",
                  "Total dollar volume (price × shares traded) of all stocks in the dataset, by calendar year")


# --- Sectors --------------------------------------------------------------------------------------
def sector_box(summary: pd.DataFrame | None = None, metric: str = "cagr", min_years: float = 10) -> go.Figure:
    """Q: Do sectors differ in growth or risk, beyond what chance would produce?"""
    s = _load("stock_summary", summary)
    s = s[s["years"] >= min_years]
    title, fmt = METRIC_LABELS[metric]
    fig = new_figure(480)
    groups = []
    for sec in style.SECTOR_ORDER:
        g = s[s["sector_group"] == sec]
        if g.empty:
            continue
        groups.append(g[metric].dropna())
        fig.add_trace(go.Box(y=g[metric], name=f"{sec}<br>({len(g)})", marker=dict(color=style.SECTOR_COLORS[sec], size=7),
                             line=dict(color=style.SECTOR_COLORS[sec], width=1.5), fillcolor="rgba(0,0,0,0)", boxpoints="all",
                             jitter=0.45, pointpos=0, customdata=np.c_[g["Ticker"], g["company"].map(short_name)],
                             hovertemplate="<b>%{customdata[0]}</b> %{customdata[1]}: %{y:" + fmt + "}<extra></extra>"))
    h, p = stats.kruskal(*groups)
    verdict = "differences are statistically significant" if p < 0.05 else "differences are not statistically significant"
    p_txt = "p < 0.001" if p < 0.001 else f"p = {p:.2f}"
    fig.update_yaxes(title_text=title, tickformat=fmt)
    fig.update_layout(showlegend=False)
    return finish(fig, f"{title} by sector: {verdict}",
                  f"Stocks with at least {min_years:g} years of data (count in brackets). Box = middle half, line = median. "
                  f"Kruskal–Wallis {p_txt}")


def sector_growth(sector_daily: pd.DataFrame | None = None, start=None, end=None, log: bool = True) -> go.Figure:
    """Q: Which sectors' survivors grew fastest over the chosen window?"""
    sd = _window(_load("sector_daily", sector_daily), start, end)
    if sd.empty:
        return _empty("No data in this window")
    fig = new_figure(500)
    ends = []
    for sec in style.SECTOR_ORDER:
        g = sd[sd["sector_group"] == sec]
        if g.empty:
            continue
        v = g["sector_index"] / g["sector_index"].iloc[0]
        fig.add_trace(go.Scatter(x=g["Date"], y=v, name=sec, line=dict(color=style.SECTOR_COLORS[sec], width=1.6),
                                 hovertemplate="$%{y:,.2f}"))
        ends.append((g["Date"].iloc[-1], v.iloc[-1], f"{sec} {money(v.iloc[-1])}", style.SECTOR_COLORS[sec]))
    end_labels(fig, ends, log=log)
    allv = np.concatenate([np.asarray(t.y, float) for t in fig.data])
    if log:
        fig.update_yaxes(type="log", **log_ticks(np.nanmin(allv), np.nanmax(allv)))
    else:
        fig.update_yaxes(tickprefix="$")
    fig.update_yaxes(title_text="Value of $1 (equal-weight within sector)")
    fig.update_xaxes(hoverformat="%d %b %Y", range=[sd["Date"].min(), sd["Date"].max()])
    fig.update_layout(hovermode="x unified", margin=dict(r=210), showlegend=False)
    return finish(fig, f"Growth of $1 by sector, {_period_text(sd['Date'])}",
                  "Equal-weight basket of each sector's surviving stocks. Survivorship inflates every line; compare sectors, not levels")


# --- Market health ------------------------------------------------------------------------------
def market_breadth(market: pd.DataFrame | None = None, start=None, end=None) -> go.Figure:
    """Q: Are most stocks in an uptrend, or only a few?"""
    m = _window(_load("market_daily", market), start, end)
    fig = new_figure(420)
    for e in _bear_episodes(_load("market_daily", market)).itertuples():
        if e.trough_date >= m["Date"].min() and e.peak_date <= m["Date"].max():
            shade(fig, e.peak_date, e.trough_date)
    fig.add_trace(go.Scatter(x=m["Date"], y=m["pct_above_ma200"], name="Stocks above their 200-day average",
                             line=dict(color=style.BLUE, width=1.4), hovertemplate="%{x|%d %b %Y}: %{y:.0%}<extra></extra>"))
    fig.add_hline(y=0.5, line=dict(color=style.INK_MUTED, width=1, dash="dot"))
    m_all_last = _load("market_daily", market)["Date"].max()
    last = m.iloc[-1]
    label(fig, last["Date"], last["pct_above_ma200"], f"<b>{last['pct_above_ma200']:.0%}</b>", xshift=6)
    fig.update_yaxes(tickformat=".0%", range=[0, 1], title_text="Share of stocks in an uptrend")
    fig.update_layout(showlegend=False, margin=dict(r=60))
    when = "On the latest day" if last["Date"] >= m_all_last else f"On {last['Date']:%-d %b %Y}"
    return finish(fig, f"{when}, {last['pct_above_ma200']:.0%} of stocks were above their long-term trend",
                  "Share of stocks trading above their 200-day moving average. Grey bands = QQQ bear markets")


def seasonality(periods: pd.DataFrame | None = None, ticker: str = "QQQ") -> go.Figure:
    """Q: Are some calendar months reliably better or worse (e.g. the 'September effect')?"""
    periods = _load("period_returns", periods)
    p = periods[(periods["Ticker"] == ticker) & (periods["freq"] == "M") & ~periods["incomplete_period"]]
    g = p.groupby("month")["ret"].agg(["mean", "std", "count"])
    ci = 1.96 * g["std"] / np.sqrt(g["count"])
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    fig = new_figure(420)
    fig.add_trace(go.Bar(x=months, y=g["mean"], marker=dict(color=np.where(g["mean"] >= 0, style.GAIN, style.LOSS), cornerradius=3),
                         error_y=dict(type="data", array=ci, color=style.INK_MUTED, thickness=1.2, width=4),
                         customdata=np.c_[ci, g["count"]],
                         hovertemplate="%{x}: average %{y:+.2%} (±%{customdata[0]:.2%}, %{customdata[1]} years)<extra></extra>"))
    fig.add_hline(y=0, line=dict(color=style.INK_MUTED, width=1))
    pv = A.calendar_effects(_load("market_daily", None), periods, series=ticker)["month_kruskal_p"]
    fig.update_yaxes(tickformat=".1%", title_text="Average monthly return")
    fig.update_xaxes(showgrid=False)
    excl = [mo for mo, lo, hi in zip(months, g["mean"] - ci, g["mean"] + ci) if lo > 0 or hi < 0]
    ci_note = ("Every interval crosses zero." if not excl else
               f"Only {', '.join(excl)} exclude{'s' if len(excl) == 1 else ''} zero; with 12 months tested, "
               "one such result is expected by chance.")
    if pv >= 0.05:
        title = f"No calendar month is reliably better or worse (p = {pv:.2f})"
    else:
        title = f"Average returns differ by calendar month (p = {pv:.3f})"
    return finish(fig, title, f"{ticker}: average return by calendar month with 95% confidence intervals, "
                              f"Kruskal–Wallis test across months. {ci_note}")


# --- Registry with representative arguments (for exports, tests and review) -------------------------
EXPLORE_FIGURES = {
    "e01_price_history": lambda: price_history(ticker="AAPL", start="2018-01-01"),
    "e02_growth_comparison": lambda: growth_comparison(tickers=("AAPL", "MSFT", "NVDA", "AMZN")),
    "e03_drawdown_history": lambda: drawdown_history(ticker="NVDA"),
    "e04_rolling_volatility": lambda: rolling_volatility(tickers=("NVDA", "COST")),
    "e05_return_distribution": lambda: return_distribution(ticker="QQQ"),
    "e06_monthly_heatmap": lambda: monthly_returns_heatmap(ticker="QQQ", start_year=2010),
    "e07_risk_return_map": lambda: risk_return_map(highlight=("NVDA", "INTC")),
    "e08_correlation_matrix": lambda: correlation_matrix(start="2023-01-01"),
    "e09_correlation_over_time": lambda: correlation_over_time(),
    "e10_volume_vs_move": lambda: volume_vs_move(),
    "e11_dollar_volume_by_year": lambda: dollar_volume_by_year(),
    "e17_volume_history": lambda: volume_history(ticker="NVDA", start="2022-01-01"),
    "e12_sector_box_cagr": lambda: sector_box(metric="cagr"),
    "e13_sector_box_volatility": lambda: sector_box(metric="ann_volatility"),
    "e14_sector_growth": lambda: sector_growth(),
    "e15_market_breadth": lambda: market_breadth(start="2015-01-01"),
    "e16_seasonality": lambda: seasonality(),
}
