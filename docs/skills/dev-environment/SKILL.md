---
name: dev-environment
description: Set up, enter and use the isolated development environment of raaml. Use before you build, test, lint or format, when you add dependencies, or when environment problems occur.
---

# Development Environment

**Type:** Native (Python venv)

The environment is a Python virtual environment in `.venv/` at the project root. The project needs Python 3.12 or newer; it is developed on Python 3.14.

## Setup

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -e ".[dev]"
```

The first command creates the environment. The second installs the project in editable mode together with the development tools (pytest, ruff). The versions of the tools are pinned in `pyproject.toml`.

## Use

Activate the environment for interactive work:

```bash
source .venv/bin/activate
```

Or call the binaries directly with `.venv/bin/<tool>` (for example `.venv/bin/pytest`). The scripts in `scripts/` use the environment automatically. For the commands of each tool, see the pip, pytest, and ruff skills.

## Dependencies

- Runtime dependencies are in `[project] dependencies` of `pyproject.toml`. The development tools are in `[project.optional-dependencies] dev`, with exact version pins.
- After you add a dependency: run `.venv/bin/pip install -e ".[dev]"` again, and record the new third-party component in Section 2 of `docs/THIRD-PARTY-NOTICES.md`.

## Troubleshooting

| Symptom | Correction |
|---|---|
| `command not found` for pytest or ruff | Activate the environment (`source .venv/bin/activate`) or call `.venv/bin/<tool>` |
| `import raaml` fails | The editable install is missing or stale. Run `.venv/bin/pip install -e ".[dev]"` |
| Checksum failure for `vendor/omg-raaml` | Run `scripts/fetch-omg-specs.sh` to re-download and verify the reference files |
| Python version too old | The project needs Python 3.12 or newer. Check `python3 --version` |
