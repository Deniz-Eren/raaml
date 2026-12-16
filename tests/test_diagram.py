# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Tests for the diagram renderer module ``src/raaml/diagram.py``.

The tests are hermetic: they build layout inputs in memory, render the
golden and example analyses, and they do not depend on the fetched OMG
reference files. The symbol assets under ``src/raaml/symbols/`` are
package data and always present, so the snapshot tests may embed them.

The coverage is:

- the FMEA chain layout, including the regressions that the failure-mode,
  cause, and effect nodes are all emitted and that every node fits the
  canvas;
- the deterministic output snapshots of the golden and example analyses
  in all three output formats, stored under ``tests/golden/diagram/``;
  the snapshot of the source file path is normalized to a placeholder
  (``&lt;source&gt;`` in the HTML snapshots, ``<source>`` elsewhere) so
  the snapshots are location-independent, and the snapshots regenerate
  with ``RAAML_REGEN_DIAGRAM_GOLDEN=1 pytest tests/test_diagram.py``;
- the symbol usage per kind: the symbol maps cover exactly the schema
  kind enumerations, every mapped symbol exists, the layout and the HTML
  output use the symbol of the node kind, and the provenance flags match
  ADR-22;
- the error paths for invalid input: an invalid analysis file, a missing
  file, a situations document, and an unsupported output format, both
  through ``render_analysis`` and through the command entry point.
