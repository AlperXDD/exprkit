"""Turn an expression string into tokens."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass


class ExprError(ValueError):
    """Any lexing, parsing or evaluation error, with the source position."""

    def __init__(self, message: str, pos: int | None = None) -> None:
        super().__init__(message if pos is None else f"{message} at position {pos}")
        self.message = message
        self.pos = pos

    def caret(self, src: str, indent: str = "  ") -> str:
        """The source with a ``^`` under the error position (just the source if there is none).

        >>> print(ExprError("unexpected '*'", 4).caret("2 + * 3"))
          2 + * 3
              ^
        """
        if self.pos is None:
            return indent + src
        return f"{indent}{src}\n{indent}{' ' * self.pos}^"


@dataclass(frozen=True)
class Token:
    kind: str  # NUM, NAME, OP, LPAREN, RPAREN, COMMA, EOF
    text: str
    pos: int


_TWO_CHAR_OPS = {"**", "==", "!=", "<=", ">="}
_ONE_CHAR_OPS = set("+-*/%^<>=")


def tokenize(src: str) -> Iterator[Token]:
    i, n = 0, len(src)
    while i < n:
        ch = src[i]
        if ch.isspace():
            i += 1
        elif ch.isdigit() or (ch == "." and i + 1 < n and src[i + 1].isdigit()):
            start = i
            while i < n and (src[i].isdigit() or src[i] in "._"):
                i += 1
            mantissa = src[start:i]
            if "__" in mantissa or mantissa.endswith("_") or "_." in mantissa or "._" in mantissa:
                # same rule as Python: one underscore, only between digits
                raise ExprError(f"malformed number {mantissa!r}", start)
            if i < n and src[i] in "eE":
                j = i + 1
                if j < n and src[j] in "+-":
                    j += 1
                if j < n and src[j].isdigit():
                    i = j
                    while i < n and src[i].isdigit():
                        i += 1
            text = src[start:i]
            if text.count(".") > 1:
                raise ExprError(f"malformed number {text!r}", start)
            yield Token("NUM", text.replace("_", ""), start)
        elif ch.isalpha() or ch == "_":
            start = i
            while i < n and (src[i].isalnum() or src[i] == "_"):
                i += 1
            yield Token("NAME", src[start:i], start)
        elif src[i : i + 2] in _TWO_CHAR_OPS:
            yield Token("OP", src[i : i + 2], i)
            i += 2
        elif ch in _ONE_CHAR_OPS:
            yield Token("OP", ch, i)
            i += 1
        elif ch == "(":
            yield Token("LPAREN", ch, i)
            i += 1
        elif ch == ")":
            yield Token("RPAREN", ch, i)
            i += 1
        elif ch == ",":
            yield Token("COMMA", ch, i)
            i += 1
        else:
            raise ExprError(f"unexpected character {ch!r}", i)
    yield Token("EOF", "", n)
