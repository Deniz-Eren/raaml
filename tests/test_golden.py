# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Golden tests for the raaml instance validator.

The golden corpus lives in ``tests/golden/``:

- ``valid/`` holds sample FTA, FMEA, and situations YAML files (including
  a valid transfer pair) that the validator must accept with no findings.
- ``invalid/`` holds YAML files that the validator must reject. Every top
  level file in ``invalid/`` has a ``.yaml.expected`` sidecar with the
  exact rendered findings (one per line) that the validator must produce,
  so a change in a finding message or in the finding set fails the test.
  The ``invalid/support/`` files are referenced targets of the transfer
  fixtures and are not validated on their own.

The tests call the validator without a metamodel index, so they are
hermetic and do not depend on the fetched OMG reference files. The
metamodel kind check has its own tests in ``tests/test_validator.py``.
"""

from pathlib import Path

import pytest

from raaml import validator
from raaml.validator import validate_file

GOLDEN = Path(__file__).resolve().parent / "golden"
VALID_DIR = GOLDEN / "valid"
INVALID_DIR = GOLDEN / "invalid"

#: The valid golden files, including the transfer subtree.
VALID_FILES = sorted(VALID_DIR.rglob("*.yaml"))

#: The invalid golden files; the support/ targets are not cases.
INVALID_FILES = sorted(INVALID_DIR.glob("*.yaml"))

DOCUMENT_TYPES = (validator.FTA_FORMAT, validator.FMEA_FORMAT, validator.SITUATIONS_FORMAT)


def expected_lines(path: Path) -> list[str]:
    """The finding lines of a .expected sidecar, without comments."""
    sidecar = path.with_suffix(".yaml.expected")
    assert sidecar.is_file(), f"missing golden expectations: {sidecar}"
    return [
        line
        for line in sidecar.read_text(encoding="utf-8").splitlines()
        if line and not line.lstrip().startswith("#")
    ]


def rendered(result: validator.FileResult) -> list[str]:
    return [finding.render() for finding in result.findings]


# ---------------------------------------------------------------------------
# Corpus integrity
# ---------------------------------------------------------------------------


def test_corpus_is_not_empty() -> None:
    assert VALID_FILES, "no valid golden files found"
    assert INVALID_FILES, "no invalid golden files found"


def test_every_invalid_file_has_an_expected_sidecar() -> None:
    for path in INVALID_FILES:
        assert path.with_suffix(".yaml.expected").is_file(), f"no sidecar for {path.name}"


def test_every_expected_sidecar_has_a_fixture() -> None:
    for sidecar in sorted(INVALID_DIR.glob("*.yaml.expected")):
        assert sidecar.with_suffix("").is_file(), f"orphan sidecar {sidecar.name}"


# ---------------------------------------------------------------------------
# The valid files pass
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("path", VALID_FILES, ids=lambda p: p.parent.name + "/" + p.name)
def test_valid_golden_file_passes(path: Path) -> None:
    result = validate_file(path)
    assert result.ok, rendered(result)
    assert result.document_type in DOCUMENT_TYPES


# ---------------------------------------------------------------------------
# The invalid files are rejected with exactly the expected findings
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("path", INVALID_FILES, ids=lambda p: p.name)
def test_invalid_golden_file_is_rejected(path: Path) -> None:
    result = validate_file(path)
    assert not result.ok, f"{path.name} passed but must be rejected"
    assert rendered(result) == expected_lines(path), f"{path.name} findings drifted"


# ---------------------------------------------------------------------------
# The command line reports the same verdicts
# ---------------------------------------------------------------------------


def test_main_passes_the_valid_corpus() -> None:
    code = validator.main([str(p) for p in VALID_FILES], "--no-metamodel-check")
    assert code == 0


def test_main_fails_on_the_invalid_corpus() -> None:
    code = validator.main([str(p) for p in INVALID_FILES], "--no-metamodel-check")
    assert code == 1
