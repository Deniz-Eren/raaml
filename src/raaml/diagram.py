# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Diagram renderer for FTA and FMEA analyses.

This module loads and validates analysis files, computes deterministic
layouts, and emits HTML, Mermaid, and Markdown outputs with inline SVG
symbols. The notation is defined in docs/formats/diagram-notation.md; the
symbol geometry was verified against the OMG stereotype icons decoded from
the fetched XMI files (ADR-21, ADR-22).

The HTML output uses a layered HTML+SVG stage (ADR-23): a bottom inline SVG
layer draws orthogonal connector paths, shape frames, and crisp 96x96-viewBox
SVG symbols from ``src/raaml/symbols/``, and a top positioned HTML ``<div>``
layer manages multi-line text wrapping and metadata badges inside or attached
to each symbol with zero JavaScript and no external dependencies.
"""

from __future__ import annotations

import html
import sys
import textwrap
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml

from .validator import validate_file

SYMBOLS_DIR = Path(__file__).parent / "symbols"
SVG_NS = "http://www.w3.org/2000/svg"
SYMBOL_SIZE = 96

# Canvas and FTA layout constants (ADR-23, docs/formats/diagram-notation.md).
CANVAS_PAD = 24
FTA_RECT_EVENT_W = 204
FTA_COMP_EVENT_W = 192
FTA_EVENT_SYM_SIZE = 84
FTA_EVENT_STEM_PAD = 6
FTA_TRANSFER_W = 180
FTA_TRANSFER_SYM_SIZE = 72
FTA_GATE_SYM_SIZE = 72
FTA_GATE_LABEL_W = 104
FTA_GATE_LABEL_GAP = 6
FTA_H_GAP = 28
FTA_V_GAP = 40
FTA_SIDE_GAP = 32
FTA_SIDE_V_GAP = 20

# FMEA layout constants (ADR-23, docs/formats/diagram-notation.md).
FMEA_CARD_W = 248
FMEA_H_GAP = 72
FMEA_V_GAP = 24
FMEA_FM_GAP = 36
FMEA_ICON_SIZE = 24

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

# Event kinds whose primary graphic is a sized rectangular event frame.
_RECT_EVENT_KINDS = frozenset({"TopEvent", "IntermediateEvent"})

# Event kinds with a wide open interior suitable for overlaid compact text.
_OPEN_INTERIOR_EVENTS = frozenset({"BasicEvent", "ConditionalEvent", "HouseEvent"})


@dataclass(frozen=True)
class Rect:
    """An axis-aligned rectangle in canvas pixel coordinates."""

    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def cx(self) -> float:
        return self.x + self.w / 2.0

    @property
    def cy(self) -> float:
        return self.y + self.h / 2.0

    def overlaps(self, other: Rect) -> bool:
        """True when the interiors of the two rectangles intersect."""
        return (
            self.x < other.right
            and self.right > other.x
            and self.y < other.bottom
            and self.bottom > other.y
        )


@dataclass(frozen=True)
class SymbolGeometry:
    """Exact geometric ports and optional safe inner text box in 96x96 space."""

    top_x: float
    top_y: float
    bottom_x: float
    bottom_y: float
    left_x: float
    left_y: float
    right_x: float
    right_y: float
    bottom_stubs: tuple[float, ...] = ()
    cond_x: float | None = None
    cond_y: float | None = None
    inner_box: tuple[float, float, float, float] | None = None  # (x, y, w, h)


# Exact ports verified directly from src/raaml/symbols/ (96x96 viewBox).
SYMBOL_GEOMETRY: dict[str, SymbolGeometry] = {
    "TopEvent": SymbolGeometry(48, 24, 48, 72, 12, 48, 84, 48),
    "IntermediateEvent": SymbolGeometry(48, 24, 48, 72, 12, 48, 84, 48),
    "BasicEvent": SymbolGeometry(48, 7, 48, 89, 7, 48, 89, 48, inner_box=(14, 28, 68, 40)),
    "ConditionalEvent": SymbolGeometry(48, 25, 48, 71, 7, 48, 89, 48, inner_box=(14, 33, 68, 30)),
    "DormantEvent": SymbolGeometry(48, 21, 48, 75, 5, 48, 91, 48),
    "HouseEvent": SymbolGeometry(48, 7, 48, 89, 15.2, 62, 80.8, 62, inner_box=(18, 40, 60, 44)),
    "UndevelopedEvent": SymbolGeometry(48, 21.033, 48, 74.967, 5, 48, 91, 48),
    "ZeroEvent": SymbolGeometry(48, 7, 48, 89, 15.2, 62, 80.8, 62),
    "TransferIn": SymbolGeometry(48, 7, 48, 89, 27, 48, 69, 48),
    "TransferOut": SymbolGeometry(48, 7, 48, 89, 27, 48, 69, 48),
    "AND": SymbolGeometry(48, 0, 48, 96, 20, 48, 76, 48, bottom_stubs=(28, 68)),
    "OR": SymbolGeometry(48, 0, 48, 96, 20, 48, 76, 48, bottom_stubs=(28, 68)),
    "XOR": SymbolGeometry(48, 0, 48, 96, 20, 48, 76, 48, bottom_stubs=(28, 68)),
    "SEQ": SymbolGeometry(48, 0, 48, 96, 20, 48, 76, 48, bottom_stubs=(28, 68)),
    "INHIBIT": SymbolGeometry(
        43.856,
        0,
        43.856,
        96,
        16.144,
        48,
        95.856,
        48,
        cond_x=95.856,
        cond_y=48,
    ),
    "MAJORITY_VOTE": SymbolGeometry(48, 7, 48, 80, 12.1, 48, 83.9, 48),
    "NOT": SymbolGeometry(48, 4.5, 48, 91.5, 14.2, 48, 81.8, 48),
    "Item": SymbolGeometry(48, 24, 48, 72, 12, 48, 84, 48),
    "FailureMode": SymbolGeometry(48, 21, 48, 75, 21, 48, 75, 48),
    "Cause": SymbolGeometry(48, 24, 48, 72, 12, 48, 84, 48),
    "Effect": SymbolGeometry(48, 24, 48, 72, 12, 48, 84, 48),
}


@dataclass
class Node:
    """A node in the diagram (event, gate, transfer, or FMEA element).

    ``x``, ``y``, ``width``, and ``height`` define the overall bounding box
    of the node on the canvas. ``box_rect`` and ``inner_text_rect`` record
    the exact regions managed by the HTML text layer.
    """

    id: str
    kind: str
    symbol_file: str
    x: int
    y: int
    label: str = ""
    is_raaml_convention: bool = False
    annotation: str = ""
    width: int = SYMBOL_SIZE
    height: int = SYMBOL_SIZE
    description: str = ""
    badges: tuple[str, ...] = ()
    anchor_x: int | None = None
    sym_x: int | None = None
    sym_y: int | None = None
    sym_size: int = SYMBOL_SIZE
    box_rect: Rect | None = None
    inner_text_rect: Rect | None = None
    inner_text: str = ""

    @property
    def bounds(self) -> Rect:
        return Rect(self.x, self.y, self.width, self.height)

    @property
    def axis_x(self) -> float:
        return float(self.anchor_x) if self.anchor_x is not None else self.x + self.width / 2.0


@dataclass
class Edge:
    """A directed edge from source to target (cause to effect)."""

    source: str
    target: str
    kind: Literal["causal", "condition", "transfer_out"] = "causal"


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


def _wrap_line_count(text: str, inner_width: float, char_px: float) -> int:
    """Conservatively estimate the wrapped line count of a string."""
    if not text:
        return 0
    chars_per_line = max(8, int(inner_width / char_px))
    lines = 0
    for paragraph in text.splitlines() or [text]:
        wrapped = textwrap.wrap(
            paragraph,
            width=chars_per_line,
            break_long_words=True,
            break_on_hyphens=True,
        )
        lines += max(1, len(wrapped))
    return lines


def _estimate_box_height(
    *,
    title: str,
    description: str = "",
    badges: tuple[str, ...] = (),
    inner_w: float,
    min_h: int = 48,
    has_icon_header: bool = False,
) -> int:
    """Deterministically compute a generous card/box height that never clips."""
    title_w = inner_w - (FMEA_ICON_SIZE + 8) if has_icon_header else inner_w
    title_lines = _wrap_line_count(title, max(48.0, title_w), 7.6)
    desc_lines = _wrap_line_count(description, inner_w, 6.4)
    title_h = max(FMEA_ICON_SIZE if has_icon_header else 0, title_lines * 16)
    desc_h = (4 + desc_lines * 15) if desc_lines else 0
    badge_h = 0
    if badges:
        # Estimate badge rows conservatively.
        row_w = 0.0
        rows = 1
        for badge in badges:
            bw = len(badge) * 6.5 + 18
            if row_w > 0 and row_w + 6 + bw > inner_w:
                rows += 1
                row_w = bw
            else:
                row_w = bw if row_w == 0 else row_w + 6 + bw
        badge_h = 6 + rows * 22
    total = 14 + title_h + desc_h + badge_h + 10  # top/bottom padding + safety buffer
    return max(min_h, int(total))


def _format_number(value: object) -> str:
    """Format a YAML numeric rating cleanly."""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def _format_probability(value: object) -> str:
    if isinstance(value, str):
        return value
    return f"P = {_format_number(value)}"


# ---------------------------------------------------------------------------
# FTA node construction and subtree-aligned layout
# ---------------------------------------------------------------------------


def _build_fta_event_node(node_id: str, event_data: dict) -> Node:
    """Build an unpositioned FTA event node with exact internal geometry."""
    kind = event_data["kind"]
    symbol_file, is_raaml = FTA_EVENT_SYMBOLS[kind]
    description = str(event_data.get("description", ""))
    has_prob = "probability" in event_data
    prob_text = _format_probability(event_data["probability"]) if has_prob else ""
    prio_badge = (f"prio {event_data['priority']}",) if "priority" in event_data else ()

    if kind in _RECT_EVENT_KINDS:
        w = FTA_RECT_EVENT_W
        badges = tuple(b for b in (prob_text, *prio_badge) if b)
        h = _estimate_box_height(
            title=node_id,
            description=description,
            badges=badges,
            inner_w=w - 16,
            min_h=60,
        )
        return Node(
            id=node_id,
            kind=kind,
            symbol_file=symbol_file,
            x=0,
            y=0,
            label=node_id,
            is_raaml_convention=is_raaml,
            annotation=prob_text,
            width=w,
            height=h,
            description=description,
            badges=badges,
            anchor_x=w // 2,
            box_rect=Rect(0, 0, w, h),
        )

    # Composite IEC 61025 event: description box above + stem + 1:1 OMG symbol.
    w = FTA_COMP_EVENT_W
    sym_s = FTA_EVENT_SYM_SIZE
    k = sym_s / SYMBOL_SIZE
    geom = SYMBOL_GEOMETRY[kind]
    if kind in _OPEN_INTERIOR_EVENTS:
        box_badges = prio_badge
        inner_text = prob_text
    else:
        # Diamonds and slashed house carry probability in the upper box so
        # internal strokes stay clear.
        box_badges = tuple(b for b in (prob_text, *prio_badge) if b)
        inner_text = ""

    box_h = _estimate_box_height(
        title=node_id,
        description=description,
        badges=box_badges,
        inner_w=w - 16,
        min_h=44,
    )
    sym_x = (w - sym_s) // 2
    sym_y = box_h + FTA_EVENT_STEM_PAD
    inner_rect: Rect | None = None
    if inner_text and geom.inner_box is not None:
        ix, iy, iw, ih = geom.inner_box
        inner_rect = Rect(sym_x + ix * k, sym_y + iy * k, iw * k, ih * k)
    total_h = sym_y + sym_s

    return Node(
        id=node_id,
        kind=kind,
        symbol_file=symbol_file,
        x=0,
        y=0,
        label=node_id,
        is_raaml_convention=is_raaml,
        annotation=prob_text,
        width=w,
        height=total_h,
        description=description,
        badges=box_badges,
        anchor_x=w // 2,
        sym_x=sym_x,
        sym_y=sym_y,
        sym_size=sym_s,
        box_rect=Rect(0, 0, w, box_h),
        inner_text_rect=inner_rect,
        inner_text=inner_text,
    )


def _build_fta_gate_node(gate_name: str, gate_data: dict) -> Node:
    """Build an unpositioned FTA gate node with left label and exact stub axis."""
    kind = gate_data["kind"]
    symbol_file, is_raaml = FTA_GATE_SYMBOLS[kind]
    description = str(gate_data.get("description", ""))
    sym_s = FTA_GATE_SYM_SIZE
    k = sym_s / SYMBOL_SIZE
    geom = SYMBOL_GEOMETRY[kind]

    m_text = f"m \u2265 {gate_data['m']}" if "m" in gate_data else ""
    badges = (m_text,) if m_text else ()
    label_h = _estimate_box_height(
        title=gate_name,
        description="",
        badges=badges,
        inner_w=FTA_GATE_LABEL_W - 6,
        min_h=34,
    )
    total_h = max(sym_s, label_h)
    sym_x = FTA_GATE_LABEL_W + FTA_GATE_LABEL_GAP
    sym_y = (total_h - sym_s) // 2
    label_y = (total_h - label_h) // 2
    total_w = sym_x + sym_s
    anchor_x = int(round(sym_x + geom.top_x * k))

    return Node(
        id=gate_name,
        kind=kind,
        symbol_file=symbol_file,
        x=0,
        y=0,
        label=gate_name,
        is_raaml_convention=is_raaml,
        annotation=m_text,
        width=total_w,
        height=total_h,
        description=description,
        badges=badges,
        anchor_x=anchor_x,
        sym_x=sym_x,
        sym_y=sym_y,
        sym_size=sym_s,
        inner_text_rect=Rect(0, label_y, FTA_GATE_LABEL_W, label_h),
        inner_text=gate_name,
    )


def _build_fta_transfer_node(
    node_id: str,
    kind: Literal["TransferIn", "TransferOut"],
    label: str,
) -> Node:
    """Build an unpositioned TransferIn or TransferOut node."""
    symbol_file, is_raaml = TRANSFER_SYMBOLS[kind]
    w = FTA_TRANSFER_W
    sym_s = FTA_TRANSFER_SYM_SIZE
    k = sym_s / SYMBOL_SIZE
    geom = SYMBOL_GEOMETRY[kind]
    sym_x = (w - sym_s) // 2
    sym_y = 0
    label_y = int(round(geom.bottom_y * k)) + 6
    label_h = _estimate_box_height(
        title=label,
        description="",
        badges=(),
        inner_w=w - 10,
        min_h=28,
    )
    total_h = label_y + label_h
    return Node(
        id=node_id,
        kind=kind,
        symbol_file=symbol_file,
        x=0,
        y=0,
        label=label,
        is_raaml_convention=is_raaml,
        width=w,
        height=total_h,
        anchor_x=w // 2,
        sym_x=sym_x,
        sym_y=sym_y,
        sym_size=sym_s,
        inner_text_rect=Rect(0, label_y, w, label_h),
        inner_text=label,
    )


def _shift_node(node: Node, dx: int, dy: int) -> None:
    """Translate a node and all of its internal geometry by (dx, dy)."""
    node.x += dx
    node.y += dy
    if node.anchor_x is not None:
        node.anchor_x += dx
    if node.sym_x is not None:
        node.sym_x += dx
    if node.sym_y is not None:
        node.sym_y += dy
    if node.box_rect is not None:
        r = node.box_rect
        node.box_rect = Rect(r.x + dx, r.y + dy, r.w, r.h)
    if node.inner_text_rect is not None:
        r = node.inner_text_rect
        node.inner_text_rect = Rect(r.x + dx, r.y + dy, r.w, r.h)


def compute_fta_layout(data: dict) -> tuple[list[Node], list[Edge], int, int]:
    """Compute the deterministic subtree-aligned layout for an FTA diagram.

    The top event sits at the root. Gates producing an event sit directly
    below it; their input events and transfer nodes sit below the gate in
    document order. ``INHIBIT`` condition events branch horizontally off the
    gate's right-hand condition stub into dedicated reserved horizontal space.
    When ``tree.transferOut`` is ``true``, a ``TransferOut`` dashed triangle
    attaches horizontally to the right of the top event.

    Args:
        data: The parsed FTA YAML data

    Returns:
        A tuple of (nodes, edges, width, height)
    """
    events: dict = data.get("events", {})
    gates: dict = data.get("gates", {})
    tree_meta: dict = data["tree"]
    top_event_name: str = tree_meta["topEvent"]

    # Step 1: Discover all reachable nodes in deterministic document order,
    # building a spanning tree (primary placement) while keeping all DAG edges.
    node_map: dict[str, Node] = {}
    v_children: dict[str, list[str]] = {}
    s_children: dict[str, list[str]] = {}
    edges: list[Edge] = []

    def ensure_event(name: str) -> None:
        if name not in node_map:
            node_map[name] = _build_fta_event_node(name, events[name])

    def visit_event(event_name: str) -> None:
        ensure_event(event_name)
        for gate_name, gate_data in gates.items():
            if gate_data.get("output") != event_name:
                continue
            is_new = gate_name not in node_map
            if is_new:
                node_map[gate_name] = _build_fta_gate_node(gate_name, gate_data)
                v_children.setdefault(event_name, []).append(gate_name)
            edges.append(Edge(source=gate_name, target=event_name, kind="causal"))
            if is_new:
                visit_gate(gate_name, gate_data)

    def visit_gate(gate_name: str, gate_data: dict) -> None:
        for index, item in enumerate(gate_data.get("inputs", [])):
            if isinstance(item, str):
                input_id = item
                is_new = input_id not in node_map
                if is_new:
                    ensure_event(input_id)
                    v_children.setdefault(gate_name, []).append(input_id)
                edges.append(Edge(source=input_id, target=gate_name, kind="causal"))
                if is_new:
                    visit_event(input_id)
            elif isinstance(item, dict) and "tree" in item:
                input_id = f"{gate_name}#transfer#{index}"
                target_label = str(item["tree"])
                node_map[input_id] = _build_fta_transfer_node(input_id, "TransferIn", target_label)
                v_children.setdefault(gate_name, []).append(input_id)
                edges.append(Edge(source=input_id, target=gate_name, kind="causal"))

        for cond_name in gate_data.get("condition", []):
            if not isinstance(cond_name, str) or cond_name not in events:
                continue
            is_new = cond_name not in node_map
            if is_new:
                ensure_event(cond_name)
                s_children.setdefault(gate_name, []).append(cond_name)
            edges.append(Edge(source=cond_name, target=gate_name, kind="condition"))
            if is_new:
                visit_event(cond_name)

    visit_event(top_event_name)

    if tree_meta.get("transferOut") is True:
        transfer_out_id = f"{top_event_name}#transfer-out"
        node_map[transfer_out_id] = _build_fta_transfer_node(
            transfer_out_id,
            "TransferOut",
            str(tree_meta.get("name", top_event_name)),
        )
        s_children.setdefault(top_event_name, []).append(transfer_out_id)
        edges.append(Edge(source=top_event_name, target=transfer_out_id, kind="transfer_out"))

    # Step 2: Bottom-up subtree extent calculation relative to each node's axis_x.
    # For each node u: (left_extent, right_extent, total_height, v_right_extent).
    extents: dict[str, tuple[int, int, int, int]] = {}

    def measure(uid: str) -> tuple[int, int, int, int]:
        node = node_map[uid]
        own_left = int(round(node.axis_x))
        own_right = node.width - own_left

        vc = v_children.get(uid, [])
        if not vc:
            v_left, v_right, v_h = own_left, own_right, node.height
        elif len(vc) == 1:
            cl, cr, ch, _ = measure(vc[0])
            v_left = max(own_left, cl)
            v_right = max(own_right, cr)
            v_h = node.height + FTA_V_GAP + ch
        else:
            c_measures = [measure(cid) for cid in vc]
            total_span = sum(m[0] + m[1] for m in c_measures) + FTA_H_GAP * (len(vc) - 1)
            half_left = total_span // 2
            half_right = total_span - half_left
            v_left = max(own_left, half_left)
            v_right = max(own_right, half_right)
            v_h = node.height + FTA_V_GAP + max(m[2] for m in c_measures)

        sc = s_children.get(uid, [])
        if sc:
            s_measures = [measure(sid) for sid in sc]
            side_w = max(m[0] + m[1] for m in s_measures)
            side_h = sum(m[2] for m in s_measures) + FTA_SIDE_V_GAP * (len(sc) - 1)
            right_ext = v_right + FTA_SIDE_GAP + side_w
            total_h = max(v_h, side_h)
        else:
            right_ext = v_right
            total_h = v_h

        extents[uid] = (v_left, right_ext, total_h, v_right)
        return extents[uid]

    root_left, root_right, root_h, _ = measure(top_event_name)

    # Step 3: Top-down placement from the computed extents.
    def place(uid: str, axis_x: int, top_y: int) -> None:
        node = node_map[uid]
        own_left = int(round(node.axis_x))
        _shift_node(node, axis_x - own_left, top_y)

        vc = v_children.get(uid, [])
        child_y = top_y + node.height + FTA_V_GAP
        if len(vc) == 1:
            place(vc[0], axis_x, child_y)
        elif len(vc) > 1:
            c_measures = [extents[cid] for cid in vc]
            total_span = sum(m[0] + m[1] for m in c_measures) + FTA_H_GAP * (len(vc) - 1)
            cursor_x = axis_x - total_span // 2
            for cid, (cl, cr, _ch, _vr) in zip(vc, c_measures, strict=True):
                place(cid, cursor_x + cl, child_y)
                cursor_x += cl + cr + FTA_H_GAP

        sc = s_children.get(uid, [])
        if sc:
            _vl, _re, _th, v_right = extents[uid]
            side_left_x = axis_x + v_right + FTA_SIDE_GAP
            cur_y = top_y
            for sid in sc:
                sl, _sr, sh, _svr = extents[sid]
                place(sid, side_left_x + sl, cur_y)
                cur_y += sh + FTA_SIDE_V_GAP

    place(top_event_name, CANVAS_PAD + root_left, CANVAS_PAD)

    canvas_width = CANVAS_PAD * 2 + root_left + root_right
    canvas_height = CANVAS_PAD * 2 + root_h
    nodes = list(node_map.values())
    return nodes, edges, canvas_width, canvas_height


# ---------------------------------------------------------------------------
# FMEA node construction and three-column chain layout
# ---------------------------------------------------------------------------


def _build_fmea_card(
    node_id: str,
    kind: str,
    title: str,
    description: str,
    badges: tuple[str, ...],
    annotation: str = "",
) -> Node:
    """Build an unpositioned FMEA card node sized for its wrapped text."""
    symbol_file, is_raaml = FMEA_SYMBOLS[kind]
    w = FMEA_CARD_W
    h = _estimate_box_height(
        title=title,
        description=description,
        badges=badges,
        inner_w=w - 20,
        min_h=68,
        has_icon_header=True,
    )
    return Node(
        id=node_id,
        kind=kind,
        symbol_file=symbol_file,
        x=0,
        y=0,
        label=title,
        is_raaml_convention=is_raaml,
        annotation=annotation,
        width=w,
        height=h,
        description=description,
        badges=badges,
        anchor_x=w // 2,
        sym_x=10,
        sym_y=10,
        sym_size=FMEA_ICON_SIZE,
        box_rect=Rect(0, 0, w, h),
    )


def compute_fmea_layout(data: dict) -> tuple[list[Node], list[Edge], int, int]:
    """Compute the three-column cause-to-effect chain layout for an FMEA diagram.

    The causes sit in the left column in document order, the item sits in the
    center column with its failure mode directly below it, and the effects sit
    in the right column in document order. Every card is dynamically sized for
    its title, description, and quantitative rating badges so nothing clips.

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

    # Build item card.
    item_badges: list[str] = []
    if item.get("id"):
        item_badges.append(f"ID {item['id']}")
    rpn_annotation = ""
    if isinstance(rpn, dict) and "RPN" in rpn:
        rpn_annotation = f"RPN {_format_number(rpn['RPN'])}"
        item_badges.append(rpn_annotation)
    if isinstance(rpn, dict) and rpn.get("previousRPNValues"):
        prev = ", ".join(_format_number(v) for v in rpn["previousRPNValues"])
        item_badges.append(f"prev: {prev}")
    item_node = _build_fmea_card(
        node_id="item",
        kind="Item",
        title=str(item.get("name", "")),
        description=str(item.get("description", "")),
        badges=tuple(item_badges),
        annotation=rpn_annotation,
    )

    # Build failure mode card.
    fm_kind = str(failure_mode.get("kind", ""))
    fm_node: Node | None = None
    if fm_kind:
        fm_badges: list[str] = []
        if "detectability" in failure_mode:
            fm_badges.append(f"DET {_format_number(failure_mode['detectability'])}")
        if failure_mode.get("premitigationDetectabilities"):
            pre = ", ".join(_format_number(v) for v in failure_mode["premitigationDetectabilities"])
            fm_badges.append(f"pre: {pre}")
        fm_node = _build_fmea_card(
            node_id="failure-mode",
            kind="FailureMode",
            title=fm_kind,
            description=str(failure_mode.get("description", "")),
            badges=tuple(fm_badges),
        )

    # Build cause cards.
    cause_nodes: list[Node] = []
    for i, (cause_name, cause) in enumerate(causes.items()):
        c_badges: list[str] = []
        if "occurrence" in cause:
            c_badges.append(f"OCC {_format_number(cause['occurrence'])}")
        if cause.get("premitigationOccurrences"):
            pre = ", ".join(_format_number(v) for v in cause["premitigationOccurrences"])
            c_badges.append(f"pre: {pre}")
        cause_nodes.append(
            _build_fmea_card(
                node_id=f"cause-{i}",
                kind="Cause",
                title=str(cause_name),
                description=str(cause.get("description", "")),
                badges=tuple(c_badges),
            )
        )

    # Build effect cards.
    effect_nodes: list[Node] = []
    for i, (effect_name, effect) in enumerate(effects.items()):
        e_badges: list[str] = []
        if "severity" in effect:
            e_badges.append(f"SEV {_format_number(effect['severity'])}")
        if effect.get("premitigationSeverities"):
            pre = ", ".join(_format_number(v) for v in effect["premitigationSeverities"])
            e_badges.append(f"pre: {pre}")
        effect_nodes.append(
            _build_fmea_card(
                node_id=f"effect-{i}",
                kind="Effect",
                title=str(effect_name),
                description=str(effect.get("description", "")),
                badges=tuple(e_badges),
            )
        )

    # Compute column heights and canvas size.
    causes_h = (
        sum(n.height for n in cause_nodes) + FMEA_V_GAP * (len(cause_nodes) - 1)
        if cause_nodes
        else 0
    )
    effects_h = (
        sum(n.height for n in effect_nodes) + FMEA_V_GAP * (len(effect_nodes) - 1)
        if effect_nodes
        else 0
    )
    center_h = item_node.height + (FMEA_FM_GAP + fm_node.height if fm_node else 0)
    content_h = max(causes_h, center_h, effects_h, SYMBOL_SIZE)
    canvas_width = CANVAS_PAD * 2 + 3 * FMEA_CARD_W + 2 * FMEA_H_GAP
    canvas_height = CANVAS_PAD * 2 + content_h

    # Position columns (centered vertically).
    col_left_x = CANVAS_PAD
    col_mid_x = CANVAS_PAD + FMEA_CARD_W + FMEA_H_GAP
    col_right_x = CANVAS_PAD + 2 * (FMEA_CARD_W + FMEA_H_GAP)

    nodes: list[Node] = []
    edges: list[Edge] = []

    item_y = CANVAS_PAD + (content_h - center_h) // 2
    _shift_node(item_node, col_mid_x, item_y)
    nodes.append(item_node)

    if fm_node is not None:
        _shift_node(fm_node, col_mid_x, item_y + item_node.height + FMEA_FM_GAP)
        nodes.append(fm_node)
        edges.append(Edge(source="item", target="failure-mode", kind="causal"))

    cur_y = CANVAS_PAD + (content_h - causes_h) // 2
    for cnode in cause_nodes:
        _shift_node(cnode, col_left_x, cur_y)
        nodes.append(cnode)
        edges.append(Edge(source=cnode.id, target="item", kind="causal"))
        cur_y += cnode.height + FMEA_V_GAP

    cur_y = CANVAS_PAD + (content_h - effects_h) // 2
    for enode in effect_nodes:
        _shift_node(enode, col_right_x, cur_y)
        nodes.append(enode)
        edges.append(Edge(source="item", target=enode.id, kind="causal"))
        cur_y += enode.height + FMEA_V_GAP

    return nodes, edges, canvas_width, canvas_height


