"""exprkit - a safe math expression evaluator (no eval)."""

from .evaluator import Evaluator, evaluate
from .lexer import ExprError
from .parser import parse

__all__ = ["Evaluator", "ExprError", "evaluate", "parse"]
__version__ = "0.1.0"
