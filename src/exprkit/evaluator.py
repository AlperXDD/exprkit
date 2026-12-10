"""Evaluate an AST against a variable/function environment. No eval(), ever."""

from __future__ import annotations

import math
import operator
from collections.abc import Callable, Mapping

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
            return -value if node.op == "-" else value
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


def evaluate(src: str, **variables: float) -> float:
    """One-shot helper: ``evaluate("2 * x + 1", x=3) == 7``."""
    return Evaluator(variables).eval(src)
