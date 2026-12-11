"""Evaluate an AST against a variable/function environment. No eval(), ever."""

from __future__ import annotations

import difflib
import math
import operator
from collections.abc import Callable, Iterable, Mapping
from decimal import ROUND_HALF_UP, Context, Decimal, InvalidOperation

from .lexer import ExprError
from .parser import Assign, Binary, Call, Node, Num, Unary, Var, parse

MAX_EXPONENT = 10_000


def _round(x: float, digits: float = 0) -> float:
    """Round half away from zero, on the number as written, like a spreadsheet does.

    Python's round() gives round(2.5) == 2 and round(0.125, 2) == 0.12, which looks like a bug
    to anyone typing a formula.

    >>> _round(2.5), _round(-2.5), _round(0.125, 2), _round(1250, -2)
    (3.0, -3.0, 0.13, 1300.0)
    """
    if digits != int(digits):
        raise ValueError("digits must be a whole number")
    digits = int(digits)
    try:
        exact = Decimal(repr(float(x)))
        step = Decimal(1).scaleb(-digits)
        return float(exact.quantize(step, rounding=ROUND_HALF_UP, context=_ROUNDING))
    except InvalidOperation:  # far more digits than a float has: nothing to round
        return round(x, digits)


_ROUNDING = Context(prec=60)


def _min(*args: float) -> float:
    if not args:
        raise ValueError("needs at least one argument")
    return min(args)


def _max(*args: float) -> float:
    if not args:
        raise ValueError("needs at least one argument")
    return max(args)


def _unknown(kind: str, name: str, known: Iterable[str], pos: int | None) -> ExprError:
    """`unknown variable 'qyt'; did you mean qty?`"""
    close = difflib.get_close_matches(name, sorted(set(known)), n=1, cutoff=0.6)
    hint = f"; did you mean {close[0]}?" if close else ""
    return ExprError(f"unknown {kind} {name!r}{hint}", pos)


def _clamp(x: float, lo: float, hi: float) -> float:
    if lo > hi:
        raise ValueError(f"lower bound {lo:g} is above upper bound {hi:g}")
    return min(max(x, lo), hi)


DEFAULT_FUNCTIONS: dict[str, Callable[..., float]] = {
    "abs": abs,
    "min": _min,
    "max": _max,
    "clamp": _clamp,
    "round": _round,
    "sqrt": math.sqrt,
    "exp": math.exp,
    "ln": math.log,
    "log10": math.log10,
    "log": lambda x, base=math.e: math.log(x, base),
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "floor": math.floor,
    "ceil": math.ceil,
    "hypot": math.hypot,
}
DEFAULT_CONSTANTS = {"pi": math.pi, "e": math.e, "tau": math.tau}


def _pow(a: float, b: float) -> float:
    if abs(b) > MAX_EXPONENT:
        raise ExprError(f"exponent too large ({b:g})")
    return a**b


def _finite(value: float) -> float:
    """Results must be real, finite numbers: 1e308 * 10 is an overflow, not inf."""
    if isinstance(value, complex):
        raise ExprError("result is not a real number")
    if math.isinf(value):
        raise ExprError("numeric overflow")
    if math.isnan(value):
        raise ExprError("result is not a number")
    return value


_BINARY: dict[str, Callable[[float, float], float]] = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "/": operator.truediv,
    "%": operator.mod,
    "^": _pow,
    "==": lambda a, b: float(a == b),
    "!=": lambda a, b: float(a != b),
    "<": lambda a, b: float(a < b),
    ">": lambda a, b: float(a > b),
    "<=": lambda a, b: float(a <= b),
    ">=": lambda a, b: float(a >= b),
}


def _call(fn: Callable[..., float], name: str, pos: int, args: list[float]) -> float:
    try:
        result = float(fn(*args))
    except (TypeError, ValueError) as exc:
        raise ExprError(f"{name}(): {exc}", pos) from None
    except OverflowError:
        raise ExprError(f"{name}(): numeric overflow", pos) from None
    try:
        return _finite(result)
    except ExprError as exc:
        raise ExprError(f"{name}(): {exc.args[0]}", pos) from None


