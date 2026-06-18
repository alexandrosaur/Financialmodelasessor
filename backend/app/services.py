"""Stock data services wrapping yfinance.

This module is the single place that talks to Yahoo Finance. It exposes:
  * :func:`fetch_history`   - raw OHLCV history for one or more symbols.
  * :func:`fetch_info`      - company fundamentals for a symbol (cached).
  * :func:`build_full_series` - OHLCV + fundamentals + derived metrics, used by
    the Explore tab and the formula evaluator.

Derived metrics (daily return, volatility, moving averages, RSI, etc.) are
computed here so the formula evaluator and the Explore tab share one source of
truth.
"""
from __future__ import annotations

import math
import time
from datetime import datetime
from functools import lru_cache
from typing import Any, Iterable

import numpy as np
import pandas as pd
import yfinance as yf
from sqlalchemy.orm import Session
from yfinance.exceptions import YFRateLimitError

from . import models


# --------------------------------------------------------------------------- #
# Symbol validation
# --------------------------------------------------------------------------- #
def _clean_symbol(symbol: str) -> str:
    """Normalise a ticker symbol: uppercase, stripped, no whitespace."""
    return "".join(symbol.strip().upper().split())


class DataFetchError(Exception):
    """Raised when stock history cannot be fetched from the upstream provider."""


# --------------------------------------------------------------------------- #
# History fetching
# --------------------------------------------------------------------------- #
def _download_history(
    tickers: list[str],
    start: str,
    end: str,
    threads: bool = True,
) -> pd.DataFrame | None:
    """Download history via yfinance with optional retry and throttling."""
    max_attempts = 3
    for attempt in range(max_attempts):
        try:
            return yf.download(
                tickers=tickers,
                start=start,
                end=end,
                auto_adjust=False,
                actions=True,
                progress=False,
                threads=threads,
                group_by="column",
            )
        except YFRateLimitError as exc:
            if attempt < max_attempts - 1:
                delay = 2 ** attempt
                print(
                    f"[fetch_history] rate limited (attempt {attempt + 1}/{max_attempts}), retrying in {delay}s: {exc}"
                )
                time.sleep(delay)
                continue
            print(
                f"[fetch_history] rate limited after {max_attempts} attempts, falling back to sequential symbol fetch"
            )
            return None
        except Exception as exc:  # noqa: BLE001 - yfinance raises many things
            print(f"[fetch_history] yfinance error: {exc}")
            return None
    return None


def _fetch_history_sequentially(symbols: list[str], start: str, end: str) -> pd.DataFrame:
    """Fetch history one symbol at a time to preserve available data."""
    frames: dict[str, pd.DataFrame] = {}
    for symbol in symbols:
        hist = _download_history([symbol], start, end, threads=False)
        if hist is None or hist.empty:
            continue
        frames[symbol] = hist

    if not frames:
        return pd.DataFrame()
    if len(frames) == 1:
        return next(iter(frames.values()))

    out = pd.concat(frames, names=["Symbol", "Date"])
    out = out.reset_index(level=0)
    return out


def fetch_history(
    symbols: str | Iterable[str],
    start: str,
    end: str,
) -> pd.DataFrame:
    """Fetch daily OHLCV history via ``yf.download``.

    Always returns a DataFrame with a flattened column layout so callers don't
    have to deal with yfinance's MultiIndex:

        columns: Open, High, Low, Close, Adj Close, Volume, Dividends, Stock Splits
        index:   Date (tz-naive)
        For multiple symbols a 'Symbol' level is added to the index.

    Returns an empty DataFrame on failure (callers should handle empties).
    """
    if isinstance(symbols, str):
        sym_list = [_clean_symbol(symbols)]
    else:
        sym_list = [_clean_symbol(s) for s in symbols if s and s.strip()]
        sym_list = list(dict.fromkeys(sym_list))  # de-dup, preserve order

    if not sym_list:
        return pd.DataFrame()

    hist = _download_history(sym_list, start, end, threads=True)
    if hist is None or hist.empty:
        hist = _fetch_history_sequentially(sym_list, start, end)

    if hist is None or hist.empty:
        return pd.DataFrame()

    # Flatten the MultiIndex columns. yfinance returns columns like
    # (Open, AAPL) for multi-symbol or just "Open" for single-symbol.
    hist = _flatten_columns(hist, sym_list)

    # Normalise the index to tz-naive dates.
    if isinstance(hist.index, pd.DatetimeIndex):
        hist.index = pd.to_datetime(hist.index).tz_localize(None).normalize()
    hist.index.name = "Date"

    # Sort to be safe.
    hist = hist.sort_index()
    return hist


