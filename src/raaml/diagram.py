# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Diagram renderer for FTA and FMEA analyses.

This module loads and validates analysis files, computes deterministic
layouts, and emits HTML, Mermaid, and Markdown outputs with inline SVG
symbols. The notation is defined in docs/formats/diagram-notation.md; the
symbol geometry was verified against the OMG stereotype icons decoded from
the fetched XMI files (ADR-21, ADR-22).
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml

from .validator import validate_file

SYMBOLS_DIR = Path(__file__).parent / "symbols"
SVG_NS = "http://www.w3.org/2000/svg"
SYMBOL_SIZE = 96

# FTA layout constants (notation reference: "FTA Tree Layout")
FTA_H_PITCH = 120  # 96 symbol + 24 gap, left edge to left edge
FTA_V_PITCH = 144  # 96 symbol + 48 gap, level to level

# FMEA layout constants (notation reference: "FMEA Chain Layout")
FMEA_H_PITCH = 144  # 96 symbol + 48 gap, column to column
FMEA_V_PITCH = 120  # 96 symbol + 24 gap, node to node in a column

# Event kind -> (symbol file, is raaml convention). Provenance verified
# against the decoded OMG icons: FTA.xmi carries BasicEvent,
# ConditionalEvent, DormantEvent, HouseEvent, ZeroEvent, all seven gates,
# and TransferIn; GeneralRAAML.xmi carries Undeveloped. TopEvent,
# IntermediateEvent, and TransferOut have no OMG icon (ADR-22).
FTA_EVENT_SYMBOLS: dict[str, tuple[str, bool]] = {
    "TopEvent": ("fta/top-event.svg", True),
    "BasicEvent": ("fta/basic-event.svg", False),
    "ConditionalEvent": ("fta/conditional-event.svg", False),
    "DormantEvent": ("fta/dormant-event.svg", False),
    "HouseEvent": ("fta/house-event.svg", False),
    "IntermediateEvent": ("fta/intermediate-event.svg", True),
    "UndevelopedEvent": ("fta/undeveloped-event.svg", False),
    "ZeroEvent": ("fta/zero-event.svg", False),
}

FTA_GATE_SYMBOLS: dict[str, tuple[str, bool]] = {
    "AND": ("fta/and-gate.svg", False),
    "OR": ("fta/or-gate.svg", False),
    "XOR": ("fta/xor-gate.svg", False),
    "SEQ": ("fta/seq-gate.svg", False),
    "INHIBIT": ("fta/inhibit-gate.svg", False),
    "MAJORITY_VOTE": ("fta/majority-vote-gate.svg", False),
    "NOT": ("fta/not-gate.svg", False),
}

TRANSFER_SYMBOLS: dict[str, tuple[str, bool]] = {
    "TransferIn": ("fta/transfer-in.svg", False),
    "TransferOut": ("fta/transfer-out.svg", True),
}

# FMEA elements are raaml conventions: FMEA is a tabular method in RAAML
# and carries no graphical notation in the metamodel (ADR-22).
FMEA_SYMBOLS: dict[str, tuple[str, bool]] = {
    "Item": ("fmea/item.svg", True),
    "FailureMode": ("fmea/failure-mode.svg", True),
    "Cause": ("fmea/cause.svg", True),
    "Effect": ("fmea/effect.svg", True),
}


@dataclass
class Node:
    """A node in the diagram (event, gate, or FMEA element).

    x and y are the top-left corner of the 96x96 symbol box.
    """

    id: str
    kind: str
    symbol_file: str
    x: int
    y: int
    label: str = ""
    is_raaml_convention: bool = False
    annotation: str = ""


@dataclass
class Edge:
    """A directed edge from source to target (cause to effect)."""

    source: str
    target: str


@dataclass
class Diagram:
    """A rendered diagram with nodes, edges, and metadata."""

    format: Literal["fta-1.0", "fmea-1.0"]
    name: str
    description: str
    source_file: str
    nodes: list[Node]
    edges: list[Edge]
    width: int
    height: int


