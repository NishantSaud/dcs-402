"""Dashboard tests: layout wiring, the data cache, and the real callbacks driven through
Dash's HTTP endpoint (the same requests the browser sends)."""
from __future__ import annotations

import base64
import json
import math

import numpy as np
import plotly.graph_objects as go
import pytest

from src import analysis as A
from src.charts.theme import TICKER_PALETTE

from dashboard import data as D
from dashboard.app import create_app
from dashboard.components import figure_rows
from dashboard.layout import validation_layout


# --- helpers ---------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def app():
    return create_app()


@pytest.fixture(scope="module")
def client(app):
    return app.server.test_client()


def _id(s):
    return json.loads(s) if isinstance(s, str) and s.startswith("{") else s


def _outputs(key: str) -> list[dict]:
    parts = key[2:-2].split("...") if key.startswith("..") else [key]
    out = []
    for p in parts:
        idstr, prop = p.rsplit(".", 1)
        out.append({"id": _id(idstr), "property": prop.split("@")[0]})
    return out


def find_key(app, output_id, prop: str) -> str:
    """The callback_map key of the callback whose first output is (output_id, prop)."""
    for key in app.callback_map:
        first = _outputs(key)[0]
        if first["id"] == output_id and first["property"] == prop:
            return key
    raise KeyError((output_id, prop))


def call(client, app, key: str, values: dict, changed: list[str]):
    """POST a callback request. `values` maps (id, property) -> value for every input and state."""
    dep = app.callback_map[key]

    def pack(items):
        out = []
        for i in items:
            iid = _id(i["id"])
            k = (json.dumps(iid, sort_keys=True, separators=(",", ":")) if isinstance(iid, dict) else iid, i["property"])
            out.append({"id": iid, "property": i["property"], "value": values.get(k)})
        return out

    outputs = _outputs(key)
    body = {"output": key, "outputs": outputs if len(outputs) > 1 or key.startswith("..") else outputs[0],
            "inputs": pack(dep["inputs"]), "state": pack(dep.get("state", [])), "changedPropIds": changed}
    r = client.post("/_dash-update-component", json=body)
    assert r.status_code in (200, 204), r.data[:500]
    if r.status_code == 204:
        return None
    resp = r.get_json()["response"]
    flat = {}
    for cid_, props in resp.items():
        for prop, v in props.items():
            flat[(cid_, prop)] = v
    return flat


def chart_id(name: str, kind: str = "chart") -> str:
    return json.dumps({"chart": name, "type": kind}, sort_keys=True, separators=(",", ":"))   # Dash's key format


# --- layout -----------------------------------------------------------------------------------------
def _collect_ids(component, found: set):
    cid_ = getattr(component, "id", None)
    if cid_ is not None:
        found.add(json.dumps(cid_, sort_keys=True) if isinstance(cid_, dict) else cid_)
    children = getattr(component, "children", None)
    if isinstance(children, (list, tuple)):
        for c in children:
            _collect_ids(c, found)
    elif children is not None and hasattr(children, "to_plotly_json"):
        _collect_ids(children, found)
    return found


def test_every_callback_id_exists_in_layout(app):
    ids = _collect_ids(validation_layout(), set())
    # pattern-matching ids are checked by type; MATCH/ALL ids are not literal
    types = {json.loads(i).get("type") for i in ids if i.startswith("{")}
    types.add("table-grid")                      # created inside the table-view modal when it opens
    missing = []
    for key, dep in app.callback_map.items():
        for item in _outputs(key) + [{"id": _id(i["id"])} for i in dep["inputs"] + dep.get("state", [])]:
            iid = item["id"]
            if isinstance(iid, dict):
                if iid["type"] not in types:
                    missing.append(iid)
            elif iid not in ids:
                missing.append(iid)
    assert not missing, missing


def test_index_and_layout_endpoints(client):
    assert client.get("/").status_code == 200
    assert client.get("/_dash-layout").status_code == 200


