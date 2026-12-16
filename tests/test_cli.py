# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Tests for the raaml command line interface."""

import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

GOLDEN = Path(__file__).parent / "golden"
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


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


def test_unknown_command_fails() -> None:
    result = run_cli("nope")
    assert result.returncode == 2
    assert "invalid choice" in result.stderr


def test_new_without_format_fails() -> None:
    result = run_cli("new")
    assert result.returncode == 2
    assert "required" in result.stderr


def test_new_fta_writes_a_template_that_validates(tmp_path: Path) -> None:
    target = tmp_path / "example-fta.yaml"
    result = run_cli("new", "fta", str(target))
    assert result.returncode == 0
    assert "NEW: PASS" in result.stdout
    assert target.exists()
    check = run_cli("validate", str(target))
    assert check.returncode == 0, check.stdout + check.stderr


def test_new_fmea_writes_a_template_that_validates(tmp_path: Path) -> None:
    target = tmp_path / "example-fmea.yaml"
    result = run_cli("new", "fmea", str(target))
    assert result.returncode == 0
    assert "NEW: PASS" in result.stdout
    assert target.exists()
    check = run_cli("validate", str(target))
    assert check.returncode == 0, check.stdout + check.stderr


def test_new_refuses_to_overwrite(tmp_path: Path) -> None:
    target = tmp_path / "example-fta.yaml"
    target.write_text("keep me\n", encoding="utf-8")
    result = run_cli("new", "fta", str(target))
    assert result.returncode == 1
    assert "refusing to overwrite" in result.stderr
    assert target.read_text(encoding="utf-8") == "keep me\n"


def test_validate_accepts_a_valid_golden_file() -> None:
    result = run_cli("validate", str(GOLDEN / "valid" / "minimal-fta.yaml"))
    assert result.returncode == 0, result.stdout + result.stderr


def test_validate_rejects_an_invalid_golden_file() -> None:
    result = run_cli("validate", str(GOLDEN / "invalid" / "two-top-events.yaml"))
    assert result.returncode == 1
    assert "two-top-events" in result.stdout


def test_conformance_reports_skip_without_the_vendor_files(tmp_path: Path) -> None:
    result = run_cli("conformance", "--vendor-dir", str(tmp_path / "no-vendor"))
    assert result.returncode == 2
    assert "SKIP" in result.stderr


def test_diagram_renders_an_example_to_stdout() -> None:
    result = run_cli("diagram", str(EXAMPLES / "ledger-sync-fta.yaml"), "--format", "mermaid")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "graph TD" in result.stdout


def test_diagram_writes_the_output_to_the_out_file(tmp_path: Path) -> None:
    target = tmp_path / "ledger-sync-fmea.mmd"
    result = run_cli(
        "diagram",
        str(EXAMPLES / "ledger-sync-fmea.yaml"),
        "--format",
        "mermaid",
        "--out",
        str(target),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "graph LR" in target.read_text(encoding="utf-8")


def test_diagram_rejects_an_invalid_file() -> None:
    result = run_cli(
        "diagram", str(GOLDEN / "invalid" / "two-top-events.yaml"), "--format", "mermaid"
    )
    assert result.returncode == 1
    assert "Error" in result.stderr


def test_diagram_without_files_fails() -> None:
    result = run_cli("diagram")
    assert result.returncode == 2
    assert "required" in result.stderr


def test_diagram_multiple_files_with_file_out_fails(tmp_path: Path) -> None:
    result = run_cli(
        "diagram",
        str(EXAMPLES / "ledger-sync-fta.yaml"),
        str(EXAMPLES / "ledger-sync-fmea.yaml"),
        "--out",
        str(tmp_path / "out.html"),
    )
    assert result.returncode == 2
    assert "existing directory" in result.stderr
