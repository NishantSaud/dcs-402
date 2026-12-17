"""All dashboard interactivity.

Cross-filtering
---------------
* clicking a stock on the risk-return map, or a row in the screener table, makes it the focus stock;
* "Explore ..." buttons in the story jump to the matching analysis tab;
* clicking a stock on the wealth-concentration curve adds it to the story's "underwater" chart;
* the focus stock is ringed on the risk-return map; the period presets and date picker stay in sync.

Every chart callback goes through ``data.render``, so a failure shows a message in
that card instead of breaking the page.
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
from dash import ALL, MATCH, Input, Output, State, ctx, dcc, no_update
from dash.exceptions import PreventUpdate

from src.charts.theme import money
from src.story import _to_builtin

from . import data as D
from . import layout as L
from .components import cid, figure_rows, table_grid


# --- helpers ----------------------------------------------------------------------------------------
def chart_out(name: str, allow_duplicate: bool = False) -> list[Output]:
    kw = {"allow_duplicate": True} if allow_duplicate else {}
    return [Output(cid("chart", name), "figure", **kw), Output(cid("chart-title", name), "children", **kw),
            Output(cid("chart-sub", name), "children", **kw), Output(cid("chart", name), "style", **kw)]


def unpack(p) -> tuple:
    fig, title, sub, height = p
    return fig, title, sub, {"height": f"{height}px"}


def window(start, end) -> tuple[str, str]:
    """Validated date window as ISO strings (hashable, so figures can be cached)."""
    s = pd.Timestamp(start) if start else D.FIRST_DATE
    e = pd.Timestamp(end) if end else D.LAST_DATE
    s, e = max(s, D.FIRST_DATE), min(e, D.LAST_DATE)
    if s > e:
        s, e = e, s
    return s.date().isoformat(), e.date().isoformat()


def colors_tuple(color_map: dict | None, tickers) -> tuple:
    cm = D.assign_colors(list(tickers), color_map)
    return tuple(sorted(cm.items()))


def _pct(v, fmt="{:+.1%}") -> str:
    return "–" if v is None or (isinstance(v, float) and math.isnan(v)) else fmt.format(v).replace("-", "−")


def _growth(total) -> str:
    """+27% for modest changes, '$1 → $2,090' once money has more than doubled (percentages get unreadable)."""
    if total is None or math.isnan(total):
        return "–"
    if total >= 1:
        return f"$1 → {money(1 + total)}"                            # same 3-significant-figure rounding as the story
    return _pct(total, "{:+.0%}")


# --- registration -----------------------------------------------------------------------------------
def register(app) -> None:  # noqa: C901 - one place for all callbacks keeps the wiring readable

    # Tabs: render only the active tab (graphs drawn while hidden get the wrong size)
    @app.callback(Output("tab-content", "children"), Output("filter-wrap", "style"), Input("tabs", "active_tab"))
    def show_tab(tab):
        builders = {"story": L.story_tab, "performance": L.performance_tab, "risk": L.risk_tab,
                    "volume": L.volume_tab, "compare": L.compare_tab, "data": L.data_tab}
        style = {"display": "block"} if tab in L.FILTER_TABS else {"display": "none"}
        return builders.get(tab, L.story_tab)(), style

    # Period presets <-> date picker (one callback, so the two can update each other without a loop)
    @app.callback(Output("period", "value"), Output("dates", "start_date"), Output("dates", "end_date"),
                  Input("period", "value"), Input("dates", "start_date"), Input("dates", "end_date"),
                  prevent_initial_call=True)
    def sync_period(period, start, end):
        if ctx.triggered_id == "period":
            if period not in D.PERIODS_PRESETS:
                raise PreventUpdate
            _, s, e = D.PERIODS_PRESETS[period]
            return no_update, s.date().isoformat(), e.date().isoformat()
        s, e = window(start, end)
        for key, (_, ps, pe) in D.PERIODS_PRESETS.items():
            if ps.date().isoformat() == s and pe.date().isoformat() == e:
                return key, no_update, no_update
        return "custom", no_update, no_update

    # At most five comparison stocks; stable colour per stock
    @app.callback(Output("compare", "value"), Input("compare", "value"), prevent_initial_call=True)
    def limit_compare(values):
        if values and len(values) > D.MAX_SERIES - 1:
            return values[-(D.MAX_SERIES - 1):]
        raise PreventUpdate

    @app.callback(Output("color-map", "data"), Input("focus", "value"), Input("compare", "value"), State("color-map", "data"))
    def update_colors(focus, compare, previous):
        return D.assign_colors(D.series_list(focus, compare), previous)

    # --- Cross-filtering: what sets the focus stock ---------------------------------------------------
    @app.callback(Output("tabs", "active_tab", allow_duplicate=True), Output("focus", "value", allow_duplicate=True),
                  Input({"type": "goto", "tab": ALL, "ticker": ALL, "beat": ALL}, "n_clicks"), prevent_initial_call=True)
    def goto(clicks):
        if not ctx.triggered_id or not any(clicks):
            raise PreventUpdate
        return ctx.triggered_id["tab"], ctx.triggered_id["ticker"]

    @app.callback(Output("focus", "value", allow_duplicate=True), Input(cid("chart", "risk_return"), "clickData"),
                  prevent_initial_call=True)
    def focus_from_map(click):
        try:
            t = click["points"][0]["customdata"][0]
        except (TypeError, KeyError, IndexError):
            raise PreventUpdate
        if t not in D.BY_TICKER:
            raise PreventUpdate
        return t

    @app.callback(Output("focus", "value", allow_duplicate=True), Input("screener", "selectedRows"), prevent_initial_call=True)
    def focus_from_table(rows):
        if not rows:
            raise PreventUpdate
        return rows[0]["Ticker"]

    # --- Story interactions --------------------------------------------------------------------------
    @app.callback(*chart_out("s04_wealth_concentration"), Input("story-cohort", "value"), prevent_initial_call=True)
    def story_cohort(cohort):
        return unpack(D.render(D.wealth, cohort or "2000-01-03"))

    @app.callback(Output("story-underwater-pick", "value", allow_duplicate=True),
                  Input(cid("chart", "s04_wealth_concentration"), "clickData"), State("story-underwater-pick", "value"),
                  prevent_initial_call=True)
    def wealth_click(click, current):
        try:
            t = click["points"][0]["customdata"][0]
        except (TypeError, KeyError, IndexError):
            raise PreventUpdate
        return [*(x for x in (current or []) if x != t), t][-3:]          # newest pick last, keep three

    @app.callback(*chart_out("s05_underwater"), Output("story-underwater-pick", "value"),
                  Input("story-underwater-pick", "value"), prevent_initial_call=True)
    def story_underwater(picked):
        picked = [t for t in (picked or []) if t in D.BY_TICKER]
        trimmed = picked[-3:] if picked else ["NVDA"]
        out = unpack(D.render(D.underwater, tuple(trimmed)))
        return (*out, trimmed if trimmed != (picked or None) else no_update)

    # --- Performance ----------------------------------------------------------------------------------
    @app.callback(*chart_out("price"), Input("focus", "value"), Input("dates", "start_date"), Input("dates", "end_date"),
                  Input("price-mas", "value"), Input("price-log", "value"))
    def price(focus, start, end, mas, log_scale):
        s, e = window(start, end)
        return unpack(D.render(D.price, focus, s, e, tuple(sorted(mas or [])), bool(log_scale)))

    @app.callback(*chart_out("growth"), Input("focus", "value"), Input("compare", "value"), Input("dates", "start_date"),
                  Input("dates", "end_date"), Input("growth-log", "value"), Input("color-map", "data"))
    def growth(focus, compare, start, end, log_scale, cmap):
        s, e = window(start, end)
        tickers = tuple(D.series_list(focus, compare))
        return unpack(D.render(D.growth, tickers, s, e, colors_tuple(cmap, tickers), bool(log_scale)))

    @app.callback(*chart_out("heatmap"), Input("focus", "value"), Input("dates", "start_date"), Input("dates", "end_date"))
    def heatmap(focus, start, end):
        return unpack(D.render(D.heatmap, focus, *window(start, end)))

    kpi_outputs = [Output("kpi-window", "children")]
    for k, _, _ in L.KPI_DEFS:
        kpi_outputs += [Output(f"{k}-value", "children"), Output(f"{k}-compare", "children")]

    @app.callback(*kpi_outputs, Input("focus", "value"), Input("dates", "start_date"), Input("dates", "end_date"))
    def kpis(focus, start, end):
        s, e = window(start, end)
        try:
            k = D.kpis(focus, s, e)
        except Exception:                                            # noqa: BLE001
            D.log.exception("kpis failed")
            k = None
        if not k:
            return [f"{focus}: no data in this period"] + ["–", ""] * len(L.KPI_DEFS)
        share = k["valid_return_share"]
        if share > 0.99:
            note = ""
        elif share < 0.05:
            note = (" Its adjusted price was below $1 throughout, where cent rounding makes daily returns unreliable, "
                    "so volatility, Sharpe and best/worst day are not shown.")
        else:
            note = f" Volatility, Sharpe and best/worst day use the {share:.0%} of days when the price was at least $1."
        head = (f"{focus} · {D.COMPANY.get(focus, '')} · {k['start']:%-d %b %Y} – {k['end']:%-d %b %Y} "
                f"({k['years']:.1f} years). Compared with QQQ over the same days.{note}")
        short = k["years"] < 1
        no_daily = "Price below $1 (see note)"
        return [
            head,
            _growth(k["total_return"]), f"QQQ: {_growth(k['qqq_total_return'])}",
            "–" if short else _pct(k["cagr"], "{:.1%}"), "Needs a period of 1 year+" if short else f"QQQ: {_pct(k['qqq_cagr'], '{:.1%}')}",
            _pct(k["max_drawdown"], "{:.0%}"), f"QQQ: {_pct(k['qqq_max_drawdown'], '{:.0%}')}",
            _pct(k["ann_volatility"], "{:.0%}"),
            no_daily if math.isnan(k["ann_volatility"]) else f"QQQ: {_pct(k['qqq_ann_volatility'], '{:.0%}')}",
            _pct(k["sharpe_rf0"], "{:.2f}"),
            no_daily if math.isnan(k["sharpe_rf0"]) else f"QQQ: {_pct(k['qqq_sharpe_rf0'], '{:.2f}')}",
            f"{_pct(k['best_day'], '{:+.0%}')} / {_pct(k['worst_day'], '{:+.0%}')}",
            (f"{k['best_day_date']:%-d %b %Y} / {k['worst_day_date']:%-d %b %Y}" if k["best_day_date"] is not None
             else no_daily),
        ]

    # --- Risk -----------------------------------------------------------------------------------------
    @app.callback(*chart_out("drawdown"), Input("focus", "value"), Input("dates", "start_date"), Input("dates", "end_date"))
    def drawdown(focus, start, end):
        return unpack(D.render(D.drawdown, focus, *window(start, end)))

    @app.callback(*chart_out("volatility"), Input("focus", "value"), Input("compare", "value"), Input("dates", "start_date"),
                  Input("dates", "end_date"), Input("vol-window", "value"), Input("color-map", "data"))
    def volatility(focus, compare, start, end, win, cmap):
        tickers = tuple(D.series_list(focus, compare))
        return unpack(D.render(D.volatility, tickers, *window(start, end), win or "vol_63d", colors_tuple(cmap, tickers)))

    @app.callback(*chart_out("distribution"), Input("focus", "value"), Input("dates", "start_date"), Input("dates", "end_date"),
                  Input("dist-series", "value"))
    def distribution(focus, start, end, series):
        return unpack(D.render(D.distribution, "QQQ" if series == "QQQ" else focus, *window(start, end)))

    @app.callback(*chart_out("corr_matrix"), Input("focus", "value"), Input("compare", "value"), Input("dates", "start_date"),
                  Input("dates", "end_date"))
    def corr_matrix(focus, compare, start, end):
        return unpack(D.render(D.corr_matrix, tuple(D.series_list(focus, compare)), *window(start, end)))

    # --- Volume ---------------------------------------------------------------------------------------
    @app.callback(*chart_out("volume"), Output("spikes-grid", "rowData"), Output("spikes-title", "children"),
                  Input("focus", "value"), Input("dates", "start_date"), Input("dates", "end_date"))
    def volume(focus, start, end):
        s, e = window(start, end)
        out = unpack(D.render(D.volume, focus, s, e))
        try:
            rows = D.spikes(focus, s, e).replace({np.nan: None}).to_dict("records")
        except Exception:                                            # noqa: BLE001
            D.log.exception("spikes failed")
            rows = []
        return (*out, rows, f"{focus}'s {len(rows)} busiest trading days in this period")

    # --- Compare & sectors -------------------------------------------------------------------------------
    @app.callback(*chart_out("risk_return"), Input("rr-years", "value"), Input("rr-sectors", "value"),
                  Input("focus", "value"), Input("compare", "value"))
    def risk_return(min_years, sectors, focus, compare):
        return unpack(D.render(D.risk_return, float(min_years or 10), tuple(sectors or ()),
                               tuple(D.series_list(focus, compare))))

    @app.callback(*chart_out("sector_box"), Input("box-metric", "value"))
    def sector_box(metric):
        return unpack(D.render(D.sector_box, metric or "cagr", 10.0))

    @app.callback(*chart_out("sector_growth"), Input("dates", "start_date"), Input("dates", "end_date"), Input("sector-log", "value"))
    def sector_growth(start, end, log_scale):
        return unpack(D.render(D.sector_growth, *window(start, end), bool(log_scale)))

    @app.callback(*chart_out("breadth"), Input("dates", "start_date"), Input("dates", "end_date"))
    def breadth(start, end):
        return unpack(D.render(D.breadth, *window(start, end)))

    @app.callback(*chart_out("seasonality"), Input("season-series", "value"), Input("focus", "value"))
    def seasonality(series, focus):
        return unpack(D.render(D.seasonality, focus if series == "focus" else (series or "QQQ")))

    # --- Table view for every chart (pattern-matching) -----------------------------------------------------
    @app.callback(Output(cid("table-modal", MATCH), "is_open"), Output(cid("table-body", MATCH), "children"),
                  Input(cid("table-btn", MATCH), "n_clicks"), State(cid("chart", MATCH), "figure"), prevent_initial_call=True)
    def open_table(n, fig):
        if not n:
            raise PreventUpdate
        return True, table_grid(ctx.triggered_id["chart"], figure_rows(fig))

    @app.callback(Output(cid("table-grid", MATCH), "exportDataAsCsv"), Input(cid("table-csv", MATCH), "n_clicks"),
                  prevent_initial_call=True)
    def table_csv(n):
        return bool(n)

    # --- Downloads ------------------------------------------------------------------------------------
    @app.callback(Output("download", "data", allow_duplicate=True), Input("dl-stock", "n_clicks"), State("focus", "value"),
                  State("dates", "start_date"), State("dates", "end_date"), prevent_initial_call=True)
    def download_stock(n, focus, start, end):
        if not n:
            raise PreventUpdate
        s, e = window(start, end)
        d = D.BY_TICKER[focus]
        d = d[(d["Date"] >= s) & (d["Date"] <= e)]
        cols = ["Date", "Ticker", "Open", "High", "Low", "Close", "Adj Close", "Volume", "ret", "ret_valid", "drawdown",
                "ma_50", "ma_200", "vol_63d", "rel_volume"]
        return dcc.send_data_frame(d[cols].to_csv, f"{focus}_{s}_{e}.csv", index=False)

    @app.callback(Output("download", "data", allow_duplicate=True), Input("dl-story", "n_clicks"), prevent_initial_call=True)
    def download_story(n):
        if not n:
            raise PreventUpdate
        return dcc.send_string(json.dumps(_to_builtin(D.N), indent=2), "story_numbers.json")

    @app.callback(Output("download", "data", allow_duplicate=True), Input("dl-summary", "n_clicks"), prevent_initial_call=True)
    def download_summary(n):
        if not n:
            raise PreventUpdate
        return dcc.send_data_frame(D.SUMMARY.to_csv, "nasdaq100_stock_summary.csv", index=False)

    @app.callback(Output("screener", "exportDataAsCsv"), Input("screener-csv", "n_clicks"), prevent_initial_call=True)
    def screener_csv(n):
        return bool(n)
