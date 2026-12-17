"""Reusable layout pieces: chart cards (with a table view for every chart) and KPI cards."""
from __future__ import annotations

import base64

import dash_ag_grid as dag
import dash_bootstrap_components as dbc
import numpy as np
from dash import dcc, html

from src import style

GRAPH_CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d", "sendDataToCloud"],
    "showSendToCloud": False,                    # never offer to upload data to a cloud service
    "toImageButtonOptions": {"format": "png", "scale": 2},
}
SOURCE_SHORT = "Source: course NASDAQ-100 dataset (3 Jan 2000 – 18 Feb 2026); QQQ from Yahoo Finance."


def cid(kind: str, name: str) -> dict:
    """Pattern-matching id, so one callback serves the table view of every chart."""
    return {"type": kind, "chart": name}


def chart_card(name: str, data=None, controls=None, caption=None, footer_extra=None) -> dbc.Card:
    """A chart in a card: the header states the message (title) and what is plotted (subtitle)."""
    fig, title, sub, height = data if data is not None else ({}, "", "", 420)
    body = []
    if controls is not None:
        body.append(html.Div(controls, className="chart-controls"))
    body.append(dcc.Loading(dcc.Graph(id=cid("chart", name), figure=fig, config=GRAPH_CONFIG,
                                      style={"height": f"{height}px"}),
                            type="dot", color=style.INK_MUTED, delay_show=300))
    if caption:
        body.append(html.P(caption, className="chart-caption"))
    footer = [dbc.Button("Table view", id=cid("table-btn", name), color="link", size="sm", className="table-btn",
                         title="Show the numbers behind this chart as a sortable table"),
              *(footer_extra or []),
              html.Span(SOURCE_SHORT, className="source")]
    return dbc.Card([
        dbc.CardHeader([html.H3(title, id=cid("chart-title", name), className="chart-title"),
                        html.P(sub, id=cid("chart-sub", name), className="chart-sub")]),
        dbc.CardBody(body),
        dbc.CardFooter(footer, className="chart-footer"),
        dbc.Modal([
            dbc.ModalHeader(dbc.ModalTitle("Data behind this chart")),
            dbc.ModalBody(id=cid("table-body", name)),
            dbc.ModalFooter([dbc.Button("Download CSV", id=cid("table-csv", name), color="secondary", size="sm")]),
        ], id=cid("table-modal", name), size="xl", scrollable=True),
    ], className="chart-card")


def kpi_card(kid: str, label: str, help_text: str) -> dbc.Col:
    return dbc.Col(dbc.Card(dbc.CardBody([
        html.Div([label, html.Span(" ⓘ", className="kpi-help")], className="kpi-label"),
        html.Div("–", id=f"{kid}-value", className="kpi-value"),
        html.Div("", id=f"{kid}-compare", className="kpi-compare"),
        dbc.Tooltip(help_text, target=f"{kid}-card", placement="bottom"),
    ]), id=f"{kid}-card", className="kpi-card"), xs=6, md=4, xl=2)


# --- Table view: turn any figure (as Dash sends it back) into rows ----------------------------------
def _arr(v):
    """Plotly sends numpy arrays as base64 'typed arrays'; decode them, pass plain lists through."""
    if isinstance(v, dict) and "bdata" in v:
        a = np.frombuffer(base64.b64decode(v["bdata"]), dtype=np.dtype(v["dtype"]))
        return a.reshape(v["shape"]) if "shape" in v and isinstance(v["shape"], (list, tuple)) else a
    if isinstance(v, dict) and "_inputArray" in v:                      # plotly.js may cache decoded arrays here
        return np.asarray(list(v["_inputArray"].values()))
    return np.asarray(v, dtype=object) if v is not None else None


def _clean(x):
    if isinstance(x, str) and len(x) >= 19 and x[10] == "T" and x[11:19] == "00:00:00":
        return x[:10]                                                  # plain dates, not midnight timestamps
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, np.integer):
        return int(x)
    return x


def _axis_title(fig: dict, axis: str, default: str) -> str:
    t = ((fig or {}).get("layout", {}).get(axis) or {}).get("title") or {}
    text = t.get("text") if isinstance(t, dict) else t
    return (text or default).replace("<br>", " ")


def figure_rows(fig: dict, max_rows: int = 20000) -> list[dict]:
    """Rows for the table view. Columns are named after the chart's axis titles."""
    xname, yname = _axis_title(fig, "xaxis", "x"), _axis_title(fig, "yaxis", "y")
    if xname == yname:
        xname, yname = f"{xname} (x)", f"{yname} (y)"
    rows = []
    for t in (fig or {}).get("data", []):
        if t.get("hoverinfo") == "skip":
            continue                                                   # decorative marks (reference lines, rings)
        name = t.get("name") or ""
        kind = t.get("type", "scatter")
        if kind == "heatmap":
            z, x, y = _arr(t.get("z")), _arr(t.get("x")), _arr(t.get("y"))
            if z is None:
                continue
            z = np.asarray(z, dtype=float).reshape(len(y), len(x)) if z.ndim == 1 else np.asarray(z, dtype=float)
            rows += [{"row": _clean(y[i]), "column": _clean(x[j]), "value": _clean(z[i, j])}
                     for i in range(len(y)) for j in range(len(x)) if np.isfinite(z[i, j])]
            continue
        x, y, cd = _arr(t.get("x")), _arr(t.get("y")), _arr(t.get("customdata"))
        n = len(x) if x is not None else (len(y) if y is not None else 0)
        for i in range(n):
            r = {"series": name}
            if x is not None:
                r[xname] = _clean(x[i])
            if y is not None and i < len(y):
                r[yname] = _clean(y[i])
            if cd is not None and i < len(cd):
                first = cd[i][0] if np.ndim(cd[i]) else cd[i]
                if isinstance(first, str):
                    r["label"] = first
            rows.append(r)
            if len(rows) >= max_rows:
                return rows
    return rows


def table_grid(name: str, rows: list[dict]):
    if not rows:
        return html.P("This chart has no tabular data.", className="text-muted")
    cols = list(dict.fromkeys(k for r in rows[:200] for k in r))
    return html.Div([
        html.P(f"{len(rows):,} rows. Sort or filter by clicking a column header.", className="text-muted small"),
        dag.AgGrid(id=cid("table-grid", name), rowData=rows,
                   columnDefs=[{"field": c, "filter": True, "sortable": True} for c in cols],
                   defaultColDef={"resizable": True, "flex": 1, "minWidth": 110},
                   csvExportParams={"fileName": f"{name}.csv"},
                   style={"height": "60vh"}),
    ])
