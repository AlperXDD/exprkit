# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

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
