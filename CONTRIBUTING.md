# Contributing

Useful contributions include new safe tools, stricter approval examples, and
planners that are tested against the existing budget and approval rules.

## Setup

```bash
pip install -e ".[dev]"
```

## Before opening a pull request

```bash
ruff check src tests
ruff format --check src tests
pytest -q
```

## Guidelines

- Any tool that changes state must be declared `risk="write"`.
- Do not add `eval()`, `exec()` or shell calls to a built-in tool.
- A new planner must pass the existing agent tests when used with the `Agent`.
- Update `docs/ARCHITECTURE.md` when you change the run lifecycle or the gate order.
- Add a line to `CHANGELOG.md` under "Unreleased".