def load_symbol(symbol_file: str) -> str:
    """Load an SVG symbol file and return its full content.

    Args:
        symbol_file: Path relative to the symbols directory
            (e.g., "fta/basic-event.svg")

    Returns:
        The SVG content as a string

    Raises:
        FileNotFoundError: If the symbol file is not found
    """
    symbol_path = SYMBOLS_DIR / symbol_file
    if not symbol_path.exists():
        raise FileNotFoundError(f"Symbol file not found: {symbol_path}")
    return symbol_path.read_text(encoding="utf-8")


def symbol_inner_svg(symbol_file: str) -> str:
    """Return the inner elements of a symbol file for inline embedding.

    The copyright comments of the source file are not part of the returned
    markup; the attribution lives in the symbol file itself.

    Args:
        symbol_file: Path relative to the symbols directory

    Returns:
        The serialized inner SVG elements as a string

    Raises:
        FileNotFoundError: If the symbol file is not found
    """
    tree = ET.parse(SYMBOLS_DIR / symbol_file)
    root = tree.getroot()
    ET.register_namespace("", SVG_NS)
    parts = [ET.tostring(child, encoding="unicode") for child in root if isinstance(child.tag, str)]
    return "".join(parts)


def _node_for(
    node_id: str,
    kind: str,
    symbol_map: dict[str, tuple[str, bool]],
    x: int,
    y: int,
    label: str = "",
    annotation: str = "",
) -> Node:
    symbol_file, is_raaml = symbol_map[kind]
    return Node(
        id=node_id,
        kind=kind,
        symbol_file=symbol_file,
        x=x,
        y=y,
        label=label,
        is_raaml_convention=is_raaml,
        annotation=annotation,
    )


