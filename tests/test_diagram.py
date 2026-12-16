# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Tests for the diagram renderer module ``src/raaml/diagram.py``.

The tests are hermetic: they build layout inputs in memory, render the
golden and example analyses, and they do not depend on the fetched OMG
reference files. The symbol assets under ``src/raaml/symbols/`` are
package data and always present, so the snapshot tests may embed them.

The coverage is:

- the FMEA chain layout, including the regressions that the failure-mode,
  cause, and effect nodes are all emitted, carry their ratings, and fit
  the canvas without clipping;
- the FTA subtree-aligned layout, including ``INHIBIT.condition`` events,
  ``TransferOut`` nodes, ``MAJORITY_VOTE.m`` badges, duplicate transfer
  inputs, and mathematical canvas-bounds and non-overlap invariants;
- HTML/XML escaping and Mermaid label quoting for special characters;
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
- the error paths for invalid input and multi-file ``--out`` handling,
  both through ``render_analysis`` and through the command entry point.
"""

import json
import os
from pathlib import Path

import pytest
import yaml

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

#: The copyright and SPDX headers the snapshot files carry (CONVENTIONS.md).
SNAPSHOT_HEADERS = {
    "html": (
        "<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->\n"
        "<!-- SPDX-License-Identifier: MIT -->"
    ),
    "mermaid": (
        "%% Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>\n%% SPDX-License-Identifier: MIT"
    ),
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
    kinds (AND, INHIBIT with a condition, XOR, and SEQ), and both transfer
    node kinds."""
    return {
        "format": "fta-1.0",
        "tree": {"name": "all-kinds", "topEvent": "top", "transferOut": True},
        "events": {
            "top": {"kind": "TopEvent", "description": "Top undesired event"},
            "mid": {"kind": "IntermediateEvent", "description": "Intermediate event"},
            "zero": {"kind": "ZeroEvent", "probability": 0},
            "house": {"kind": "HouseEvent", "probability": "OCCURS"},
            "basic": {"kind": "BasicEvent", "probability": 0.01},
            "undevel": {"kind": "UndevelopedEvent", "probability": 0.02},
            "cond": {"kind": "ConditionalEvent", "probability": 0.5},
            "dorm": {"kind": "DormantEvent", "probability": 0.003},
        },
        "gates": {
            "g-top": {"kind": "AND", "inputs": ["mid", "basic"], "output": "top"},
            "g-mid": {
                "kind": "INHIBIT",
                "inputs": ["zero"],
                "condition": ["house"],
                "output": "mid",
            },
            "g-zero": {"kind": "XOR", "inputs": ["dorm", "undevel"], "output": "zero"},
            "g-house": {
                "kind": "SEQ",
                "inputs": [{"tree": "elsewhere.yaml"}, "cond"],
                "output": "house",
            },
        },
    }


def _assert_layout_invariants(nodes: list[Node], width: int, height: int) -> None:
    """Assert that every node and HTML text box fits inside the canvas without overlap."""
    for node in nodes:
        assert 0 <= node.x, f"{node.id} starts left of the canvas"
        assert node.x + node.width <= width, f"{node.id} overflows the canvas width"
        assert 0 <= node.y, f"{node.id} starts above the canvas"
        assert node.y + node.height <= height, f"{node.id} overflows the canvas height"
        for label, rect in (("box_rect", node.box_rect), ("inner_text_rect", node.inner_text_rect)):
            if rect is None:
                continue
            assert 0 <= rect.x and rect.right <= width, f"{node.id}.{label} overflows width"
            assert 0 <= rect.y and rect.bottom <= height, f"{node.id}.{label} overflows height"

    for i, a in enumerate(nodes):
        for b in nodes[i + 1 :]:
            assert not a.bounds.overlaps(b.bounds), (
                f"nodes overlap: {a.id} ({a.bounds}) vs {b.id} ({b.bounds})"
            )

    text_rects = []
    for node in nodes:
        if node.box_rect is not None:
            text_rects.append((f"{node.id}.box", node.box_rect))
        if node.inner_text_rect is not None:
            text_rects.append((f"{node.id}.inner", node.inner_text_rect))
    for i, (na, ra) in enumerate(text_rects):
        for nb, rb in text_rects[i + 1 :]:
            assert not ra.overlaps(rb), f"text boxes overlap: {na} ({ra}) vs {nb} ({rb})"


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
    """No node or text box is positioned outside the canvas or overlaps another.

    Regression: the failure-mode node hangs below the item, so the canvas
    height must account for the whole item-plus-failure-mode stack and its
    text labels.
    """
    nodes, _edges, width, height = compute_fmea_layout(_fmea_data(n_causes, n_effects))
    _assert_layout_invariants(nodes, width, height)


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


