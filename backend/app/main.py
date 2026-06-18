"""Financial Dashboard API.

A single FastAPI app that:
  * Serves the built React frontend from ``/`` (production single-service mode).
  * Exposes JSON endpoints under ``/api`` for stock data, multi-stock
    comparison, metric exploration, and a safe formula evaluator.

Environment variables:
  * ``ALLOWED_ORIGINS`` - comma-separated CORS origins (dev defaults applied).
  * ``FRONTEND_DIST``   - path to the built frontend (default ``frontend/dist``).
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from . import metrics_catalog, services
from .database import engine, get_db
from .evaluator import FormulaError, evaluate_expression
from . import models  # noqa: F401  (imported for Base metadata side-effect)

# Create database tables.
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Financial Dashboard API", version="2.0.0")

# --------------------------------------------------------------------------- #
# CORS
# --------------------------------------------------------------------------- #
_DEFAULT_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
_allowed = os.environ.get("ALLOWED_ORIGINS")
_origins = [o.strip() for o in _allowed.split(",") if o.strip()] if _allowed else _DEFAULT_ORIGINS

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- #
# Pydantic request models
# --------------------------------------------------------------------------- #
class CompareRequest(BaseModel):
    symbols: list[str]
    start: str
    end: str

    @field_validator("symbols")
    @classmethod
    def _non_empty(cls, v: list[str]) -> list[str]:
        cleaned = [s.strip().upper() for s in v if s and s.strip()]
        if not cleaned:
            raise ValueError("At least one symbol is required")
        return cleaned


class FormulaRequest(BaseModel):
    symbol: str
    start: str
    end: str
    expression: list[dict]


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _validate_date_range(start: str, end: str) -> tuple[str, str]:
    """Coerce and sanity-check the date range. Returns (start, end) strings."""
    try:
        start_dt = datetime.fromisoformat(start)
        end_dt = datetime.fromisoformat(end)
    except ValueError as exc:
        raise HTTPException(400, f"Invalid date format: {exc}") from exc

    if start_dt >= end_dt:
        raise HTTPException(400, "'start' must be before 'end'")

    # Cap the range to avoid multi-decade fetches that time out on Render's
    # free tier. 20 years is plenty for the stated use case (2010-2020+).
    if (end_dt - start_dt).days > 365 * 25:
        raise HTTPException(400, "Date range cannot exceed 25 years")

    # yfinance 'end' is exclusive; bump by one day so the requested end date
    # is actually included.
    end_inclusive = (end_dt + timedelta(days=1)).date().isoformat()
    return start_dt.date().isoformat(), end_inclusive


# --------------------------------------------------------------------------- #
# Health & metadata
# --------------------------------------------------------------------------- #
@app.get("/api")
@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "Financial Dashboard API", "version": "2.0.0"}


@app.get("/api/metrics")
def list_metrics() -> dict:
    """Return the catalog of all available fields for the UI dropdowns."""
    return {"metrics": metrics_catalog.as_dicts()}


# --------------------------------------------------------------------------- #
# Search
# --------------------------------------------------------------------------- #
@app.get("/api/search")
def search(q: str) -> dict:
    """Look up basic info for a symbol (uses cached ticker.info)."""
    if not q or not q.strip():
        raise HTTPException(400, "Query 'q' is required")
    info = services.fetch_info(q)
    return {
        "symbol": info.get("symbol", q.strip().upper()),
        "name": info.get("longName") or info.get("shortName") or q.strip().upper(),
        "exchange": info.get("exchange", "Unknown"),
        "currency": info.get("currency", "USD"),
        "type": info.get("quoteType", ""),
    }


# --------------------------------------------------------------------------- #
# Single stock history
# --------------------------------------------------------------------------- #
@app.get("/api/stock/{symbol}")
def get_stock(
    symbol: str,
    start: str = Query(..., description="ISO start date, e.g. 2010-01-01"),
    end: str = Query(..., description="ISO end date, e.g. 2020-12-31"),
    db: Session = Depends(get_db),
) -> dict:
    """Daily OHLCV history for a symbol over [start, end]."""
    start_s, end_s = _validate_date_range(start, end)

    services.save_search(db, symbol)

    try:
        hist = services.fetch_history(symbol, start_s, end_s)
    except services.DataFetchError as exc:
        raise HTTPException(503, str(exc)) from exc

    if hist.empty:
        return {"symbol": symbol.upper(), "start": start, "end": end, "data": []}

    # Keep the lightweight OHLCV shape for the basic chart.
    payload = []
    for date, row in hist.iterrows():
        payload.append({
            "date": _iso_date(date),
            "open": _num(row.get("Open")),
            "high": _num(row.get("High")),
            "low": _num(row.get("Low")),
            "close": _num(row.get("Close")),
            "adj_close": _num(row.get("Adj Close")),
            "volume": _num(row.get("Volume")),
        })
    return {"symbol": symbol.upper(), "start": start, "end": end, "data": payload}


@app.get("/api/stock/{symbol}/full")
def get_stock_full(
    symbol: str,
    start: str = Query(...),
    end: str = Query(...),
    db: Session = Depends(get_db),
) -> dict:
    """Full series: OHLCV + fundamentals + derived metrics for the Explore tab."""
    start_s, end_s = _validate_date_range(start, end)
    services.save_search(db, symbol)

    try:
        df = services.build_full_series(symbol, start_s, end_s)
    except services.DataFetchError as exc:
        raise HTTPException(503, str(exc)) from exc

    if df.empty:
        return {
            "symbol": symbol.upper(),
            "start": start,
            "end": end,
            "info": services.fetch_info(symbol),
            "data": [],
        }

    records = services.df_to_records(df)
    info = services.fetch_info(symbol)
    return {
        "symbol": symbol.upper(),
        "start": start,
        "end": end,
        "info": {
            "symbol": info.get("symbol"),
            "name": info.get("longName") or info.get("shortName"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "currency": info.get("currency"),
        },
        "data": records,
    }


@app.get("/api/stock/{symbol}/info")
def get_info(symbol: str) -> dict:
    """Raw company info (cached)."""
    info = services.fetch_info(symbol)
    if not info or info == {"symbol": symbol.upper()}:
        raise HTTPException(404, f"No info found for {symbol}")
    return info


# --------------------------------------------------------------------------- #
# Multi-stock comparison
# --------------------------------------------------------------------------- #
@app.post("/api/compare")
def compare(req: CompareRequest) -> dict:
    """Overlay multiple stocks: one fetch, per-symbol close series + info."""
    start_s, end_s = _validate_date_range(req.start, req.end)
    symbols = req.symbols

    try:
        hist = services.fetch_history(symbols, start_s, end_s)
    except services.DataFetchError as exc:
        raise HTTPException(503, str(exc)) from exc

    if hist.empty:
        return {"start": req.start, "end": req.end, "series": {}}

    series: dict[str, dict] = {}
    for sym in symbols:
        sub = _slice_symbol(hist, sym)
        if sub is None or sub.empty:
            series[sym] = {"data": [], "info": services.fetch_info(sym)}
            continue
        points = [
            {"date": _iso_date(d), "close": _num(r.get("Close"))}
            for d, r in sub.iterrows()
        ]
        series[sym] = {
            "info": {
                "symbol": sym,
                "name": _info_name(sym),
            },
            "data": points,
        }
    return {"start": req.start, "end": req.end, "series": series}


def _slice_symbol(hist: "object", symbol: str):
    """Extract one symbol's frame from a possibly-multi-index history."""
    # build_full_series returns a flat frame when only one symbol.
    if "Symbol" not in getattr(hist, "columns", []):
        return hist
    return hist[hist["Symbol"] == symbol].drop(columns=["Symbol"])


