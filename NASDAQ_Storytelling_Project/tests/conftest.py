"""Shared pytest setup: make the project importable and share loaded data across tests."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def data():
    from src.data_loader import load_processed
    names = ["stock_daily", "market_daily", "stock_summary", "period_returns", "sector_daily", "correlation_monthly"]
    return {n: load_processed(n) for n in names}