def test_fmea_html_renders_all_labels_and_ratings() -> None:
    """Every FMEA card renders its name, description, and quantitative badges."""
    html = render_analysis(EXAMPLES / "ledger-sync-fmea.yaml", "html")
    for expected in (
        "http-client",
        "ID LS-HTTP",
        "RPN 0.14",
        "prev: 0.56",
        "LossOfFunction",
        "DET 5",
        "token-not-refreshed",
        "OCC 0.004",
        "run-aborts",
        "SEV 7",
    ):
        assert expected in html, f"missing {expected!r} in rendered FMEA HTML"


# ---------------------------------------------------------------------------
# FTA completeness and layout invariants
# ---------------------------------------------------------------------------


def test_fta_renders_inhibit_condition_events() -> None:
    """INHIBIT.condition events appear in the layout, HTML, and Mermaid outputs."""
    data = yaml.safe_load((EXAMPLES / "ledger-sync-fta.yaml").read_text(encoding="utf-8"))
    nodes, edges, width, height = compute_fta_layout(data)
    _assert_layout_invariants(nodes, width, height)
    by_id = {n.id: n for n in nodes}
    assert "backups-disabled" in by_id
    assert by_id["backups-disabled"].kind == "HouseEvent"
    assert by_id["backups-disabled"].inner_text == "OCCURS"
    assert any(
        e.source == "backups-disabled" and e.target == "loss-gate" and e.kind == "condition"
        for e in edges
    )
    html = render_analysis(EXAMPLES / "ledger-sync-fta.yaml", "html")
    assert "backups-disabled" in html
    assert "OCCURS" in html
    assert "<td>HouseEvent</td>" in html
    mmd = render_analysis(EXAMPLES / "ledger-sync-fta.yaml", "mermaid")
    assert "backups_disabled -. condition .-> loss_gate" in mmd


def test_fta_renders_transfer_out_node() -> None:
    """A tree with tree.transferOut: true renders a TransferOut node."""
    src = GOLDEN / "valid" / "subtrees" / "ignition-transfer-fta.yaml"
    data = yaml.safe_load(src.read_text(encoding="utf-8"))
    nodes, edges, width, height = compute_fta_layout(data)
    _assert_layout_invariants(nodes, width, height)
    assert any(n.kind == "TransferOut" for n in nodes)
    assert any(e.kind == "transfer_out" for e in edges)
    html = render_analysis(src, "html")
    assert "<td>TransferOut</td>" in html
    mmd = render_analysis(src, "mermaid")
    assert "-.->" in mmd


def test_fta_duplicate_transfer_inputs_emit_distinct_edges() -> None:
    """Two identical transfer dicts in a gate's inputs produce two distinct nodes and edges."""
    data = {
        "format": "fta-1.0",
        "tree": {"name": "dup-transfer", "topEvent": "top"},
        "events": {"top": {"kind": "TopEvent"}},
        "gates": {
            "g": {
                "kind": "AND",
                "inputs": [{"tree": "sub.yaml"}, {"tree": "sub.yaml"}],
                "output": "top",
            }
        },
    }
    nodes, edges, width, height = compute_fta_layout(data)
    _assert_layout_invariants(nodes, width, height)
    transfer_ids = {n.id for n in nodes if n.kind == "TransferIn"}
    assert transfer_ids == {"g#transfer#0", "g#transfer#1"}
    edge_sources = {e.source for e in edges if e.target == "g"}
    assert edge_sources == {"g#transfer#0", "g#transfer#1"}


