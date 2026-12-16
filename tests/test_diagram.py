# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Tests for the diagram renderer module ``src/raaml/diagram.py``.

The tests are hermetic: they build layout inputs in memory or render the
example analyses as Mermaid, and they do not depend on the fetched OMG
reference files or on loading any symbol asset. They cover the FMEA chain
layout (including the regressions that the failure-mode, cause, and effect
nodes are all emitted and that every node fits the canvas), the Mermaid
shape mapping, and the end-to-end rendering of the example analyses.
"""

from pathlib import Path

import pytest

from raaml.diagram import (
    SYMBOL_SIZE,
    Diagram,
    Node,
    compute_fmea_layout,
    render_analysis,
    render_mermaid,
)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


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
