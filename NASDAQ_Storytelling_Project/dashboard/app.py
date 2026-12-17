"""Entry point of the dashboard.

Run from the project root:
    .venv/bin/python -m dashboard.app          # then open http://127.0.0.1:8050
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import dash  # noqa: E402
import dash_bootstrap_components as dbc  # noqa: E402

from dashboard import callbacks, layout  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app() -> dash.Dash:
    app = dash.Dash(
        __name__,
        title="Hindsight Is 20% · NASDAQ-100 dashboard",
        external_stylesheets=[dbc.themes.BOOTSTRAP],   # Bootstrap 5 from the jsDelivr CDN (needs internet for styling)
        assets_folder=str(Path(__file__).parent / "assets"),
        suppress_callback_exceptions=True,              # tab content is rendered on demand
        meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}],
    )
    app.layout = layout.page
    app.validation_layout = layout.validation_layout()
    callbacks.register(app)
    return app


app = create_app()
server = app.server                                     # for a production WSGI server, e.g. gunicorn dashboard.app:server

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8050, debug=False)
