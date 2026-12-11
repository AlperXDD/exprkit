"""exprkit - a safe math expression evaluator (no eval)."""

from .evaluator import Evaluator, Expression, evaluate
from .lexer import ExprError
from .parser import parse

__all__ = ["Evaluator", "ExprError", "Expression", "evaluate", "parse"]
__version__ = "0.4.0"
