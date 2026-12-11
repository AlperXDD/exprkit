import io
import math

import pytest

from exprkit import Evaluator, ExprError, evaluate
from exprkit.lexer import tokenize
from exprkit.parser import Binary, Num, parse
from exprkit.repl import format_number, run_lines


def test_tokenizer_numbers_and_ops():
    kinds = [(t.kind, t.text) for t in tokenize("1_000 + .5e-1**x")]
    assert kinds == [
        ("NUM", "1000"),
        ("OP", "+"),
        ("NUM", ".5e-1"),
        ("OP", "**"),
        ("NAME", "x"),
        ("EOF", ""),
    ]


@pytest.mark.parametrize(
    "src, expected",
    [
        ("1 + 2 * 3", 7),
        ("(1 + 2) * 3", 9),
        ("2 ^ 3 ^ 2", 512),  # right associative
        ("-2 ^ 2", -4),  # unary binds looser than ^
        ("2 ** -1", 0.5),
        ("10 % 4 - 7 / 2", -1.5),
        ("(3 > 2) == 1", 1),
        ("max(1, 5, 3) + abs(-2)", 7),
        ("log(8, 2)", 3),
        ("sqrt(16) + floor(2.7)", 6),
    ],
)
def test_evaluate(src, expected):
    assert evaluate(src) == pytest.approx(expected)


def test_constants_and_variables():
    assert evaluate("2 * pi * r", r=1) == pytest.approx(math.tau)


def test_ast_shape():
    assert parse("1 + 2") == Binary("+", Num(1.0), Num(2.0))


def test_assignment_persists_in_evaluator():
    ev = Evaluator()
    ev.eval("rate = 0.2")
    assert ev.eval("100 * (1 + rate)") == pytest.approx(120)
    with pytest.raises(ExprError, match="constant"):
        ev.eval("pi = 3")


def test_custom_functions():
    ev = Evaluator(functions={"double": lambda x: 2 * x})
    assert ev.eval("double(21)") == 42


@pytest.mark.parametrize(
    "src, message",
    [
        ("1 +", "the expression ends too early at position 3"),
        ("(1 + 2", "'(' is never closed at position 0"),
        ("2 $ 3", "unexpected character"),
        ("foo + 1", "unknown variable 'foo'"),
        ("bar(1)", "unknown function 'bar'"),
        ("1 / 0", "division by zero"),
        ("2 ^ 100000", "exponent too large"),
        ("sqrt(-1)", "sqrt()"),
        ("(-8) ^ 0.5", "not a real number"),
        ("1 2", "missing operator before '2' (write 1 "),
        ("1.2.3", "malformed number"),
    ],
)
def test_errors(src, message):
    with pytest.raises(ExprError, match=message.replace("(", r"\(").replace(")", r"\)")):
        evaluate(src)


def test_error_has_position():
    with pytest.raises(ExprError) as info:
        evaluate("1 + foo")
    assert info.value.pos == 4


def test_no_python_eval_escape():
    with pytest.raises(ExprError):
        evaluate("__import__('os')")


def test_format_number():
    assert format_number(3.0) == "3"
    assert format_number(1 / 3) == "0.333333333333"


def test_repl_session():
    out = io.StringIO()
    code = run_lines(["x = 4", "x ^ 2", "_ + 1", "oops(", "quit", "1"], out)
    lines = out.getvalue().splitlines()
    assert lines[:3] == ["4", "16", "17"]
    assert lines[3:] == ["error: the expression ends too early", "  oops(", "       ^"]
    assert code == 1