# ---------------------------------------------------------------------------
# Exact port helpers and orthogonal edge routing
# ---------------------------------------------------------------------------


def _port(node: Node, side: str) -> tuple[float, float]:
    """Return the exact geometric connection point on the given side of a node."""
    geom = SYMBOL_GEOMETRY.get(node.kind)
    # Rectangular box nodes (TopEvent, IntermediateEvent, FMEA cards)
    if node.box_rect is not None and (node.kind in _RECT_EVENT_KINDS or node.kind in FMEA_SYMBOLS):
        r = node.box_rect
        if side == "top":
            return (r.cx, r.y)
        if side == "bottom":
            return (r.cx, r.bottom)
        if side == "left":
            return (r.x, r.cy)
        return (r.right, r.cy)

    # Composite FTA events: upper box + lower SVG symbol
    if node.box_rect is not None and node.sym_x is not None and node.sym_y is not None and geom:
        k = node.sym_size / SYMBOL_SIZE
        r = node.box_rect
        if side == "top":
            return (r.cx, r.y)
        if side == "bottom":
            return (node.sym_x + geom.bottom_x * k, node.sym_y + geom.bottom_y * k)
        if side == "left":
            return (r.x, r.cy)
        return (r.right, r.cy)

    # Standalone symbol nodes (Gates, TransferIn, TransferOut)
    if node.sym_x is not None and node.sym_y is not None and geom:
        k = node.sym_size / SYMBOL_SIZE
        if side == "top":
            return (node.sym_x + geom.top_x * k, node.sym_y + geom.top_y * k)
        if side == "bottom":
            return (node.sym_x + geom.bottom_x * k, node.sym_y + geom.bottom_y * k)
        if side == "condition" and geom.cond_x is not None and geom.cond_y is not None:
            return (node.sym_x + geom.cond_x * k, node.sym_y + geom.cond_y * k)
        if side == "left":
            return (node.sym_x + geom.left_x * k, node.sym_y + geom.left_y * k)
        return (node.sym_x + geom.right_x * k, node.sym_y + geom.right_y * k)

    # Fallback for manually constructed synthetic Node instances in unit tests
    if side == "top":
        return (node.x + node.width / 2.0, float(node.y))
    if side == "bottom":
        return (node.x + node.width / 2.0, float(node.y + node.height))
    if side == "left":
        return (float(node.x), node.y + node.height / 2.0)
    return (float(node.x + node.width), node.y + node.height / 2.0)


