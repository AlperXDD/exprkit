import re

import pytest

from exprkit import ExprError, Expression, evaluate


@pytest.mark.parametrize(
    "src, expected",
    [
        ("3 > 2 > 1", 1.0),
        ("1 < 2 < 3", 1.0),
        ("1 < 3 < 2", 0.0),
        ("0 <= 5 <= 10", 1.0),
        ("3 > 2 == 1", 0.0),  # (3 > 2) and (2 == 1), like Python
        ("(3 > 2) == 1", 1.0),  # parentheses opt out of chaining
        ("1 == 1 == 1", 1.0),
        ("1 < 2 and 2 < 3 < 4", 1.0),
    ],
)
def test_comparison_chains(src, expected):
    assert evaluate(src) == expected


def test_chain_compiles_the_same():
    fn = Expression("lo <= x <= hi").compile()
    assert [fn({"lo": 0, "hi": 10, "x": x}) for x in (-1, 0, 5, 10, 11)] == [0.0, 1.0, 1.0, 1.0, 0.0]


@pytest.mark.parametrize(
    "src, message",
    [
        ("exp(1000)", "exp(): numeric overflow"),
        ("floor(1e400)", "floor(): numeric overflow"),
        ("1e308 * 10", "numeric overflow"),
        ("1e308 + 1e308", "numeric overflow"),
        ("max()", "at least one argument"),
        ("round(2.5, 0.5)", "whole number"),
        ("clamp(5, 10, 1)", "above upper bound"),
    ],
)
def test_errors_are_expr_errors(src, message):
    with pytest.raises(ExprError, match=re.escape(message)):
        evaluate(src)


@pytest.mark.parametrize("src", ["exp(1000)", "1e308 * 10"])
def test_compiled_path_raises_the_same(src):
    with pytest.raises(ExprError):
        Expression(src).compile()({})


@pytest.mark.parametrize(
    "src, expected",
    [
        ("round(2.567, 2)", 2.57),
        ("round(1234, -2)", 1200.0),
        ("min(7)", 7.0),
        ("max(3)", 3.0),
        ("clamp(15, 0, 10)", 10.0),
        ("clamp(-3, 0, 10)", 0.0),
        ("clamp(4, 0, 10)", 4.0),
    ],
)
def test_builtin_fixes_and_clamp(src, expected):
    assert evaluate(src) == pytest.approx(expected)
