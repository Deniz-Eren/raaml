---
name: pytest
description: Run the raaml test suite with pytest in the development environment. Use when you run tests, add a test, or debug a test failure.
---

# pytest

The test files are in `tests/` and follow the `test_<name>.py` naming rule from [CONVENTIONS.md](../../CONVENTIONS.md). Run all commands in the development environment (see the [dev-environment skill](../dev-environment/SKILL.md)).

## Run the tests

```bash
.venv/bin/pytest
```

`scripts/build-agent.sh` runs the suite as its test step, and the git pre-commit hook runs the build agent.

## Common commands

- Run one file: `.venv/bin/pytest tests/test_example.py`
- Run one test: `.venv/bin/pytest tests/test_example.py::test_name`
- Verbose output: `.venv/bin/pytest -v`
- Stop after the first failure: `.venv/bin/pytest -x`
- Show the output of `print` and logs: `.venv/bin/pytest -s`

## Add a test

Put the file in `tests/` with the name `test_<name>.py` and the test functions `test_<name>`. Use plain `assert` statements. Import the package under test as `raaml` (the editable install provides it). The suite must pass before you commit.