def _info_name(symbol: str) -> Optional[str]:
    info = services.fetch_info(symbol)
    return info.get("longName") or info.get("shortName") or symbol


# --------------------------------------------------------------------------- #
# Formula evaluation
# --------------------------------------------------------------------------- #
@app.post("/api/formula/evaluate")
def evaluate_formula(req: FormulaRequest) -> dict:
    """Evaluate a user-built formula over a stock's full series."""
    start_s, end_s = _validate_date_range(req.start, req.end)
    try:
        df = services.build_full_series(req.symbol, start_s, end_s)
    except services.DataFetchError as exc:
        raise HTTPException(503, str(exc)) from exc

    if df.empty:
        raise HTTPException(
            404, f"No data for {req.symbol} in [{req.start}, {req.end}]"
        )

    try:
        result = evaluate_expression(req.expression, df)
    except FormulaError as exc:
        raise HTTPException(400, str(exc)) from exc

    points = [
        {"date": _iso_date(d), "value": _num(v)}
        for d, v in result.items()
    ]
    stats = _series_stats(result)
    return {
        "symbol": req.symbol.upper(),
        "start": req.start,
        "end": req.end,
        "points": points,
        "stats": stats,
    }


def _series_stats(series) -> dict:
    """Summary statistics for the formula result."""
    if series is None or len(series) == 0:
        return {"count": 0}
    arr = series.dropna()
    if arr.empty:
        return {"count": 0}
    return {
        "count": int(len(arr)),
        "min": _num(arr.min()),
        "max": _num(arr.max()),
        "mean": _num(arr.mean()),
        "latest": _num(arr.iloc[-1]),
    }