# --- data cache and helpers ---------------------------------------------------------------------------
@pytest.mark.parametrize("ticker", ["NVDA", "AAPL", "KHC", "ARM"])
def test_window_kpis_match_summary(ticker):
    s = D.SUMMARY.set_index("Ticker").loc[ticker]
    k = A.window_kpis(D.BY_TICKER[ticker], D.MARKET)
    for col in ["cagr", "ann_volatility", "sharpe_rf0", "max_drawdown", "qqq_cagr_same_period"]:
        got = k["qqq_cagr" if col == "qqq_cagr_same_period" else col]
        assert math.isclose(got, s[col], rel_tol=1e-9, abs_tol=1e-12), (col, got, s[col])


def test_kpis_short_window_has_no_cagr():
    k = A.window_kpis(D.BY_TICKER["NVDA"], D.MARKET, "2025-06-01", "2025-09-01")
    assert k["years"] < 1 and math.isnan(k["cagr"]) and not math.isnan(k["total_return"])


def test_assign_colors_stable_and_ignores_stale_colours():
    first = D.assign_colors(["NVDA", "AAPL", "MSFT"], None)
    grown = D.assign_colors(["NVDA", "AAPL", "MSFT", "AMZN"], first)
    assert all(grown[t] == first[t] for t in first)                       # colour follows the stock
    stale = D.assign_colors(["NVDA", "AMZN"], {"NVDA": "#D55E00", "AMZN": "#0072B2"})
    assert set(stale.values()) <= set(TICKER_PALETTE) and len(set(stale.values())) == 2
    assert "#D55E00" not in TICKER_PALETTE                                # vermillion is reserved


def test_render_turns_errors_into_a_message():
    fig, title, sub, h = D.render(lambda: 1 / 0)
    assert title == "Chart unavailable" and "ZeroDivisionError" in sub and h > 0
    assert "could not be drawn" in fig.layout.annotations[0].text


def test_figure_rows_decode_binary_arrays_and_use_axis_titles():
    fig = go.Figure(go.Scatter(x=np.arange(5), y=np.linspace(0, 1, 5), name="s"))
    fig.update_layout(xaxis_title="Year", yaxis_title="Return")
    as_sent = json.loads(fig.to_json())                                   # numpy -> base64 'bdata', as Dash sends it
    assert "bdata" in json.dumps(as_sent)
    rows = figure_rows(as_sent)
    assert rows[0] == {"series": "s", "Year": 0, "Return": 0.0} and rows[-1]["Return"] == 1.0


def test_story_payloads_have_titles():
    for name in ["s01_growth_of_a_dollar", "s02_dotcom_years", "s03_survivorship_gap", "s06_worst_falls",
                 "s07_long_road_back", "s08_crash_correlation", "s09_distance_from_peak", "s10_index_vs_typical_stock"]:
        fig, title, sub, h = D.story(name)
        assert title and sub and h > 200, name
        assert not any(a.name == "source" for a in fig.layout.annotations), name


# --- callbacks through HTTP ------------------------------------------------------------------------------
def test_price_callback(client, app):
    key = find_key(app, {"chart": "price", "type": "chart"}, "figure")
    out = call(client, app, key, {("focus", "value"): "AAPL", ("dates", "start_date"): "2020-01-01",
                                  ("dates", "end_date"): "2020-12-31", ("price-mas", "value"): [50, 200],
                                  ("price-log", "value"): False}, ["focus.value"])
    title = out[(chart_id("price", "chart-title"), "children")]
    assert title.startswith("Apple (AAPL)") and "2020" in title
    assert len(out[(chart_id("price"), "figure")]["data"]) >= 3


def test_kpi_callback_explains_sub_dollar_prices(client, app):
    key = find_key(app, "kpi-window", "children")
    out = call(client, app, key, {("focus", "value"): "NVDA", ("dates", "start_date"): "2007-01-02",
                                  ("dates", "end_date"): "2009-12-31"}, ["focus.value"])
    assert "below $1" in out[("kpi-window", "children")]
    assert out[("kpi-vol-value", "children")] == "–"
    assert "below $1" in out[("kpi-vol-compare", "children")]
    full = call(client, app, key, {("focus", "value"): "NVDA", ("dates", "start_date"): "2000-01-03",
                                   ("dates", "end_date"): "2026-02-18"}, ["focus.value"])
    assert full[("kpi-total-value", "children")] == "$1 → $2,090"            # same rounding as the story
    assert full[("kpi-cagr-compare", "children")] == "QQQ: 8.1%"


