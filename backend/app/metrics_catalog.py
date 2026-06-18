"""Catalog of all fields available to the Explore tab and formula builder.

Each entry carries the column name (as it appears in the DataFrame produced by
:func:`services.build_full_series`), a human label, a description, the unit,
and the axis "kind" used by the frontend to decide which Y axis to plot on
(``price`` / ``percent`` / ``count`` / ``ratio`` / ``currency`` / ``text``).
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Literal


AxisKind = Literal["price", "percent", "count", "ratio", "currency", "text"]


@dataclass
class MetricDef:
    key: str           # column name in the DataFrame
    label: str         # short UI label
    description: str   # longer explanation
    unit: str          # e.g. "$", "%", "shares", ""
    axis: AxisKind     # groups metrics onto shared chart axes
    category: str      # grouping in the UI: Price / Volume / Returns / ...


# Category constants (keep stable for frontend filtering).
CAT_PRICE = "Price"
CAT_VOLUME = "Volume & Corporate Actions"
CAT_RETURNS = "Returns"
CAT_VOLATILITY = "Volatility & Risk"
CAT_TREND = "Trend Indicators"
CAT_MOMENTUM = "Momentum"
CAT_FUNDAMENTAL = "Fundamentals"
CAT_REFERENCE = "Reference"


CATALOG: list[MetricDef] = [
    # --- Price ---
    MetricDef("open", "Open", "Opening price", "$", "price", CAT_PRICE),
    MetricDef("high", "High", "Intraday high", "$", "price", CAT_PRICE),
    MetricDef("low", "Low", "Intraday low", "$", "price", CAT_PRICE),
    MetricDef("close", "Close", "Closing price", "$", "price", CAT_PRICE),
    MetricDef("adj_close", "Adj. Close", "Dividend/split-adjusted close", "$", "price", CAT_PRICE),

    # --- Volume & corporate actions ---
    MetricDef("volume", "Volume", "Shares traded", "shares", "count", CAT_VOLUME),
    MetricDef("dividends", "Dividends", "Cash dividend per share", "$", "price", CAT_VOLUME),
    MetricDef("splits", "Splits", "Stock split ratio", "ratio", "ratio", CAT_VOLUME),

    # --- Returns ---
    MetricDef("daily_return", "Daily Return", "Day-over-day % change", "%", "percent", CAT_RETURNS),
    MetricDef("log_return", "Log Return", "Logarithmic daily return", "%", "percent", CAT_RETURNS),
    MetricDef("cum_return", "Cumulative Return", "Total % change since first day", "%", "percent", CAT_RETURNS),

    # --- Volatility & risk ---
    MetricDef("volatility_20", "Volatility (20d)", "Annualised rolling 20-day volatility", "%", "percent", CAT_VOLATILITY),
    MetricDef("drawdown", "Drawdown", "% below running peak", "%", "percent", CAT_VOLATILITY),

    # --- Trend indicators ---
    MetricDef("sma_20", "SMA 20", "20-day simple moving average", "$", "price", CAT_TREND),
    MetricDef("sma_50", "SMA 50", "50-day simple moving average", "$", "price", CAT_TREND),
    MetricDef("sma_200", "SMA 200", "200-day simple moving average", "$", "price", CAT_TREND),
    MetricDef("ema_12", "EMA 12", "12-day exponential moving average", "$", "price", CAT_TREND),

    # --- Momentum ---
    MetricDef("rsi_14", "RSI (14)", "Relative Strength Index", "", "ratio", CAT_MOMENTUM),

    # --- Fundamentals (constant across dates; from ticker.info) ---
    MetricDef("market_cap", "Market Cap", "Current market capitalisation", "$", "currency", CAT_FUNDAMENTAL),
    MetricDef("trailing_pe", "Trailing P/E", "Trailing price/earnings", "ratio", "ratio", CAT_FUNDAMENTAL),
    MetricDef("forward_pe", "Forward P/E", "Forward price/earnings", "ratio", "ratio", CAT_FUNDAMENTAL),
    MetricDef("forward_eps", "Forward EPS", "Forward earnings per share", "$", "price", CAT_FUNDAMENTAL),
    MetricDef("trailing_eps", "Trailing EPS", "Trailing earnings per share", "$", "price", CAT_FUNDAMENTAL),
    MetricDef("dividend_yield", "Dividend Yield", "Dividend yield", "%", "percent", CAT_FUNDAMENTAL),
    MetricDef("payout_ratio", "Payout Ratio", "Earnings paid as dividends", "ratio", "ratio", CAT_FUNDAMENTAL),
    MetricDef("profit_margins", "Profit Margin", "Net profit margin", "%", "percent", CAT_FUNDAMENTAL),
    MetricDef("shares_outstanding", "Shares Outstanding", "Total shares outstanding", "shares", "count", CAT_FUNDAMENTAL),
    MetricDef("enterprise_to_revenue", "EV/Revenue", "Enterprise value / revenue", "ratio", "ratio", CAT_FUNDAMENTAL),
    MetricDef("enterprise_to_ebitda", "EV/EBITDA", "Enterprise value / EBITDA", "ratio", "ratio", CAT_FUNDAMENTAL),
    MetricDef("beta", "Beta", "Sensitivity vs. market", "ratio", "ratio", CAT_FUNDAMENTAL),
    MetricDef("fifty_two_week_high", "52w High", "52-week high", "$", "price", CAT_FUNDAMENTAL),
    MetricDef("fifty_two_week_low", "52w Low", "52-week low", "$", "price", CAT_FUNDAMENTAL),

    # --- Reference (text) ---
    MetricDef("sector", "Sector", "GICS sector", "", "text", CAT_REFERENCE),
    MetricDef("industry", "Industry", "Industry classification", "", "text", CAT_REFERENCE),
    MetricDef("currency", "Currency", "Trading currency", "", "text", CAT_REFERENCE),
    MetricDef("long_name", "Company Name", "Full company name", "", "text", CAT_REFERENCE),
]


def as_dicts() -> list[dict]:
    """Serialise the catalog to plain dicts for the JSON API."""
    return [asdict(m) for m in CATALOG]


def keys() -> set[str]:
    """Set of valid column keys (for fast lookup)."""
    return {m.key for m in CATALOG}
