#!/usr/bin/env bash
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
#
# Build agent: build, test and static analysis for raaml.
# The exit code is 0 for PASS, and not 0 for FAIL.
set -euo pipefail
cd "$(dirname "$0")/.."

# Runs a command in the development environment (native Python venv).
run() {
  (source .venv/bin/activate && "$@")
}

echo "==> build"
run python -m pip install -e ".[dev]" --quiet --disable-pip-version-check

echo "==> test"
run pytest -q

echo "==> lint"
SRC_DIRS=(src)
[ -d tests ] && SRC_DIRS+=(tests)
[ -d scripts ] && SRC_DIRS+=(scripts)
run ruff check "${SRC_DIRS[@]}"

echo "BUILD: PASS"
