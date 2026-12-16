# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Tests for the example analyses in ``examples/``.

The examples analyze the ledger-sync project described in
``examples/README.md``. The tests call the validator without a metamodel
index, so they are hermetic and do not depend on the fetched OMG
reference files: the schema layer, the well-formedness layer, and the
RPN formula run in every checkout.
"""

from pathlib import Path

import pytest

from raaml import validator
from raaml.diagram import render_analysis
from raaml.validator import validate_file

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

#: The example analysis files; the README is not an analysis.
EXAMPLE_FILES = sorted(EXAMPLES.glob("*.yaml"))

#: Copyright and SPDX header prepended to the committed HTML example diagrams.
EXAMPLE_HTML_HEADER = (
    "<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->\n"
    "<!-- SPDX-License-Identifier: MIT -->\n"
)

DOCUMENT_TYPES = (validator.FTA_FORMAT, validator.FMEA_FORMAT, validator.SITUATIONS_FORMAT)


def test_examples_directory_is_not_empty() -> None:
    assert EXAMPLE_FILES, "no example analysis files found"


@pytest.mark.parametrize("path", EXAMPLE_FILES, ids=lambda p: p.name)
def test_example_file_passes(path: Path) -> None:
    result = validate_file(path)
    assert result.ok, [finding.render() for finding in result.findings]
    assert result.document_type in DOCUMENT_TYPES


def test_the_two_formats_are_represented() -> None:
    types = {validate_file(path).document_type for path in EXAMPLE_FILES}
    assert types == {validator.FTA_FORMAT, validator.FMEA_FORMAT}


def test_readme_describes_the_target_project() -> None:
    readme = (EXAMPLES / "README.md").read_text(encoding="utf-8")
    assert "ledger-sync" in readme
    for name in ("http-client", "token-manager", "local-store"):
        assert name in readme, f"the README does not describe the element {name}"


#: The element references the README claims for each analysis file.
ELEMENT_CLAIMS = {
    "ledger-sync-fta.yaml": ("local-store", "http-client", "token-manager", "backup-writer"),
    "ledger-sync-fmea.yaml": ("http-client", "token-manager"),
}


@pytest.mark.parametrize("name", sorted(ELEMENT_CLAIMS))
def test_readme_element_claims_hold(name: str) -> None:
    text = (EXAMPLES / name).read_text(encoding="utf-8")
    for element in ELEMENT_CLAIMS[name]:
        assert element in text, f"{name} does not reference the element {element}"


@pytest.mark.parametrize("path", EXAMPLE_FILES, ids=lambda p: p.name)
def test_rendered_html_example_matches_source(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every committed examples/*.html matches raaml diagram output."""
    html_path = path.with_suffix(".html")
    assert html_path.is_file(), f"missing rendered HTML example: {html_path.name}"
    repo_root = EXAMPLES.parent
    monkeypatch.chdir(repo_root)
    rel_source = path.relative_to(repo_root)
    expected = EXAMPLE_HTML_HEADER + render_analysis(rel_source, "html") + "\n"
    actual = html_path.read_text(encoding="utf-8")
    assert actual == expected, f"{html_path.name} drifted from {path.name}; regenerate per README"
