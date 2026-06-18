"""API-level integration tests (uses FastAPI TestClient, no live network calls).

These tests mock yfinance so they run fast and deterministically. They cover
the request validation, error handling, and response shapes.

Run:  cd backend && python -m pytest tests/test_api.py -v
"""
from __future__ import annotations

from unittest.mock import patch

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import app.services as svc

# Patch yfinance BEFORE importing the app so the module-level side effects
# (table creation, etc.) work in isolation.
@pytest.fixture(autouse=True)
def _no_network():
    with patch("app.services.yf"), patch("app.services.yf.download"), \
         patch("app.services.yf.Ticker"):
        yield


from app.main import app

client = TestClient(app)


def _mock_download(return_df: pd.DataFrame):
    """Patch yf.download to return the given DataFrame."""
    import app.services as svc
    return patch.object(svc, "fetch_history", return_value=return_df), \
           patch.object(svc, "fetch_info", return_value={"symbol": "TEST", "longName": "Test Corp"})


def _sample_history() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Open": [100.0, 101.0],
            "High": [102.0, 103.0],
            "Low": [99.0, 100.0],
            "Close": [101.0, 102.0],
            "Adj Close": [100.0, 101.0],
            "Volume": [1000, 1100],
            "Dividends": [0.0, 0.0],
            "Stock Splits": [0.0, 0.0],
        },
        index=pd.DatetimeIndex(["2024-01-02", "2024-01-03"], name="Date"),
    )


# --------------------------------------------------------------------------- #
# Health / metrics
# --------------------------------------------------------------------------- #
class TestHealth:
    def test_health(self):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_metrics(self):
        r = client.get("/api/metrics")
        assert r.status_code == 200
        metrics = r.json()["metrics"]
        assert len(metrics) > 20
        keys = [m["key"] for m in metrics]
        assert "close" in keys
        assert "forward_pe" in keys


# --------------------------------------------------------------------------- #
# Stock endpoint
# --------------------------------------------------------------------------- #
class TestStock:
    def test_stock_success(self):
        hist = _sample_history()
        with patch("app.services.fetch_history", return_value=hist), \
             patch("app.services.save_search"):
            r = client.get("/api/stock/AAPL?start=2024-01-01&end=2024-01-31")
        assert r.status_code == 200
        body = r.json()
        assert body["symbol"] == "AAPL"
        assert len(body["data"]) == 2
        first = body["data"][0]
        assert first["close"] == 101.0
        assert first["volume"] == 1000

    def test_stock_empty_range(self):
        with patch("app.services.fetch_history", return_value=pd.DataFrame()), \
             patch("app.services.save_search"):
            r = client.get("/api/stock/AAPL?start=2024-01-01&end=2024-01-31")
        assert r.status_code == 200
        assert r.json()["data"] == []

    def test_stock_rate_limited(self):
        with patch("app.services.fetch_history", side_effect=svc.DataFetchError("Yahoo Finance rate limit exceeded. Please wait and try again.")), \
             patch("app.services.save_search"):
            r = client.get("/api/stock/AAPL?start=2024-01-01&end=2024-01-31")
        assert r.status_code == 503
        assert "rate limit" in r.json()["detail"].lower()

    def test_stock_bad_range(self):
        r = client.get("/api/stock/AAPL?start=2024-06-01&end=2024-01-01")
        assert r.status_code == 400

    def test_stock_too_wide_range(self):
        r = client.get("/api/stock/AAPL?start=1900-01-01&end=2030-01-01")
        assert r.status_code == 400

    def test_stock_missing_params(self):
        r = client.get("/api/stock/AAPL")
        assert r.status_code == 422  # FastAPI validation error


# --------------------------------------------------------------------------- #
# Compare endpoint
# --------------------------------------------------------------------------- #
class TestCompare:
    def test_compare_success(self):
        hist = _sample_history()
        # fetch_history for multi-symbol returns a flat frame with a Symbol column.
        multi_hist = pd.DataFrame(
            {
                "Symbol": ["AAPL", "AAPL", "MSFT", "MSFT"],
                "Open": [100, 101, 200, 201],
                "High": [102, 103, 202, 203],
                "Low": [99, 100, 199, 200],
                "Close": [101, 102, 201, 202],
                "Adj Close": [100, 101, 200, 201],
                "Volume": [1000, 1100, 2000, 2100],
                "Dividends": [0, 0, 0, 0],
                "Stock Splits": [0, 0, 0, 0],
            },
            index=pd.DatetimeIndex(
                ["2024-01-02", "2024-01-03", "2024-01-02", "2024-01-03"],
                name="Date",
            ),
        )
        with patch("app.services.fetch_history", return_value=multi_hist), \
             patch("app.services.fetch_info", return_value={"symbol": "AAPL", "longName": "Apple"}):
            r = client.post("/api/compare", json={
                "symbols": ["AAPL", "MSFT"],
                "start": "2024-01-01",
                "end": "2024-01-31",
            })
        assert r.status_code == 200
        body = r.json()
        assert "AAPL" in body["series"]
        assert "MSFT" in body["series"]
        assert len(body["series"]["AAPL"]["data"]) == 2

    def test_compare_empty_symbols(self):
        r = client.post("/api/compare", json={
            "symbols": [],
            "start": "2024-01-01",
            "end": "2024-01-31",
        })
        assert r.status_code == 422

    def test_compare_bad_dates(self):
        r = client.post("/api/compare", json={
            "symbols": ["AAPL"],
            "start": "2024-06-01",
            "end": "2024-01-01",
        })
        assert r.status_code == 400


# --------------------------------------------------------------------------- #
# Formula endpoint
# --------------------------------------------------------------------------- #
class TestFormula:
    def test_formula_success(self):
        df = pd.DataFrame(
            {
                "close": [100.0, 110.0],
                "forward_eps": [10.0, 11.0],
                "open": [99.0, 109.0],
            },
            index=pd.date_range("2024-01-01", periods=2),
        )
        with patch("app.services.build_full_series", return_value=df):
            r = client.post("/api/formula/evaluate", json={
                "symbol": "AAPL",
                "start": "2024-01-01",
                "end": "2024-01-31",
                "expression": [
                    {"type": "field", "value": "close"},
                    {"type": "op", "value": "/"},
                    {"type": "field", "value": "forward_eps"},
                ],
            })
        assert r.status_code == 200
        body = r.json()
        assert len(body["points"]) == 2
        assert body["stats"]["count"] == 2
        assert body["stats"]["latest"] is not None

    def test_formula_bad_expression(self):
        df = pd.DataFrame(
            {"close": [100.0]},
            index=pd.date_range("2024-01-01", periods=1),
        )
        with patch("app.services.build_full_series", return_value=df):
            r = client.post("/api/formula/evaluate", json={
                "symbol": "AAPL",
                "start": "2024-01-01",
                "end": "2024-01-31",
                "expression": [{"type": "field", "value": "nonexistent"}],
            })
        assert r.status_code == 400
        assert "Unknown field" in r.json()["detail"]

    def test_formula_rate_limited(self):
        with patch("app.services.build_full_series", side_effect=svc.DataFetchError("Yahoo Finance rate limit exceeded. Please wait and try again.")):
            r = client.post("/api/formula/evaluate", json={
                "symbol": "AAPL",
                "start": "2024-01-01",
                "end": "2024-01-31",
                "expression": [{"type": "field", "value": "close"}],
            })
        assert r.status_code == 503
        assert "rate limit" in r.json()["detail"].lower()
