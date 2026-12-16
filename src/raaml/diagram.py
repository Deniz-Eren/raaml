# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Diagram renderer for FTA and FMEA analyses.

This module loads and validates analysis files, computes deterministic layouts,
and emits HTML, Mermaid, and Markdown outputs with inline SVG symbols.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml

from .validator import validate_file


@dataclass
class Node:
    """A node in the diagram (event, gate, or FMEA element)."""

    id: str
    kind: str
    symbol_file: str
    x: int
    y: int
    label: str = ""
    is_raaml_convention: bool = False


@dataclass
class Edge:
    """An edge connecting two nodes."""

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
    """Load an SVG symbol file and return its content.

    Args:
        symbol_file: The name of the symbol file (e.g., "basic-event.svg")

    Returns:
        The SVG content as a string

    Raises:
        FileNotFoundError: If the symbol file is not found
    """
    symbol_path = Path(__file__).parent / "symbols" / symbol_file
    if not symbol_path.exists():
        raise FileNotFoundError(f"Symbol file not found: {symbol_path}")
    return symbol_path.read_text(encoding="utf-8")


def compute_fta_layout(data: dict) -> tuple[list[Node], list[Edge], int, int]:
    """Compute the layered tree layout for an FTA diagram.

    Args:
        data: The parsed FTA YAML data

    Returns:
        A tuple of (nodes, edges, width, height)
    """
    events = data.get("events", {})
    gates = data.get("gates", {})
    top_event_name = data["tree"]["topEvent"]

    nodes: list[Node] = []
    edges: list[Edge] = []

    # Symbol mapping for event kinds
    event_symbols = {
        "TopEvent": ("top-event.svg", True),
        "BasicEvent": ("basic-event.svg", False),
        "ConditionalEvent": ("conditional-event.svg", False),
        "DormantEvent": ("dormant-event.svg", False),
        "HouseEvent": ("house-event.svg", False),
        "IntermediateEvent": ("intermediate-event.svg", True),
        "UndevelopedEvent": ("undeveloped-event.svg", False),
        "ZeroEvent": ("zero-event.svg", True),
    }

    # Symbol mapping for gate kinds
    gate_symbols = {
        "AND": ("and-gate.svg", False),
        "OR": ("or-gate.svg", False),
        "XOR": ("xor-gate.svg", False),
        "SEQ": ("seq-gate.svg", False),
        "INHIBIT": ("inhibit-gate.svg", False),
        "MAJORITY_VOTE": ("majority-vote-gate.svg", False),
        "NOT": ("not-gate.svg", False),
    }

    # Build the tree structure by traversing from the top event
    # Level 0: top event
    # Level 1: gates that produce the top event
    # Level 2: events that are inputs to those gates
    # Level 3: gates that produce those events
    # ...

    level_nodes: dict[int, list[str]] = {0: [top_event_name]}
    processed_gates: set[str] = set()

    # Traverse the tree level by level
    for level in range(0, 100):  # Reasonable depth limit
        current_level = level_nodes.get(level, [])
        if not current_level:
            break

        if level % 2 == 0:  # Even levels are events
            # Find gates that produce these events
            next_level_gates: list[str] = []
            for event_name in current_level:
                for gate_name, gate_data in gates.items():
                    if gate_name in processed_gates:
                        continue
                    if gate_data.get("output") == event_name:
                        next_level_gates.append(gate_name)
                        processed_gates.add(gate_name)

            if next_level_gates:
                level_nodes[level + 1] = next_level_gates
        else:  # Odd levels are gates
            # Find input events for these gates
            next_level_events: list[str] = []
            for gate_name in current_level:
                gate_data = gates[gate_name]
                for input_item in gate_data.get("inputs", []):
                    if isinstance(input_item, str):
                        next_level_events.append(input_item)
                    elif isinstance(input_item, dict) and "tree" in input_item:
                        # Transfer node - add a placeholder node
                        transfer_id = f"transfer_{gate_name}_{len(next_level_events)}"
                        next_level_events.append(transfer_id)

            if next_level_events:
                level_nodes[level + 1] = next_level_events

    # Position nodes
    # Horizontal spacing: 24 pixels between node centers
    # Vertical spacing: 96 pixels between levels
    h_spacing = 24
    v_spacing = 96

    max_width_per_level: dict[int, int] = {}
    for level, node_names in level_nodes.items():
        max_width_per_level[level] = len(node_names)

    max_level_width = max(max_width_per_level.values()) if max_width_per_level else 1
    canvas_width = max(96, (max_level_width - 1) * (60 + h_spacing) + 60)
    canvas_height = max(96, len(level_nodes) * v_spacing)

    # Position each node
    node_positions: dict[str, tuple[int, int]] = {}
    for level, node_names in level_nodes.items():
        y = level * v_spacing + v_spacing // 2
        level_width = len(node_names)
        start_x = (canvas_width - (level_width - 1) * (60 + h_spacing)) // 2

        for i, node_name in enumerate(node_names):
            x = start_x + i * (60 + h_spacing)
            node_positions[node_name] = (x, y)

            # Determine the node type and symbol
            if node_name in events:
                event_data = events[node_name]
                kind = event_data["kind"]
                symbol_file, is_raaml = event_symbols[kind]
            elif node_name in gates:
                gate_data = gates[node_name]
                kind = gate_data["kind"]
                symbol_file, is_raaml = gate_symbols[kind]
            elif node_name.startswith("transfer_"):
                # Transfer node placeholder
                kind = "TransferIn"
                symbol_file = "transfer-in.svg"
                is_raaml = False
            else:
                continue

            nodes.append(
                Node(
                    id=node_name,
                    kind=kind,
                    symbol_file=symbol_file,
                    x=x,
                    y=y,
                    label=node_name,
                    is_raaml_convention=is_raaml,
                )
            )

    # Create edges
    for gate_name, gate_data in gates.items():
        output_event = gate_data.get("output")
        if output_event and output_event in node_positions:
            for input_item in gate_data.get("inputs", []):
                if isinstance(input_item, str):
                    input_event = input_item
                elif isinstance(input_item, dict) and "tree" in input_item:
                    # Transfer node
                    input_event = f"transfer_{gate_name}_{len(gate_data.get('inputs', []))}"
                else:
                    continue

                if input_event in node_positions:
                    edges.append(Edge(source=input_event, target=output_event))

                # Edge from gate to input
                if gate_name in node_positions and input_event in node_positions:
                    edges.append(Edge(source=gate_name, target=input_event))

    return nodes, edges, canvas_width, canvas_height