class Evaluator:
    def __init__(
        self,
        variables: Mapping[str, float] | None = None,
        functions: Mapping[str, Callable[..., float]] | None = None,
    ) -> None:
        self.variables: dict[str, float] = {**DEFAULT_CONSTANTS, **(variables or {})}
        self.functions: dict[str, Callable[..., float]] = {**DEFAULT_FUNCTIONS, **(functions or {})}

    def eval(self, src: str) -> float:
        return self.visit(parse(src))

    def visit(self, node: Node) -> float:
        if isinstance(node, Num):
            return node.value
        if isinstance(node, Var):
            try:
                return self.variables[node.name]
            except KeyError:
                raise _unknown("variable", node.name, self.variables, node.pos) from None
        if isinstance(node, Unary):
            value = self.visit(node.operand)
            if node.op == "not":
                return float(not value)
            return -value if node.op == "-" else value
        if isinstance(node, Binary) and node.op in ("and", "or"):
            # short-circuit, so `x != 0 and 1 / x > 2` never divides by zero
            left = self.visit(node.left)
            if node.op == "and":
                return float(bool(left) and bool(self.visit(node.right)))
            return float(bool(left) or bool(self.visit(node.right)))
        if isinstance(node, Binary):
            left, right = self.visit(node.left), self.visit(node.right)
            try:
                result = _BINARY[node.op](left, right)
            except ZeroDivisionError:
                raise ExprError("division by zero") from None
            except OverflowError:
                raise ExprError("numeric overflow") from None
            return _finite(result)
        if isinstance(node, Call) and node.name == "if" and "if" not in self.functions:
            if len(node.args) != 3:
                raise ExprError("if() takes exactly 3 arguments: condition, then, else", node.pos)
            cond, then, other = node.args
            return self.visit(then) if self.visit(cond) else self.visit(other)
        if isinstance(node, Call):
            fn = self.functions.get(node.name)
            if fn is None:
                raise _unknown("function", node.name, [*self.functions, "if"], node.pos)
            args = [self.visit(a) for a in node.args]
            return _call(fn, node.name, node.pos, args)
        if isinstance(node, Assign):
            if node.name in DEFAULT_CONSTANTS:
                raise ExprError(f"cannot assign to constant {node.name!r}")
            value = self.visit(node.value)
            self.variables[node.name] = value
            return value
        raise TypeError(f"unknown node {node!r}")  # pragma: no cover


Compiled = Callable[[Mapping[str, float]], float]


def _compile(node: Node, functions: Mapping[str, Callable[..., float]]) -> Compiled:
    """Turn a tree into nested closures: same semantics as Evaluator.visit, no per-node dispatch."""
    if isinstance(node, Num):
        value = node.value
        return lambda env: value
    if isinstance(node, Var):
        name, pos = node.name, node.pos
        constant = DEFAULT_CONSTANTS.get(name)

        def var(env: Mapping[str, float]) -> float:
            try:
                return env[name]
            except KeyError:
                if constant is not None:
                    return constant
                raise _unknown("variable", name, env, pos) from None

        return var
    if isinstance(node, Unary):
        operand = _compile(node.operand, functions)
        if node.op == "not":
            return lambda env: float(not operand(env))
        if node.op == "-":
            return lambda env: -operand(env)
        return operand
    if isinstance(node, Binary):
        left, right = _compile(node.left, functions), _compile(node.right, functions)
        if node.op == "and":
            return lambda env: float(bool(left(env)) and bool(right(env)))
        if node.op == "or":
            return lambda env: float(bool(left(env)) or bool(right(env)))
        op = _BINARY[node.op]

        def binary(env: Mapping[str, float]) -> float:
            try:
                result = op(left(env), right(env))
            except ZeroDivisionError:
                raise ExprError("division by zero") from None
            except OverflowError:
                raise ExprError("numeric overflow") from None
            return _finite(result)

        return binary
    if isinstance(node, Call) and node.name == "if" and "if" not in functions:
        if len(node.args) != 3:
            raise ExprError("if() takes exactly 3 arguments: condition, then, else", node.pos)
        cond, then, other = (_compile(a, functions) for a in node.args)
        return lambda env: then(env) if cond(env) else other(env)
    if isinstance(node, Call):
        fn = functions.get(node.name)
        if fn is None:
            raise _unknown("function", node.name, [*functions, "if"], node.pos)
        args = [_compile(a, functions) for a in node.args]
        fname, pos = node.name, node.pos

        def call(env: Mapping[str, float]) -> float:
            return _call(fn, fname, pos, [a(env) for a in args])

        return call
    if isinstance(node, Assign):
        raise ExprError("assignments cannot be compiled; compile the right-hand side instead")
    raise TypeError(f"unknown node {node!r}")  # pragma: no cover


