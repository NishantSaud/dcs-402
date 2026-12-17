"""Page layout. The Story tab tells *Hindsight Is 20%* beat by beat; the other tabs let
the audience test each beat on any stock and period.

Every number in the Story text comes from ``story_numbers()``, the same source
the notebooks and slides use.
"""
from __future__ import annotations

import dash_ag_grid as dag
import dash_bootstrap_components as dbc
from dash import dcc, html

from src import config, style
from src.charts.explore import METRIC_LABELS
from src.story import CENTRAL_QUESTION, CLOSING_LINE, STORY_SUBTITLE, STORY_TITLE

from . import data as D
from .components import chart_card, kpi_card

TABS = [("story", "The story"), ("performance", "Performance"), ("risk", "Risk"), ("volume", "Volume"),
        ("compare", "Compare & sectors"), ("data", "Data & method")]
FILTER_TABS = {"performance", "risk", "volume", "compare"}
N = D.N


def _fmt_date(ts) -> str:
    return f"{ts:%-d %b %Y}"


# --- Frame ---------------------------------------------------------------------------------------
def header() -> html.Header:
    m = N["meta"]
    return html.Header(dbc.Container([
        html.Div([
            html.H1(STORY_TITLE, className="brand"),
            html.P(STORY_SUBTITLE, className="tagline"),
        ]),
        html.Div([
            html.Span(f"{m['n_tickers_analysis']} stocks + QQQ", className="meta-pill"),
            html.Span(f"{_fmt_date(D.FIRST_DATE)} – {_fmt_date(D.LAST_DATE)}", className="meta-pill"),
            html.Span(f"{m['n_trading_days']:,} trading days", className="meta-pill"),
        ], className="meta"),
    ], fluid=True, className="header-inner"), className="site-header")


def filter_bar() -> html.Div:
    """Filters live in one row above the charts and apply to every analysis tab."""
    return dbc.Card(dbc.CardBody(dbc.Row([
        dbc.Col([dbc.Label("Focus stock", html_for="focus"),
                 dcc.Dropdown(id="focus", options=D.TICKER_OPTIONS, value=D.DEFAULT_FOCUS, clearable=False,
                              persistence=True, persistence_type="session")], md=3),
        dbc.Col([dbc.Label("Compare with (up to 4)", html_for="compare"),
                 dcc.Dropdown(id="compare", options=D.TICKER_OPTIONS, value=D.DEFAULT_COMPARE, multi=True,
                              persistence=True, persistence_type="session")], md=4),
        dbc.Col([dbc.Label("Period", html_for="period"),
                 dbc.Select(id="period", value="all",
                            options=[{"label": v[0], "value": k} for k, v in D.PERIODS_PRESETS.items()]
                            + [{"label": "Custom dates", "value": "custom"}])], md=2),
        dbc.Col([dbc.Label("From – to"),
                 dcc.DatePickerRange(id="dates", start_date=D.FIRST_DATE.date(), end_date=D.LAST_DATE.date(),
                                     min_date_allowed=D.FIRST_DATE.date(), max_date_allowed=D.LAST_DATE.date(),
                                     display_format="D MMM YYYY", minimum_nights=20, className="date-range")], md=3),
    ], className="g-3")), className="filter-bar")


def footer() -> html.Footer:
    return html.Footer([
        html.P([f"Data: course NASDAQ-100 dataset ({_fmt_date(D.FIRST_DATE)} – {_fmt_date(D.LAST_DATE)}), "
                "QQQ benchmark and sector labels from Yahoo Finance. Historical analysis only: nothing here is a forecast "
                "or investment advice."]),
    ], className="site-footer")


def page() -> html.Div:
    return html.Div([
        dcc.Store(id="color-map", storage_type="session"),
        dcc.Download(id="download"),
        header(),
        dbc.Container([
            dbc.Tabs([dbc.Tab(label=label, tab_id=tid) for tid, label in TABS], id="tabs", active_tab="story",
                     className="main-tabs"),
            html.Div(filter_bar(), id="filter-wrap", style={"display": "none"}),
            html.Div(id="tab-content", className="tab-content-wrap"),
            footer(),
        ], fluid=True, className="page"),
    ])