def compute_fta_layout(data: dict) -> tuple[list[Node], list[Edge], int, int]:
    """Compute the layered tree layout for an FTA diagram.

    The top event is at the root (top center). Gates that produce an event
    are placed one level below it; the input events of those gates are one
    level below the gate, and so on. Sibling order follows the document
    order of the events and gates maps. A node is placed at the shallowest
    level assigned to it.

    Args:
        data: The parsed FTA YAML data

    Returns:
        A tuple of (nodes, edges, width, height)
    """
    events: dict = data.get("events", {})
    gates: dict = data.get("gates", {})
    top_event_name = data["tree"]["topEvent"]

    edges: list[Edge] = []
    # id -> (kind, label, annotation)
    placed: dict[str, tuple[str, str, str]] = {}
    level_nodes: dict[int, list[str]] = {0: [top_event_name]}
    placed[top_event_name] = (
        events[top_event_name]["kind"],
        top_event_name,
        "",
    )
    processed_gates: set[str] = set()

    for level in range(200):  # depth bound; the validator rejects cycles
        current = level_nodes.get(level, [])
        if not current:
            break

        if level % 2 == 0:
            # Events: find the gates that produce them (placed below).
            next_nodes: list[str] = []
            for event_name in current:
                for gate_name, gate_data in gates.items():
                    if gate_name in processed_gates:
                        continue
                    if gate_data.get("output") == event_name:
                        processed_gates.add(gate_name)
                        next_nodes.append(gate_name)
                        placed.setdefault(
                            gate_name,
                            (gate_data["kind"], gate_name, ""),
                        )
        else:
            # Gates: collect their input events and transfer nodes.
            next_nodes = []
            for gate_name in current:
                gate_data = gates[gate_name]
                for index, item in enumerate(gate_data.get("inputs", [])):
                    if isinstance(item, str):
                        input_name = item
                        annotation = ""
                    elif isinstance(item, dict) and "tree" in item:
                        input_name = f"{gate_name}#transfer#{index}"
                        annotation = str(item["tree"])
                    else:
                        continue
                    if input_name not in placed:
                        if annotation:
                            placed[input_name] = ("TransferIn", input_name, annotation)
                        else:
                            placed[input_name] = (
                                events[input_name]["kind"],
                                input_name,
                                "",
                            )
                    next_nodes.append(input_name)

        # Deduplicate, preserving document order; skip already-placed nodes.
        seen: set[str] = set()
        ordered: list[str] = []
        for node_id in next_nodes:
            if node_id not in seen:
                # A node keeps its shallowest level.
                if any(node_id in ids for ids in level_nodes.values()):
                    continue
                seen.add(node_id)
                ordered.append(node_id)
        if ordered:
            level_nodes[level + 1] = ordered

    # Position the nodes: x is the left edge of the 96x96 symbol box.
    node_positions: dict[str, tuple[int, int]] = {}
    max_count = max((len(ids) for ids in level_nodes.values()), default=1)
    canvas_width = max(SYMBOL_SIZE, max_count * FTA_H_PITCH - (FTA_H_PITCH - SYMBOL_SIZE))
    for level, node_ids in sorted(level_nodes.items()):
        y = level * FTA_V_PITCH
        count = len(node_ids)
        span = count * FTA_H_PITCH - (FTA_H_PITCH - SYMBOL_SIZE)
        start_x = (canvas_width - span) // 2
        for i, node_id in enumerate(node_ids):
            node_positions[node_id] = (start_x + i * FTA_H_PITCH, y)

    nodes: list[Node] = []
    for node_id, (x, y) in node_positions.items():
        kind, label, annotation = placed[node_id]
        if kind == "TransferIn":
            symbol_file, is_raaml = TRANSFER_SYMBOLS["TransferIn"]
            nodes.append(
                Node(
                    id=node_id,
                    kind=kind,
                    symbol_file=symbol_file,
                    x=x,
                    y=y,
                    label=annotation,
                    is_raaml_convention=is_raaml,
                )
            )
        elif kind in FTA_GATE_SYMBOLS:
            nodes.append(_node_for(node_id, kind, FTA_GATE_SYMBOLS, x, y, label))
        else:
            nodes.append(_node_for(node_id, kind, FTA_EVENT_SYMBOLS, x, y, label))

    # Edges: causality points from inputs to the gate, and from the gate to
    # its output event (the icon stubs confirm the orientation: one stub on
    # top toward the output, two on the bottom toward the inputs).
    for gate_name, gate_data in gates.items():
        if gate_name not in node_positions:
            continue
        output_event = gate_data.get("output")
        if output_event in node_positions:
            edges.append(Edge(source=gate_name, target=output_event))
        for item in gate_data.get("inputs", []):
            if isinstance(item, str):
                input_name = item
            elif isinstance(item, dict) and "tree" in item:
                index = gate_data.get("inputs", []).index(item)
                input_name = f"{gate_name}#transfer#{index}"
            else:
                continue
            if input_name in node_positions:
                edges.append(Edge(source=input_name, target=gate_name))

    canvas_height = max(SYMBOL_SIZE, (max(level_nodes.keys(), default=0) + 1) * FTA_V_PITCH)
    return nodes, edges, canvas_width, canvas_height