def _fmt_coord(value: float) -> str:
    """Format a coordinate concisely for SVG paths."""
    rounded = round(value, 2)
    if rounded == int(rounded):
        return str(int(rounded))
    return f"{rounded:g}"


def _render_fta_edges(diagram: Diagram, positions: dict[str, Node]) -> list[str]:
    """Emit orthogonal Manhattan bus paths for an FTA diagram."""
    parts: list[str] = []

    # Pre-draw bottom stub bridge bars for two-stub gates (AND/OR/XOR/SEQ) that
    # have incoming causal inputs, so the two SVG stubs meet the input bus cleanly.
    inputs_by_gate: dict[str, list[Node]] = {}
    for edge in diagram.edges:
        if edge.kind == "causal" and edge.target in positions and edge.source in positions:
            target = positions[edge.target]
            if target.kind in FTA_GATE_SYMBOLS:
                inputs_by_gate.setdefault(edge.target, []).append(positions[edge.source])

    gate_bus_y: dict[str, float] = {}
    for gate_id, sources in inputs_by_gate.items():
        gate = positions[gate_id]
        geom = SYMBOL_GEOMETRY.get(gate.kind)
        if not geom or not geom.bottom_stubs or gate.sym_x is None or gate.sym_y is None:
            continue
        k = gate.sym_size / SYMBOL_SIZE
        s1_x = gate.sym_x + geom.bottom_stubs[0] * k
        s2_x = gate.sym_x + geom.bottom_stubs[1] * k
        stub_y = gate.sym_y + geom.bottom_y * k
        below_ys = [y for src in sources if (y := _port(src, "top")[1]) > stub_y]
        bus_y = min(stub_y + 12.0, (stub_y + min(below_ys)) / 2.0) if below_ys else stub_y + 12.0
        gate_bus_y[gate_id] = bus_y
        # Drop both stubs vertically to a small horizontal bridge at bus_y.
        parts.append(
            f"<path d='M {_fmt_coord(s1_x)} {_fmt_coord(stub_y)} "
            f"V {_fmt_coord(bus_y)} H {_fmt_coord(s2_x)} "
            f"V {_fmt_coord(stub_y)}' fill='none' stroke='#000000' stroke-width='2'/>"
        )

    for edge in diagram.edges:
        source = positions.get(edge.source)
        target = positions.get(edge.target)
        if not source or not target:
            continue

        if edge.kind == "transfer_out":
            x1, y1 = _port(source, "right")
            x2, y2 = _port(target, "left")
            parts.append(
                f"<path d='M {_fmt_coord(x1)} {_fmt_coord(y1)} "
                f"H {_fmt_coord((x1 + x2) / 2.0)} V {_fmt_coord(y2)} H {_fmt_coord(x2)}' "
                f"fill='none' stroke='#000000' stroke-width='2' stroke-dasharray='6,4'/>"
            )
            continue

        if edge.kind == "condition":
            # Arrow points from condition event into INHIBIT right condition stub.
            tx, ty = _port(target, "condition")
            if source.bounds.right <= tx:
                # Shared event placed to the left of the INHIBIT gate: depart its
                # right border and route below/above the gate to its right stub.
                sx, sy = _port(source, "right")
                clear_x = max(target.bounds.right, tx) + 12.0
                if source.bounds.bottom <= target.bounds.y:
                    bend_y = (source.bounds.bottom + target.bounds.y) / 2.0
                else:
                    bend_y = max(source.bounds.bottom, target.bounds.bottom) + 12.0
                d = (
                    f"M {_fmt_coord(sx)} {_fmt_coord(sy)} "
                    f"H {_fmt_coord(sx + 10.0)} V {_fmt_coord(bend_y)} "
                    f"H {_fmt_coord(clear_x)} V {_fmt_coord(ty)} H {_fmt_coord(tx)}"
                )
            else:
                sx, sy = _port(source, "left")
                # If the condition stub y falls inside the source box, draw straight horizontal.
                if (
                    source.box_rect is not None
                    and source.box_rect.y + 6 <= ty <= source.box_rect.bottom - 6
                ):
                    d = f"M {_fmt_coord(sx)} {_fmt_coord(ty)} H {_fmt_coord(tx)}"
                else:
                    mid_x = (tx + sx) / 2.0
                    d = (
                        f"M {_fmt_coord(sx)} {_fmt_coord(sy)} "
                        f"H {_fmt_coord(mid_x)} V {_fmt_coord(ty)} H {_fmt_coord(tx)}"
                    )
            parts.append(
                f"<path d='{d}' fill='none' stroke='#000000' stroke-width='2' "
                "marker-end='url(#arrowhead)'/>"
            )
            continue

        # Standard causal edge: source (lower) -> target (upper).
        x1, y1 = _port(source, "top")
        x2, y2 = _port(target, "bottom")
        geom = SYMBOL_GEOMETRY.get(target.kind)
        if target.id in gate_bus_y and geom and geom.bottom_stubs and target.sym_y is not None:
            # Meet the shared two-stub bridge bar cleanly without overwriting the stubs.
            k = target.sym_size / SYMBOL_SIZE
            bus_y = gate_bus_y[target.id]
            s1_x = (target.sym_x or 0) + geom.bottom_stubs[0] * k
            s2_x = (target.sym_x or 0) + geom.bottom_stubs[1] * k
            # Connect source up to bus_y, then horizontally to nearest point on [s1_x, s2_x].
            attach_x = max(s1_x, min(s2_x, x1))
            if abs(x1 - attach_x) < 0.5:
                d = f"M {_fmt_coord(x1)} {_fmt_coord(y1)} V {_fmt_coord(bus_y)}"
            else:
                d = (
                    f"M {_fmt_coord(x1)} {_fmt_coord(y1)} "
                    f"V {_fmt_coord(bus_y)} H {_fmt_coord(attach_x)}"
                )
            parts.append(
                f"<path d='{d}' fill='none' stroke='#000000' stroke-width='2' "
                "marker-end='url(#arrowhead)'/>"
            )
        else:
            if abs(x1 - x2) < 0.5:
                d = f"M {_fmt_coord(x1)} {_fmt_coord(y1)} V {_fmt_coord(y2)}"
            else:
                mid_y = (y1 + y2) / 2.0
                d = (
                    f"M {_fmt_coord(x1)} {_fmt_coord(y1)} "
                    f"V {_fmt_coord(mid_y)} H {_fmt_coord(x2)} V {_fmt_coord(y2)}"
                )
            parts.append(
                f"<path d='{d}' fill='none' stroke='#000000' stroke-width='2' "
                "marker-end='url(#arrowhead)'/>"
            )
    return parts


