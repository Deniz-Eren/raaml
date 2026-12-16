#!/usr/bin/env bash
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
#
# Formatter agent for raaml. It does a check of the formatting (no lint).
# Command: scripts/formatter-agent.sh [--fix]
# The exit code is 0 when the formatting is clean, and not 0 when there are violations.
set -euo pipefail
cd "$(dirname "$0")/.."

FIX=0
[ "${1:-}" = "--fix" ] && FIX=1

# Runs a command in the development environment (native Python venv).
run() {
  (source .venv/bin/activate && "$@")
}

# Source directories of the standard Python layout that exist. The script
# does not examine build/, .git/, vendor/, .venv/, or __pycache__/.
SRC_DIRS=()
for d in src tests scripts; do
  [ -d "$d" ] && SRC_DIRS+=("$d")
done
[ "${#SRC_DIRS[@]}" -gt 0 ] || { echo "FORMAT: PASS (no source directories yet)"; exit 0; }

echo "==> format ($([ "$FIX" -eq 1 ] && echo fix || echo check)): ${SRC_DIRS[*]}"

if [ "$FIX" -eq 1 ]; then
  run ruff format "${SRC_DIRS[@]}"
else
  run ruff format --check "${SRC_DIRS[@]}"
fi

echo "FORMAT: PASS"
