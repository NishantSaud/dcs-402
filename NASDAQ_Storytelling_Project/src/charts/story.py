"""The story charts: one function per beat of *Hindsight Is 20%*.

Each function answers one question (in its docstring), returns a complete
Plotly figure and takes its headline numbers from :func:`src.story.story_numbers`,
so the dashboard, the HTML exports and the slides show identical figures.
Data frames can be passed in (the dashboard does, from its cache); if they are
omitted the processed Parquet files are loaded.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .. import analysis as A, style
from ..data_loader import load_processed
from ..story import story_numbers
from .theme import TEMPLATE_NAME, callout, esc, finish, label, money, new_figure, shade, short_name

MONTHS_SHORT = "%b %Y"


def _load(name: str, df: pd.DataFrame | None) -> pd.DataFrame:
    return load_processed(name) if df is None else df


def _hist_bins(values: pd.Series, names: pd.Series, lo: float, hi: float, step: float) -> pd.DataFrame:
    """Fixed-width bins with the members of each bin (for hover lists)."""
    edges = np.arange(lo, hi + step / 2, step)
    idx = np.clip(np.digitize(values, edges, right=False) - 1, 0, len(edges) - 2)
    rows = []
    for i in range(len(edges) - 1):
        members = names[idx == i].tolist()
        rows.append({"left": edges[i], "right": edges[i + 1], "mid": (edges[i] + edges[i + 1]) / 2,
                     "count": len(members), "members": ", ".join(sorted(members)) or "–"})
    return pd.DataFrame(rows)


def _wrap(text: str, width: int = 60) -> str:
    out, line = [], ""
    for w in text.split(", "):
        if len(line) + len(w) > width:
            out.append(line.rstrip(", "))
            line = ""
        line += w + ", "
    out.append(line.rstrip(", "))
    return "<br>".join(out)


# --- Beat 0 / 1: the hook and the survivors --------------------------------------------
def growth_of_a_dollar(market: pd.DataFrame | None = None) -> go.Figure:
    """Q: What did $1 grow to in today's stocks vs in the index people could actually buy?"""
    m = _load("market_daily", market)
    n = story_numbers()
    surv, qqq = 1 + m["ew_cum_return"], 1 + m["qqq_cum_return"]
    fig = new_figure(520)
    fig.add_trace(go.Scatter(x=m["Date"], y=qqq, name="QQQ (the real NASDAQ-100)", line=dict(color=style.MARKET, width=2),
                             hovertemplate="$%{y:,.2f}"))
    fig.add_trace(go.Scatter(x=m["Date"], y=surv, name="Today's 98 stocks (equal-weight)", line=dict(color=style.SURVIVORS, width=2),
                             hovertemplate="$%{y:,.2f}"))
    trough = m.loc[m["Date"] < "2003-01-01", "qqq_drawdown"].idxmin()
    shade(fig, "2000-03-27", m.loc[trough, "Date"], "Dot-com crash")
    rec = pd.Timestamp(n["survivorship"]["qqq_recovery_date"])
    callout(fig, m.loc[trough, "Date"], np.log10(qqq[trough]),
            f"The real index fell {abs(n['survivorship']['qqq_fall_from_2000_peak']):.0f}%<br>from its 2000 peak", ax=60, ay=40, xanchor="left")
    callout(fig, rec, np.log10(qqq[m["Date"] == rec].iloc[0]),
            f"Back to its 2000 peak only in {rec:%b %Y},<br>{n['survivorship']['qqq_years_to_regain_2000_peak']} years later",
            ax=40, ay=70, xanchor="left")
    end = m["Date"].iloc[-1]
    label(fig, end, np.log10(surv.iloc[-1]), f"{money(surv.iloc[-1])} today's survivors", bold=True)
    label(fig, end, np.log10(qqq.iloc[-1]), f"{money(qqq.iloc[-1])} the real index", bold=True)
    ticks = [0.25, 0.5, 1, 2, 5, 10, 20, 50, 100, 200]
    fig.update_yaxes(type="log", tickvals=ticks, ticktext=[f"${t:g}" for t in ticks], title_text="Value of $1 (log scale)")
    fig.update_xaxes(hoverformat="%d %b %Y", range=[m["Date"].iloc[0] - pd.Timedelta(days=60), end + pd.Timedelta(days=60)])
    fig.update_layout(hovermode="x unified", showlegend=False, margin=dict(r=190))
    h = n["hook"]
    return finish(fig, f"$1 in today's NASDAQ-100 stocks became {money(h['survivors_final_value'])}; "
                       f"in the real index, {money(h['qqq_final_value'])}",
                  f"Growth of $1 invested on 3 Jan 2000, dividends reinvested. Survivors = today's 98 stocks, "
                  f"equal-weight ({h['survivors_cagr']}% a year); QQQ = {h['qqq_cagr']}% a year")