# --- The story --------------------------------------------------------------------------------------
def _beat(num: str, title: str, text: list, children: list, caveat: str | None = None, goto=None) -> html.Section:
    head = [html.Span(num, className="beat-num"), html.H2(title, className="beat-title")]
    extra = []
    if goto:
        tab, ticker, label = goto
        extra.append(dbc.Button(label, id={"type": "goto", "tab": tab, "ticker": ticker, "beat": num}, color="link",
                                className="goto-btn"))
    return html.Section([
        html.Div(head, className="beat-head"),
        html.Div([html.P(t) for t in text] + extra, className="beat-text"),
        *children,
        html.P(["Caveat: ", caveat], className="caveat") if caveat else None,
    ], className="beat")


def story_tab() -> html.Div:
    h, sv, c, pw, cc, nm = (N[k] for k in ["hook", "survivorship", "concentration", "price_of_winning",
                                           "crash_correlation", "narrow_market"])
    yr = sv["yearly_2000_2002"]
    gaps = sv["gap_by_start_year"]
    by = nm["by_year"]
    hero = html.Section([
        dbc.Row([
            dbc.Col(html.Div([html.Div(f"${h['survivors_final_value']:.0f}", className="hero-num hero-blue"),
                              html.P(["What $1 put into ", html.B("today's NASDAQ-100 stocks"), " in January 2000 became",
                                      html.Br(), f"{h['survivors_cagr']}% a year"])], className="hero-block"), md=4),
            dbc.Col(html.Div([html.Div(f"${h['qqq_final_value']:.2f}", className="hero-num hero-ink"),
                              html.P(["What $1 put into ", html.B("the NASDAQ-100 investors could actually buy"),
                                      " (QQQ) became", html.Br(), f"{h['qqq_cagr']}% a year"])], className="hero-block"), md=4),
            dbc.Col(html.Div([html.P("The question", className="eyebrow"), html.P(CENTRAL_QUESTION, className="question")],
                             className="hero-block hero-question"), md=4),
        ], className="g-4 align-items-stretch"),
    ], className="hero")

    beat1 = _beat("1", "The data only remembers the survivors", [
        "This dataset holds the companies in the NASDAQ-100 today, traced back to 2000. Companies that collapsed after the "
        "dot-com bubble are simply not in it, because they are no longer in the index.",
        f"So in {list(yr)[0]} and {list(yr)[1]}, while the real index fell {abs(yr[2000]['qqq']):.0f}% and {abs(yr[2001]['qqq']):.0f}%, "
        f"the companies we now know as winners were rising (+{yr[2000]['survivors']:.0f}% and +{yr[2001]['survivors']:.0f}%). "
        f"The real index needed {sv['qqq_years_to_regain_2000_peak']} years just to get back to its 2000 peak.",
    ], [
        chart_card("s01_growth_of_a_dollar", D.story("s01_growth_of_a_dollar")),
        dbc.Row([dbc.Col(chart_card("s02_dotcom_years", D.story("s02_dotcom_years")), lg=6),
                 dbc.Col(chart_card("s03_survivorship_gap", D.story("s03_survivorship_gap"),
                                    caption=f"The gap shrinks from {gaps[2000]} to {gaps[2020]} percentage points a year as the "
                                            "look-back gets shorter: the signature of survivorship bias."), lg=6)], className="g-4"),
    ], caveat="part of the gap comes from weighting: our basket holds every stock equally, while QQQ weights companies by "
              "size. Without market-cap data the two effects cannot be separated exactly, but weighting alone cannot "
              "explain survivors rising in 2000–01 while the index fell by a third each year.")

    beat2 = _beat("2", "Even among survivors, winners were rare", [
        f"Put $1 into each of the {c['cohort_size']} stocks already listed in January 2000. Five of them, "
        f"{', '.join(c['top5'][:-1])} and {c['top5'][-1]}, would have produced {c['top5_share']:.0f}% of your final money, "
        f"and just {c['stocks_for_half']} stocks more than half of it.",
        f"The typical (median) stock grew {c['median_multiple']:.0f}×; the average was {c['mean_multiple']:.0f}×, "
        "pulled up by a handful of giants. Picking those few in advance is the hard part.",
    ], [
        chart_card("s04_wealth_concentration", D.wealth("2000-01-03"), controls=[
            dbc.Label("Start year:", className="me-2"),
            dbc.RadioItems(id="story-cohort", value="2000-01-03", inline=True,
                           options=[{"label": "2000", "value": "2000-01-03"}, {"label": "2005", "value": "2005-01-03"},
                                    {"label": "2010", "value": "2010-01-04"}]),
            html.Span("Click any dot to see what holding that stock felt like (below).", className="hint"),
        ], caption=f"Starting later weakens the effect (top 5 = {c['top5_share_by_cohort']['2005']:.0f}% from 2005, "
                   f"{c['top5_share_by_cohort']['2010']:.0f}% from 2010) but it never disappears."),
    ])

    beat3 = _beat("3", "The price of winning", [
        f"The typical stock's worst fall was {abs(pw['median_max_drawdown']):.0f}%, and {pw['n_fell_80']} of 98 lost more than 80% "
        f"at some point. NVIDIA fell {abs(pw['drawdowns']['NVDA']):.0f}% and spent {pw['nvda_pct_days_20_below_peak']:.0f}% of all "
        f"days more than 20% below its peak. Amazon fell {abs(pw['drawdowns']['AMZN']):.0f}%.",
        f"Some recoveries took decades: Micron needed {pw['dotcom_years_to_recover']['MU']} years to regain its 2000 price. "
        "Holding a future winner meant sitting through losses most people would not tolerate.",
    ], [
        chart_card("s05_underwater", D.underwater(("NVDA", "AMZN", "AAPL")), controls=[
            dbc.Label("Stocks (up to 3):", className="me-2"),
            dcc.Dropdown(id="story-underwater-pick", options=D.TICKER_OPTIONS, value=["NVDA", "AMZN", "AAPL"], multi=True,
                         className="inline-dropdown"),
        ]),
        dbc.Row([dbc.Col(chart_card("s06_worst_falls", D.story("s06_worst_falls")), lg=6),
                 dbc.Col(chart_card("s07_long_road_back", D.story("s07_long_road_back")), lg=6)], className="g-4"),
    ], caveat="prices before about 2005 are below $1 for several stocks and rounded to the cent, so their deepest falls "
              "are accurate to about ±1 percentage point.",
       goto=("risk", "NVDA", "Explore any stock's falls and recoveries →"))

    beat4 = _beat("4", "Diversification failed when it mattered", [
        "Spreading money over many stocks is meant to soften losses, because stocks rarely all fall at once. "
        f"But in all {cc['since_2003_n']} bear markets since 2003, stocks moved more in step during the fall than just before it.",
        f"In the COVID crash the average correlation between stocks jumped from {cc['covid_before']} to {cc['covid_during']}: "
        "almost everything fell together. Diversification helped least exactly when it was needed most.",
    ], [chart_card("s08_crash_correlation", D.story("s08_crash_correlation"))],
        caveat=f"this shows that stocks fell together, not why. The pattern does not hold for the 2000–02 dot-com waves, "
               f"possibly because the stocks that crashed together are the ones missing from the data. "
               f"Statistical test since 2003: sign test p = {cc['since_2003_sign_p']:.3f}.",
        goto=("risk", "NVDA", "Explore correlations between any stocks →"))

    twist = _beat("!", "It is happening right now", [
        f"On {_fmt_date(D.LAST_DATE)} the index was only {abs(nm['qqq_below_peak']):.0f}% below its record, yet "
        f"{nm['n_stocks_20_below_peak']} of its 98 stocks were more than 20% below theirs.",
        f"In 2024 the index rose {by[2024]['qqq']:.0f}% while the typical stock rose {by[2024]['median_stock']:.0f}%, and only "
        f"{by[2024]['share_beating_qqq']:.0f}% of stocks beat it. A few giants carry the index, so today's winners will look "
        "obvious in hindsight too.",
    ], [dbc.Row([dbc.Col(chart_card("s09_distance_from_peak", D.story("s09_distance_from_peak")), lg=6),
                 dbc.Col(chart_card("s10_index_vs_typical_stock", D.story("s10_index_vs_typical_stock")), lg=6)],
                className="g-4")],
        caveat="this describes the market on the last day of data; it is not a forecast.",
        goto=("compare", "NVDA", "Compare any stocks and sectors →"))

    close = html.Section([
        html.H2("What to take away", className="beat-title"),
        dbc.Row([
            dbc.Col(html.Div([html.Span("1", className="take-num"), html.H4("Ask who is missing from the data"),
                              html.P("Success stories are usually survivor stories.")], className="takeaway"), md=4),
            dbc.Col(html.Div([html.Span("2", className="take-num"), html.H4("Big winners are rare"),
                              html.P("A few stocks did almost all the work, and they look obvious only in hindsight.")],
                             className="takeaway"), md=4),
            dbc.Col(html.Div([html.Span("3", className="take-num"), html.H4("Winning meant surviving the losses"),
                              html.P("Every star stock crashed, and spreading bets helped least in the crashes.")],
                             className="takeaway"), md=4),
        ], className="g-4"),
        html.P(CLOSING_LINE, className="closing-line"),
    ], className="beat conclusion")
    return html.Div([hero, beat1, beat2, beat3, beat4, twist, close], className="story")