def _render_fmea_edges(diagram: Diagram, positions: dict[str, Node]) -> list[str]:
    """Emit orthogonal stepped paths for an FMEA chain diagram."""
    parts: list[str] = []
    for edge in diagram.edges:
        source = positions.get(edge.source)
        target = positions.get(edge.target)
        if not source or not target:
            continue
        if edge.target == "failure-mode":
            x1, y1 = _port(source, "bottom")
            x2, y2 = _port(target, "top")
            d = f"M {_fmt_coord(x1)} {_fmt_coord(y1)} V {_fmt_coord(y2)}"
        else:
            x1, y1 = _port(source, "right")
            x2, y2 = _port(target, "left")
            if abs(y1 - y2) < 0.5:
                d = f"M {_fmt_coord(x1)} {_fmt_coord(y1)} H {_fmt_coord(x2)}"
            else:
                mid_x = (x1 + x2) / 2.0
                d = (
                    f"M {_fmt_coord(x1)} {_fmt_coord(y1)} "
                    f"H {_fmt_coord(mid_x)} V {_fmt_coord(y2)} H {_fmt_coord(x2)}"
                )
        parts.append(
            f"<path d='{d}' fill='none' stroke='#000000' stroke-width='2' "
            "marker-end='url(#arrowhead)'/>"
        )
    return parts