def dotcom_years(periods: pd.DataFrame | None = None) -> go.Figure:
    """Q: How could today's stocks rise while the index crashed? (They are the ones that survived.)"""
    yr = story_numbers()["survivorship"]["yearly_2000_2002"]
    years = [str(y) for y in yr]
    fig = new_figure(440)
    for key, name, color in [("survivors", "Today's survivors (equal-weight)", style.SURVIVORS),
                             ("qqq", "QQQ (the real NASDAQ-100)", style.MARKET)]:
        vals = [yr[y][key] for y in yr]
        fig.add_trace(go.Bar(x=years, y=vals, name=name, marker=dict(color=color, cornerradius=4),
                             text=[esc(f"{v:+.0f}%") for v in vals], textposition="outside", cliponaxis=False,
                             textfont=dict(color=style.INK, size=13), hovertemplate="%{x}: %{y:+.1f}%<extra>" + name + "</extra>"))
    fig.update_yaxes(title_text="Calendar-year return (%)", zeroline=True, zerolinecolor=style.INK_MUTED, zerolinewidth=1,
                     range=[-50, 35], ticksuffix="%")
    fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08)
    return finish(fig, "While the real index crashed, today's survivors were rising",
                  "Calendar-year return, 2000–2002. The companies that collapsed in the dot-com bust are not in the dataset")


def survivorship_gap(market: pd.DataFrame | None = None) -> go.Figure:
    """Q: Does the gap behave like survivorship bias, i.e. shrink as we look back less far?"""
    g = A.survivorship_gap_by_start(_load("market_daily", market))
    years = g["start"].dt.year.astype(str)
    colors = [style.HIGHLIGHT] + [style.CONTEXT] * (len(g) - 1)
    fig = new_figure(440)
    fig.add_trace(go.Bar(x=years, y=g["gap_pp"], marker=dict(color=colors, cornerradius=4),
                         text=[f"+{v:.1f} pp" for v in g["gap_pp"]], textposition="outside", cliponaxis=False,
                         textfont=dict(color=style.INK, size=13),
                         customdata=np.c_[g["survivor_cagr"] * 100, g["qqq_cagr"] * 100],
                         hovertemplate="From %{x}: survivors %{customdata[0]:.1f}%/yr vs QQQ %{customdata[1]:.1f}%/yr"
                                       "<br>Gap %{y:.1f} percentage points<extra></extra>"))
    fig.update_yaxes(title_text="Survivors' yearly growth minus QQQ's (pp)", range=[0, g["gap_pp"].max() * 1.2])
    fig.update_xaxes(title_text="Comparison starts in", type="category")
    return finish(fig, "The further back you look, the bigger the illusion",
                  "Extra yearly growth of today's survivors over QQQ, from each start year to Feb 2026 "
                  "(percentage points). Fewer companies have had time to disappear from a shorter window")