"""

import json
import os
from pathlib import Path

import pytest

from raaml.diagram import (
    FMEA_SYMBOLS,
    FTA_EVENT_SYMBOLS,
    FTA_GATE_SYMBOLS,
    SYMBOL_SIZE,
    TRANSFER_SYMBOLS,
    Diagram,
    Node,
    compute_fmea_layout,
    compute_fta_layout,
    main,
    render_analysis,
    render_html,
    render_mermaid,
    symbol_inner_svg,
)
from raaml.validator import PACKAGE_DIR, SCHEMA_FILES

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
GOLDEN = Path(__file__).resolve().parent / "golden"
DIAGRAM_GOLDEN = GOLDEN / "diagram"

#: The analysis files whose rendered output has a golden snapshot.
SNAPSHOT_SOURCES = (
    GOLDEN / "valid" / "fuel-supply-fta.yaml",
    GOLDEN / "valid" / "fuel-pump-fmea.yaml",
    GOLDEN / "valid" / "minimal-fta.yaml",
    GOLDEN / "valid" / "transfer-parent-fta.yaml",
    EXAMPLES / "ledger-sync-fta.yaml",
    EXAMPLES / "ledger-sync-fmea.yaml",
)

#: The output formats and their snapshot file extensions.
SNAPSHOT_FORMATS = (("html", "html"), ("mermaid", "mermaid"), ("markdown", "md"))

#: The environment variable that rewrites the snapshots instead of comparing.
REGEN_ENV = "RAAML_REGEN_DIAGRAM_GOLDEN"

#: The copyright header the snapshot files carry; the pre-commit hook
#: requires it in the first five lines of every non-markdown file.
SNAPSHOT_HEADERS = {
    "html": "<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->",
    "mermaid": "%% Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>",
    "markdown": "<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->",
}


def _fmea_data(n_causes: int = 0, n_effects: int = 0, failure_mode: bool = True) -> dict:
    """Build a minimal valid FMEA data dict with the given column sizes."""
    data: dict = {"format": "fmea-1.0", "item": {"name": "test-item"}}
    if failure_mode:
        data["failureMode"] = {"kind": "LossOfFunction"}
    if n_causes:
        data["causes"] = {f"c{i}": {"description": f"Cause {i}"} for i in range(n_causes)}
    if n_effects:
        data["effects"] = {f"e{i}": {"description": f"Effect {i}"} for i in range(n_effects)}
    return data


def _full_fta_data() -> dict:
    """Build an FTA data dict that exercises every event kind, four gate
    kinds, and a transfer input."""
    return {
        "format": "fta-1.0",
        "tree": {"name": "all-kinds", "topEvent": "top"},
        "events": {
            "top": {"kind": "TopEvent"},
            "mid": {"kind": "IntermediateEvent"},
            "zero": {"kind": "ZeroEvent"},
            "house": {"kind": "HouseEvent"},
            "basic": {"kind": "BasicEvent"},
            "undevel": {"kind": "UndevelopedEvent"},
            "cond": {"kind": "ConditionalEvent"},
            "dorm": {"kind": "DormantEvent"},
        },
        "gates": {
            "g-top": {"kind": "AND", "inputs": ["mid", "basic"], "output": "top"},
            "g-mid": {"kind": "OR", "inputs": ["zero", "house"], "output": "mid"},
            "g-zero": {"kind": "XOR", "inputs": ["dorm", "undevel"], "output": "zero"},
            "g-house": {
                "kind": "SEQ",
                "inputs": [{"tree": "elsewhere.yaml"}, "cond"],
                "output": "house",
            },
        },
    }


# ---------------------------------------------------------------------------
# The FMEA chain layout
# ---------------------------------------------------------------------------


def test_fmea_layout_emits_the_full_chain() -> None:
    """The failure-mode, cause, and effect nodes are all emitted.

    Regression: the FMEA layout reads ``causes``, ``effects``,
    ``failureMode``, and ``rpn`` from the top level of the document. An
    earlier defect read them from inside the ``item`` block, so they were
    always empty and only the item node was emitted.
    """
    nodes, edges, _width, _height = compute_fmea_layout(_fmea_data(n_causes=2, n_effects=1))
    kinds = sorted(node.kind for node in nodes)
    assert kinds == ["Cause", "Cause", "Effect", "FailureMode", "Item"]
    # item->failure-mode, cause->item (x2), item->effect
    assert len(edges) == 4
    pairs = {(edge.source, edge.target) for edge in edges}
    assert ("item", "failure-mode") in pairs
    assert ("cause-0", "item") in pairs
    assert ("cause-1", "item") in pairs
    assert ("item", "effect-0") in pairs


@pytest.mark.parametrize("n_causes,n_effects", [(0, 0), (1, 1), (3, 2), (5, 0), (0, 4)])
def test_fmea_nodes_fit_the_canvas(n_causes: int, n_effects: int) -> None:
    """No node is positioned outside the canvas.

    Regression: the failure-mode node hangs below the item, so the canvas
    height must account for the whole item-plus-failure-mode stack, not
    just the tallest cause/effect column.
    """
    nodes, _edges, width, height = compute_fmea_layout(_fmea_data(n_causes, n_effects))
    for node in nodes:
        assert 0 <= node.x, f"{node.kind} starts left of the canvas"
        assert node.x + SYMBOL_SIZE <= width, f"{node.kind} overflows the canvas width"
        assert 0 <= node.y, f"{node.kind} starts above the canvas"
        assert node.y + SYMBOL_SIZE <= height, f"{node.kind} overflows the canvas height"


def test_fmea_failure_mode_label_is_the_kind() -> None:
    nodes, _edges, _width, _height = compute_fmea_layout(_fmea_data())
    failure_mode = next(node for node in nodes if node.kind == "FailureMode")
    assert failure_mode.label == "LossOfFunction"


def test_fmea_item_carries_the_rpn_annotation() -> None:
    data = _fmea_data()
    data["rpn"] = {"RPN": 0.14}
    nodes, _edges, _width, _height = compute_fmea_layout(data)
    item = next(node for node in nodes if node.kind == "Item")
    assert "RPN" in item.annotation
    assert "0.14" in item.annotation


# ---------------------------------------------------------------------------
# The Mermaid shape mapping
# ---------------------------------------------------------------------------


def test_mermaid_shape_mapping() -> None:
    """Each kind maps to the closest valid Mermaid flowchart shape."""
    kinds = ["BasicEvent", "ConditionalEvent", "DormantEvent", "HouseEvent", "NOT", "Cause"]
    nodes = [Node(f"n{i}", kind, "fta/x.svg", 0, i * 100, kind) for i, kind in enumerate(kinds)]
    diagram = Diagram("fta-1.0", "t", "d", "f", nodes, [], 96, len(kinds) * 100)
    out = render_mermaid(diagram)
    assert "n0((BasicEvent))" in out  # circle
    assert "n1([ConditionalEvent])" in out  # stadium
    assert "n2{DormantEvent}" in out  # rhombus
    assert "n3{{HouseEvent}}" in out  # hexagon
    assert "n4]>NOT]" in out  # asymmetric
    assert "n5(Cause)" in out  # rounded


def test_mermaid_does_not_emit_invalid_triple_braces() -> None:
    """Regression: the hexagon shape emitted the invalid ``{{{...}}}`` syntax.

    Mermaid has no triple-brace node shape; the hexagon is ``{{...}}`` and
    the rhombus is ``{...}``.
    """
    nodes = [Node("n0", "HouseEvent", "fta/x.svg", 0, 0, "HouseEvent")]
    diagram = Diagram("fta-1.0", "t", "d", "f", nodes, [], 96, 96)
    out = render_mermaid(diagram)
    assert "{{{" not in out
    assert "n0{{HouseEvent}}" in out


def test_fmea_example_renders_full_chain_mermaid() -> None:
    """End-to-end: the example FMEA renders all four chain nodes."""
    out = render_analysis(EXAMPLES / "ledger-sync-fmea.yaml", "mermaid")
    assert "item[" in out
    assert "failure_mode{" in out
    assert "cause_0(" in out
    assert "effect_0(" in out


def test_fta_example_renders_events_and_gates() -> None:
    """End-to-end: the example FTA renders its events and gates."""
    out = render_analysis(EXAMPLES / "ledger-sync-fta.yaml", "mermaid")
    assert "graph TD" in out
    assert "((token-expired))" in out  # a basic event maps to a circle


# ---------------------------------------------------------------------------
# The symbol usage per kind
# ---------------------------------------------------------------------------


def test_symbol_maps_cover_exactly_the_schema_kinds() -> None:
    """The symbol maps cover the schema kind enumerations, no more, no less."""
    fta_schema = json.loads((PACKAGE_DIR / "schemas" / SCHEMA_FILES[0]).read_text(encoding="utf-8"))
    event_kinds = set(fta_schema["$defs"]["event"]["properties"]["kind"]["enum"])
    gate_kinds = set(fta_schema["$defs"]["gate"]["properties"]["kind"]["enum"])
    assert set(FTA_EVENT_SYMBOLS) == event_kinds
    assert set(FTA_GATE_SYMBOLS) == gate_kinds
    assert set(TRANSFER_SYMBOLS) == {"TransferIn", "TransferOut"}
    assert set(FMEA_SYMBOLS) == {"Item", "FailureMode", "Cause", "Effect"}


def test_provenance_flags_match_adr_22() -> None:
    """Only the kinds without an OMG icon carry the raaml-convention flag.

    ADR-22: TopEvent, IntermediateEvent, TransferOut, and the four FMEA
    elements have no OMG stereotype icon; every other kind implements the
    documented OMG notation geometry.
    """
    all_maps: dict[str, tuple[str, bool]] = {
        **FTA_EVENT_SYMBOLS,
        **FTA_GATE_SYMBOLS,
        **TRANSFER_SYMBOLS,
        **FMEA_SYMBOLS,
    }
    conventions = {kind for kind, (_, is_raaml) in all_maps.items() if is_raaml}
    assert conventions == {
        "TopEvent",
        "IntermediateEvent",
        "TransferOut",
        "Item",
        "FailureMode",
        "Cause",
        "Effect",
    }


def test_every_mapped_symbol_exists_and_parses() -> None:
    """Every symbol file in the maps exists and yields inline SVG markup."""
    all_maps: dict[str, tuple[str, bool]] = {
        **FTA_EVENT_SYMBOLS,
        **FTA_GATE_SYMBOLS,
        **TRANSFER_SYMBOLS,
        **FMEA_SYMBOLS,
    }
    for kind, (symbol_file, _is_raaml) in all_maps.items():
        inner = symbol_inner_svg(symbol_file)
        assert inner.strip(), f"{kind}: symbol {symbol_file} has no drawable content"


def test_fta_layout_uses_the_symbol_of_each_kind() -> None:
    """The layout gives every node the symbol and the flag of its kind."""
    nodes, edges, _width, _height = compute_fta_layout(_full_fta_data())
    by_kind = {node.kind: node for node in nodes}
    assert set(by_kind) == {
        "TopEvent",
        "IntermediateEvent",
        "ZeroEvent",
        "HouseEvent",
        "BasicEvent",
        "UndevelopedEvent",
        "ConditionalEvent",
        "DormantEvent",
        "AND",
        "OR",
        "XOR",
        "SEQ",
        "TransferIn",
    }
    all_maps: dict[str, tuple[str, bool]] = {
        **FTA_EVENT_SYMBOLS,
        **FTA_GATE_SYMBOLS,
        **TRANSFER_SYMBOLS,
    }
    for node in nodes:
        expected_file, expected_flag = all_maps[node.kind]
        assert node.symbol_file == expected_file, f"{node.id}: wrong symbol"
        assert node.is_raaml_convention == expected_flag, f"{node.id}: wrong provenance flag"
    # The transfer input becomes a TransferIn node labeled with the target.
    transfer = by_kind["TransferIn"]
    assert transfer.id == "g-house#transfer#0"
    assert transfer.label == "elsewhere.yaml"
    # Edges: gate to its output event, each input to the gate.
    pairs = {(edge.source, edge.target) for edge in edges}
    assert ("g-top", "top") in pairs
    assert ("mid", "g-top") in pairs
    assert ("basic", "g-top") in pairs
    assert ("g-house#transfer#0", "g-house") in pairs


def test_html_embeds_the_symbol_of_every_kind() -> None:
    """The HTML output embeds the symbol of every kind with its provenance."""
    all_maps: dict[str, tuple[str, bool]] = {
        **FTA_EVENT_SYMBOLS,
        **FTA_GATE_SYMBOLS,
        **TRANSFER_SYMBOLS,
    }
    nodes = [
        Node(f"n-{kind}", kind, symbol_file, 0, index * SYMBOL_SIZE, kind, is_raaml)
        for index, (kind, (symbol_file, is_raaml)) in enumerate(all_maps.items())
    ]
    diagram = Diagram("fta-1.0", "all kinds", "d", "<source>", nodes, [], SYMBOL_SIZE, 0)
    html = render_html(diagram)
    for node in nodes:
        assert symbol_inner_svg(node.symbol_file) in html, f"{node.kind}: symbol not embedded"
        assert f"<td>{node.kind}</td>" in html, f"{node.kind}: missing from the legend"
        expected_provenance = (
            "raaml convention (no OMG icon in the specification)"
            if node.is_raaml_convention
            else "OMG RAAML notation geometry"
        )
        assert expected_provenance in html, f"{node.kind}: wrong provenance in the legend"


# ---------------------------------------------------------------------------
# The golden output snapshots
# ---------------------------------------------------------------------------


def _snapshot_path(source: Path, fmt: str) -> Path:
    ext = dict(SNAPSHOT_FORMATS)[fmt]
    return DIAGRAM_GOLDEN / f"{source.stem}.{ext}"


def _snapshot_content(source: Path, fmt: str) -> str:
    """The expected snapshot content: the render output with the source
    path normalized to a placeholder and the copyright header prepended.

    The HTML snapshot uses the escaped ``&lt;source&gt;`` so the placeholder
    does not parse as a void element when a developer eyeballs a snapshot.
    """
    placeholder = "&lt;source&gt;" if fmt == "html" else "<source>"
    content = render_analysis(source, fmt).replace(str(source), placeholder)
    return f"{SNAPSHOT_HEADERS[fmt]}\n{content}\n"


@pytest.mark.parametrize("source", SNAPSHOT_SOURCES, ids=lambda p: p.stem)
@pytest.mark.parametrize("fmt,_ext", SNAPSHOT_FORMATS)
def test_render_snapshot(source: Path, fmt: str, _ext: str) -> None:
    """The rendered output of each golden and example file is stable."""
    expected = _snapshot_content(source, fmt)
    path = _snapshot_path(source, fmt)
    if os.environ.get(REGEN_ENV) == "1":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(expected, encoding="utf-8")
        pytest.skip(f"regenerated {path.relative_to(GOLDEN.parent)}")
    assert path.is_file(), f"missing snapshot {path.name}; regenerate with {REGEN_ENV}=1"
    actual = path.read_text(encoding="utf-8")
    assert actual == expected, f"snapshot drifted: {path.name}"


# ---------------------------------------------------------------------------
# The error paths for invalid input
# ---------------------------------------------------------------------------


def test_render_analysis_rejects_an_invalid_file() -> None:
    with pytest.raises(ValueError, match="Analysis file validation failed"):
        render_analysis(GOLDEN / "invalid" / "unknown-format.yaml", "mermaid")


def test_render_analysis_rejects_a_missing_file() -> None:
    with pytest.raises(ValueError, match="cannot read file"):
        render_analysis(GOLDEN / "valid" / "does-not-exist.yaml", "mermaid")


def test_render_analysis_rejects_a_situations_document() -> None:
    """A situations document validates but has no diagram notation."""
    with pytest.raises(ValueError, match="Unsupported format"):
        render_analysis(GOLDEN / "valid" / "shared-situations.yaml", "mermaid")


def test_render_analysis_rejects_an_unsupported_output_format() -> None:
    with pytest.raises(ValueError, match="Unsupported output format"):
        render_analysis(EXAMPLES / "ledger-sync-fta.yaml", "pdf")  # type: ignore[arg-type]


def test_main_renders_to_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    code = main([str(GOLDEN / "valid" / "minimal-fta.yaml"), "--format", "mermaid"])
    assert code == 0
    assert "graph TD" in capsys.readouterr().out


def test_main_writes_the_output_file(tmp_path: Path) -> None:
    out = tmp_path / "diagram.md"
    code = main(
        [
            str(EXAMPLES / "ledger-sync-fmea.yaml"),
            "--format",
            "markdown",
            "--out",
            str(out),
        ]
    )
    assert code == 0
    assert "```mermaid" in out.read_text(encoding="utf-8")


def test_main_reports_validation_errors(capsys: pytest.CaptureFixture[str]) -> None:
    code = main([str(GOLDEN / "invalid" / "unknown-format.yaml")])
    assert code == 1
    assert "Error:" in capsys.readouterr().err