# ---------------------------------------------------------------------------
# HTML, Mermaid, and Markdown emitters
# ---------------------------------------------------------------------------


def _esc(text: str) -> str:
    """Escape dynamic text for HTML and XML attributes/content."""
    return html.escape(text, quote=True)


def _node_tooltip(node: Node) -> str:
    """Build a concise plain-text hover tooltip for a node."""
    pieces = [f"{node.kind}: {node.label or node.id}"]
    if node.description:
        pieces.append(node.description)
    if node.badges:
        pieces.append(" | ".join(node.badges))
    elif node.annotation:
        pieces.append(node.annotation)
    return "\n".join(pieces)


def _render_html_box_content(node: Node, include_icon: bool = False) -> str:
    """Render the inner HTML of a node's text box (title, description, badges)."""
    parts: list[str] = []
    if include_icon:
        inner = symbol_inner_svg(node.symbol_file)
        parts.append(
            "<div class='card-header'>"
            f"<svg class='card-icon' width='{FMEA_ICON_SIZE}' height='{FMEA_ICON_SIZE}' "
            f"viewBox='0 0 {SYMBOL_SIZE} {SYMBOL_SIZE}'>{inner}</svg>"
            f"<span class='node-title'>{_esc(node.label or node.id)}</span>"
            "</div>"
        )
    else:
        parts.append(f"<div class='node-title'>{_esc(node.label or node.id)}</div>")

    if node.description:
        parts.append(f"<div class='node-desc'>{_esc(node.description)}</div>")

    if node.badges:
        pills = "".join(
            f"<span class='badge{' badge-rpn' if b.startswith('RPN ') else ''}'>{_esc(b)}</span>"
            for b in node.badges
        )
        parts.append(f"<div class='node-badges'>{pills}</div>")
    return "".join(parts)