def test_fta_majority_vote_shows_m_badge() -> None:
    """A MAJORITY_VOTE gate carries its m threshold as a badge."""
    data = {
        "format": "fta-1.0",
        "tree": {"name": "mv", "topEvent": "top"},
        "events": {
            "top": {"kind": "TopEvent"},
            "a": {"kind": "BasicEvent", "probability": 0.1},
            "b": {"kind": "BasicEvent", "probability": 0.2},
            "c": {"kind": "BasicEvent", "probability": 0.3},
        },
        "gates": {
            "vote": {"kind": "MAJORITY_VOTE", "m": 2, "inputs": ["a", "b", "c"], "output": "top"}
        },
    }
    nodes, edges, width, height = compute_fta_layout(data)
    _assert_layout_invariants(nodes, width, height)
    vote = next(n for n in nodes if n.id == "vote")
    assert "m \u2265 2" in vote.badges
    diagram = Diagram("fta-1.0", "mv", "", "<source>", nodes, edges, width, height)
    html = render_html(diagram)
    assert "m \u2265 2" in html


@pytest.mark.parametrize("source", SNAPSHOT_SOURCES, ids=lambda p: p.stem)
def test_snapshot_sources_satisfy_layout_invariants(source: Path) -> None:
    """Every golden and example analysis fits its canvas with zero overlaps."""
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    if data["format"] == "fta-1.0":
        nodes, _edges, width, height = compute_fta_layout(data)
    else:
        nodes, _edges, width, height = compute_fmea_layout(data)
    _assert_layout_invariants(nodes, width, height)


# ---------------------------------------------------------------------------
# Escaping and Mermaid shape mapping
# ---------------------------------------------------------------------------


def test_fta_shared_event_dag_routing() -> None:
    """A shared event feeding gates at different levels keeps one placement and a unified bus_y."""
    data = {
        "format": "fta-1.0",
        "tree": {"name": "dag", "topEvent": "top"},
        "events": {
            "top": {"kind": "TopEvent"},
            "left": {"kind": "IntermediateEvent"},
            "right": {"kind": "IntermediateEvent"},
            "shared": {"kind": "BasicEvent", "probability": 0.01},
            "other": {"kind": "BasicEvent", "probability": 0.02},
        },
        "gates": {
            "g-top": {"kind": "OR", "inputs": ["left", "right"], "output": "top"},
            "g-left": {"kind": "AND", "inputs": ["shared", "other"], "output": "left"},
            "g-right": {
                "kind": "INHIBIT",
                "inputs": ["other"],
                "condition": ["shared"],
                "output": "right",
            },
        },
    }
    nodes, edges, width, height = compute_fta_layout(data)
    _assert_layout_invariants(nodes, width, height)
    # Shared events appear exactly once in nodes, with all DAG edges preserved.
    assert [n.id for n in nodes].count("shared") == 1
    assert [n.id for n in nodes].count("other") == 1
    pairs = {(e.source, e.target, e.kind) for e in edges}
    assert ("shared", "g-left", "causal") in pairs
    assert ("other", "g-left", "causal") in pairs
    assert ("other", "g-right", "causal") in pairs
    assert ("shared", "g-right", "condition") in pairs
    # HTML rendering succeeds without crossing back across shared's far-left border.
    diagram = Diagram("fta-1.0", "dag", "", "<source>", nodes, edges, width, height)
    html = render_html(diagram)
    shared = next(n for n in nodes if n.id == "shared")
    assert f"M {shared.x + shared.width} " in html


