# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.5.0] - 2026-12-12

### Added
- Did-you-mean for unknown variables and functions (`unknown variable 'qyt'; did you mean
  qty?`), in evaluation, `Expression.validate()` and compiled formulas.
- `ExprError.message` (text without the position) and `ExprError.caret(src)`; the REPL prints a
  caret under the error.
- Clearer syntax errors: an unclosed `(` is reported at the `(`, a stray `)` as having no match,
  `2x` as a missing operator (`write 2 * x`), and an expression that stops short as such.

### Changed
- `round()` rounds half away from zero on the decimal value, like a spreadsheet: `round(2.5)`
  is now `3` (was `2`) and `round(0.125, 2)` is `0.13` (was `0.12`).

### Fixed
- Misplaced underscores in numbers (`1__000`, `1_`, `1_.5`) were silently accepted; they are
  now a `malformed number` error, as in Python.
- `max()` with no arguments said "max(): max() needs at least one argument".

## [0.4.0] - 2026-12-12

### Added
- Comparison chains: `0 <= x <= 10` means `0 <= x and x <= 10`, as in maths and Python.
- `clamp(x, lo, hi)`.

### Changed
- `3 > 2 == 1` is now `(3 > 2) and (2 == 1)` (0), not `(3 > 2) == 1` (1). Parenthesise to
  compare a comparison's result.

### Fixed
- `3 > 2 > 1` gave 0: it compared `(3 > 2)`, i.e. 1, with 1.
- `exp(1000)` and `floor(1e400)` leaked a raw `OverflowError`; function results that
  overflow, or come out as `inf`/`nan`, are `ExprError`s now.
- `1e308 * 10` quietly returned `inf` while `10 ^ 400` raised; both are "numeric overflow".
- `round(x, 2)` failed because numbers are floats; `min(7)`/`max(7)` complained that a float
  is not iterable.

## [0.3.0] - 2026-12-11

### Added
- `Expression.compile(functions=None)` returns a closure-compiled callable taking one mapping;
  about 3x faster than the interpreter for many rows, with the same results and errors.

### Fixed
- Deeply nested or very long input (`((((…1))))`, `1+1+1+…`, `----1`) raised `RecursionError`.
  It is now an `ExprError`; limits are `MAX_DEPTH = 200` and `MAX_LENGTH = 10_000`.

## [0.2.0] - 2026-12-10

### Added
- `and`, `or` and `not` with short-circuit evaluation.
- Lazy `if(condition, then, else)`; only the chosen branch runs.
- `Expression`: parse a formula once, list its variables (`.names`) and functions,
  `validate()` it against what your app provides, and call it many times.

### Changed
- `and`, `or` and `not` are now reserved words and cannot be used as variable names.

## [0.1.0]

### Added
- First release: Pratt parser, evaluator, REPL, math functions and constants.