# --- Analysis tabs ------------------------------------------------------------------------------------
KPI_DEFS = [
    ("kpi-total", "Total return", "How much $1 grew (or shrank) over the chosen period, compared with QQQ."),
    ("kpi-cagr", "Yearly growth", "The steady yearly growth rate that gives the same result (CAGR). "
                                  "Only shown for periods of at least a year."),
    ("kpi-mdd", "Worst fall", "The biggest drop from a previous high to a later low (maximum drawdown)."),
    ("kpi-vol", "Volatility", "How much daily returns swing, scaled to a year. Higher = bumpier ride."),
    ("kpi-sharpe", "Risk-adjusted return", "Average daily return divided by volatility, per year (Sharpe ratio, "
                                              "risk-free rate taken as 0). Higher is better. In very bumpy periods it can be "
                                              "positive even though the stock lost money overall: big swings shrink compound "
                                              "growth below the average daily return."),
    ("kpi-days", "Best / worst day", "The single best and worst daily moves in the period."),
]


def performance_tab() -> html.Div:
    return html.Div([
        html.Div([html.H2("How did this stock perform?", className="tab-title"), html.P(id="kpi-window", className="tab-sub")]),
        dbc.Row([kpi_card(k, label, help_) for k, label, help_ in KPI_DEFS], className="g-3 kpi-row"),
        chart_card("price", controls=[
            dbc.Checklist(id="price-mas", value=[50, 200], inline=True, switch=True,
                          options=[{"label": f"{w}-day average", "value": w} for w in config.MA_WINDOWS],
                          persistence=True, persistence_type="session"),
            dbc.Switch(id="price-log", label="Log scale", value=False, persistence=True, persistence_type="session"),
        ], footer_extra=[dbc.Button("Download this stock's data (CSV)", id="dl-stock", color="link", size="sm")]),
        chart_card("growth", controls=[
            dbc.Switch(id="growth-log", label="Log scale (equal distances = equal % changes)", value=True,
                       persistence=True, persistence_type="session")]),
        chart_card("heatmap"),
    ])