def test_fta_two_stub_gate_reuses_bridge_bus_y_for_all_inputs() -> None:
    """All incoming causal edges to a two-stub gate terminate on the bridge's exact bus_y."""
    data = {
        "format": "fta-1.0",
        "tree": {"name": "dag-bus", "topEvent": "top"},
        "events": {
            "top": {"kind": "TopEvent"},
            "short-ev": {"kind": "IntermediateEvent", "description": "s"},
            "tall-ev": {
                "kind": "IntermediateEvent",
                "description": (
                    "A longer description wrapping over three lines to offset the gate slightly"
                ),
            },
            "shared": {"kind": "BasicEvent", "probability": 0.01},
            "deep": {"kind": "BasicEvent", "probability": 0.02},
        },
        "gates": {
            "g-top": {"kind": "OR", "inputs": ["short-ev", "tall-ev"], "output": "top"},
            "g-short": {"kind": "OR", "inputs": ["shared"], "output": "short-ev"},
            "g-tall": {"kind": "AND", "inputs": ["shared", "deep"], "output": "tall-ev"},
        },
    }
    nodes, edges, width, height = compute_fta_layout(data)
    _assert_layout_invariants(nodes, width, height)
    diagram = Diagram("fta-1.0", "dag-bus", "", "<source>", nodes, edges, width, height)
    html = render_html(diagram)
    g_tall = next(n for n in nodes if n.id == "g-tall")
    assert g_tall.sym_y is not None
    # The bridge bar and every incoming causal edge to g-tall share one bus_y
    # strictly tighter than the default stub_y + 12 (proving reuse of gate_bus_y).
    deep = next(n for n in nodes if n.id == "deep")
    shared = next(n for n in nodes if n.id == "shared")
    stub_y = g_tall.sym_y + g_tall.sym_size
    assert stub_y < shared.y < stub_y + 24
    below_ys = [n.y for n in (shared, deep) if n.y > stub_y]
    expected_bus_y = min(stub_y + 12.0, (stub_y + min(below_ys)) / 2.0)
    assert expected_bus_y < stub_y + 12.0
    bus_str = (
        str(int(expected_bus_y)) if expected_bus_y == int(expected_bus_y) else f"{expected_bus_y:g}"
    )
    assert f"V {bus_str} H" in html
    assert f"M {deep.x + deep.width // 2} {deep.y} V {bus_str}" in html


def test_html_and_mermaid_escape_special_characters(tmp_path: Path) -> None:
    """Special XML/HTML, Mermaid punctuation, and multiline names are safely escaped."""
    src = tmp_path / "special.yaml"
    src.write_text(
        """\
format: fmea-1.0
item:
  name: "pump <A&B>\\nline2"
  description: 'Checks <script>alert(1)</script> & "pressure"'
failureMode:
  kind: LossOfFunction
causes:
  c1:
    description: 'Valve (A) & [B] "sticks"'
""",
        encoding="utf-8",
    )
    html = render_analysis(src, "html")
    assert "<script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "pump &lt;A&amp;B&gt;" in html

    mmd = render_analysis(src, "mermaid")
    assert mmd.splitlines()[0] == "%% pump <A&B> line2"
    assert mmd.splitlines()[2] == "graph LR"
    assert 'cause_0("Valve (A) & [B] #quot;sticks#quot;")' in mmd


def test_mermaid_shape_mapping() -> None:
    """Each kind maps to the closest valid quoted Mermaid flowchart shape."""
    kinds = ["BasicEvent", "ConditionalEvent", "DormantEvent", "HouseEvent", "NOT", "Cause"]
    nodes = [Node(f"n{i}", kind, "fta/x.svg", 0, i * 100, kind) for i, kind in enumerate(kinds)]
    diagram = Diagram("fta-1.0", "t", "d", "f", nodes, [], 96, len(kinds) * 100)
    out = render_mermaid(diagram)
    assert 'n0(("BasicEvent"))' in out  # circle
    assert 'n1(["ConditionalEvent"])' in out  # stadium
    assert 'n2{"DormantEvent"}' in out  # rhombus
    assert 'n3{{"HouseEvent"}}' in out  # hexagon
    assert 'n4>"NOT"]' in out  # valid Mermaid asymmetric flag syntax
    assert 'n5("Cause")' in out  # rounded