def _flatten_columns(hist: pd.DataFrame, symbols: list[str]) -> pd.DataFrame:
    """Collapse yfinance's MultiIndex columns into a flat frame per symbol."""
    # Single symbol, no MultiIndex -> nothing to do.
    if not isinstance(hist.columns, pd.MultiIndex):
        return hist.rename(columns=str.strip)

    frames: dict[str, pd.DataFrame] = {}
    for sym in symbols:
        if sym in hist.columns.get_level_values(1):
            sub = hist.xs(sym, level=1, axis=1)
            frames[sym] = sub

    if len(frames) == 1:
        # Single symbol: return flat frame.
        return next(iter(frames.values()))

    # Multiple symbols: add a Symbol level to the index.
    out = pd.concat(frames, names=["Symbol", "Date"])
    out = out.reset_index(level=0)
    return out


# --------------------------------------------------------------------------- #
# Company info (cached per-process to avoid throttling)
# --------------------------------------------------------------------------- #
_INFO_CACHE: dict[str, tuple[float, dict]] = {}
_INFO_TTL = 300.0  # seconds


def fetch_info(symbol: str) -> dict[str, Any]:
    """Return company fundamentals for ``symbol``.

    Cached in-process for ``_INFO_TTL`` seconds to avoid hammering Yahoo and
    getting rate-limited. Returns whatever fields Yahoo provides (may be
    partial) and always includes at least ``{'symbol': ...}``.
    """
    sym = _clean_symbol(symbol)
    now = time.time()
    cached = _INFO_CACHE.get(sym)
    if cached and (now - cached[0]) < _INFO_TTL:
        return cached[1]

    info: dict[str, Any] = {"symbol": sym}
    try:
        ticker = yf.Ticker(sym)
        fetched = ticker.info
        if isinstance(fetched, dict):
            # Keep only JSON-serialisable, non-NaN values.
            for key, value in fetched.items():
                if _is_serialisable(value):
                    info[key] = value
    except Exception as exc:  # noqa: BLE001
        print(f"[fetch_info] error for {sym}: {exc}")

    _INFO_CACHE[sym] = (now, info)
    return info


def _is_serialisable(value: Any) -> bool:
    """Best-effort check that a value is JSON-serialisable."""
    if isinstance(value, (str, int, bool)) or value is None:
        return True
    if isinstance(value, float):
        return not math.isnan(value)
    return False


# --------------------------------------------------------------------------- #
# Derived-metric computation
# --------------------------------------------------------------------------- #
# Fundamental fields pulled from ticker.info that we expose to the UI/formula
# engine. Keys map to human-friendly descriptions.
FUNDAMENTAL_FIELDS: dict[str, str] = {
    "marketCap": "Market capitalisation (current, USD)",
    "trailingPE": "Trailing P/E ratio",
    "forwardPE": "Forward P/E ratio",
    "forwardEps": "Forward earnings per share",
    "trailingEps": "Trailing earnings per share",
    "dividendYield": "Dividend yield (decimal)",
    "payoutRatio": "Payout ratio",
    "profitMargins": "Profit margin (decimal)",
    "sharesOutstanding": "Shares outstanding",
    "enterpriseToRevenue": "Enterprise value / revenue",
    "enterpriseToEbitda": "Enterprise value / EBITDA",
    "beta": "Beta vs. market",
    "fiftyTwoWeekHigh": "52-week high",
    "fiftyTwoWeekLow": "52-week low",
    "sector": "Sector",
    "industry": "Industry",
    "currency": "Currency",
    "longName": "Company name",
}


def build_full_series(symbol: str, start: str, end: str) -> pd.DataFrame:
    """Return a daily series with raw + fundamental + derived columns.

    Columns always present (when available):
        open, high, low, close, adj_close, volume, dividends, splits
    Fundamental columns (constant across dates): market_cap, trailing_pe,
        forward_pe, forward_eps, trailing_eps, dividend_yield, ...
    Derived columns: daily_return, log_return, cum_return, volatility_20,
        sma_20, sma_50, sma_200, ema_12, rsi_14, drawdown
    """
    sym = _clean_symbol(symbol)
    hist = fetch_history(sym, start, end)
    if hist.empty:
        return pd.DataFrame()

    df = pd.DataFrame(index=hist.index)
    df["open"] = hist["Open"]
    df["high"] = hist["High"]
    df["low"] = hist["Low"]
    df["close"] = hist["Close"]
    df["adj_close"] = hist.get("Adj Close", hist["Close"])
    df["volume"] = hist["Volume"]
    if "Dividends" in hist.columns:
        df["dividends"] = hist["Dividends"]
    if "Stock Splits" in hist.columns:
        df["splits"] = hist["Stock Splits"]

    _add_derived_metrics(df)
    _add_fundamentals(df, sym)

    df.index.name = "date"
    return df