def risk_tab() -> html.Div:
    return html.Div([
        html.H2("How risky was it?", className="tab-title"),
        html.P("Losses, turbulence and extreme days for the focus stock, and how closely the selected stocks move together.",
               className="tab-sub"),
        chart_card("drawdown"),
        chart_card("volatility", controls=[
            dbc.RadioItems(id="vol-window", value="vol_63d", inline=True,
                           options=[{"label": "1-month window", "value": "vol_21d"}, {"label": "3-month window", "value": "vol_63d"}],
                           persistence=True, persistence_type="session")]),
        dbc.Row([
            dbc.Col(chart_card("distribution", controls=[
                dbc.RadioItems(id="dist-series", value="focus", inline=True,
                               options=[{"label": "Focus stock", "value": "focus"}, {"label": "QQQ", "value": "QQQ"}],
                               persistence=True, persistence_type="session")]), xl=6),
            dbc.Col(chart_card("corr_matrix"), xl=6),
        ], className="g-4"),
        chart_card("corr_time", D.static("corr_time")),
    ])


def volume_tab() -> html.Div:
    return html.Div([
        html.H2("What does trading activity tell us?", className="tab-title"),
        html.P("Unusual volume marks big news days. Across all stocks it signals the size of a move, not its direction.",
               className="tab-sub"),
        chart_card("volume"),
        dbc.Card([dbc.CardHeader([html.H3(id="spikes-title", className="chart-title"),
                                  html.P("Volume ÷ the previous 50-day median, with the price move that day. "
                                         "Returns are blank while the price was below $1 (cent rounding makes them unreliable).",
                                         className="chart-sub")]),
                  dbc.CardBody(dag.AgGrid(id="spikes-grid", columnDefs=[
                      {"field": "Date"},
                      {"field": "rel_volume", "headerName": "× usual volume", "valueFormatter": {"function": "d3.format('.1f')(params.value) + '×'"}},
                      {"field": "return", "headerName": "Price move", "valueFormatter": {"function": "params.value == null ? '–' : d3.format('+.1%')(params.value)"}},
                      {"field": "volume", "headerName": "Shares traded", "valueFormatter": {"function": "d3.format(',.0f')(params.value)"}},
                      {"field": "dollar_volume", "headerName": "Value traded", "valueFormatter": {"function": "d3.format('$,.3s')(params.value).replace('G', 'B')"}},
                      {"field": "close", "headerName": "Adjusted close", "valueFormatter": {"function": "d3.format('$,.2f')(params.value)"}},
                  ], defaultColDef={"sortable": True, "resizable": True, "flex": 1}, style={"height": "420px"}))],
                 className="chart-card"),
        dbc.Row([dbc.Col(chart_card("volume_move", D.static("volume_move")), xl=7),
                 dbc.Col(chart_card("dollar_volume", D.static("dollar_volume")), xl=5)], className="g-4"),
    ])