def compute_fmea_layout(data: dict) -> tuple[list[Node], list[Edge], int, int]:
    """Compute the cause-to-effect chain layout for an FMEA diagram.

    The causes are on the left in document order, the item node is in the
    center with its failure mode below it, and the effects are on the right
    in document order. The RPN is an annotation on the item node.

    Args:
        data: The parsed FMEA YAML data

    Returns:
        A tuple of (nodes, edges, width, height)
    """
    item = data["item"]
    causes: dict = data.get("causes", {})
    effects: dict = data.get("effects", {})
    failure_mode: dict = data.get("failureMode", {})
    rpn = data.get("rpn", {})
    failure_mode_kind = failure_mode.get("kind", "")

    nodes: list[Node] = []
    edges: list[Edge] = []

    max_count = max(len(causes), len(effects), 1)
    column_height = max_count * FMEA_V_PITCH - (FMEA_V_PITCH - SYMBOL_SIZE)
    # The center column stacks the failure mode below the item with a 24-pixel
    # gap, so the canvas must fit the whole item + failure-mode stack, not a
    # single symbol; otherwise the failure-mode node is clipped below the edge.
    center_stack_height = (
        SYMBOL_SIZE + (FMEA_V_PITCH - SYMBOL_SIZE) + SYMBOL_SIZE
        if failure_mode_kind
        else SYMBOL_SIZE
    )
    canvas_width = 2 * FMEA_H_PITCH + SYMBOL_SIZE
    canvas_height = max(column_height, center_stack_height, SYMBOL_SIZE)

    # Item node: center column; the item + failure-mode stack is centered.
    item_x = FMEA_H_PITCH
    item_y = (canvas_height - center_stack_height) // 2
    rpn_annotation = ""
    if isinstance(rpn, dict) and "RPN" in rpn:
        rpn_annotation = f"RPN {rpn['RPN']}"
    nodes.append(
        _node_for(
            "item",
            "Item",
            FMEA_SYMBOLS,
            item_x,
            item_y,
            label=str(item.get("name", "")),
            annotation=rpn_annotation,
        )
    )

    # Failure mode: below the item.
    if failure_mode_kind:
        nodes.append(
            _node_for(
                "failure-mode",
                "FailureMode",
                FMEA_SYMBOLS,
                item_x,
                item_y + SYMBOL_SIZE + (FMEA_V_PITCH - SYMBOL_SIZE),
                label=failure_mode_kind,
            )
        )
        edges.append(Edge(source="item", target="failure-mode"))

    # Causes: left column, vertically centered, document order top to bottom.
    causes_span = len(causes) * FMEA_V_PITCH - (FMEA_V_PITCH - SYMBOL_SIZE) if causes else 0
    causes_start = (canvas_height - causes_span) // 2
    for i, (cause_name, cause) in enumerate(causes.items()):
        cause_id = f"cause-{i}"
        nodes.append(
            _node_for(
                cause_id,
                "Cause",
                FMEA_SYMBOLS,
                0,
                causes_start + i * FMEA_V_PITCH,
                label=str(cause.get("description", cause_name)),
            )
        )
        edges.append(Edge(source=cause_id, target="item"))

    # Effects: right column, vertically centered, document order top to bottom.
    effects_x = 2 * FMEA_H_PITCH
    effects_span = len(effects) * FMEA_V_PITCH - (FMEA_V_PITCH - SYMBOL_SIZE) if effects else 0
    effects_start = (canvas_height - effects_span) // 2
    for i, (effect_name, effect) in enumerate(effects.items()):
        effect_id = f"effect-{i}"
        nodes.append(
            _node_for(
                effect_id,
                "Effect",
                FMEA_SYMBOLS,
                effects_x,
                effects_start + i * FMEA_V_PITCH,
                label=str(effect.get("description", effect_name)),
            )
        )
        edges.append(Edge(source="item", target=effect_id))

    return nodes, edges, canvas_width, canvas_height