def render_html(diagram: Diagram) -> str:
    """Render the diagram as a standalone HTML document with a layered HTML+SVG stage.

    Args:
        diagram: The diagram to render

    Returns:
        The HTML content as a string
    """
    positions = {node.id: node for node in diagram.nodes}
    esc_name = _esc(diagram.name)
    esc_desc = _esc(diagram.description)
    esc_source = _esc(diagram.source_file)

    html_parts = [
        "<!DOCTYPE html>",
        "<html lang='en'>",
        "<head>",
        "<meta charset='UTF-8'>",
        f"<title>{esc_name}</title>",
        "<style>",
        "  * { box-sizing: border-box; }",
        "  body { font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;",
        "    margin: 24px; color: #111827; background: #ffffff; line-height: 1.4; }",
        "  h1 { margin: 0 0 8px 0; font-size: 22px; }",
        "  h2 { margin: 24px 0 10px 0; font-size: 16px; }",
        "  .lead { margin: 0 0 16px 0; color: #4b5563; }",
        "  .diagram { border: 1px solid #d1d5db; border-radius: 6px; padding: 16px;",
        "    margin: 20px 0; background: #fafafa; overflow-x: auto; }",
        "  .diagram-stage { position: relative; margin: 0 auto; background: #ffffff; }",
        "  .diagram-svg { position: absolute; inset: 0; display: block; }",
        "  .diagram-labels { position: absolute; inset: 0; }",
        "  .node-box { position: absolute; display: flex; flex-direction: column;",
        "    align-items: center; justify-content: center; text-align: center;",
        "    padding: 6px 8px; overflow-wrap: anywhere; }",
        "  .fmea-card { align-items: stretch; justify-content: flex-start; text-align: left;",
        "    padding: 8px 10px; }",
        "  .card-header { display: flex; align-items: center; gap: 6px; }",
        "  .card-icon { flex: 0 0 auto; display: block; }",
        "  .node-title { font-size: 12px; font-weight: 700; color: #111827; line-height: 1.25; }",
        "  .node-desc { margin-top: 4px; font-size: 11px; color: #374151; line-height: 1.3; }",
        "  .node-badges { margin-top: 5px; display: flex; flex-wrap: wrap; gap: 4px;",
        "    justify-content: center; }",
        "  .fmea-card .node-badges { justify-content: flex-start; }",
        "  .badge { display: inline-block; padding: 1px 6px; font-size: 10px; font-weight: 600;",
        "    border-radius: 999px; background: #f3f4f6; border: 1px solid #d1d5db;",
        "    color: #111827; white-space: nowrap; }",
        "  .badge-rpn { background: #fef3c7; border-color: #f59e0b; color: #78350f; }",
        "  .symbol-overlay { position: absolute; display: flex; flex-direction: column;",
        "    align-items: center; justify-content: center; text-align: center;",
        "    font-size: 10px; font-weight: 700; color: #111827; line-height: 1.15;",
        "    overflow-wrap: anywhere; pointer-events: auto; }",
        "  .gate-label { position: absolute; display: flex; flex-direction: column;",
        "    align-items: flex-end; justify-content: center; text-align: right;",
        "    padding-right: 2px; overflow-wrap: anywhere; }",
        "  .transfer-label { position: absolute; display: flex; align-items: flex-start;",
        "    justify-content: center; text-align: center; font-size: 10px; font-weight: 600;",
        "    color: #111827; line-height: 1.25; overflow-wrap: anywhere; }",
        "  .legend table { border-collapse: collapse; }",
        "  .legend th, .legend td { border: 1px solid #d1d5db; padding: 8px 10px;",
        "    text-align: left; font-size: 13px; }",
        "  .legend th { background-color: #f3f4f6; }",
        "  .analysis-info { margin: 20px 0; padding: 12px 14px; border: 1px solid #e5e7eb;",
        "    border-radius: 6px; background-color: #f9fafb; font-size: 13px; }",
        "  .analysis-info p { margin: 4px 0; }",
        "</style>",
        "</head>",
        "<body>",
        f"<h1>{esc_name}</h1>",
    ]

    if diagram.description:
        html_parts.append(f"<p class='lead'>{esc_desc}</p>")

    html_parts.append("<div class='diagram'>")
    html_parts.append(
        f"<div class='diagram-stage' style='width:{diagram.width}px;height:{diagram.height}px;'>"
    )
    html_parts.append(
        f"<svg class='diagram-svg' width='{diagram.width}' height='{diagram.height}' "
        f"viewBox='0 0 {diagram.width} {diagram.height}' xmlns='{SVG_NS}'>"
    )
    html_parts.append(
        "<defs>"
        "<marker id='arrowhead' markerWidth='8' markerHeight='8' "
        "refX='7' refY='3' orient='auto' markerUnits='strokeWidth'>"
        "<polygon points='0,0 8,3 0,6' fill='#000000' />"
        "</marker>"
        "</defs>"
    )

    # Layer 1a: Orthogonal connector edges.
    if diagram.format == "fta-1.0":
        html_parts.extend(_render_fta_edges(diagram, positions))
    else:
        html_parts.extend(_render_fmea_edges(diagram, positions))

    # Layer 1b: Crisp SVG shape frames, stems, and inline OMG-verified symbols.
    label_divs: list[str] = []
    for node in diagram.nodes:
        tooltip = _esc(_node_tooltip(node))
        if diagram.format == "fmea-1.0" and node.box_rect is not None:
            r = node.box_rect
            rx = 10 if node.kind in ("Cause", "Effect") else 0
            stroke_w = 2.5 if node.kind == "Item" else 2
            rx_attr = f" rx='{rx}' ry='{rx}'" if rx else ""
            html_parts.append(
                f"<rect x='{_fmt_coord(r.x)}' y='{_fmt_coord(r.y)}' "
                f"width='{_fmt_coord(r.w)}' height='{_fmt_coord(r.h)}'{rx_attr} "
                f"fill='#ffffff' stroke='#000000' stroke-width='{stroke_w}'/>"
            )
            label_divs.append(
                f"<div class='node-box fmea-card' title='{tooltip}' "
                f"style='left:{_fmt_coord(r.x)}px;top:{_fmt_coord(r.y)}px;"
                f"width:{_fmt_coord(r.w)}px;height:{_fmt_coord(r.h)}px;'>"
                f"{_render_html_box_content(node, include_icon=True)}</div>"
            )
            continue

        # FTA rectangular event frame (TopEvent / IntermediateEvent).
        if node.kind in _RECT_EVENT_KINDS and node.box_rect is not None:
            r = node.box_rect
            is_top = node.kind == "TopEvent"
            rx_attr = " rx='8' ry='8'" if is_top else ""
            stroke_w = 3 if is_top else 2
            html_parts.append(
                f"<rect x='{_fmt_coord(r.x)}' y='{_fmt_coord(r.y)}' "
                f"width='{_fmt_coord(r.w)}' height='{_fmt_coord(r.h)}'{rx_attr} "
                f"fill='#ffffff' stroke='#000000' stroke-width='{stroke_w}'/>"
            )
            label_divs.append(
                f"<div class='node-box' title='{tooltip}' "
                f"style='left:{_fmt_coord(r.x)}px;top:{_fmt_coord(r.y)}px;"
                f"width:{_fmt_coord(r.w)}px;height:{_fmt_coord(r.h)}px;'>"
                f"{_render_html_box_content(node)}</div>"
            )
            continue

        # FTA composite event (upper text box + vertical stem + inline SVG symbol).
        if node.box_rect is not None and node.sym_x is not None and node.sym_y is not None:
            r = node.box_rect
            geom = SYMBOL_GEOMETRY[node.kind]
            k = node.sym_size / SYMBOL_SIZE
            stem_x = r.cx
            stem_y2 = node.sym_y + geom.top_y * k
            html_parts.append(
                f"<rect x='{_fmt_coord(r.x)}' y='{_fmt_coord(r.y)}' "
                f"width='{_fmt_coord(r.w)}' height='{_fmt_coord(r.h)}' "
                "fill='#ffffff' stroke='#000000' stroke-width='2'/>"
            )
            html_parts.append(
                f"<line x1='{_fmt_coord(stem_x)}' y1='{_fmt_coord(r.bottom)}' "
                f"x2='{_fmt_coord(stem_x)}' y2='{_fmt_coord(stem_y2)}' "
                "stroke='#000000' stroke-width='2'/>"
            )
            inner = symbol_inner_svg(node.symbol_file)
            html_parts.append(
                f"<svg x='{node.sym_x}' y='{node.sym_y}' width='{node.sym_size}' "
                f"height='{node.sym_size}' viewBox='0 0 {SYMBOL_SIZE} "
                f"{SYMBOL_SIZE}'>{inner}</svg>"
            )
            label_divs.append(
                f"<div class='node-box' title='{tooltip}' "
                f"style='left:{_fmt_coord(r.x)}px;top:{_fmt_coord(r.y)}px;"
                f"width:{_fmt_coord(r.w)}px;height:{_fmt_coord(r.h)}px;'>"
                f"{_render_html_box_content(node)}</div>"
            )
            if node.inner_text_rect is not None and node.inner_text:
                ir = node.inner_text_rect
                label_divs.append(
                    f"<div class='symbol-overlay' title='{tooltip}' "
                    f"style='left:{_fmt_coord(ir.x)}px;top:{_fmt_coord(ir.y)}px;"
                    f"width:{_fmt_coord(ir.w)}px;height:{_fmt_coord(ir.h)}px;'>"
                    f"{_esc(node.inner_text)}</div>"
                )
            continue

        # Standalone SVG symbol (FTA gates, TransferIn, TransferOut, or synthetic test nodes).
        sx = node.sym_x if node.sym_x is not None else node.x
        sy = node.sym_y if node.sym_y is not None else node.y
        inner = symbol_inner_svg(node.symbol_file)
        html_parts.append(
            f"<svg x='{sx}' y='{sy}' width='{node.sym_size}' "
            f"height='{node.sym_size}' viewBox='0 0 {SYMBOL_SIZE} "
            f"{SYMBOL_SIZE}'>{inner}</svg>"
        )
        if node.inner_text_rect is not None and node.inner_text:
            ir = node.inner_text_rect
            if node.kind in FTA_GATE_SYMBOLS:
                badges_html = ""
                if node.badges:
                    pills = "".join(f"<span class='badge'>{_esc(b)}</span>" for b in node.badges)
                    badges_html = f"<div class='node-badges'>{pills}</div>"
                label_divs.append(
                    f"<div class='gate-label' title='{tooltip}' "
                    f"style='left:{_fmt_coord(ir.x)}px;top:{_fmt_coord(ir.y)}px;"
                    f"width:{_fmt_coord(ir.w)}px;height:{_fmt_coord(ir.h)}px;'>"
                    f"<div class='node-title'>{_esc(node.inner_text)}</div>"
                    f"{badges_html}</div>"
                )
            else:
                label_divs.append(
                    f"<div class='transfer-label' title='{tooltip}' "
                    f"style='left:{_fmt_coord(ir.x)}px;top:{_fmt_coord(ir.y)}px;"
                    f"width:{_fmt_coord(ir.w)}px;height:{_fmt_coord(ir.h)}px;'>"
                    f"{_esc(node.inner_text)}</div>"
                )

    html_parts.append("</svg>")
    html_parts.append("<div class='diagram-labels'>")
    html_parts.extend(label_divs)
    html_parts.append("</div>")
    html_parts.append("</div>")
    html_parts.append("</div>")

    # Legend with miniature symbols (embeds symbol_inner_svg for every kind used).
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
            f"<td>{_esc(node.kind)}</td>"
            f"<td>{_esc(provenance)}</td>"
            "</tr>"
        )
    html_parts.append("</table>")
    html_parts.append("</div>")

    html_parts.append("<div class='analysis-info'>")
    html_parts.append("<h2>Analysis Identification</h2>")
    html_parts.append(f"<p><strong>Name:</strong> {esc_name}</p>")
    if diagram.description:
        html_parts.append(f"<p><strong>Description:</strong> {esc_desc}</p>")
    html_parts.append(f"<p><strong>Source:</strong> {esc_source}</p>")
    html_parts.append("</div>")

    html_parts.append("</body>")
    html_parts.append("</html>")
    return "\n".join(html_parts)


