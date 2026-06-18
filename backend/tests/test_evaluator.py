"""Unit tests for the formula evaluator.

Run:  cd backend && python -m pytest tests/ -v
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from app.evaluator import (
    FormulaError,
    _Parser,
    collect_field_names,
    evaluate,
    evaluate_expression,
    parse,
)


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
@pytest.fixture()
def sample_df() -> pd.DataFrame:
    """A minimal 3-row DataFrame with a few columns to test against."""
    return pd.DataFrame(
        {
            "close": [100.0, 105.0, 110.0],
            "open": [99.0, 104.0, 108.0],
            "volume": [1_000_000, 1_200_000, 900_000],
            "forward_eps": [10.0, 10.5, 11.0],
        },
        index=pd.date_range("2024-01-01", periods=3),
    )


# --------------------------------------------------------------------------- #
# Parser tests
# --------------------------------------------------------------------------- #
class TestParser:
    def test_single_field(self):
        node = parse([{"type": "field", "value": "close"}])
        assert node.name == "close"

    def test_constant(self):
        node = parse([{"type": "num", "value": 42.5}])
        assert node.value == 42.5

    def test_binary_add(self):
        node = parse([
            {"type": "field", "value": "close"},
            {"type": "op", "value": "+"},
            {"type": "num", "value": 1},
        ])
        assert isinstance(node, dict) or hasattr(node, "op")

    def test_precedence_mul_before_add(self):
        # "close + 1 * 2" should parse as close + (1 * 2), not (close + 1) * 2
        node = parse([
            {"type": "field", "value": "close"},
            {"type": "op", "value": "+"},
            {"type": "num", "value": 1},
            {"type": "op", "value": "*"},
            {"type": "num", "value": 2},
        ])
        # The top-level node should be a BinOp with '+' (addition), and the
        # right child should be a BinOp with '*' (multiplication).
        assert node.op == "+"
        # left should be a field, right should be the multiply
        assert isinstance(node.left, type(parse([{"type": "field", "value": "x"}])))
        assert node.right.op == "*"

    def test_parens_override_precedence(self):
        # "(close + 1) * 2" — parens force the add to happen first
        node = parse([
            {"type": "lparen"},
            {"type": "field", "value": "close"},
            {"type": "op", "value": "+"},
            {"type": "num", "value": 1},
            {"type": "rparen"},
            {"type": "op", "value": "*"},
            {"type": "num", "value": 2},
        ])
        assert node.op == "*"
        assert node.left.op == "+"

    def test_unary_minus(self):
        node = parse([
            {"type": "op", "value": "-"},
            {"type": "field", "value": "close"},
        ])

    def test_empty_raises(self):
        with pytest.raises(FormulaError, match="Empty expression"):
            parse([])

    def test_bad_token_type_raises(self):
        with pytest.raises(FormulaError, match="Unknown token type"):
            parse([{"type": "bogus", "value": "x"}])

    def test_unsupported_operator_raises(self):
        with pytest.raises(FormulaError, match="Unsupported operator"):
            parse([
                {"type": "field", "value": "close"},
                {"type": "op", "value": "^"},
                {"type": "num", "value": 2},
            ])

    def test_trailing_token_raises(self):
        with pytest.raises(FormulaError, match="Unexpected trailing"):
            parse([
                {"type": "num", "value": 1},
                {"type": "op", "value": "+"},
                {"type": "num", "value": 2},
                {"type": "num", "value": 3},
            ])

    def test_mismatched_parens_raises(self):
        with pytest.raises(FormulaError, match="rparen"):
            parse([
                {"type": "lparen"},
                {"type": "num", "value": 1},
            ])

    def test_non_list_raises(self):
        with pytest.raises(FormulaError, match="must be a list"):
            parse("not a list")  # type: ignore[arg-type]

    def test_malformed_token_raises(self):
        with pytest.raises(FormulaError, match="Malformed token"):
            parse([42])  # type: ignore[list-item]


# --------------------------------------------------------------------------- #
# Evaluator tests
# --------------------------------------------------------------------------- #
class TestEvaluate:
    def test_field_returns_series(self, sample_df):
        node = parse([{"type": "field", "value": "close"}])
        result = evaluate(node, sample_df)
        assert isinstance(result, pd.Series)
        assert list(result) == [100.0, 105.0, 110.0]

    def test_num_returns_float(self, sample_df):
        node = parse([{"type": "num", "value": 3.14}])
        result = evaluate(node, sample_df)
        assert result == 3.14

    def test_add_field_and_constant(self, sample_df):
        node = parse([
            {"type": "field", "value": "close"},
            {"type": "op", "value": "+"},
            {"type": "num", "value": 10},
        ])
        result = evaluate(node, sample_df)
        expected = [110.0, 115.0, 120.0]
        for r, e in zip(result, expected):
            assert abs(r - e) < 1e-9

    def test_subtraction(self, sample_df):
        node = parse([
            {"type": "field", "value": "close"},
            {"type": "op", "value": "-"},
            {"type": "field", "value": "open"},
        ])
        # high doesn't exist; use close - open
        node = parse([
            {"type": "field", "value": "close"},
            {"type": "op", "value": "-"},
            {"type": "field", "value": "open"},
        ])
        result = evaluate(node, sample_df)
        assert list(result) == [1.0, 1.0, 2.0]

    def test_multiplication(self, sample_df):
        # close * volume -> daily turnover
        node = parse([
            {"type": "field", "value": "close"},
            {"type": "op", "value": "*"},
            {"type": "field", "value": "volume"},
        ])
        result = evaluate(node, sample_df)
        expected = [100_000_000, 126_000_000, 99_000_000]
        for r, e in zip(result, expected):
            assert abs(r - e) < 1.0

    def test_division(self, sample_df):
        # close / forward_eps -> forward P/E
        node = parse([
            {"type": "field", "value": "close"},
            {"type": "op", "value": "/"},
            {"type": "field", "value": "forward_eps"},
        ])
        result = evaluate(node, sample_df)
        expected = [10.0, 10.0, 10.0]
        for r, e in zip(result, expected):
            assert abs(r - e) < 1e-9

    def test_complex_expression(self, sample_df):
        # (close + open) / 2
        node = parse([
            {"type": "lparen"},
            {"type": "field", "value": "close"},
            {"type": "op", "value": "+"},
            {"type": "field", "value": "open"},
            {"type": "rparen"},
            {"type": "op", "value": "/"},
            {"type": "num", "value": 2},
        ])
        result = evaluate(node, sample_df)
        expected = [99.5, 104.5, 109.0]
        for r, e in zip(result, expected):
            assert abs(r - e) < 1e-9

    def test_division_by_zero_produces_null(self, sample_df):
        # close / 0 -> nullish (NaN or NA), not an exception
        node = parse([
            {"type": "field", "value": "close"},
            {"type": "op", "value": "/"},
            {"type": "num", "value": 0},
        ])
        result = evaluate(node, sample_df)
        for r in result:
            assert pd.isna(r)

    def test_unknown_field_raises(self, sample_df):
        node = parse([{"type": "field", "value": "nonexistent"}])
        with pytest.raises(FormulaError, match="Unknown field"):
            evaluate(node, sample_df)

    def test_unary_minus(self, sample_df):
        node = parse([
            {"type": "op", "value": "-"},
            {"type": "field", "value": "close"},
        ])
        result = evaluate(node, sample_df)
        assert list(result) == [-100.0, -105.0, -110.0]


# --------------------------------------------------------------------------- #
# evaluate_expression (end-to-end)
# --------------------------------------------------------------------------- #
class TestEvaluateExpression:
    def test_basic(self, sample_df):
        tokens = [
            {"type": "field", "value": "close"},
            {"type": "op", "value": "*"},
            {"type": "num", "value": 2},
        ]
        result = evaluate_expression(tokens, sample_df)
        assert isinstance(result, pd.Series)
        assert len(result) == 3
        assert list(result) == [200.0, 210.0, 220.0]

    def test_drops_nan(self, sample_df):
        # All values should be valid here; but division by zero creates NaNs.
        tokens = [
            {"type": "field", "value": "close"},
            {"type": "op", "value": "/"},
            {"type": "num", "value": 0},
        ]
        result = evaluate_expression(tokens, sample_df)
        # Should be empty (all NaN dropped)
        assert len(result) == 0


# --------------------------------------------------------------------------- #
# collect_field_names
# --------------------------------------------------------------------------- #
class TestCollectFieldNames:
    def test_basic(self):
        tokens = [
            {"type": "field", "value": "close"},
            {"type": "op", "value": "/"},
            {"type": "field", "value": "forward_eps"},
        ]
        assert collect_field_names(tokens) == ["close", "forward_eps"]

    def test_no_fields(self):
        assert collect_field_names([{"type": "num", "value": 1}]) == []

    def test_deduplicates(self):
        tokens = [
            {"type": "field", "value": "close"},
            {"type": "op", "value": "+"},
            {"type": "field", "value": "close"},
        ]
        assert collect_field_names(tokens) == ["close"]
