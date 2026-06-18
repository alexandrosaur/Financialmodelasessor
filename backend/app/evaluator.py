"""Safe formula evaluator.

The Formula tab lets a user build an expression like
``close / forward_eps`` from a controlled vocabulary of fields and operators.
This module evaluates such an expression against a pandas DataFrame **without**
ever calling ``eval``/``exec`` or constructing arbitrary Python. The expression
is parsed from a token list into a small AST and then walked recursively.

Grammar (classic recursive-descent, operator precedence):

    expr   := term (('+' | '-') term)*
    term   := factor (('*' | '/') factor)*
    factor := number | field | '(' expr ')' | '-' factor

Supported tokens (sent from the UI):
    {'type': 'num',   'value': <float>}
    {'type': 'field', 'value': <column name>}
    {'type': 'op',    'value': '+' | '-' | '*' | '/'}
    {'type': 'lparen'}
    {'type': 'rparen'}
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Union

import pandas as pd


class FormulaError(ValueError):
    """Raised when an expression cannot be parsed or evaluated."""


# A value during evaluation is either a Python number (for constants) or a
# pandas Series aligned to the date index (for fields and computations).
Value = Union[float, pd.Series]


@dataclass
class Number:
    value: float


@dataclass
class Field:
    name: str


@dataclass
class UnaryMinus:
    operand: Any


@dataclass
class BinOp:
    op: str
    left: Any
    right: Any


# --------------------------------------------------------------------------- #
# Parser
# --------------------------------------------------------------------------- #
class _Parser:
    """Recursive-descent parser turning a token list into an AST."""

    def __init__(self, tokens: list[dict]) -> None:
        self.tokens = tokens
        self.pos = 0

    def _peek(self) -> dict | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _advance(self) -> dict:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def _expect(self, token_type: str) -> dict:
        tok = self._peek()
        if tok is None or tok.get("type") != token_type:
            raise FormulaError(f"Expected {token_type!r} but got {tok!r}")
        return self._advance()

    def parse(self) -> Any:
        if not self.tokens:
            raise FormulaError("Empty expression")
        node = self._expr()
        if self.pos != len(self.tokens):
            raise FormulaError(f"Unexpected trailing token: {self._peek()!r}")
        return node

    def _expr(self) -> Any:
        node = self._term()
        while True:
            tok = self._peek()
            if tok and tok["type"] == "op" and tok["value"] in ("+", "-"):
                self._advance()
                node = BinOp(tok["value"], node, self._term())
            else:
                return node

    def _term(self) -> Any:
        node = self._factor()
        while True:
            tok = self._peek()
            if tok and tok["type"] == "op" and tok["value"] in ("*", "/"):
                self._advance()
                node = BinOp(tok["value"], node, self._factor())
            else:
                return node

    def _factor(self) -> Any:
        tok = self._peek()
        if tok is None:
            raise FormulaError("Unexpected end of expression")

        if tok["type"] == "op" and tok["value"] == "-":
            self._advance()
            return UnaryMinus(self._factor())
        if tok["type"] == "op" and tok["value"] == "+":
            self._advance()
            return self._factor()
        if tok["type"] == "num":
            self._advance()
            return Number(float(tok["value"]))
        if tok["type"] == "field":
            self._advance()
            return Field(tok["value"])
        if tok["type"] == "lparen":
            self._advance()
            node = self._expr()
            self._expect("rparen")
            return node

        raise FormulaError(f"Unexpected token: {tok!r}")


def parse(tokens: list[dict]) -> Any:
    """Parse a token list into an AST. Raises :class:`FormulaError` on bad input."""
    _validate_tokens(tokens)
    return _Parser(tokens).parse()


def _validate_tokens(tokens: list[dict]) -> None:
    """Reject malformed token structures before parsing."""
    if not isinstance(tokens, list):
        raise FormulaError("Expression must be a list of tokens")
    allowed_ops = {"+", "-", "*", "/"}
    for tok in tokens:
        if not isinstance(tok, dict) or "type" not in tok:
            raise FormulaError(f"Malformed token: {tok!r}")
        ttype = tok["type"]
        if ttype == "op":
            if tok.get("value") not in allowed_ops:
                raise FormulaError(f"Unsupported operator: {tok!r}")
        elif ttype in ("num", "field"):
            if "value" not in tok:
                raise FormulaError(f"Token missing 'value': {tok!r}")
        elif ttype in ("lparen", "rparen"):
            pass
        else:
            raise FormulaError(f"Unknown token type: {tok!r}")


# --------------------------------------------------------------------------- #
# Evaluator
# --------------------------------------------------------------------------- #
def evaluate(node: Any, df: pd.DataFrame) -> Value:
    """Evaluate a parsed AST against ``df``.

    Field names must exist as columns in ``df``. Division by zero yields
    ``NaN`` (propagated through pandas) rather than raising.
    """
    if isinstance(node, Number):
        return node.value

    if isinstance(node, Field):
        if node.name not in df.columns:
            available = ", ".join(sorted(df.columns))
            raise FormulaError(
                f"Unknown field '{node.name}'. Available: {available}"
            )
        return df[node.name]

    if isinstance(node, UnaryMinus):
        operand = evaluate(node.operand, df)
        return -operand

    if isinstance(node, BinOp):
        left = evaluate(node.left, df)
        right = evaluate(node.right, df)
        return _apply_binop(node.op, left, right)

    raise FormulaError(f"Cannot evaluate node: {node!r}")


def _apply_binop(op: str, left: Value, right: Value) -> Value:
    if op == "+":
        return left + right
    if op == "-":
        return left - right
    if op == "*":
        return left * right
    if op == "/":
        # pandas handles /0 by producing inf/nan; we convert inf to nan so the
        # chart simply shows a gap instead of a broken axis.
        result = left / right
        if isinstance(result, pd.Series):
            return result.replace([float("inf"), float("-inf")], pd.NA)
        if isinstance(result, float) and math_isinf(result):
            return float("nan")
        return result
    raise FormulaError(f"Unsupported operator: {op}")


def math_isinf(value: float) -> bool:
    import math

    return math.isinf(value)


def evaluate_expression(
    tokens: list[dict], df: pd.DataFrame
) -> pd.Series:
    """End-to-end: parse + evaluate, returning the resulting Series.

    Strips leading NaNs so the chart starts at the first computable point.
    """
    node = parse(tokens)
    result = evaluate(node, df)
    if isinstance(result, pd.Series):
        series = result.copy()
    else:
        # A pure-constant expression (e.g. "2 + 3") -> broadcast over the index.
        series = pd.Series([float(result)] * len(df), index=df.index)
    series = series.dropna()
    return series


def collect_field_names(tokens: list[dict]) -> list[str]:
    """Return the distinct field names referenced in a token list.

    Useful for pre-fetch validation in the API layer.
    """
    names: list[str] = []
    seen: set[str] = set()
    for tok in tokens:
        if tok.get("type") == "field":
            name = tok["value"]
            if name not in seen:
                seen.add(name)
                names.append(name)
    return names
