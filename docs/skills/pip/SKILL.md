---
name: pip
description: Install, build, and clean the raaml Python package with pip in the development environment. Use when you install dependencies, change pyproject.toml, build or install the package, or clean build artifacts.
---

# pip (build system)

The package uses the `src/` layout and the setuptools build backend. The single source of the project version is `[project] version` in `pyproject.toml`. Run all commands in the development environment (see the [dev-environment skill](../dev-environment/SKILL.md)).

## Install

```bash
.venv/bin/pip install -e ".[dev]"
```

This installs the package in editable mode together with the pinned development tools. Run it after you change `pyproject.toml`, the source layout, or the dependencies.

## Dependencies

- Runtime dependencies: `[project] dependencies` in `pyproject.toml`.
- Development tools: `[project.optional-dependencies] dev`. The versions are pinned exactly. Upgrade a pin only as a deliberate change, with an ADR.
- Record every new third-party component in Section 2 of `docs/THIRD-PARTY-NOTICES.md`.

## Build the distribution

Only needed for a release, not for daily work:

```bash
.venv/bin/python -m pip install build
```

```bash
.venv/bin/python -m build
```

The artifacts go into `dist/`.

## Clean

```bash
.venv/bin/pip uninstall -y raaml
```

Then remove the build leftovers: the `src/raaml.egg-info/` directory, and `build/` and `dist/` when you built a distribution. All three are git-ignored.

## How the scripts use it

`scripts/build-agent.sh` runs the editable install as its build step, then the tests and the lint. `scripts/formatter-agent.sh` does not install; it expects an up-to-date environment.