def test_period_preset_and_custom_dates_stay_in_sync(client, app):
    key = find_key(app, "period", "value")
    preset = call(client, app, key, {("period", "value"): "gfc", ("dates", "start_date"): None,
                                     ("dates", "end_date"): None}, ["period.value"])
    assert preset[("dates", "start_date")] == "2007-01-02" and preset[("dates", "end_date")] == "2009-12-31"
    custom = call(client, app, key, {("period", "value"): "gfc", ("dates", "start_date"): "2008-01-01",
                                     ("dates", "end_date"): "2009-12-31"}, ["dates.start_date"])
    assert custom[("period", "value")] == "custom"


def test_clicking_the_map_sets_focus(client, app):
    key = next(k for k in app.callback_map if k.startswith("focus.value@")
               and "risk_return" in app.callback_map[k]["inputs"][0]["id"])
    out = call(client, app, key, {(chart_id("risk_return"), "clickData"): {"points": [{"customdata": ["MNST", "x"]}]}},
               [f'{chart_id("risk_return")}.clickData'])
    assert out[("focus", "value")] == "MNST"


def test_screener_row_sets_focus(client, app):
    key = next(k for k in app.callback_map if k.startswith("focus.value@")
               and app.callback_map[k]["inputs"][0]["id"] == "screener")
    out = call(client, app, key, {("screener", "selectedRows"): [{"Ticker": "ADBE"}]}, ["screener.selectedRows"])
    assert out[("focus", "value")] == "ADBE"


def test_table_view_opens_with_rows(client, app):
    key = next(k for k in app.callback_map if "table-modal" in k)
    fig = json.loads(go.Figure(go.Bar(x=["a", "b"], y=[1, 2], name="bars")).to_json())
    dep = app.callback_map[key]
    body = {"output": key,
            "outputs": [{"id": {"chart": "growth", "type": "table-modal"}, "property": "is_open"},
                        {"id": {"chart": "growth", "type": "table-body"}, "property": "children"}],
            "inputs": [{"id": {"chart": "growth", "type": "table-btn"}, "property": "n_clicks", "value": 1}],
            "state": [{"id": {"chart": "growth", "type": "chart"}, "property": "figure", "value": fig}],
            "changedPropIds": [json.dumps({"chart": "growth", "type": "table-btn"}, separators=(",", ":"), sort_keys=True) + ".n_clicks"]}
    assert dep["inputs"][0]["property"] == "n_clicks"
    r = client.post("/_dash-update-component", json=body)
    assert r.status_code == 200, r.data[:400]
    resp = r.get_json()["response"]
    modal = next(v for k, v in resp.items() if "table-modal" in k)
    body_children = json.dumps(next(v for k, v in resp.items() if "table-body" in k))
    assert modal["is_open"] is True and '"series": "bars"' in body_children


def test_story_download(client, app):
    key = next(k for k in app.callback_map if k.startswith("download.data@")
               and app.callback_map[k]["inputs"][0]["id"] == "dl-story")
    out = call(client, app, key, {("dl-story", "n_clicks"): 1}, ["dl-story.n_clicks"])
    payload = out[("download", "data")]
    text = base64.b64decode(payload["content"]).decode() if payload.get("base64") else payload["content"]
    assert payload["filename"] == "story_numbers.json"
    assert json.loads(text)["hook"]["survivors_final_value"] == pytest.approx(127.39)


def test_chart_errors_do_not_break_the_page(client, app):
    key = find_key(app, {"chart": "price", "type": "chart"}, "figure")
    out = call(client, app, key, {("focus", "value"): "NOT_A_TICKER", ("dates", "start_date"): "2020-01-01",
                                  ("dates", "end_date"): "2020-12-31", ("price-mas", "value"): [],
                                  ("price-log", "value"): False}, ["focus.value"])
    assert out[(chart_id("price"), "figure")]["layout"]["annotations"]          # a message, not a crash
