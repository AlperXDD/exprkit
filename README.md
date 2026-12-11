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
| Comparison | `== != < > <= >=` → `1` or `0`; chains like `0 <= x <= 10` work as in maths |
| Logic | `and`, `or`, `not` (short-circuit, result `1` or `0`) |
| Conditional | `if(condition, then, else)` — only the chosen branch is evaluated |
| Grouping | `( )` |
| Variables | `x`, assignment `x = expr` (top level), `_` = last result in the REPL |
| Constants | `pi`, `e`, `tau` |
| Functions | `abs min max clamp round sqrt exp ln log log10 sin cos tan asin acos atan floor ceil hypot` |

Precedence follows math conventions: `-2^2 == -4`, `2^3^2 == 512`. Logic binds loosest:
`not a == b` is `not (a == b)`, and `and` binds tighter than `or`. Because evaluation
short-circuits, `qty > 0 and 100 / qty < 10` is safe when `qty` is 0.

Results are always finite real numbers: anything that would overflow to `inf`, turn into
`nan` or go complex is an `ExprError` instead, whether it comes from an operator or a function.

```text
>>> evaluate('3 > 2 > 1')
1.0
>>> evaluate('0 <= 12 <= 10')
0.0
>>> evaluate('clamp(140, 0, 100)')
100.0
>>> evaluate('round(19.999, 2)')
20.0
>>> evaluate('exp(1000)')
ExprError: exp(): numeric overflow at position 0
>>> evaluate('1e308 * 10')
ExprError: numeric overflow
```

```text
$ exprkit
> qty = 12
12
> unit = 4.5
4.5
> if(qty >= 10, unit * qty * 0.9, unit * qty)
48.6
> qty > 0 and 100 / qty < 10
1
```

### Errors that point at the problem

A formula typed by a person usually fails on a typo. Errors carry the position, and the REPL
draws a caret under it; unknown names get a did-you-mean from the variables and functions in
scope, and an unclosed `(` is reported where it opens, not at the end of the line:

```text
$ exprkit
> qty = 12
12
> qyt * 4.5
error: unknown variable 'qyt'; did you mean qty?
  qyt * 4.5
  ^
> round(2.5) + round(0.125, 2)
3.13
> max(qty, (2 + 3)
error: '(' is never closed
  max(qty, (2 + 3)
     ^
> 2qty
error: missing operator before 'qty' (write 2 * qty)
  2qty
   ^
```

`ExprError.message` is the text without the position and `ExprError.caret(src)` draws the two
lines, for showing the same thing in your own UI.

`round()` rounds half away from zero on the number as written, the way spreadsheets do:
`round(2.5)` is `3` and `round(0.125, 2)` is `0.13` (Python's own `round` gives `2` and `0.12`).

## Formulas from users: parse once, validate early

`Expression` parses a formula once, tells you which variables it needs, and checks it against
what your app can provide — so a typo is rejected when the user saves the formula, not at 3 a.m.
when the nightly job runs it:

```python
from exprkit import Expression, ExprError

formula = Expression("price * qantity + shipping")
sorted(formula.names)  # ['price', 'qantity', 'shipping']

try:
    formula.validate(variables=["price", "quantity", "shipping"])
except ExprError as err:
    print(err, err.pos)  # unknown variable 'qantity' at position 8   8

total = Expression("price * quantity + shipping")
for order in orders:  # the AST is reused, nothing is re-parsed
    total(price=order.price, quantity=order.qty, shipping=4.99)
```

`validate()` also accepts your custom `functions`; call-time functions are passed with
`expr(functions={...}, **variables)`.

## Many rows: `compile()`

`Expression.compile()` turns the tree into nested closures once, then evaluates a mapping per call
with no per-node dispatch — same results and errors, about 3× faster:

```python
price = Expression("if(qty >= 10, unit * qty * 0.9, unit * qty) * if(member, 0.95, 1)").compile()
totals = [price(row) for row in rows]  # rows: dicts with qty, unit, member
```

```text
interpreted: 0.26s  compiled: 0.08s  (3.4x faster) for 100,000 rows
```

## Safety

- Only the node types above exist; names resolve to your variables and functions, nothing else
- Exponents are capped (`MAX_EXPONENT`) so `9^9^9` can't hang the process
- Input is limited to `MAX_LENGTH` (10,000) characters and `MAX_DEPTH` (200) levels of nesting,
  so `((((…1))))` or `1+1+1+…` from a hostile user is an `ExprError`, not a `RecursionError`
  that takes down the request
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