def compare_tab() -> html.Div:
    metric_opts = [{"label": v[0], "value": k} for k, v in METRIC_LABELS.items()]
    return html.Div([
        html.H2("How do stocks and sectors compare?", className="tab-title"),
        html.P("Click any stock on the map to make it the focus stock.", className="tab-sub"),
        chart_card("risk_return", controls=[
            html.Div([dbc.Label("Minimum years of data"),
                      dcc.Slider(id="rr-years", min=1, max=26, step=1, value=10, marks={1: "1", 5: "5", 10: "10", 15: "15", 20: "20", 26: "26"},
                                 persistence=True, persistence_type="session")], className="slider-wrap"),
            html.Div([dbc.Label("Sectors"),
                      dbc.Checklist(id="rr-sectors", value=list(style.SECTOR_ORDER), inline=True,
                                    options=[{"label": s, "value": s} for s in style.SECTOR_ORDER],
                                    persistence=True, persistence_type="session")]),
        ]),
        dbc.Row([
            dbc.Col(chart_card("sector_box", controls=[
                dbc.Select(id="box-metric", value="cagr", options=metric_opts, persistence=True, persistence_type="session")]), xl=6),
            dbc.Col(chart_card("sector_growth", controls=[
                dbc.Switch(id="sector-log", label="Log scale", value=True, persistence=True, persistence_type="session")]), xl=6),
        ], className="g-4"),
        dbc.Row([
            dbc.Col(chart_card("breadth"), xl=6),
            dbc.Col(chart_card("seasonality", controls=[
                dbc.RadioItems(id="season-series", value="QQQ", inline=True,
                               options=[{"label": "QQQ", "value": "QQQ"}, {"label": "Survivor basket", "value": "EW_UNIVERSE"},
                                        {"label": "Focus stock", "value": "focus"}],
                               persistence=True, persistence_type="session")]), xl=6),
        ], className="g-4"),
    ])


def _pct(fmt: str = ".1%") -> dict:
    return {"function": f"params.value == null ? '–' : d3.format('{fmt}')(params.value)"}


SCREENER_COLUMNS = [
    {"field": "Ticker", "pinned": "left", "width": 95},
    {"field": "company", "headerName": "Company", "minWidth": 170},
    {"field": "sector_group", "headerName": "Sector"},
    {"field": "first_date", "headerName": "Data from"},
    {"field": "years", "headerName": "Years", "valueFormatter": _pct(".1f"), "filter": "agNumberColumnFilter"},
    {"field": "cagr", "headerName": "Yearly growth", "valueFormatter": _pct(), "filter": "agNumberColumnFilter"},
    {"field": "qqq_cagr_same_period", "headerName": "QQQ, same years", "valueFormatter": _pct(), "filter": "agNumberColumnFilter"},
    {"field": "excess_cagr_vs_qqq", "headerName": "Beat QQQ by", "valueFormatter": _pct("+.1%"), "filter": "agNumberColumnFilter"},
    {"field": "ann_volatility", "headerName": "Volatility", "valueFormatter": _pct(".0%"), "filter": "agNumberColumnFilter"},
    {"field": "max_drawdown", "headerName": "Worst fall", "headerTooltip": "Largest fall from a previous high (maximum drawdown)", "valueFormatter": _pct(".0%"), "filter": "agNumberColumnFilter"},
    {"field": "mdd_years_to_recover", "headerName": "Bottom → recovered (yrs)",
     "headerTooltip": "Years from the bottom of the worst fall back to the previous peak; blank = not yet recovered", "valueFormatter": _pct(".1f"), "filter": "agNumberColumnFilter"},
    {"field": "current_drawdown", "headerName": "Below peak now", "headerTooltip": "How far below its record high the stock was on the last day", "valueFormatter": _pct(".0%"), "filter": "agNumberColumnFilter"},
    {"field": "sharpe_rf0", "headerName": "Sharpe (rf 0)", "valueFormatter": _pct(".2f"), "filter": "agNumberColumnFilter"},
    {"field": "beta_qqq", "headerName": "Beta vs QQQ", "headerTooltip": "1.5 = typically moves 1.5% when QQQ moves 1%", "valueFormatter": _pct(".2f"), "filter": "agNumberColumnFilter"},
    {"field": "pct_years_beating_qqq", "headerName": "Years beating QQQ", "valueFormatter": _pct(".0%"), "filter": "agNumberColumnFilter"},
    {"field": "total_multiple", "headerName": "$1 became", "headerTooltip": "Value of $1 invested on the stock's first day in the data", "valueFormatter": {"function": "d3.format('$,.3~s')(params.value)"},
     "filter": "agNumberColumnFilter"},
]

