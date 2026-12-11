import math

import pytest

from exprkit import ExprError, Expression, evaluate, parse
from exprkit.parser import MAX_DEPTH, MAX_LENGTH


@pytest.mark.parametrize(
    "src",
    [
        "(" * 3000 + "1" + ")" * 3000,
        "-" * 3000 + "1",
        "2^" * 2000 + "2",
        "not " * 1500 + "1",
        "1+" * 3000 + "1",
        "f(" * 1000 + "1" + ")" * 1000,
    ],
)
def test_hostile_nesting_is_an_expr_error_not_a_crash(src):
    with pytest.raises(ExprError, match=r"too deeply|too long"):
        evaluate(src)


def test_reasonable_nesting_still_works():
    assert evaluate("(" * 150 + "1" + ")" * 150) == 1
    assert evaluate("+".join(["1"] * (MAX_DEPTH - 1))) == MAX_DEPTH - 1


def test_length_limit():
    with pytest.raises(ExprError, match="too long"):
        parse("1" * (MAX_LENGTH + 1))


CASES = [
    ("2 * pi * r", {"r": 1.5}),
    ("if(qty >= 10, unit * qty * 0.9, unit * qty)", {"qty": 12, "unit": 4.5}),
    ("if(qty >= 10, unit * qty * 0.9, unit * qty)", {"qty": 3, "unit": 4.5}),
    ("qty > 0 and 100 / qty < 10", {"qty": 0}),
    ("not a or b", {"a": 1, "b": 0}),
    ("-x ^ 2 + max(x, 3) % 2", {"x": 5}),
    ("sqrt(hypot(a, b)) >= 2", {"a": 3, "b": 4}),
]


@pytest.mark.parametrize("src, env", CASES)
def test_compiled_matches_interpreter(src, env):
    expr = Expression(src)
    assert expr.compile()(env) == pytest.approx(expr(**env))


def test_compiled_errors_match():
    fn = Expression("a / b").compile()
    with pytest.raises(ExprError, match="division by zero"):
        fn({"a": 1, "b": 0})
    with pytest.raises(ExprError, match="unknown variable 'b'"):
        fn({"a": 1})
    with pytest.raises(ExprError, match="unknown function 'nope'"):
        Expression("nope(1)").compile()
    with pytest.raises(ExprError, match="sqrt"):
        Expression("sqrt(x)").compile()({"x": -1})


def test_compiled_custom_functions_and_constants():
    fn = Expression("vat(price) + pi - pi").compile({"vat": lambda x: x * 1.2})
    assert fn({"price": 100}) == pytest.approx(120)
    # a variable named like a constant wins, as with the interpreter
    assert Expression("e").compile()({"e": 2}) == 2
    assert Expression("e").compile()({}) == math.e


def test_assignment_cannot_be_compiled():
    with pytest.raises(ExprError, match="assignments"):
        Expression("x = 1").compile()
