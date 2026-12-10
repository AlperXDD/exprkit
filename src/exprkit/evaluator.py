"""Evaluate an AST against a variable/function environment. No eval(), ever."""

from __future__ import annotations

import math
import operator
from collections.abc import Callable, Iterable, Mapping

from .lexer import ExprError
from .parser import Assign, Binary, Call, Node, Num, Unary, Var, parse

MAX_EXPONENT = 10_000

DEFAULT_FUNCTIONS: dict[str, Callable[..., float]] = {
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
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
                raise ExprError(f"unknown variable {node.name!r}", node.pos) from None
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
            if isinstance(result, complex):
                raise ExprError("result is not a real number")
            return result
        if isinstance(node, Call) and node.name == "if" and "if" not in self.functions:
            if len(node.args) != 3:
                raise ExprError("if() takes exactly 3 arguments: condition, then, else", node.pos)
            cond, then, other = node.args
            return self.visit(then) if self.visit(cond) else self.visit(other)
        if isinstance(node, Call):
            fn = self.functions.get(node.name)
            if fn is None:
                raise ExprError(f"unknown function {node.name!r}", node.pos)
            args = [self.visit(a) for a in node.args]
            try:
                return float(fn(*args))
            except (TypeError, ValueError) as exc:
                raise ExprError(f"{node.name}(): {exc}", node.pos) from None
        if isinstance(node, Assign):
            if node.name in DEFAULT_CONSTANTS:
                raise ExprError(f"cannot assign to constant {node.name!r}")
            value = self.visit(node.value)
            self.variables[node.name] = value
            return value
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
                raise ExprError(f"unknown variable {node.name!r}", node.pos)
            if isinstance(node, Call) and node.name not in allowed_fns:
                raise ExprError(f"unknown function {node.name!r}", node.pos)

    def __call__(
        self, functions: Mapping[str, Callable[..., float]] | None = None, **variables: float
    ) -> float:
        return Evaluator(variables, functions).visit(self.tree)

    def __repr__(self) -> str:
        return f"Expression({self.source!r})"


def evaluate(src: str, **variables: float) -> float:
    """One-shot helper: ``evaluate("2 * x + 1", x=3) == 7``."""
    return Evaluator(variables).eval(src)
