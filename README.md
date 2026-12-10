# exprkit

[![CI](https://github.com/AlperXDD/exprkit/actions/workflows/ci.yml/badge.svg)](https://github.com/AlperXDD/exprkit/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-3776AB?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-0-success)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
![License](https://img.shields.io/badge/license-MIT-blue)

A safe math expression evaluator for Python. User-supplied formulas (pricing rules, spreadsheet-like
fields, config values) get parsed into an AST and evaluated by a tiny interpreter — `eval()` is never
involved, so there is nothing to escape from.

```python
from exprkit import evaluate, Evaluator

evaluate("2 * pi * r", r=1.5)  # 9.42477796076938
evaluate("max(price * 0.9, price - 5)", price=40)  # 36.0

ev = Evaluator(functions={"vat": lambda x: x * 1.2})
ev.eval("base = 120")
ev.eval("vat(base) - 10")  # 134.0
```

```text
$ exprkit
> x = 4
4
> x ^ 2 + sqrt(x)
18
> _ / 0
error: division by zero
```

## Language

| | |
| --- | --- |
| Numbers | `42`, `3.14`, `.5`, `1e-3`, `1_000_000` |
| Arithmetic | `+ - * / %`, power `^` or `**` (right-associative) |
| Comparison | `== != < > <= >=` → `1` or `0` |
| Grouping | `( )` |
| Variables | `x`, assignment `x = expr` (top level), `_` = last result in the REPL |
| Constants | `pi`, `e`, `tau` |
| Functions | `abs min max round sqrt exp ln log log10 sin cos tan asin acos atan floor ceil hypot` |

Precedence follows math conventions: `-2^2 == -4`, `2^3^2 == 512`.

## Safety

- Only the node types above exist; names resolve to your variables and functions, nothing else
- Exponents are capped (`MAX_EXPONENT`) so `9^9^9` can't hang the process
- Complex results, overflow and division by zero raise `ExprError`
- Every error carries a `pos` for pointing at the bad character in a UI

## How it works

1. `lexer.py` — hand-written tokenizer
2. `parser.py` — Pratt parser with a binding-power table (~100 lines)
3. `evaluator.py` — AST walker with pluggable variables/functions

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