def _walk(node: Node):
    yield node
    if isinstance(node, Unary):
        yield from _walk(node.operand)
    elif isinstance(node, Binary):
        yield from _walk(node.left)
        yield from _walk(node.right)
    elif isinstance(node, Call):
        for arg in node.args:
            yield from _walk(arg)
    elif isinstance(node, Assign):
        yield from _walk(node.value)


class Expression:
    """A formula parsed once and evaluated many times.

    >>> price = Expression("if(qty >= 10, unit * qty * 0.9, unit * qty)")
    >>> sorted(price.names)
    ['qty', 'unit']
    >>> price(unit=4, qty=10)
    36.0
    """

    def __init__(self, src: str) -> None:
        self.source = src
        self.tree = parse(src)
        nodes = list(_walk(self.tree))
        self.names = frozenset(
            n.name for n in nodes if isinstance(n, Var) and n.name not in DEFAULT_CONSTANTS
        )
        self.function_names = frozenset(n.name for n in nodes if isinstance(n, Call))

    def validate(
        self,
        variables: Iterable[str] = (),
        functions: Mapping[str, Callable[..., float]] | Iterable[str] = (),
    ) -> None:
        """Raise ExprError (with position) for the first unknown variable or function.

        Use it when a user saves a formula, long before it is evaluated with real data."""
        allowed_vars = set(variables) | set(DEFAULT_CONSTANTS)
        allowed_fns = set(functions) | set(DEFAULT_FUNCTIONS) | {"if"}
        for node in sorted(_walk(self.tree), key=lambda n: getattr(n, "pos", -1)):
            if isinstance(node, Var) and node.name not in allowed_vars:
                raise _unknown("variable", node.name, allowed_vars, node.pos)
            if isinstance(node, Call) and node.name not in allowed_fns:
                raise _unknown("function", node.name, allowed_fns, node.pos)

    def __call__(
        self, functions: Mapping[str, Callable[..., float]] | None = None, **variables: float
    ) -> float:
        return Evaluator(variables, functions).visit(self.tree)

    def compile(self, functions: Mapping[str, Callable[..., float]] | None = None) -> Compiled:
        """Return a fast callable taking one mapping of variables, for evaluating many rows.

        Unknown functions are reported now; unknown variables when the callable runs.

        >>> total = Expression("qty * unit * (1 - discount)").compile()
        >>> total({"qty": 2, "unit": 5, "discount": 0}), total({"qty": 4, "unit": 5, "discount": 0.5})
        (10.0, 10.0)
        """
        return _compile(self.tree, {**DEFAULT_FUNCTIONS, **(functions or {})})

    def __repr__(self) -> str:
        return f"Expression({self.source!r})"


def evaluate(src: str, **variables: float) -> float:
    """One-shot helper: ``evaluate("2 * x + 1", x=3) == 7``."""
    return Evaluator(variables).eval(src)