# --------------------------------------------------------------------------- #
# Search history
# --------------------------------------------------------------------------- #
@app.get("/api/search/history")
def search_history(limit: int = 10, db: Session = Depends(get_db)) -> list[dict]:
    rows = services.get_search_history(db, limit)
    return [{"symbol": r.symbol, "search_date": r.search_date.isoformat()} for r in rows]


# --------------------------------------------------------------------------- #
# Scalar helpers
# --------------------------------------------------------------------------- #
def _num(value):
    """Coerce a numpy/pandas scalar to a JSON-friendly number (or None)."""
    if value is None:
        return None
    try:
        import math

        if isinstance(value, float) and math.isnan(value):
            return None
    except (TypeError, ValueError):
        pass
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    import math
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, 6)


def _iso_date(value) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    try:
        return pd_ts_to_date(value)
    except Exception:  # noqa: BLE001
        return str(value)


def pd_ts_to_date(value) -> str:
    import pandas as pd

    return pd.Timestamp(value).date().isoformat()


# --------------------------------------------------------------------------- #
# Static frontend serving (production single-service mode)
# --------------------------------------------------------------------------- #
# Mounted LAST so /api routes take precedence. We don't mount a StaticFiles app
# at "/" (that would shadow /api); instead a single catch-all route serves real
# files from the dist dir and falls back to index.html for SPA routes.
_frontend_dist = Path(os.environ.get("FRONTEND_DIST", "frontend/dist"))
_frontend_ready = _frontend_dist.exists() and (_frontend_dist / "index.html").exists()

# Some build configs emit hashed assets under dist/assets/. If that directory
# exists, mount it directly for efficient static serving with correct headers.
_assets_dir = _frontend_dist / "assets"
if _frontend_ready and _assets_dir.is_dir():
    app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")


@app.get("/{full_path:path}")
def spa_fallback(full_path: str):
    """Serve a built asset if it exists, otherwise return index.html (SPA).

    Skipped automatically when the frontend hasn't been built (see below).
    """
    if not _frontend_ready:
        return {
            "message": "Financial Dashboard API. Frontend not built yet.",
            "hint": "Run `npm run build` in frontend/, or set FRONTEND_DIST.",
        }
    # Guard against path traversal: only serve files inside the dist dir.
    candidate = (_frontend_dist / full_path).resolve()
    try:
        candidate.relative_to(_frontend_dist.resolve())
    except ValueError:
        return FileResponse(str(_frontend_dist / "index.html"))
    if full_path and candidate.is_file():
        return FileResponse(str(candidate))
    # Unknown path -> SPA entry point (client-side routing takes over).
    return FileResponse(str(_frontend_dist / "index.html"))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=False)