def _add_derived_metrics(df: pd.DataFrame) -> None:
    """Mutates ``df`` to add computed columns based on price/volume."""
    close = df["close"]

    # Returns.
    df["daily_return"] = close.pct_change() * 100.0
    df["log_return"] = np.log(close / close.shift(1)) * 100.0
    df["cum_return"] = (close / close.iloc[0] - 1.0) * 100.0

    # Volatility (annualised, rolling 20-day std of log returns).
    df["volatility_20"] = (
        df["log_return"].rolling(20).std() * np.sqrt(252)
    )

    # Moving averages.
    for window in (20, 50, 200):
        df[f"sma_{window}"] = close.rolling(window).mean()
    df["ema_12"] = close.ewm(span=12, adjust=False).mean()

    # RSI (14-period Wilder's).
    df["rsi_14"] = _rsi(close, 14)

    # Drawdown from running max.
    running_max = close.cummax()
    df["drawdown"] = (close / running_max - 1.0) * 100.0


def _rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's Relative Strength Index."""
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(100.0)  # no loss -> RSI 100


def _add_fundamentals(df: pd.DataFrame, symbol: str) -> None:
    """Join constant fundamental fields onto every row of ``df``."""
    info = fetch_info(symbol)
    # Map yfinance info keys to our snake_case column names.
    mapping = {
        "marketCap": "market_cap",
        "trailingPE": "trailing_pe",
        "forwardPE": "forward_pe",
        "forwardEps": "forward_eps",
        "trailingEps": "trailing_eps",
        "dividendYield": "dividend_yield",
        "payoutRatio": "payout_ratio",
        "profitMargins": "profit_margins",
        "sharesOutstanding": "shares_outstanding",
        "enterpriseToRevenue": "enterprise_to_revenue",
        "enterpriseToEbitda": "enterprise_to_ebitda",
        "beta": "beta",
        "fiftyTwoWeekHigh": "fifty_two_week_high",
        "fiftyTwoWeekLow": "fifty_two_week_low",
        "sector": "sector",
        "industry": "industry",
        "currency": "currency",
        "longName": "long_name",
    }
    for info_key, col in mapping.items():
        if info_key in info:
            df[col] = info[info_key]


# --------------------------------------------------------------------------- #
# Search history
# --------------------------------------------------------------------------- #
def save_search(db: Session, symbol: str) -> None:
    """Persist a search to history (best-effort, never raises)."""
    try:
        db.add(models.SearchHistory(symbol=_clean_symbol(symbol)))
        db.commit()
    except Exception as exc:  # noqa: BLE001
        print(f"[save_search] error: {exc}")
        db.rollback()


def get_search_history(db: Session, limit: int = 10) -> list[models.SearchHistory]:
    try:
        return (
            db.query(models.SearchHistory)
            .order_by(models.SearchHistory.search_date.desc())
            .limit(limit)
            .all()
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[get_search_history] error: {exc}")
        return []


# --------------------------------------------------------------------------- #
# Serialization helpers
# --------------------------------------------------------------------------- #
def df_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert a DataFrame to a list of JSON-friendly dicts (ISO dates)."""
    if df is None or df.empty:
        return []

    # Reset the index so 'date'/'Date' becomes a column, then serialise.
    out = df.reset_index()
    # Unify the date column name.
    if "Date" in out.columns:
        out = out.rename(columns={"Date": "date"})
    if "Symbol" in out.columns:
        out = out.rename(columns={"Symbol": "symbol"})

    records: list[dict[str, Any]] = []
    for _, row in out.iterrows():
        record: dict[str, Any] = {}
        for col, value in row.items():
            record[col] = _json_value(value)
        records.append(record)
    return records


def _json_value(value: Any) -> Any:
    """Coerce a pandas/numpy scalar into a JSON-friendly Python value."""
    # Handle missing values first.
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if math.isnan(float(value)) else round(float(value), 6)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, pd.Timestamp):
        return value.date().isoformat()
    return value