METHOD_MD = f"""
### How the numbers were made

- **Data:** {N['meta']['n_rows_raw']:,} daily price rows for {N['meta']['n_tickers_raw']} NASDAQ-100 stocks
  ({_fmt_date(D.FIRST_DATE)} – {_fmt_date(D.LAST_DATE)}). **AZN** (stale, illiquid series) and **GOOG** (duplicate of GOOGL)
  are excluded, which leaves **{N['meta']['n_tickers_analysis']} stocks**. QQQ, the fund that tracks the NASDAQ-100, is the benchmark.
- **Returns** use prices adjusted for splits and dividends. A daily return counts only when the previous price was at
  least **$1**: prices are rounded to the cent, so below $1 one cent is a 1%+ jump.
- **Survivor basket:** an equal-weight average of the stocks in the data each day. **QQQ** weights companies by size.
- **Bear market:** a fall of at least 20% from a peak, dated with a symmetric 20% rule.
- **Correlation:** the average pairwise correlation of daily returns, during each bear market vs the same number of days before it.
- **Statistics:** rank-based tests (Spearman, Kruskal–Wallis, Wilcoxon, sign test), because returns are far from normal.
  Results that are not significant are labelled so in the charts.

### Limitations

- **Survivorship bias:** only today's members are included. This is the subject of the story, and it inflates every
  "growth of $1" figure for individual stocks and sectors.
- Equal weighting and survivorship both contribute to the survivor-vs-QQQ gap; without market-cap data they cannot be separated exactly.
- Sector labels are today's classification (Yahoo Finance / Morningstar), applied to the whole history.
- Sharpe ratios assume a 0% risk-free rate. Nothing here is a forecast or investment advice.
"""


def data_tab() -> html.Div:
    return html.Div([
        html.H2("All stocks at a glance", className="tab-title"),
        html.P("Sort or filter any column; click a row to make that stock the focus stock on the other tabs.", className="tab-sub"),
        dbc.Card(dbc.CardBody([
            html.Div([
                dbc.Button("Download table (CSV)", id="screener-csv", color="secondary", size="sm", className="me-2"),
                dbc.Button("Download story numbers (JSON)", id="dl-story", color="secondary", size="sm", outline=True, className="me-2"),
                dbc.Button("Download full stock summary (CSV)", id="dl-summary", color="secondary", size="sm", outline=True),
            ], className="mb-3"),
            dag.AgGrid(id="screener", rowData=D.screener_rows(), columnDefs=SCREENER_COLUMNS,
                       defaultColDef={"sortable": True, "resizable": True, "filter": True, "minWidth": 110, "flex": 1},
                       dashGridOptions={"rowSelection": {"mode": "singleRow", "checkboxes": False, "enableClickSelection": True},
                                        "animateRows": False},
                       csvExportParams={"fileName": "nasdaq100_stock_summary.csv"}, style={"height": "560px"}),
        ]), className="chart-card"),
        dbc.Card(dbc.CardBody(dcc.Markdown(METHOD_MD, className="method")), className="chart-card"),
    ])


def validation_layout() -> html.Div:
    """Every component any callback may reference, so Dash can validate callbacks up front."""
    return html.Div([page(), story_tab(), performance_tab(), risk_tab(), volume_tab(), compare_tab(), data_tab()])
