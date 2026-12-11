"""A Pratt (top-down operator precedence) parser producing a small AST."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Union

from .lexer import ExprError, Token, tokenize


@dataclass(frozen=True)
class Num:
    value: float


@dataclass(frozen=True)
class Var:
    name: str
    pos: int


@dataclass(frozen=True)
class Unary:
    op: str
    operand: Node


@dataclass(frozen=True)
class Binary:
    op: str
    left: Node
    right: Node


@dataclass(frozen=True)
class Call:
    name: str
    args: tuple[Node, ...]
    pos: int


@dataclass(frozen=True)
class Assign:
    name: str
    value: Node


Node = Union[Num, Var, Unary, Binary, Call, Assign]

# binding power: (left, right). Right-assoc ops have right < left.
_INFIX = {
    "or": (4, 5),
    "and": (6, 7),
    "==": (10, 11),
    "!=": (10, 11),
    "<": (10, 11),
    ">": (10, 11),
    "<=": (10, 11),
    ">=": (10, 11),
    "+": (20, 21),
    "-": (20, 21),
    "*": (30, 31),
    "/": (30, 31),
    "%": (30, 31),
    "^": (51, 50),
    "**": (51, 50),
}
MAX_DEPTH = 200  # deeper trees are rejected, so hostile input can't exhaust the Python stack
MAX_LENGTH = 10_000  # characters

_PREFIX_BP = 40  # binds looser than ^, so -2^2 == -4
_NOT_BP = 8  # `not a == b` means `not (a == b)`
KEYWORDS = frozenset({"and", "or", "not"})
COMPARISONS = frozenset({"==", "!=", "<", ">", "<=", ">="})


def _is_infix(tok: Token) -> bool:
    return (tok.kind == "OP" or (tok.kind == "NAME" and tok.text in ("and", "or"))) and tok.text in _INFIX


class Parser:
    def __init__(self, src: str) -> None:
        self.tokens = list(tokenize(src))
        self.i = 0

    @property
    def tok(self) -> Token:
        return self.tokens[self.i]

    def advance(self) -> Token:
        tok = self.tokens[self.i]
        self.i += 1
        return tok

    def close(self, opener: Token) -> None:
        """Consume the ')' matching `opener`, or explain what's in the way."""
        if self.tok.kind == "RPAREN":
            self.advance()
            return
        if self.tok.kind == "EOF":
            raise ExprError("'(' is never closed", opener.pos)
        raise ExprError(f"expected ')' or an operator, got {self.tok.text!r}", self.tok.pos)

    def _trailing(self) -> ExprError:
        tok, before = self.tok, self.tokens[self.i - 1]
        if tok.kind == "RPAREN":
            return ExprError("')' has no matching '('", tok.pos)
        if tok.kind in ("NUM", "NAME", "LPAREN") and before.kind in ("NUM", "NAME", "RPAREN"):
            example = f" (write {before.text} * {tok.text})" if "(" not in before.text + tok.text else ""
            return ExprError(f"missing operator before {tok.text!r}{example}", tok.pos)
        return ExprError(f"unexpected {tok.text!r}", tok.pos)

    def parse(self) -> Node:
        # assignment: NAME '=' expr  (only at top level)
        if self.tok.kind == "NAME" and self.tok.text not in KEYWORDS and self.tokens[self.i + 1].text == "=":
            name = self.advance().text
            self.advance()
            node: Node = Assign(name, self.expr(0))
        else:
            node = self.expr(0)
        if self.tok.kind != "EOF":
            raise self._trailing()
        return node

    def expr(self, min_bp: int) -> Node:
        left = self.prefix()
        last_compared: Node | None = None  # right side of the previous comparison in a chain
        while _is_infix(self.tok):
            lbp, rbp = _INFIX[self.tok.text]
            if lbp < min_bp:
                break
            op = self.advance().text
            right = self.expr(rbp)
            if op in COMPARISONS and last_compared is not None:
                # a < b < c means (a < b) and (b < c), as in maths and Python
                left = Binary("and", left, Binary(op, last_compared, right))
            else:
                left = Binary("^" if op == "**" else op, left, right)
            last_compared = right if op in COMPARISONS else None
        return left

    def prefix(self) -> Node:
        tok = self.advance()
        if tok.kind == "NUM":
            try:
                return Num(float(tok.text))
            except ValueError:
                raise ExprError(f"malformed number {tok.text!r}", tok.pos) from None
        if tok.kind == "NAME" and tok.text == "not":
            return Unary("not", self.expr(_NOT_BP))
        if tok.kind == "NAME" and tok.text in KEYWORDS:
            raise ExprError(f"unexpected keyword {tok.text!r}", tok.pos)
        if tok.kind == "NAME":
            if self.tok.kind == "LPAREN":
                opener = self.advance()
                args: list[Node] = []
                if self.tok.kind != "RPAREN":
                    args.append(self.expr(0))
                    while self.tok.kind == "COMMA":
                        self.advance()
                        args.append(self.expr(0))
                self.close(opener)
                return Call(tok.text, tuple(args), tok.pos)
            return Var(tok.text, tok.pos)
        if tok.kind == "OP" and tok.text in "+-":
            return Unary(tok.text, self.expr(_PREFIX_BP))
        if tok.kind == "LPAREN":
            inner = self.expr(0)
            self.close(tok)
            return inner
        if tok.kind == "EOF":
            raise ExprError("the expression ends too early", tok.pos)
        raise ExprError(f"unexpected {tok.text!r}", tok.pos)


def _depth(node: Node) -> int:
    """Tree depth without recursion (left-deep chains like 1+1+1+... are built by a loop)."""
    deepest, stack = 0, [(node, 1)]
    while stack:
        current, level = stack.pop()
        deepest = max(deepest, level)
        if isinstance(current, Unary):
            stack.append((current.operand, level + 1))
        elif isinstance(current, Binary):
            stack.extend(((current.left, level + 1), (current.right, level + 1)))
        elif isinstance(current, Call):
            stack.extend((arg, level + 1) for arg in current.args)
        elif isinstance(current, Assign):
            stack.append((current.value, level + 1))
    return deepest


def parse(src: str) -> Node:
    """Parse `src` into an AST, rejecting input that is too long or too deeply nested.

    >>> parse("(" * 500 + "1" + ")" * 500)
    Traceback (most recent call last):
    exprkit.lexer.ExprError: expression is nested too deeply (limit 200)
    """
    if len(src) > MAX_LENGTH:
        raise ExprError(f"expression is too long ({len(src)} characters, limit {MAX_LENGTH})")
    try:
        tree = Parser(src).parse()
    except RecursionError:
        raise ExprError(f"expression is nested too deeply (limit {MAX_DEPTH})") from None
    if _depth(tree) > MAX_DEPTH:
        raise ExprError(f"expression is nested too deeply (limit {MAX_DEPTH})")
    return tree
