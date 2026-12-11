"""Tiny calculator REPL: `python -m exprkit` or `exprkit "1 + 2"`."""

from __future__ import annotations

import sys
from collections.abc import Iterable, Sequence
from typing import TextIO

from .evaluator import Evaluator
from .lexer import ExprError


def format_number(value: float) -> str:
    if value == int(value) and abs(value) < 1e15:
        return str(int(value))
    return f"{value:.12g}"


def run_lines(lines: Iterable[str], out: TextIO, interactive: bool = False) -> int:
    ev = Evaluator()
    errors = 0
    if interactive:
        out.write("> ")
        out.flush()
    for raw in lines:
        line = raw.strip()
        if line in ("exit", "quit"):
            break
        if line == "vars":
            for name, value in sorted(ev.variables.items()):
                print(f"{name} = {format_number(value)}", file=out)
        elif line:
            try:
                result = ev.eval(line)
                ev.variables["_"] = result
                print(format_number(result), file=out)
            except ExprError as exc:
                errors += 1
                print(f"error: {exc.message}", file=out)
                if exc.pos is not None:
                    print(exc.caret(line), file=out)
        if interactive:
            out.write("> ")
            out.flush()
    return 1 if errors else 0


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv:
        return run_lines([" ".join(argv)], sys.stdout)
    return run_lines(sys.stdin, sys.stdout, interactive=sys.stdin.isatty())


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