def _mermaid_id(raw: str) -> str:
    """Convert a node id into a safe Mermaid identifier."""
    out = []
    for ch in raw:
        out.append(ch if (ch.isalnum() or ch == "_") else "_")
    result = "".join(out)
    if not result or result[0].isdigit():
        return f"n_{result}"
    return result


def _mermaid_label(text: str) -> str:
    """Escape a label for safe double-quoted Mermaid flowchart syntax."""
    collapsed = " ".join(text.splitlines()).strip()
    return collapsed.replace('"', "#quot;")


def render_mermaid(diagram: Diagram) -> str:
    """Render the diagram as Mermaid flowchart code.

    Standard Mermaid shapes cannot express the house event, the curved gate
    bodies, the bowtie NOT, or the conditional ellipse, so each kind maps
    to the closest valid standard shape; exact symbol fidelity is carried by
    the HTML output (ADR-21, ADR-23).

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
        "NOT": "asymmetric",
        "TransferIn": "circle",
        "TransferOut": "circle",
        "Item": "rectangle",
        "FailureMode": "diamond",
        "Cause": "rounded",
        "Effect": "rounded",
    }

    direction = "TD" if diagram.format == "fta-1.0" else "LR"
    safe_name = " ".join(diagram.name.splitlines()).strip()
    safe_source = " ".join(diagram.source_file.splitlines()).strip()
    mermaid_parts = [
        f"%% {safe_name}",
        f"%% Source: {safe_source}",
        f"graph {direction}",
    ]

    for node in diagram.nodes:
        shape = mermaid_shapes.get(node.kind, "rectangle")
        node_id = _mermaid_id(node.id)
        if diagram.format == "fmea-1.0" and node.kind in ("Cause", "Effect") and node.description:
            raw_label = node.description
        else:
            raw_label = node.label if node.label else node.kind
        label = _mermaid_label(raw_label)
        if shape == "circle":
            mermaid_parts.append(f'    {node_id}(("{label}"))')
        elif shape == "ellipse":
            mermaid_parts.append(f'    {node_id}(["{label}"])')
        elif shape == "diamond":
            mermaid_parts.append(f'    {node_id}{{"{label}"}}')
        elif shape == "hexagon":
            mermaid_parts.append(f'    {node_id}{{{{"{label}"}}}}')
        elif shape == "asymmetric":
            mermaid_parts.append(f'    {node_id}>"{label}"]')
        elif shape == "rounded":
            mermaid_parts.append(f'    {node_id}("{label}")')
        else:
            mermaid_parts.append(f'    {node_id}["{label}"]')

    for edge in diagram.edges:
        source_id = _mermaid_id(edge.source)
        target_id = _mermaid_id(edge.target)
        if edge.kind == "condition":
            mermaid_parts.append(f"    {source_id} -. condition .-> {target_id}")
        elif edge.kind == "transfer_out":
            mermaid_parts.append(f"    {source_id} -.-> {target_id}")
        else:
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


_FORMAT_EXT = {"html": "html", "mermaid": "mmd", "markdown": "md"}


def main(argv: list[str] | None = None) -> int:
    """Main entry point for the diagram renderer command.

    Args:
        argv: Command-line arguments (excluding the program name)

    Returns:
        Exit code (0 for success, 1 for validation errors, 2 for input
        errors such as a missing symbol asset, an invalid multi-file
        ``--out`` path, or a failed output write)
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
        help="Output file path (or an existing directory when rendering multiple files)",
    )
    args = parser.parse_args(argv)

    if args.out is not None and len(args.files) > 1:
        if not args.out.is_dir():
            print(
                "Error: --out must be an existing directory when rendering multiple files",
                file=sys.stderr,
            )
            return 2
        stems = [p.stem for p in args.files]
        if len(stems) != len(set(stems)):
            print(
                "Error: multiple input files share the same filename stem for --out directory",
                file=sys.stderr,
            )
            return 2

    ext = _FORMAT_EXT[args.format]
    for file_path in args.files:
        target_out: Path | None
        if args.out is None:
            target_out = None
        elif args.out.is_dir():
            target_out = args.out / f"{file_path.stem}.{ext}"
        else:
            target_out = args.out
        try:
            content = render_analysis(file_path, args.format, target_out)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        except (FileNotFoundError, OSError) as e:
            print(f"Error: {e}", file=sys.stderr)
            return 2
        if target_out is None:
            print(content)
    return 0


if __name__ == "__main__":
    sys.exit(main())
