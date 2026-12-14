# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Tests for the raaml command line interface."""

import subprocess
import sys
from importlib.metadata import version


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    """Run the CLI in a subprocess and return the completed process."""
    return subprocess.run(
        [sys.executable, "-m", "raaml", *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_help_lists_usage_and_version() -> None:
    result = run_cli("--help")
    assert result.returncode == 0
    assert "usage:" in result.stdout
    assert "--version" in result.stdout


def test_version_reports_the_project_version() -> None:
    result = run_cli("--version")
    assert result.returncode == 0
    assert version("raaml") in result.stdout


def test_no_args_prints_help() -> None:
    result = run_cli()
    assert result.returncode == 0
    assert "usage:" in result.stdout


def test_unknown_option_fails() -> None:
    result = run_cli("--nope")
    assert result.returncode == 2