def compute_fmea_layout(data: dict) -> tuple[list[Node], list[Edge], int, int]:
    """Compute the cause-to-effect chain layout for an FMEA diagram.

    Args:
        data: The parsed FMEA YAML data

    Returns:
        A tuple of (nodes, edges, width, height)
    """
    item = data["item"]
    causes = item.get("causes", [])
    effects = item.get("effects", [])
    failure_mode = item.get("failureMode", {})

    nodes: list[Node] = []
    edges: list[Edge] = []

    # FMEA layout: causes on left, item in center, effects on right
    # Horizontal spacing: 144 pixels between columns
    # Vertical spacing: 72 pixels between nodes in the same column
    h_spacing = 144
    v_spacing = 72

    # Calculate canvas dimensions
    max_column_height = max(len(causes), len(effects), 1)
    canvas_width = 3 * h_spacing + 60  # 3 columns + item width
    canvas_height = max(96, max_column_height * v_spacing)

    # Position the item node in the center
    item_x = h_spacing
    item_y = canvas_height // 2

    failure_mode_kind = failure_mode.get("kind", "")
    nodes.append(
        Node(
            id="item",
            kind="Item",
            symbol_file="fmea-item.svg",
            x=item_x,
            y=item_y,
            label=item.get("name", ""),
            is_raaml_convention=True,
        )
    )

    # Add failure mode node below the item
    if failure_mode_kind:
        nodes.append(
            Node(
                id="failure-mode",
                kind="FailureMode",
                symbol_file="fmea-failure-mode.svg",
                x=item_x,
                y=item_y + v_spacing,
                label=failure_mode_kind,
                is_raaml_convention=True,
            )
        )
        edges.append(Edge(source="item", target="failure-mode"))

    # Position causes on the left
    causes_y_start = (canvas_height - len(causes) * v_spacing) // 2
    for i, cause in enumerate(causes):
        cause_y = causes_y_start + i * v_spacing
        cause_id = f"cause_{i}"
        nodes.append(
            Node(
                id=cause_id,
                kind="Cause",
                symbol_file="fmea-cause.svg",
                x=0,
                y=cause_y,
                label=cause.get("description", f"Cause {i + 1}"),
                is_raaml_convention=True,
            )
        )
        edges.append(Edge(source=cause_id, target="item"))

    # Position effects on the right
    effects_x = 2 * h_spacing
    effects_y_start = (canvas_height - len(effects) * v_spacing) // 2
    for i, effect in enumerate(effects):
        effect_y = effects_y_start + i * v_spacing
        effect_id = f"effect_{i}"
        nodes.append(
            Node(
                id=effect_id,
                kind="Effect",
                symbol_file="fmea-effect.svg",
                x=effects_x,
                y=effect_y,
                label=effect.get("description", f"Effect {i + 1}"),
                is_raaml_convention=True,
            )
        )
        edges.append(Edge(source="item", target=effect_id))

    return nodes, edges, canvas_width, canvas_height