def _anchor(node: Node, side: str) -> tuple[int, int]:
    """Return the anchor point of a node on the given side."""
    if side == "top":
        return (node.x + SYMBOL_SIZE // 2, node.y)
    if side == "bottom":
        return (node.x + SYMBOL_SIZE // 2, node.y + SYMBOL_SIZE)
    if side == "left":
        return (node.x, node.y + SYMBOL_SIZE // 2)
    return (node.x + SYMBOL_SIZE, node.y + SYMBOL_SIZE // 2)  # right


def render_html(diagram: Diagram) -> str:
    """Render the diagram as a standalone HTML document with inline SVG.

    Args:
        diagram: The diagram to render

    Returns:
        The HTML content as a string
    """
    positions = {node.id: node for node in diagram.nodes}
    html_parts = [
        "<!DOCTYPE html>",
        "<html lang='en'>",
        "<head>",
        "<meta charset='UTF-8'>",
        f"<title>{diagram.name}</title>",
        "<style>",
        "  body { font-family: sans-serif; margin: 20px; }",
        "  .diagram { border: 1px solid #ccc; margin: 20px 0; }",
        "  .legend table { border-collapse: collapse; }",
        "  .legend th, .legend td { border: 1px solid #ccc; padding: 8px;",
        "    text-align: left; }",
        "  .legend th { background-color: #f0f0f0; }",
        "  .analysis-info { margin: 20px 0; padding: 10px;",
        "    background-color: #f9f9f9; }",
        "  .node-label { font-family: sans-serif; font-size: 10px;",
        "    text-anchor: middle; fill: #000000; }",
        "</style>",
        "</head>",
        "<body>",
        f"<h1>{diagram.name}</h1>",
    ]

    if diagram.description:
        html_parts.append(f"<p>{diagram.description}</p>")

    html_parts.append("<div class='diagram'>")
    html_parts.append(
        f"<svg width='{diagram.width}' height='{diagram.height}' "
        f"viewBox='0 0 {diagram.width} {diagram.height}' "
        f"xmlns='{SVG_NS}'>"
    )
    html_parts.append(
        "<defs>"
        "<marker id='arrowhead' markerWidth='10' markerHeight='10' "
        "refX='9' refY='3' orient='auto' markerUnits='strokeWidth'>"
        "<polygon points='0,0 10,3 0,6' fill='#000000' />"
        "</marker>"
        "</defs>"
    )

    # Edges first, so nodes draw on top.
    for edge in diagram.edges:
        source = positions.get(edge.source)
        target = positions.get(edge.target)
        if not source or not target:
            continue
        if diagram.format == "fta-1.0":
            # Vertical tree: connect bottom to top.
            if source.y > target.y:
                x1, y1 = _anchor(source, "top")
                x2, y2 = _anchor(target, "bottom")
            else:
                x1, y1 = _anchor(source, "bottom")
                x2, y2 = _anchor(target, "top")
        else:
            # Horizontal chain: connect right to left.
            x1, y1 = _anchor(source, "right")
            x2, y2 = _anchor(target, "left")
            if diagram.edges and edge.target == "failure-mode":
                # Item to failure mode: vertical connection.
                x1, y1 = _anchor(source, "bottom")
                x2, y2 = _anchor(target, "top")
        html_parts.append(
            f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' "
            f"stroke='#000000' stroke-width='2' marker-end='url(#arrowhead)'/>"
        )

    # Nodes: embed each symbol as a nested SVG at its position.
    for node in diagram.nodes:
        inner = symbol_inner_svg(node.symbol_file)
        html_parts.append(
            f"<svg x='{node.x}' y='{node.y}' width='{SYMBOL_SIZE}' "
            f"height='{SYMBOL_SIZE}' viewBox='0 0 {SYMBOL_SIZE} "
            f"{SYMBOL_SIZE}'>{inner}</svg>"
        )
        if node.annotation:
            # Annotation inside the symbol box (RPN on the item node).
            html_parts.append(
                f"<text class='node-label' x='{node.x + SYMBOL_SIZE // 2}' "
                f"y='{node.y + SYMBOL_SIZE // 2 + 30}'>{node.annotation}</text>"
            )
        if node.label and node.kind in ("TransferIn", "FailureMode"):
            # Labels below the symbol for transfer targets and failure modes.
            html_parts.append(
                f"<text class='node-label' x='{node.x + SYMBOL_SIZE // 2}' "
                f"y='{node.y + SYMBOL_SIZE + 12}'>{node.label}</text>"
            )

    html_parts.append("</svg>")
    html_parts.append("</div>")

    # Legend with miniature symbols.
    html_parts.append("<div class='legend'>")
    html_parts.append("<h2>Legend</h2>")
    html_parts.append("<table>")
    html_parts.append("<tr><th>Symbol</th><th>Kind</th><th>Provenance</th></tr>")
    seen: set[str] = set()
    for node in diagram.nodes:
        if node.kind in seen:
            continue
        seen.add(node.kind)
        inner = symbol_inner_svg(node.symbol_file)
        provenance = (
            "raaml convention (no OMG icon in the specification)"
            if node.is_raaml_convention
            else "OMG RAAML notation geometry"
        )
        html_parts.append(
            "<tr>"
            f"<td><svg width='32' height='32' viewBox='0 0 {SYMBOL_SIZE} "
            f"{SYMBOL_SIZE}'>{inner}</svg></td>"
            f"<td>{node.kind}</td>"
            f"<td>{provenance}</td>"
            "</tr>"
        )
    html_parts.append("</table>")
    html_parts.append("</div>")

    html_parts.append("<div class='analysis-info'>")
    html_parts.append("<h2>Analysis Identification</h2>")
    html_parts.append(f"<p><strong>Name:</strong> {diagram.name}</p>")
    if diagram.description:
        html_parts.append(f"<p><strong>Description:</strong> {diagram.description}</p>")
    html_parts.append(f"<p><strong>Source:</strong> {diagram.source_file}</p>")
    html_parts.append("</div>")

    html_parts.append("</body>")
    html_parts.append("</html>")
    return "\n".join(html_parts)


def render_mermaid(diagram: Diagram) -> str:
    """Render the diagram as Mermaid flowchart code.

    Standard Mermaid shapes cannot express the house event, the curved gate
    bodies, the bowtie NOT, or the conditional ellipse, so each kind maps
    to the closest standard shape; the exact symbol fidelity is carried by
    the HTML output (ADR-21).

    Args:
        diagram: The diagram to render

    Returns:
        The Mermaid code as a string
    """
    mermaid_shapes = {
        "TopEvent": "rectangle",
        "BasicEvent": "circle",
        "ConditionalEvent": "ellipse",
        "DormantEvent": "diamond",
        "HouseEvent": "hexagon",
        "IntermediateEvent": "rectangle",
        "UndevelopedEvent": "diamond",
        "ZeroEvent": "hexagon",
        "AND": "rect",
        "OR": "rect",
        "XOR": "rect",
        "SEQ": "rect",
        "INHIBIT": "rect",
        "MAJORITY_VOTE": "rect",
        "NOT": "triangle",
        "TransferIn": "circle",
        "TransferOut": "circle",
        "Item": "rectangle",
        "FailureMode": "diamond",
        "Cause": "rounded",
        "Effect": "rounded",
    }

    direction = "TD" if diagram.format == "fta-1.0" else "LR"
    mermaid_parts = [
        f"%% {diagram.name}",
        f"%% Source: {diagram.source_file}",
        f"graph {direction}",
    ]

    for node in diagram.nodes:
        shape = mermaid_shapes.get(node.kind, "rectangle")
        node_id = node.id.replace("-", "_").replace("#", "_").replace(" ", "_")
        label = node.label if node.label else node.kind
        if shape == "circle":
            mermaid_parts.append(f"    {node_id}(({label}))")
        elif shape == "ellipse":
            mermaid_parts.append(f"    {node_id}([{label}])")
        elif shape == "diamond":
            mermaid_parts.append(f"    {node_id}{{{label}}}")
        elif shape == "hexagon":
            mermaid_parts.append(f"    {node_id}{{{{{label}}}}}")
        elif shape == "triangle":
            mermaid_parts.append(f"    {node_id}]>{label}]")
        elif shape == "rounded":
            mermaid_parts.append(f"    {node_id}({label})")
        else:
            mermaid_parts.append(f"    {node_id}[{label}]")

    for edge in diagram.edges:
        source_id = edge.source.replace("-", "_").replace("#", "_").replace(" ", "_")
        target_id = edge.target.replace("-", "_").replace("#", "_").replace(" ", "_")
        mermaid_parts.append(f"    {source_id} --> {target_id}")

    return "\n".join(mermaid_parts)


def render_markdown(diagram: Diagram) -> str:
    """Render the diagram as a self-contained Markdown document.

    Args:
        diagram: The diagram to render

    Returns:
        The Markdown content as a string
    """
    md_parts = [f"# {diagram.name}", ""]
    if diagram.description:
        md_parts.extend([diagram.description, ""])

    md_parts.extend(["```mermaid", render_mermaid(diagram), "```", ""])

    md_parts.extend(
        [
            "## Legend",
            "",
            "| Kind | Provenance |",
            "|---|---|",
        ]
    )
    seen: set[str] = set()
    for node in diagram.nodes:
        if node.kind in seen:
            continue
        seen.add(node.kind)
        provenance = (
            "raaml convention (no OMG icon in the specification)"
            if node.is_raaml_convention
            else "OMG RAAML notation geometry"
        )
        md_parts.append(f"| {node.kind} | {provenance} |")
    md_parts.append("")

    md_parts.extend(
        [
            "## Analysis Identification",
            "",
            f"**Name:** {diagram.name}",
            "",
        ]
    )
    if diagram.description:
        md_parts.extend([f"**Description:** {diagram.description}", ""])
    md_parts.extend([f"**Source:** {diagram.source_file}", ""])
    return "\n".join(md_parts)


def render_analysis(
    file_path: Path,
    output_format: Literal["html", "mermaid", "markdown"] = "html",
    output_path: Path | None = None,
) -> str:
    """Render an analysis file as a diagram.

    Args:
        file_path: Path to the analysis YAML file
        output_format: The output format ("html", "mermaid", or "markdown")
        output_path: Optional path to write the output; if None, only the
            content is returned

    Returns:
        The rendered content as a string

    Raises:
        ValueError: If the analysis file fails validation or the format is
            unsupported
        FileNotFoundError: If a symbol file is missing
    """
    result = validate_file(file_path)
    if not result.ok:
        # The validator has no severity levels: every finding is an error.
        details = "; ".join(finding.render() for finding in result.findings)
        raise ValueError(f"Analysis file validation failed: {details}")

    with open(file_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    format_str = data.get("format", "")
    if format_str == "fta-1.0":
        nodes, edges, width, height = compute_fta_layout(data)
        diagram = Diagram(
            format="fta-1.0",
            name=data["tree"]["name"],
            description=data["tree"].get("description", ""),
            source_file=str(file_path),
            nodes=nodes,
            edges=edges,
            width=width,
            height=height,
        )
    elif format_str == "fmea-1.0":
        nodes, edges, width, height = compute_fmea_layout(data)
        diagram = Diagram(
            format="fmea-1.0",
            name=data["item"]["name"],
            description=data["item"].get("description", ""),
            source_file=str(file_path),
            nodes=nodes,
            edges=edges,
            width=width,
            height=height,
        )
    else:
        raise ValueError(f"Unsupported format: {format_str}")

    if output_format == "html":
        content = render_html(diagram)
    elif output_format == "mermaid":
        content = render_mermaid(diagram)
    elif output_format == "markdown":
        content = render_markdown(diagram)
    else:
        raise ValueError(f"Unsupported output format: {output_format}")

    if output_path:
        output_path.write_text(content, encoding="utf-8")
    return content


def main(argv: list[str] | None = None) -> int:
    """Main entry point for the diagram renderer command.

    Args:
        argv: Command-line arguments (excluding the program name)

    Returns:
        Exit code (0 for success, 1 for validation errors, 2 for input
        errors such as a missing symbol asset or a failed output write)
    """
    import argparse

    parser = argparse.ArgumentParser(
        description="Render FTA and FMEA analyses as diagrams",
    )
    parser.add_argument(
        "files",
        nargs="+",
        type=Path,
        help="Analysis YAML file(s) to render",
    )
    parser.add_argument(
        "--format",
        choices=["html", "mermaid", "markdown"],
        default="html",
        help="Output format (default: html)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        help="Output file path (default: stdout)",
    )
    args = parser.parse_args(argv)

    for file_path in args.files:
        try:
            content = render_analysis(file_path, args.format, args.out)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        except (FileNotFoundError, OSError) as e:
            print(f"Error: {e}", file=sys.stderr)
            return 2
        if not args.out:
            print(content)
    return 0


if __name__ == "__main__":
    sys.exit(main())
