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
_PREFIX_BP = 40  # binds looser than ^, so -2^2 == -4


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

    def expect(self, kind: str) -> Token:
        if self.tok.kind != kind:
            got = self.tok.text or "end of input"
            raise ExprError(f"expected {kind.lower()}, got {got!r}", self.tok.pos)
        return self.advance()

    def parse(self) -> Node:
        # assignment: NAME '=' expr  (only at top level)
        if self.tok.kind == "NAME" and self.tokens[self.i + 1].text == "=":
            name = self.advance().text
            self.advance()
            node: Node = Assign(name, self.expr(0))
        else:
            node = self.expr(0)
        if self.tok.kind != "EOF":
            raise ExprError(f"unexpected {self.tok.text!r}", self.tok.pos)
        return node

    def expr(self, min_bp: int) -> Node:
        left = self.prefix()
        while self.tok.kind == "OP" and self.tok.text in _INFIX:
            lbp, rbp = _INFIX[self.tok.text]
            if lbp < min_bp:
                break
            op = self.advance().text
            left = Binary("^" if op == "**" else op, left, self.expr(rbp))
        return left

    def prefix(self) -> Node:
        tok = self.advance()
        if tok.kind == "NUM":
            try:
                return Num(float(tok.text))
            except ValueError:
                raise ExprError(f"malformed number {tok.text!r}", tok.pos) from None
        if tok.kind == "NAME":
            if self.tok.kind == "LPAREN":
                self.advance()
                args: list[Node] = []
                if self.tok.kind != "RPAREN":
                    args.append(self.expr(0))
                    while self.tok.kind == "COMMA":
                        self.advance()
                        args.append(self.expr(0))
                self.expect("RPAREN")
                return Call(tok.text, tuple(args), tok.pos)
            return Var(tok.text, tok.pos)
        if tok.kind == "OP" and tok.text in "+-":
            return Unary(tok.text, self.expr(_PREFIX_BP))
        if tok.kind == "LPAREN":
            inner = self.expr(0)
            self.expect("RPAREN")
            return inner
        raise ExprError(f"unexpected {tok.text or 'end of input'!r}", tok.pos)


def parse(src: str) -> Node:
    return Parser(src).parse()