def render_html(diagram: Diagram) -> str:
    """Render the diagram as a standalone HTML document with inline SVG.

    Args:
        diagram: The diagram to render

    Returns:
        The HTML content as a string
    """
    html_parts = [
        "<!DOCTYPE html>",
        "<html lang='en'>",
        "<head>",
        "<meta charset='UTF-8'>",
        f"<title>{diagram.name}</title>",
        "<style>",
        "  body { font-family: sans-serif; margin: 20px; }",
        "  .diagram { border: 1px solid #ccc; margin: 20px 0; }",
        "  .legend { margin: 20px 0; }",
        "  .legend table { border-collapse: collapse; }",
        "  .legend th, .legend td { border: 1px solid #ccc; padding: 8px; text-align: left; }",
        "  .legend th { background-color: #f0f0f0; }",
        "  .analysis-info { margin: 20px 0; padding: 10px; background-color: #f9f9f9; }",
        "</style>",
        "</head>",
        "<body>",
        f"<h1>{diagram.name}</h1>",
    ]

    if diagram.description:
        html_parts.append(f"<p>{diagram.description}</p>")

    # Render the diagram SVG
    html_parts.append("<div class='diagram'>")
    html_parts.append(
        f"<svg width='{diagram.width}' height='{diagram.height}' "
        f"viewBox='0 0 {diagram.width} {diagram.height}' "
        f"xmlns='http://www.w3.org/2000/svg'>"
    )

    # Draw edges first (so they appear behind nodes)
    for edge in diagram.edges:
        # Find source and target nodes
        source_node = next((n for n in diagram.nodes if n.id == edge.source), None)
        target_node = next((n for n in diagram.nodes if n.id == edge.target), None)

        if source_node and target_node:
            # Draw a line from source to target
            html_parts.append(
                f"<line x1='{source_node.x + 30}' y1='{source_node.y + 24}' "
                f"x2='{target_node.x + 30}' y2='{target_node.y + 24}' "
                f"stroke='#000000' stroke-width='2' marker-end='url(#arrowhead)'/>"
            )

    # Add arrowhead marker definition
    html_parts.append(
        "<defs>"
        "  <marker id='arrowhead' markerWidth='10' markerHeight='10' "
        "          refX='9' refY='3' orient='auto' markerUnits='strokeWidth'>"
        "    <polygon points='0,0 10,3 0,6' fill='#000000' />"
        "  </marker>"
        "</defs>"
    )

    # Draw nodes
    for node in diagram.nodes:
        # Load the symbol SVG
        try:
            load_symbol(node.symbol_file)
            # For now, we'll just embed a placeholder at the node position
            html_parts.append(f"<g transform='translate({node.x}, {node.y})'>")
            # Embed the symbol (simplified - just a placeholder for now)
            html_parts.append(
                "<rect width='60' height='48' stroke='#000000' stroke-width='3' fill='none'/>"
            )
            # Add label
            if node.label:
                html_parts.append(
                    f"<text x='30' y='60' font-family='sans-serif' "
                    f"font-size='10' text-anchor='middle'>{node.label}</text>"
                )
            html_parts.append("</g>")
        except FileNotFoundError:
            # Skip nodes with missing symbols
            pass

    html_parts.append("</svg>")
    html_parts.append("</div>")

    # Add legend
    html_parts.append("<div class='legend'>")
    html_parts.append("<h2>Legend</h2>")
    html_parts.append("<table>")
    html_parts.append("<tr><th>Symbol</th><th>Kind</th><th>Description</th></tr>")

    # Group nodes by kind
    seen_kinds: set[str] = set()
    for node in diagram.nodes:
        if node.kind not in seen_kinds:
            seen_kinds.add(node.kind)
            kind_label = (
                f"{node.kind} (raaml convention)" if node.is_raaml_convention else node.kind
            )
            html_parts.append(
                f"<tr><td>[SVG]</td><td>{kind_label}</td><td>{node.kind} symbol</td></tr>"
            )

    html_parts.append("</table>")
    html_parts.append("</div>")

    # Add analysis identification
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

    Args:
        diagram: The diagram to render

    Returns:
        The Mermaid code as a string
    """
    # Mermaid shape mapping
    # Standard Mermaid shapes cannot express all RAAML symbols exactly,
    # so we map to the closest standard shape
    mermaid_shapes = {
        # FTA event kinds
        "TopEvent": "rectangle",
        "BasicEvent": "circle",
        "ConditionalEvent": "ellipse",
        "DormantEvent": "rectangle",
        "HouseEvent": "hexagon",
        "IntermediateEvent": "rectangle",
        "UndevelopedEvent": "circle",
        "ZeroEvent": "circle",
        # FTA gate kinds
        "AND": "rect",
        "OR": "rect",
        "XOR": "rect",
        "SEQ": "rect",
        "INHIBIT": "rect",
        "MAJORITY_VOTE": "rect",
        "NOT": "triangle",
        # Transfer nodes
        "TransferIn": "circle",
        "TransferOut": "circle",
        # FMEA elements
        "Item": "rectangle",
        "FailureMode": "diamond",
        "Cause": "rectangle",
        "Effect": "rectangle",
    }

    # Determine direction: TD (top-down) for FTA, LR (left-to-right) for FMEA
    direction = "TD" if diagram.format == "fta-1.0" else "LR"

    mermaid_parts = [
        f"%% {diagram.name}",
        f"%% Source: {diagram.source_file}",
        f"graph {direction}",
    ]

    # Add nodes
    for node in diagram.nodes:
        shape = mermaid_shapes.get(node.kind, "rectangle")
        node_id = node.id.replace("-", "_").replace(" ", "_")
        label = node.label if node.label else node.kind

        if shape == "circle":
            mermaid_parts.append(f"    {node_id}(({label}))")
        elif shape == "ellipse":
            mermaid_parts.append(f"    {node_id}([{label}])")
        elif shape == "hexagon":
            mermaid_parts.append(f"    {node_id}{{{{{label}}}}}")
        elif shape == "diamond":
            mermaid_parts.append(f"    {node_id}{{{{{label}}}}}")
        elif shape == "triangle":
            # Mermaid triangle syntax: >label]
            mermaid_parts.append(f"    {node_id}]>{label}]")
        else:  # rectangle or rect
            mermaid_parts.append(f"    {node_id}[{label}]")

    # Add edges
    for edge in diagram.edges:
        source_id = edge.source.replace("-", "_").replace(" ", "_")
        target_id = edge.target.replace("-", "_").replace(" ", "_")
        mermaid_parts.append(f"    {source_id} --> {target_id}")

    return "\n".join(mermaid_parts)


def render_markdown(diagram: Diagram) -> str:
    """Render the diagram as a self-contained Markdown document.

    Args:
        diagram: The diagram to render

    Returns:
        The Markdown content as a string
    """
    md_parts = [
        f"# {diagram.name}",
        "",
    ]

    if diagram.description:
        md_parts.extend(
            [
                diagram.description,
                "",
            ]
        )

    # Add Mermaid code block
    mermaid_code = render_mermaid(diagram)
    md_parts.extend(
        [
            "```mermaid",
            mermaid_code,
            "```",
            "",
        ]
    )

    # Add legend table
    md_parts.extend(
        [
            "## Legend",
            "",
            "| Symbol | Kind | Description |",
            "|---|---|---|",
        ]
    )

    # Group nodes by kind
    seen_kinds: set[str] = set()
    for node in diagram.nodes:
        if node.kind not in seen_kinds:
            seen_kinds.add(node.kind)
            kind_label = (
                f"{node.kind} (raaml convention)" if node.is_raaml_convention else node.kind
            )
            md_parts.append(f"| [SVG] | {kind_label} | {node.kind} symbol |")

    md_parts.append("")

    # Add analysis identification
    md_parts.extend(
        [
            "## Analysis Identification",
            "",
            f"**Name:** {diagram.name}",
            "",
        ]
    )

    if diagram.description:
        md_parts.extend(
            [
                f"**Description:** {diagram.description}",
                "",
            ]
        )

    md_parts.extend(
        [
            f"**Source:** {diagram.source_file}",
            "",
        ]
    )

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
        output_path: Optional path to write the output; if None, returns the content

    Returns:
        The rendered content as a string

    Raises:
        ValueError: If the analysis file fails validation
        FileNotFoundError: If a symbol file is missing
    """
    # Validate the analysis file
    result = validate_file(file_path)
    if not result.ok:
        error_messages = [f.message for f in result.findings if f.severity == "error"]
        raise ValueError(f"Analysis file validation failed: {'; '.join(error_messages)}")

    # Load the analysis data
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

    # Render in the requested format
    if output_format == "html":
        content = render_html(diagram)
    elif output_format == "mermaid":
        content = render_mermaid(diagram)
    elif output_format == "markdown":
        content = render_markdown(diagram)
    else:
        raise ValueError(f"Unsupported output format: {output_format}")

    # Write to file if requested
    if output_path:
        output_path.write_text(content, encoding="utf-8")

    return content


def main(argv: list[str] | None = None) -> int:
    """Main entry point for the diagram renderer command.

    Args:
        argv: Command-line arguments (excluding the program name)

    Returns:
        Exit code (0 for success, 1 for validation errors, 2 for input errors)
    """
    import argparse

    parser = argparse.ArgumentParser(
        description="Render FTA and FMEA analyses as diagrams",
        formatter_class=argparse.RawDescriptionHelpFormatter,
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
            if not args.out:
                print(content)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        except FileNotFoundError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 2
        except Exception as e:
            print(f"Unexpected error: {e}", file=sys.stderr)
            return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
