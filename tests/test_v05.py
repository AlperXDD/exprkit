import io

import pytest

from exprkit import Evaluator, ExprError, Expression, evaluate
from exprkit.repl import run_lines


def error(src, **variables):
    with pytest.raises(ExprError) as info:
        evaluate(src, **variables)
    return info.value


@pytest.mark.parametrize(
    "src, value",
    [
        ("round(2.5)", 3),
        ("round(-2.5)", -3),
        ("round(3.5)", 4),
        ("round(0.125, 2)", 0.13),
        ("round(2.675, 2)", 2.68),
        ("round(1250, -2)", 1300),
        ("round(1e300, 2)", 1e300),
        ("round(1.5e-20, 20)", 2e-20),
    ],
)
def test_round_half_away_from_zero(src, value):
    assert evaluate(src) == value


@pytest.mark.parametrize("src", ["1__000", "1_", "1_.5", "1._5", "1_e3"])
def test_misplaced_underscores_are_rejected(src):
    assert error(src).message.startswith("malformed number")


def test_underscores_between_digits_still_work():
    assert evaluate("1_000.000_1") == 1000.0001


def test_did_you_mean():
    assert error("qyt * 2", qty=3).message == "unknown variable 'qyt'; did you mean qty?"
    assert error("sqr(4)").message == "unknown function 'sqr'; did you mean sqrt?"
    assert error("zzz + 1").message == "unknown variable 'zzz'"
    with pytest.raises(ExprError, match="did you mean price"):
        Expression("prise * 2").validate(["price", "qty"])
    with pytest.raises(ExprError, match="did you mean unit"):
        Expression("qty * unti").compile()({"qty": 1, "unit": 2})


def test_parenthesis_messages_point_at_the_problem():
    unclosed = error("max(1, (2 + 3)")
    assert (unclosed.message, unclosed.pos) == ("'(' is never closed", 3)
    extra = error("(1 + 2))")
    assert (extra.message, extra.pos) == ("')' has no matching '('", 7)


def test_missing_operator():
    assert error("2x", x=1).message == "missing operator before 'x' (write 2 * x)"
    assert error("(1 + 2)(3)").message == "missing operator before '('"


def test_caret():
    exc = error("2 + * 3")
    assert exc.caret("2 + * 3").splitlines() == ["  2 + * 3", "      ^"]
    assert ExprError("no position").caret("x") == "  x"


def test_repl_prints_a_caret():
    out = io.StringIO()
    run_lines(["qty = 3", "qyt * 2"], out)
    assert out.getvalue().splitlines()[1:] == [
        "error: unknown variable 'qyt'; did you mean qty?",
        "  qyt * 2",
        "  ^",
    ]


def test_min_max_message_names_the_function_once():
    with pytest.raises(ExprError, match=r"^max\(\): needs at least one argument"):
        Evaluator().eval("max()")