# --- Beat 2: winners are rare --------------------------------------------------------------
def wealth_concentration(stock: pd.DataFrame | None = None, cohort_start: str = "2000-01-03",
                         summary: pd.DataFrame | None = None) -> go.Figure:
    """Q: If you had put $1 in every stock, how much of the final money came from a few winners?"""
    stock = _load("stock_daily", stock)
    s = _load("stock_summary", summary).set_index("Ticker")
    mult = A.cohort_multiples(stock, cohort_start)
    share = mult.cumsum() / mult.sum()
    k = np.arange(1, len(mult) + 1)
    n, top = len(mult), 5
    half = int((share < 0.5).sum() + 1)
    fig = new_figure(500)
    fig.add_trace(go.Scatter(x=[0, n], y=[0, 1], mode="lines", line=dict(color=style.CONTEXT, width=1.5, dash="dash"),
                             hoverinfo="skip", name="If every stock had grown equally"))
    fig.add_trace(go.Scatter(x=np.r_[0, k], y=np.r_[0, share.values], mode="lines", line=dict(color=style.INK_MUTED, width=1.5),
                             hoverinfo="skip", showlegend=False))
    is_top = k <= top
    custom = np.c_[mult.index, s.reindex(mult.index)["company"].fillna(""), mult.values]
    for mask, color, name in [(is_top, style.HIGHLIGHT, f"Top {top} stocks"), (~is_top, style.CONTEXT, "Other stocks")]:
        fig.add_trace(go.Scatter(x=k[mask], y=share.values[mask], mode="markers", name=name,
                                 marker=dict(color=color, size=9, line=dict(color=style.SURFACE, width=1.5)),
                                 customdata=custom[mask],
                                 hovertemplate="#%{x}: <b>%{customdata[0]}</b> %{customdata[1]}<br>"
                                               "$1 became $%{customdata[2]:,.0f}<br>"
                                               "Top %{x} together: %{y:.0%} of all the money<extra></extra>"))
    callout(fig, top, share.iloc[top - 1],
            f"<b>The top {top}: {share.iloc[top - 1]:.0%} of all the money</b><br>{', '.join(mult.index[:top])}",
            ax=110, ay=75, xanchor="left")
    callout(fig, half, share.iloc[half - 1], f"{half} stocks made more than half", ax=95, ay=150, xanchor="left")
    label(fig, n * 0.62, 0.62, "If every stock had<br>grown equally", xanchor="left", xshift=10, yshift=-14)
    fig.update_yaxes(title_text="Share of the final value", tickformat=".0%", range=[0, 1.04])
    fig.update_xaxes(title_text=f"Number of stocks, ranked from biggest gain ({n} in total)", range=[0, n + 1], showgrid=False)
    fig.update_layout(showlegend=False, hovermode="closest")
    yr = pd.Timestamp(cohort_start).year
    return finish(fig, f"{top} of {n} stocks created {share.iloc[top - 1]:.0%} of the wealth",
                  f"$1 put in each of the {n} stocks listed in Jan {yr}: cumulative share of the final value, "
                  f"stocks ranked from biggest gain. Median stock: {mult.median():.0f}×; average: {mult.mean():.0f}×")


