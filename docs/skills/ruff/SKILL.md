---
name: ruff
description: Lint and format the raaml Python sources with ruff in the development environment. Use when you check or fix lint findings, check or apply the code format, or change the ruff configuration.
---

# ruff

Ruff is the linter and the formatter of the project. The configuration is in `pyproject.toml` under `[tool.ruff]`; the parameters and their reasons are recorded in ADR-6 of `docs/DECISIONS.md`. Run all commands in the development environment (see the [dev-environment skill](../dev-environment/SKILL.md)).

## Check

```bash
.venv/bin/ruff check src tests
```

```bash
.venv/bin/ruff format --check src tests
```

`scripts/build-agent.sh` runs the lint, and `scripts/formatter-agent.sh` runs the format check.

## Fix

```bash
.venv/bin/ruff check --fix src tests
```

```bash
.venv/bin/ruff format src tests
```

## Rules

- Lint rule sets: the default pycodestyle and pyflakes rules, plus `I` (isort), `UP` (pyupgrade), and `B` (bugbear).
- Line length: 100. The formatter is `ruff format`, which is black compatible.
- Change the rule set or a parameter only with a clear reason, and record the change as an ADR. A configuration that ruff does not accept is a build failure.