def test_mermaid_does_not_emit_invalid_triple_braces() -> None:
    """Regression: the hexagon shape emitted the invalid ``{{{...}}}`` syntax.

    Mermaid has no triple-brace node shape; the hexagon is ``{{...}}`` and
    the rhombus is ``{...}``.
    """
    nodes = [Node("n0", "HouseEvent", "fta/x.svg", 0, 0, "HouseEvent")]
    diagram = Diagram("fta-1.0", "t", "d", "f", nodes, [], 96, 96)
    out = render_mermaid(diagram)
    assert "{{{" not in out
    assert 'n0{{"HouseEvent"}}' in out


def test_fmea_example_renders_full_chain_mermaid() -> None:
    """End-to-end: the example FMEA renders all four chain nodes."""
    out = render_analysis(EXAMPLES / "ledger-sync-fmea.yaml", "mermaid")
    assert 'item["http-client"]' in out
    assert 'failure_mode{"LossOfFunction"}' in out
    assert 'cause_0("' in out
    assert 'effect_0("' in out


def test_fta_example_renders_events_and_gates() -> None:
    """End-to-end: the example FTA renders its events and gates."""
    out = render_analysis(EXAMPLES / "ledger-sync-fta.yaml", "mermaid")
    assert "graph TD" in out
    assert '(("token-expired"))' in out  # a basic event maps to a circle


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
    nodes, edges, width, height = compute_fta_layout(_full_fta_data())
    _assert_layout_invariants(nodes, width, height)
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
        "INHIBIT",
        "XOR",
        "SEQ",
        "TransferIn",
        "TransferOut",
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
    # Edges: gate to its output event, each input to the gate, and condition edge.
    pairs = {(edge.source, edge.target, edge.kind) for edge in edges}
    assert ("g-top", "top", "causal") in pairs
    assert ("mid", "g-top", "causal") in pairs
    assert ("basic", "g-top", "causal") in pairs
    assert ("house", "g-mid", "condition") in pairs
    assert ("g-house#transfer#0", "g-house", "causal") in pairs
    assert ("top", "top#transfer-out", "transfer_out") in pairs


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
# The error paths for invalid input and CLI multi-file handling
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


def test_main_rejects_non_directory_out_for_multiple_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "single.html"
    code = main(
        [
            str(EXAMPLES / "ledger-sync-fta.yaml"),
            str(EXAMPLES / "ledger-sync-fmea.yaml"),
            "--out",
            str(out),
        ]
    )
    assert code == 2
    assert not out.exists()
    assert "existing directory" in capsys.readouterr().err


def test_main_writes_multiple_files_into_an_out_directory(tmp_path: Path) -> None:
    code = main(
        [
            str(EXAMPLES / "ledger-sync-fta.yaml"),
            str(EXAMPLES / "ledger-sync-fmea.yaml"),
            "--format",
            "html",
            "--out",
            str(tmp_path),
        ]
    )
    assert code == 0
    assert (tmp_path / "ledger-sync-fta.html").is_file()
    assert (tmp_path / "ledger-sync-fmea.html").is_file()


def test_main_rejects_duplicate_stems_for_out_directory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    out_dir = tmp_path / "out"
    dir_a.mkdir()
    dir_b.mkdir()
    out_dir.mkdir()
    minimal = (GOLDEN / "valid" / "minimal-fta.yaml").read_text(encoding="utf-8")
    file_a = dir_a / "tree.yaml"
    file_b = dir_b / "tree.yaml"
    file_a.write_text(minimal, encoding="utf-8")
    file_b.write_text(minimal, encoding="utf-8")
    code = main([str(file_a), str(file_b), "--out", str(out_dir)])
    assert code == 2
    assert not (out_dir / "tree.html").exists()
    assert "filename stem" in capsys.readouterr().err


def test_main_reports_validation_errors(capsys: pytest.CaptureFixture[str]) -> None:
    code = main([str(GOLDEN / "invalid" / "unknown-format.yaml")])
    assert code == 1
    assert "Error:" in capsys.readouterr().err