# --- Beat 3: the price of winning -------------------------------------------------------------
def underwater(stock: pd.DataFrame | None = None, tickers=("NVDA", "AMZN", "AAPL"),
               summary: pd.DataFrame | None = None) -> go.Figure:
    """Q: What did holding a future winner actually feel like?"""
    stock = _load("stock_daily", stock)
    s = _load("stock_summary", summary).set_index("Ticker")
    fig = make_subplots(rows=len(tickers), cols=1, shared_xaxes=True, vertical_spacing=0.06)
    fig.update_layout(template=TEMPLATE_NAME, height=170 * len(tickers) + 160)
    for i, t in enumerate(tickers, start=1):
        d = stock.loc[stock["Ticker"] == t, ["Date", "drawdown"]]
        fig.add_trace(go.Scatter(x=d["Date"], y=d["drawdown"], fill="tozeroy", mode="lines", name=t,
                                 line=dict(color=style.HIGHLIGHT, width=1.2), fillcolor="rgba(213,94,0,0.22)",
                                 hovertemplate=f"<b>{t}</b> %{{x|%d %b %Y}}<br>%{{y:.0%}} below its previous high<extra></extra>"),
                      row=i, col=1)
        r = s.loc[t]
        trough = d.loc[d["drawdown"].idxmin()]
        fig.add_trace(go.Scatter(x=[trough["Date"]], y=[trough["drawdown"]], mode="markers", showlegend=False, hoverinfo="skip",
                                 marker=dict(color=style.HIGHLIGHT, size=9, line=dict(color=style.SURFACE, width=1.5))),
                      row=i, col=1)
        label(fig, trough["Date"], trough["drawdown"], f"<b>{trough['drawdown']:.0%}</b> ({trough['Date']:%b %Y})",
              xshift=10, row=i, col=1)
        fig.add_annotation(text=esc(f"<b>{short_name(r['company'])}</b> ({t}) · $1 became {money(r['total_multiple'])} overall"),
                           xref="x domain", yref="y domain", x=0.995, y=0.04, xanchor="right", yanchor="bottom", showarrow=False,
                           font=dict(color=style.INK, size=13), bgcolor="rgba(255,255,255,0.8)", row=i, col=1)
        fig.update_yaxes(range=[-1.02, 0.02], tickvals=[0, -0.5, -1], tickformat=".0%", row=i, col=1)
    fig.update_yaxes(title_text="Below previous high", row=(len(tickers) + 1) // 2, col=1)
    fig.update_layout(showlegend=False, hovermode="closest")
    return finish(fig, "Every big winner nearly died first",
                  "How far each stock sat below its own previous all-time high, 2000–2026. "
                  "Shaded depth = the loss an investor was sitting on")


def worst_falls(summary: pd.DataFrame | None = None) -> go.Figure:
    """Q: Were deep crashes rare exceptions, or the normal experience?"""
    s = _load("stock_summary", summary)
    n = story_numbers()["price_of_winning"]
    b = _hist_bins(s["max_drawdown"] * 100, s["Ticker"], -100, -20, 5)
    colors = [style.HIGHLIGHT if r < -80 + 1e-9 else style.CONTEXT for r in b["right"]]
    fig = new_figure(440)
    fig.add_trace(go.Bar(x=b["mid"], y=b["count"], width=4.6, marker=dict(color=colors, cornerradius=3),
                         customdata=np.c_[b["left"], b["right"], [_wrap(m) for m in b["members"]]],
                         hovertemplate="Worst fall %{customdata[0]:.0f}% to %{customdata[1]:.0f}%: <b>%{y} stocks</b>"
                                       "<br>%{customdata[2]}<extra></extra>"))
    med = n["median_max_drawdown"]
    fig.add_vline(x=med, line=dict(color=style.INK, width=1.5, dash="dot"))
    label(fig, med, b["count"].max() * 1.08, f"Typical stock: <b>{med:.0f}%</b>", xanchor="left")
    label(fig, -99, b["count"].max() * 1.08, f"<b>{n['n_fell_80']} of 98</b> lost more than 80%", xanchor="left", xshift=0)
    fig.update_xaxes(title_text="Worst fall from a previous high (%)", ticksuffix="%", range=[-101, -19], dtick=10)
    fig.update_yaxes(title_text="Number of stocks", range=[0, b["count"].max() * 1.2])
    return finish(fig, f"{n['n_fell_80']} of 98 stocks lost more than 80% at some point",
                  "Each stock's worst fall from a previous high (maximum drawdown), 2000–2026. Hover a bar to see its stocks")


def long_road_back(stock: pd.DataFrame | None = None, market: pd.DataFrame | None = None, n_slowest: int = 10) -> go.Figure:
    """Q: After the dot-com crash, how long did investors wait just to break even?"""
    dc = A.dotcom_recovery(_load("stock_daily", stock), _load("market_daily", market))
    dc = dc.dropna(subset=["years_to_recover"]).sort_values("years_to_recover", ascending=False)
    show = pd.concat([dc[dc["Ticker"] != "QQQ"].head(n_slowest), dc[dc["Ticker"] == "QQQ"]]).sort_values("years_to_recover")
    colors = [style.MARKET if t == "QQQ" else style.SURVIVORS for t in show["Ticker"]]
    co = _load("stock_summary", None).set_index("Ticker")["company"]
    names = [("<b>QQQ (the index)</b>" if t == "QQQ" else f"{short_name(co.get(t, t))} ({t})") for t in show["Ticker"]]
    fig = new_figure(500)
    fig.add_trace(go.Bar(y=names, x=show["years_to_recover"], orientation="h", marker=dict(color=colors, cornerradius=4),
                         text=[f"{y:.1f} yrs · fell {abs(f):.0%}" for y, f in zip(show["years_to_recover"], show["fall_from_2000_peak"])],
                         textposition="outside", cliponaxis=False, textfont=dict(color=style.INK, size=12),
                         customdata=np.c_[show["peak_2000_date"].dt.strftime("%b %Y"), show["recovery_date"].dt.strftime("%b %Y")],
                         hovertemplate="%{y}: peak %{customdata[0]}, back to it in %{customdata[1]}<extra></extra>"))
    fig.update_xaxes(title_text="Years to regain the 2000 peak", range=[0, show["years_to_recover"].max() * 1.32], showgrid=True)
    fig.update_yaxes(showgrid=False)
    fig.update_layout(bargap=0.3)
    med = dc.loc[dc["Ticker"] != "QQQ", "years_to_recover"].median()
    return finish(fig, "Some giants needed two decades just to get back to even",
                  f"Years to regain the 2000 price peak: the {n_slowest} slowest stocks listed in 2000, and QQQ "
                  f"(median stock: {med:.1f} years)")


# --- Beat 4: no place to hide -------------------------------------------------------------------
def crash_correlation(stock: pd.DataFrame | None = None, market: pd.DataFrame | None = None) -> go.Figure:
    """Q: When the market crashes, do stocks still move independently, or fall together?"""
    stock, market = _load("stock_daily", stock), _load("market_daily", market)
    ep = A.bear_markets(market.set_index("Date")["qqq_adj_close"])
    ec = A.episode_correlation(stock, ep).sort_values("peak_date", ascending=False).reset_index(drop=True)
    t = A.episode_correlation_tests(ec)
    names = {"2008-06": "Financial crisis", "2007-10": "Financial crisis", "2020-02": "COVID crash"}
    ec["label"] = [f"{d:%b %Y}" + (f" · {names[f'{d:%Y-%m}']}" if f"{d:%Y-%m}" in names else "") for d in ec["peak_date"]]
    recent = ec["peak_date"] >= "2003-01-01"
    fig = new_figure(560)
    for i, r in ec.iterrows():
        fig.add_trace(go.Scatter(x=[r["corr_before"], r["corr_during"]], y=[r["label"]] * 2, mode="lines",
                                 line=dict(color=style.CONTEXT, width=3), hoverinfo="skip", showlegend=False))
    for mask, era in [(recent, "since 2003"), (~recent, "2000–2002")]:
        e = ec[mask]
        cd = np.c_[e["peak_date"].dt.strftime("%d %b %Y"), e["trough_date"].dt.strftime("%d %b %Y"), e["change"]]
        fig.add_trace(go.Scatter(x=e["corr_before"], y=e["label"], mode="markers", name="Before the fall",
                                 legendgroup="before", showlegend=bool(mask is recent),
                                 marker=dict(color=style.INK_MUTED if mask is recent else style.CONTEXT, size=11,
                                             line=dict(color=style.SURFACE, width=1.5)),
                                 customdata=cd, hovertemplate="%{y}<br>Before: %{x:.2f}<extra></extra>"))
        fig.add_trace(go.Scatter(x=e["corr_during"], y=e["label"], mode="markers", name="During the fall",
                                 legendgroup="during", showlegend=bool(mask is recent),
                                 marker=dict(color=style.HIGHLIGHT if mask is recent else style.CONTEXT, size=11,
                                             symbol="circle", line=dict(color=style.SURFACE, width=1.5)),
                                 customdata=cd, hovertemplate="%{y} (peak %{customdata[0]} → trough %{customdata[1]})"
                                                              "<br>During: %{x:.2f} (change %{customdata[2]:+.2f})<extra></extra>"))
    k_recent = int(recent.sum())
    fig.add_hline(y=k_recent - 0.5, line=dict(color=style.CONTEXT, width=1))
    s3, a = t["since_2003"], t["before_2003"]
    label(fig, 1.0, ec["label"].iloc[0], f"<b>Since 2003: stocks moved more<br>together in {s3['rose']} of {s3['n']} bear markets</b>",
          xanchor="right", yanchor="top", xshift=0, xref="paper", yshift=10)
    label(fig, 1.0, ec["label"].iloc[k_recent], f"Dot-com bust, 2000–2002:<br>no consistent change ({a['rose']} of {a['n']})",
          xanchor="right", yanchor="top", xshift=0, xref="paper", yshift=10)
    fig.update_yaxes(autorange="reversed", showgrid=False, categoryorder="array", categoryarray=list(ec["label"]))
    fig.update_xaxes(title_text="Average correlation between stocks' daily moves (0 = independent, 1 = lockstep)",
                     range=[0, 0.85], showgrid=True, gridcolor=style.GRID)
    c = story_numbers()["crash_correlation"]
    return finish(fig, "In a crash, there is no place to hide",
                  f"Average pairwise correlation of daily returns during each QQQ bear market vs the same number of days "
                  f"just before it. COVID: {c['covid_before']} → {c['covid_during']}. Sign test since 2003: p = {s3['sign_test_p']:.3f}")


# --- Twist: it is happening now ------------------------------------------------------------------
def distance_from_peak(summary: pd.DataFrame | None = None, market: pd.DataFrame | None = None) -> go.Figure:
    """Q: Is today's index high shared by most of its stocks?"""
    s = _load("stock_summary", summary)
    m = _load("market_daily", market)
    nm = story_numbers()["narrow_market"]
    b = _hist_bins(s["current_drawdown"] * 100, s["Ticker"], -95, 0, 5)
    colors = [style.HIGHLIGHT if r <= -20 + 1e-9 else style.CONTEXT for r in b["right"]]
    fig = new_figure(440)
    fig.add_trace(go.Bar(x=b["mid"], y=b["count"], width=4.6, marker=dict(color=colors, cornerradius=3),
                         customdata=np.c_[b["left"], b["right"], [_wrap(x) for x in b["members"]]],
                         hovertemplate="%{customdata[0]:.0f}% to %{customdata[1]:.0f}% below the peak: <b>%{y} stocks</b>"
                                       "<br>%{customdata[2]}<extra></extra>"))
    q = m["qqq_drawdown"].iloc[-1] * 100
    fig.add_vline(x=q, line=dict(color=style.MARKET, width=2))
    top = b["count"].max()
    label(fig, q, top * 1.12, f"<b>QQQ: {abs(q):.0f}%</b> below its record", xanchor="right", xshift=-6)
    label(fig, -94, top * 1.12, f"<b>{nm['n_stocks_20_below_peak']} of 98 stocks</b> are 20%+ below their own peak",
          xanchor="left", xshift=0)
    fig.update_xaxes(title_text="Distance below each stock's all-time high (%)", ticksuffix="%", range=[-96, 1], dtick=10)
    fig.update_yaxes(title_text="Number of stocks", range=[0, top * 1.25])
    return finish(fig, f"The index is near its record, yet {nm['n_stocks_20_below_peak']} of 98 stocks are far below theirs",
                  f"How far each stock and QQQ sat below their all-time highs on {pd.Timestamp(nm['as_of']):%d %b %Y}. "
                  "Hover a bar to see its stocks")


def index_vs_typical_stock(periods: pd.DataFrame | None = None) -> go.Figure:
    """Q: Did the typical stock share the index's recent gains?"""
    r = A.equal_weight_vs_qqq_recent(_load("period_returns", periods))
    years = r.index.astype(str)
    fig = new_figure(440)
    for col, name, color in [("qqq", "QQQ (the index)", style.MARKET), ("median_stock", "The typical (median) stock", style.SURVIVORS)]:
        fig.add_trace(go.Bar(x=years, y=r[col] * 100, name=name, marker=dict(color=color, cornerradius=4),
                             text=[f"{v:+.0%}" for v in r[col]], textposition="outside", cliponaxis=False,
                             textfont=dict(color=style.INK, size=13),
                             hovertemplate="%{x}: %{y:+.1f}%<extra>" + name + "</extra>"))
    fig.update_yaxes(title_text="Calendar-year return (%)", ticksuffix="%", range=[0, r[["qqq", "median_stock"]].max().max() * 118])
    fig.update_xaxes(tickvals=list(years), ticktext=[f"<b>{y}</b><br>{sh:.0%} of stocks beat the index"
                                                     for y, sh in zip(years, r["share_beating_qqq"])])
    fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08, margin=dict(b=115))
    b24 = r.loc[2024]
    return finish(fig, "Recently, the index has run far ahead of its typical stock",
                  f"Calendar-year return of QQQ vs the median stock in the dataset. 2024: {b24['qqq']:+.0%} vs {b24['median_stock']:+.0%}. "
                  "QQQ weights companies by size, so a few giants drive it", source_shift=-62)


# --- Registry: name -> (function, slide number, beat) --------------------------------------------
STORY_FIGURES = {
    "s01_growth_of_a_dollar": (growth_of_a_dollar, 4, "Survivors"),
    "s02_dotcom_years": (dotcom_years, 4, "Survivors"),
    "s03_survivorship_gap": (survivorship_gap, None, "Survivors (robustness)"),
    "s04_wealth_concentration": (wealth_concentration, 5, "Rare winners"),
    "s05_underwater": (underwater, 6, "Price of winning"),
    "s06_worst_falls": (worst_falls, 6, "Price of winning"),
    "s07_long_road_back": (long_road_back, None, "Price of winning"),
    "s08_crash_correlation": (crash_correlation, 7, "No place to hide"),
    "s09_distance_from_peak": (distance_from_peak, 8, "Narrow market now"),
    "s10_index_vs_typical_stock": (index_vs_typical_stock, 8, "Narrow market now"),
}
