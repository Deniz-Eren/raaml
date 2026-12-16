# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
"""Symbol conformance check: verifies the symbol geometry against the OMG icons.

The check productizes the geometry verification the diagram notation
reference (docs/formats/diagram-notation.md) claims: every symbol whose
kind carries an OMG stereotype icon is verified, shape for shape, against
the icon decoded from the fetched OMG RAAML XMI files, and every symbol
is verified against the documented 96x96 canvas and stroke conventions.
The OMG icons are embedded as hex-encoded ``uml:Image`` content in the
fetched XMI files and are never committed (ADR-8, ADR-9): the check
decodes them in memory from ``vendor/omg-raaml/`` and writes nothing.

The check runs in three layers:

1. The symbol inventory. Every kind of the renderer mapping
   (``raaml.diagram``) has exactly one symbol file on disk, and every
   ``.svg`` file on disk belongs to a mapped kind: no missing symbol and
   no orphan.
2. The canvas and stroke conventions. Every symbol uses the 96x96 canvas
   (viewBox ``0 0 96 96``, width and height 96), stroke ``#000000``, and
   stroke width 3, as the notation reference requires.
3. The OMG icon geometry. When the OMG reference files are fetched, the
   icon inventory is cross-checked against the notation (the 13 icons of
   FTA.xmi and the 1 icon of GeneralRAAML.xmi, and no others), and the
   geometry of every OMG-backed symbol is compared with its icon. The
   comparison resolves the CSS classes of the Adobe Illustrator exports,
   flattens paths (lines, cubic and quadratic curves, arcs) into
   polylines, and measures the directed Hausdorff distance between the
   two shapes; it passes when every shape pair is within ``TOLERANCE``
   pixels and no shape is left unmatched on either side. The one
   documented representation difference is recorded in
   ``EXPECTED_DIFFERENCES`` and reported as a note, not a finding: OMG
   draws the MAJORITY_VOTE "M" as a filled glyph, and raaml draws an
   original skeletal letterform (ADR-22).

The OMG geometry layer skips with a note when the reference files are
not fetched (the kind cross-check pattern of the instance validator);
the inventory and the convention layers run regardless.

Command: scripts/check-symbols.py [--vendor-dir DIR] [--symbols DIR]
  --vendor-dir  Directory with the fetched XMI files.
                Default: vendor/omg-raaml/ next to the repository root
                for the wrapper script, or vendor/omg-raaml/ under the
                current directory for a direct module run.
  --symbols     Directory with the SVG symbol library. Default: the
                package symbols directory.

Exit code: 0 when the check passes or the OMG geometry layer skips with
a note, 1 when it reports findings, 2 when the inputs are missing or
malformed.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .diagram import FMEA_SYMBOLS, FTA_EVENT_SYMBOLS, FTA_GATE_SYMBOLS, TRANSFER_SYMBOLS
from .metamodel import XMI_NS

PACKAGE_DIR = Path(__file__).resolve().parent
SYMBOLS_DIR = PACKAGE_DIR / "symbols"

#: The XMI files that carry the ``uml:Image`` stereotype icons.
ICON_SOURCES = ("FTA.xmi", "GeneralRAAML.xmi")

#: The icon kinds each source file must carry (the verified inventory of
#: docs/formats/diagram-notation.md). A source file that carries an icon
#: outside this inventory, or that lost one, is a finding: the notation
#: reference and the symbol library must follow the specification.
EXPECTED_ICON_KINDS: dict[str, tuple[str, ...]] = {
    "FTA.xmi": (
        "BasicEvent",
        "ConditionalEvent",
        "DormantEvent",
        "HouseEvent",
        "ZeroEvent",
        "AND",
        "OR",
        "SEQ",
        "XOR",
        "INHIBIT",
        "MAJORITY_VOTE",
        "NOT",
        "TransferIn",
    ),
    "GeneralRAAML.xmi": ("Undeveloped",),
}

#: The stereotype name in the XMI that differs from the symbol kind name.
ICON_KIND_TO_SYMBOL_KIND = {"Undeveloped": "UndevelopedEvent"}

#: Geometry tolerance in pixels for the shape comparison. The OMG icons
#: are Adobe Illustrator exports with rounded coordinates (the largest
#: rounding offset in the corpus is 0.005, the 0.005 px apex of the OR
#: shield), and the raaml symbols replace some OMG cubic approximations
#: with exact arcs (the AND dome, measured at 0.011 px); these two
#: deviations are the only sub-tolerance noise in the corpus, and the
#: tamper tests confirm that real geometry errors stay above the
#: tolerance by more than an order of magnitude.
TOLERANCE = 0.05

#: Target chord length of the path flattening in pixels. The sagitta of
#: the sampled chords stays below 0.01 px for the smallest radius in the
#: corpus, so the flattening error is negligible against TOLERANCE.
_FLATTEN_STEP = 1.0

#: The documented canvas and stroke conventions of the notation reference.
CANVAS = 96.0
STROKE_COLOR = "#000000"
STROKE_WIDTH = 3.0

_NUMBER_RE = re.compile(r"^[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?$")
_CSS_RULE_RE = re.compile(r"\.([A-Za-z0-9_-]+)\s*\{([^}]*)\}")
_PATH_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?")
_SHAPE_TAGS = ("circle", "ellipse", "rect", "line", "polygon", "polyline", "path")


class SymbolCheckError(Exception):
    """An input is missing or malformed; the check cannot run."""


@dataclass
class Finding:
    """One check finding: a location and a message."""

    location: str
    message: str

    def render(self) -> str:
        return f"- {self.location}: {self.message}"


@dataclass(frozen=True)
class Shape:
    """One drawn shape of an SVG drawing, with its resolved paint.

    ``family`` is the comparison family: primitives compare by their
    ``coords``, and the point-sequence family (polygon, polyline, path)
    compares by the Hausdorff distance of its flattened ``points``.
    """

    tag: str
    family: str
    coords: tuple[float, ...] = ()
    points: tuple[tuple[float, float], ...] = ()
    closed: bool = False
    fill: str | None = None
    stroke: str | None = None
    stroke_width: float | None = None

    def describe(self) -> str:
        """A short human-readable description for findings."""
        if self.family == "line":
            (x1, y1, x2, y2) = self.coords
            return f"line ({x1:g},{y1:g})-({x2:g},{y2:g})"
        if self.family == "points":
            return f"{self.tag} with {len(self.points)} points"
        return f"{self.tag}({', '.join(f'{c:g}' for c in self.coords)})"


@dataclass(frozen=True)
class Drawing:
    """A parsed SVG drawing: the canvas size and the drawn shapes."""

    width: float
    height: float
    viewBox: tuple[float, float, float, float]
    shapes: list[Shape] = field(default_factory=list)


@dataclass(frozen=True)
class Icon:
    """One decoded OMG stereotype icon."""

    kind: str  # the stereotype or class name in the XMI
    source: str  # the XMI file that carries it
    location: str  # the original file name recorded in the XMI
    svg: str  # the decoded SVG text


@dataclass(frozen=True)
class ExpectedDifference:
    """A documented representation difference between an OMG icon and a raaml symbol.

    The filters mark the shapes the check does not compare. The counts
    anchor the filters: when a side holds a number of ignored shapes
    other than the expected one, an unexpected shape is hiding behind
    the filter, and that is a finding, not silence.
    """

    note: str
    omg_ignored: str  # the shapes of the OMG icon the check does not compare
    raaml_ignored: str  # the shapes of the raaml symbol the check does not compare
    expected_omg_ignored: int
    expected_raaml_ignored: int
    omg_filter: Callable[[Shape], bool]
    raaml_filter: Callable[[Shape], bool]


def _maj_vote_omg_ignored(shape: Shape) -> bool:
    """The OMG M glyph: a filled shape without a stroke."""
    return shape.stroke is None and shape.fill != "none"


def _maj_vote_raaml_ignored(shape: Shape) -> bool:
    """The raaml M letterform: the skeletal polyline inside the dome."""
    return shape.tag == "polyline"


EXPECTED_DIFFERENCES: dict[str, ExpectedDifference] = {
    "MAJORITY_VOTE": ExpectedDifference(
        note=(
            "OMG draws the M as a filled glyph; raaml draws an original "
            "skeletal M letterform (ADR-22)"
        ),
        omg_ignored="the filled M glyph",
        raaml_ignored="the skeletal M polyline",
        expected_omg_ignored=1,
        expected_raaml_ignored=1,
        omg_filter=_maj_vote_omg_ignored,
        raaml_filter=_maj_vote_raaml_ignored,
    ),
}


# ---------------------------------------------------------------------------
# SVG parsing and geometry extraction
# ---------------------------------------------------------------------------


def _local(tag: str) -> str:
    return tag.split("}")[-1]


def _xmi_attr(element: ET.Element, name: str) -> str | None:
    """Read an xmi-namespaced attribute (the XMI files use the 20131001 namespace)."""
    for key in (f"{{{XMI_NS}}}{name}", name):
        value = element.get(key)
        if value is not None:
            return value
    return None


def _number(value: str | None, what: str) -> float:
    if value is None:
        raise SymbolCheckError(f"missing numeric attribute {what}")
    text = value.strip()
    if text.endswith("px"):
        text = text[:-2]
    if not _NUMBER_RE.match(text):
        raise SymbolCheckError(f"attribute {what} is not a number: {value!r}")
    return float(text)


def _parse_points(value: str | None, what: str) -> tuple[tuple[float, float], ...]:
    if not value:
        raise SymbolCheckError(f"missing points attribute on {what}")
    numbers = value.replace(",", " ").split()
    if len(numbers) % 2 or len(numbers) < 2:
        raise SymbolCheckError(f"points attribute of {what} is not a coordinate list: {value!r}")
    return tuple(
        (_number(numbers[i], what), _number(numbers[i + 1], what))
        for i in range(0, len(numbers), 2)
    )


def _parse_css(text: str) -> dict[str, dict[str, str]]:
    """Parse the simple ``.class{prop:value;...}`` rules of an SVG style block."""
    classes: dict[str, dict[str, str]] = {}
    for name, body in _CSS_RULE_RE.findall(text):
        declarations: dict[str, str] = {}
        for declaration in body.split(";"):
            if ":" in declaration:
                prop, value = declaration.split(":", 1)
                declarations[prop.strip().lower()] = value.strip()
        classes[name] = declarations
    return classes


def _flatten_cubic(
    start: tuple[float, float],
    control1: tuple[float, float],
    control2: tuple[float, float],
    end: tuple[float, float],
) -> list[tuple[float, float]]:
    """Sample a cubic Bezier segment into points with the end point included."""
    length = math.dist(start, control1) + math.dist(control1, control2) + math.dist(control2, end)
    steps = max(8, math.ceil(length / _FLATTEN_STEP))
    points: list[tuple[float, float]] = []
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = (
            mt**3 * start[0]
            + 3 * mt**2 * t * control1[0]
            + 3 * mt * t**2 * control2[0]
            + t**3 * end[0]
        )
        y = (
            mt**3 * start[1]
            + 3 * mt**2 * t * control1[1]
            + 3 * mt * t**2 * control2[1]
            + t**3 * end[1]
        )
        points.append((x, y))
    return points


def _flatten_quadratic(
    start: tuple[float, float], control: tuple[float, float], end: tuple[float, float]
) -> list[tuple[float, float]]:
    """Sample a quadratic Bezier segment into points with the end point included."""
    length = math.dist(start, control) + math.dist(control, end)
    steps = max(8, math.ceil(length / _FLATTEN_STEP))
    points: list[tuple[float, float]] = []
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt**2 * start[0] + 2 * mt * t * control[0] + t**2 * end[0]
        y = mt**2 * start[1] + 2 * mt * t * control[1] + t**2 * end[1]
        points.append((x, y))
    return points


def _flatten_arc(
    start: tuple[float, float],
    rx: float,
    ry: float,
    large_arc: bool,
    sweep: bool,
    end: tuple[float, float],
) -> list[tuple[float, float]]:
    """Sample an endpoint-parameterized SVG arc (rotation 0) into points.

    Converts the endpoint parameterization to the center parameterization
    (SVG 1.1, appendix F.6.5) and samples the arc with a chord length of
    at most ``_FLATTEN_STEP`` pixels.
    """
    x1, y1 = start
    x2, y2 = end
    if rx == 0.0 or ry == 0.0:
        return [end]
    dx = (x1 - x2) / 2.0
    dy = (y1 - y2) / 2.0
    x1p, y1p = dx, dy  # rotation is 0 for every arc of the notation
    lam = (x1p / rx) ** 2 + (y1p / ry) ** 2
    if lam > 1.0:
        rx *= math.sqrt(lam)
        ry *= math.sqrt(lam)
    num = rx**2 * ry**2 - rx**2 * y1p**2 - ry**2 * x1p**2
    den = rx**2 * y1p**2 + ry**2 * x1p**2
    cof = math.sqrt(max(0.0, num / den))
    if large_arc != sweep:
        cof = -cof
    cxp = cof * (rx * y1p) / ry
    cyp = cof * (-ry * x1p) / rx
    cx = cxp + (x1 + x2) / 2.0
    cy = cyp + (y1 + y2) / 2.0
    theta1 = math.atan2((y1p - cyp) / ry, (x1p - cxp) / rx)
    # The transformed second endpoint is (-x1p, -y1p) in the half-difference frame.
    theta2 = math.atan2((-y1p - cyp) / ry, (-x1p - cxp) / rx)
    dtheta = theta2 - theta1
    if dtheta < 0.0 and sweep:
        dtheta += 2.0 * math.pi
    elif dtheta > 0.0 and not sweep:
        dtheta -= 2.0 * math.pi
    radius = (rx + ry) / 2.0
    steps = max(8, math.ceil(radius * abs(dtheta) / _FLATTEN_STEP))
    return [
        (
            cx + rx * math.cos(theta1 + dtheta * i / steps),
            cy + ry * math.sin(theta1 + dtheta * i / steps),
        )
        for i in range(1, steps + 1)
    ]


def flatten_path(d: str | None) -> tuple[tuple[float, float], ...]:
    """Flatten an SVG path ``d`` attribute into a polyline of points.

    Supports the commands the notation uses: M, L, H, V, C, S, Q, T, A,
    and Z in both cases. Curves are sampled with a chord length of at
    most ``_FLATTEN_STEP`` pixels, so the flattened polyline stays within
    0.01 px of the true curve for the radii of the corpus.
    """
    if not d:
        raise SymbolCheckError("path has no d attribute")
    tokens = _PATH_TOKEN_RE.findall(d)
    if not tokens:
        raise SymbolCheckError(f"path d attribute carries no tokens: {d!r}")
    points: list[tuple[float, float]] = []
    x = y = 0.0
    start: tuple[float, float] = (0.0, 0.0)
    last_control: tuple[float, float] | None = None  # for the S and T reflection
    i = 0
    command: str | None = None

    def is_command(token: str) -> bool:
        return len(token) == 1 and token.isalpha()

    def next_number(what: str) -> float:
        nonlocal i
        if i >= len(tokens) or is_command(tokens[i]):
            raise SymbolCheckError(f"path command {command} is missing its {what} argument: {d!r}")
        value = _number(tokens[i], f"path {what}")
        i += 1
        return value

    while i < len(tokens):
        token = tokens[i]
        if is_command(token):
            command = token
            i += 1
        if command is None:
            raise SymbolCheckError(f"path starts with a number, not a command: {d!r}")
        cmd = command
        absolute = cmd.isupper()
        if cmd in "Mm":
            px, py = next_number("x"), next_number("y")
            if absolute:
                x, y = px, py
            else:
                x, y = x + px, y + py
            start = (x, y)
            points.append((x, y))
            last_control = None
            command = "L" if absolute else "l"  # implicit lineto after moveto
        elif cmd in "Ll":
            px, py = next_number("x"), next_number("y")
            if absolute:
                x, y = px, py
            else:
                x, y = x + px, y + py
            points.append((x, y))
            last_control = None
        elif cmd in "Hh":
            px = next_number("x")
            x = px if absolute else x + px
            points.append((x, y))
            last_control = None
        elif cmd in "Vv":
            py = next_number("y")
            y = py if absolute else y + py
            points.append((x, y))
            last_control = None
        elif cmd in "Cc":
            c1 = (next_number("x1"), next_number("y1"))
            c2 = (next_number("x2"), next_number("y2"))
            px, py = next_number("x"), next_number("y")
            end = (px, py) if absolute else (x + px, y + py)
            if not absolute:
                c1 = (x + c1[0], y + c1[1])
                c2 = (x + c2[0], y + c2[1])
            points.extend(_flatten_cubic((x, y), c1, c2, end))
            x, y = end
            last_control = c2
        elif cmd in "Ss":
            c2 = (next_number("x2"), next_number("y2"))
            px, py = next_number("x"), next_number("y")
            end = (px, py) if absolute else (x + px, y + py)
            if not absolute:
                c2 = (x + c2[0], y + c2[1])
            if last_control is None:
                c1 = (x, y)
            else:
                c1 = (2 * x - last_control[0], 2 * y - last_control[1])
            points.extend(_flatten_cubic((x, y), c1, c2, end))
            x, y = end
            last_control = c2
        elif cmd in "Qq":
            c = (next_number("x1"), next_number("y1"))
            px, py = next_number("x"), next_number("y")
            end = (px, py) if absolute else (x + px, y + py)
            if not absolute:
                c = (x + c[0], y + c[1])
            points.extend(_flatten_quadratic((x, y), c, end))
            x, y = end
            last_control = c
        elif cmd in "Tt":
            px, py = next_number("x"), next_number("y")
            end = (px, py) if absolute else (x + px, y + py)
            if last_control is None:
                c = (x, y)
            else:
                c = (2 * x - last_control[0], 2 * y - last_control[1])
            points.extend(_flatten_quadratic((x, y), c, end))
            x, y = end
            last_control = c
        elif cmd in "Aa":
            rx = next_number("rx")
            ry = next_number("ry")
            next_number("x-axis-rotation")  # the rotation is 0 for every arc of the notation
            large = next_number("large-arc-flag")
            sweep_flag = next_number("sweep-flag")
            px, py = next_number("x"), next_number("y")
            end = (px, py) if absolute else (x + px, y + py)
            points.extend(_flatten_arc((x, y), rx, ry, bool(large), bool(sweep_flag), end))
            x, y = end
            last_control = None
        elif cmd in "Zz":
            points.append(start)
            x, y = start
            last_control = None
            command = None  # a Z ends the subpath; the next token must be a command
        else:  # pragma: no cover - the token regex admits only the commands above
            raise SymbolCheckError(f"unsupported path command {cmd!r} in {d!r}")
    return tuple(points)


def _shape_from_element(element: ET.Element, classes: dict[str, dict[str, str]]) -> Shape | None:
    """Build a Shape from one SVG shape element, resolving the CSS classes."""
    tag = _local(element.tag)
    if tag not in _SHAPE_TAGS:
        return None
    paint: dict[str, str] = {}
    for name in (element.get("class") or "").split():
        paint.update(classes.get(name, {}))
    for prop, value in element.attrib.items():
        paint[prop.strip().lower()] = value.strip()
    fill = paint.get("fill")
    stroke = paint.get("stroke")
    stroke_width_raw = paint.get("stroke-width")
    stroke_width = _number(stroke_width_raw, "stroke-width") if stroke_width_raw else None

    def coord(name: str) -> float:
        return _number(element.get(name), f"{tag} {name}")

    if tag == "circle":
        return Shape(
            tag,
            "circle",
            (coord("cx"), coord("cy"), coord("r")),
            fill=fill,
            stroke=stroke,
            stroke_width=stroke_width,
        )
    if tag == "ellipse":
        return Shape(
            tag,
            "ellipse",
            (coord("cx"), coord("cy"), coord("rx"), coord("ry")),
            fill=fill,
            stroke=stroke,
            stroke_width=stroke_width,
        )
    if tag == "rect":
        rx = coord("rx") if element.get("rx") is not None else 0.0
        ry = coord("ry") if element.get("ry") is not None else 0.0
        return Shape(
            tag,
            "rect",
            (coord("x"), coord("y"), coord("width"), coord("height"), rx, ry),
            fill=fill,
            stroke=stroke,
            stroke_width=stroke_width,
        )
    if tag == "line":
        return Shape(
            tag,
            "line",
            (coord("x1"), coord("y1"), coord("x2"), coord("y2")),
            fill=fill,
            stroke=stroke,
            stroke_width=stroke_width,
        )
    if tag in ("polygon", "polyline"):
        return Shape(
            tag,
            "points",
            points=_parse_points(element.get("points"), tag),
            closed=tag == "polygon",
            fill=fill,
            stroke=stroke,
            stroke_width=stroke_width,
        )
    d = element.get("d")
    return Shape(
        tag,
        "points",
        points=flatten_path(d),
        closed="Z" in (d or "").upper(),
        fill=fill,
        stroke=stroke,
        stroke_width=stroke_width,
    )


def parse_svg_drawing(text: str, source: str) -> Drawing:
    """Parse SVG text into a Drawing with the canvas size and the shapes.

    Raises SymbolCheckError when the text is not well-formed SVG or holds
    an element the checker cannot interpret.
    """
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise SymbolCheckError(f"{source} is not well-formed SVG: {error}") from None
    if _local(root.tag) != "svg":
        raise SymbolCheckError(f"{source} has no svg root element")
    viewBox_raw = (root.get("viewBox") or "").replace(",", " ").split()
    if len(viewBox_raw) != 4:
        raise SymbolCheckError(f"{source} has no 4-number viewBox attribute")
    try:
        viewBox = tuple(float(v) for v in viewBox_raw)  # type: ignore[arg-type]
    except ValueError:
        raise SymbolCheckError(
            f"{source} has a non-numeric viewBox: {root.get('viewBox')!r}"
        ) from None
    drawing = Drawing(
        width=_number(root.get("width"), "svg width"),
        height=_number(root.get("height"), "svg height"),
        viewBox=viewBox,  # type: ignore[arg-type]
    )
    classes: dict[str, dict[str, str]] = {}
    for element in root.iter():
        if _local(element.tag) == "style":
            classes.update(_parse_css(element.text or ""))

    def walk(element: ET.Element) -> None:
        for child in element:
            tag = _local(child.tag)
            if tag in _SHAPE_TAGS:
                shape = _shape_from_element(child, classes)
                if shape is not None:
                    drawing.shapes.append(shape)
            elif tag == "g":
                walk(child)
            elif tag not in ("style", "title", "desc", "metadata", "defs"):
                raise SymbolCheckError(f"{source} holds an unsupported element <{tag}>")

    walk(root)
    if not drawing.shapes:
        raise SymbolCheckError(f"{source} draws no shapes")
    return drawing


# ---------------------------------------------------------------------------
# Geometry comparison
# ---------------------------------------------------------------------------


def _point_segment_distance(
    point: tuple[float, float], a: tuple[float, float], b: tuple[float, float]
) -> float:
    ax, ay = a
    bx, by = b
    px, py = point
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0.0:
        return math.dist(point, a)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq))
    return math.dist(point, (ax + t * dx, ay + t * dy))


def _polyline_distance(
    a: tuple[tuple[float, float], ...],
    a_closed: bool,
    b: tuple[tuple[float, float], ...],
    b_closed: bool,
) -> float:
    """The directed Hausdorff distance between two polylines, measured both ways."""

    def segments(points: tuple[tuple[float, float], ...], closed: bool):
        pairs = list(zip(points, points[1:], strict=False))
        if closed and len(points) > 1:
            pairs.append((points[-1], points[0]))
        return pairs

    def directed(source, source_closed, target, target_closed) -> float:
        target_segments = segments(target, target_closed)
        if not target_segments:
            return math.inf
        worst = 0.0
        for point in source:
            nearest = min(
                _point_segment_distance(point, a_seg, b_seg) for a_seg, b_seg in target_segments
            )
            worst = max(worst, nearest)
        return worst

    return max(directed(a, a_closed, b, b_closed), directed(b, b_closed, a, a_closed))


def _same_geometry(a: Shape, b: Shape) -> bool:
    """True when two shapes have the same geometry, ignoring closedness.

    The deduplication uses this predicate: the OMG NOT icon draws each
    triangle twice, once as a closed polygon and once as an open polyline
    over the same vertices, and the duplicate must not become a finding.
    """
    if a.family != b.family:
        return False
    if a.family == "line":
        # A line is the point pair ((x1,y1),(x2,y2)); direction does not matter.
        ax1, ay1, ax2, ay2 = a.coords
        bx1, by1, bx2, by2 = b.coords
        direct = max(abs(ax1 - bx1), abs(ay1 - by1), abs(ax2 - bx2), abs(ay2 - by2))
        swapped = max(abs(ax1 - bx2), abs(ay1 - by2), abs(ax2 - bx1), abs(ay2 - by1))
        return min(direct, swapped) <= TOLERANCE
    if a.family == "points":
        return _polyline_distance(a.points, a.closed, b.points, b.closed) <= TOLERANCE
    return all(abs(x - y) <= TOLERANCE for x, y in zip(a.coords, b.coords, strict=True))


def shapes_match(a: Shape, b: Shape) -> bool:
    """True when two shapes describe the same geometry within TOLERANCE.

    Closedness is part of the geometry of the point-sequence family: an
    open polyline is missing its closing edge, so it is not the same
    shape as a closed polygon over the same vertices, and a symbol that
    loses a closing edge must fail the comparison.
    """
    if a.family == "points" and a.closed != b.closed:
        return False
    return _same_geometry(a, b)


def _deduplicate(shapes: list[Shape]) -> list[Shape]:
    """Drop shapes that duplicate an earlier shape, keeping the closed one.

    The OMG NOT icon draws each triangle twice, once as a closed polygon
    and once as an open polyline over the same vertices; the duplicate
    must not become a finding, and the closed representative must be the
    one kept, so the closedness rule of shapes_match still sees it.
    """
    kept: list[Shape] = []
    for shape in shapes:
        match = next((i for i, other in enumerate(kept) if _same_geometry(shape, other)), None)
        if match is None:
            kept.append(shape)
        elif shape.closed and not kept[match].closed:
            kept[match] = shape
    return kept


def _compare_geometry(kind: str, omg: Drawing, raaml: Drawing) -> list[Finding]:
    """Compare the deduplicated shapes of an OMG icon with a raaml symbol."""
    findings: list[Finding] = []
    difference = EXPECTED_DIFFERENCES.get(kind)
    omg_ignored = [s for s in omg.shapes if difference and difference.omg_filter(s)]
    raaml_ignored = [s for s in raaml.shapes if difference and difference.raaml_filter(s)]
    if difference is not None:
        # Anchor the filters: an unexpected number of ignored shapes means a
        # real geometry error is hiding behind the expected difference.
        if len(omg_ignored) != difference.expected_omg_ignored:
            findings.append(
                Finding(
                    kind,
                    f"the OMG icon has {len(omg_ignored)} shapes matching the expected "
                    f"difference ({difference.omg_ignored}), expected "
                    f"{difference.expected_omg_ignored}",
                )
            )
        if len(raaml_ignored) != difference.expected_raaml_ignored:
            findings.append(
                Finding(
                    kind,
                    f"the raaml symbol has {len(raaml_ignored)} shapes matching the expected "
                    f"difference ({difference.raaml_ignored}), expected "
                    f"{difference.expected_raaml_ignored}",
                )
            )
    omg_shapes = _deduplicate([s for s in omg.shapes if s not in omg_ignored])
    raaml_shapes = _deduplicate([s for s in raaml.shapes if s not in raaml_ignored])
    used = [False] * len(raaml_shapes)
    for shape in omg_shapes:
        match = next(
            (
                i
                for i, other in enumerate(raaml_shapes)
                if not used[i] and shapes_match(shape, other)
            ),
            None,
        )
        if match is None:
            findings.append(
                Finding(
                    kind,
                    f"the OMG icon shape {shape.describe()} has no counterpart in the raaml "
                    f"symbol within {TOLERANCE} px",
                )
            )
        else:
            used[match] = True
    for i, shape in enumerate(raaml_shapes):
        if not used[i]:
            findings.append(
                Finding(
                    kind,
                    f"the raaml symbol shape {shape.describe()} has no counterpart in the OMG "
                    f"icon within {TOLERANCE} px",
                )
            )
    return findings


# ---------------------------------------------------------------------------
# OMG icon extraction
# ---------------------------------------------------------------------------


def _decode_icon_content(content: str, kind: str, source: str) -> str:
    """Decode the hex-encoded content of a uml:Image element.

    The content holds one byte per whitespace-separated token, and the
    tokens keep no leading zero (0x0a is written ``a``), so each token
    is parsed as a 1- or 2-digit hex number.
    """
    tokens = content.split()
    if not tokens:
        raise SymbolCheckError(f"the {source} icon for {kind} has no content")
    try:
        data = bytes(int(token, 16) for token in tokens)
    except ValueError:
        raise SymbolCheckError(f"the {source} icon content for {kind} is not hex") from None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise SymbolCheckError(
            f"the {source} icon content for {kind} is not UTF-8 SVG: {error}"
        ) from None


def load_omg_icons(vendor_dir: Path) -> dict[str, Icon]:
    """Decode the uml:Image stereotype icons of the XMI files in vendor_dir.

    Returns the icons keyed by the kind they are attached to (the name of
    the enclosing named element). Raises SymbolCheckError when a file is
    missing or holds an icon the checker cannot attach to a kind.
    """
    icons: dict[str, Icon] = {}
    for fname in ICON_SOURCES:
        path = vendor_dir / fname
        if not path.is_file():
            raise SymbolCheckError(f"{fname} is not fetched in {vendor_dir}")
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as error:
            raise SymbolCheckError(f"{fname} is not well-formed XML: {error}") from None
        parents = {child: parent for parent in root.iter() for child in parent}
        for element in root.iter():
            if _local(element.tag) != "icon":
                continue
            if not (_xmi_attr(element, "type") or "").endswith(":Image"):
                raise SymbolCheckError(f"{fname} has an icon element that is not a uml:Image")
            kind: str | None = None
            ancestor = element
            while ancestor in parents:
                ancestor = parents[ancestor]
                if ancestor.get("name"):
                    kind = ancestor.get("name")
                    break
            if kind is None:
                raise SymbolCheckError(f"{fname} has an icon element with no named owner")
            if kind in icons:
                raise SymbolCheckError(
                    f"{fname} and the other source file both carry an icon for {kind}"
                )
            icons[kind] = Icon(
                kind=kind,
                source=fname,
                location=(element.get("location") or "").replace("\\", "/").split("/")[-1],
                svg=_decode_icon_content(element.get("content") or "", kind, fname),
            )
    return icons


# ---------------------------------------------------------------------------
# The check
# ---------------------------------------------------------------------------


@dataclass
class Report:
    """The result of one symbol conformance check run."""

    findings: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)
    geometry_skipped: bool = False

    @property
    def ok(self) -> bool:
        """True when the check produced no findings."""
        return not self.findings

    def render(self) -> str:
        if not self.ok:
            verdict = "FAIL"
        elif self.geometry_skipped:
            verdict = "SKIP"
        else:
            verdict = "PASS"
        lines = [f"SYMBOL-CHECK: {verdict}"]
        lines.append(
            f"  symbol inventory: {self.stats.get('kinds', 0)} kinds mapped, "
            f"{self.stats.get('files', 0)} files, {self.stats.get('orphans', 0)} orphans"
        )
        lines.append(
            f"  canvas and stroke conventions: {self.stats.get('conventions', 0)} symbols verified"
        )
        if self.geometry_skipped:
            lines.append(
                "  OMG icon geometry: skipped (run scripts/fetch-omg-specs.sh to enable the "
                "symbol geometry check)"
            )
        else:
            lines.append(
                f"  OMG icon geometry: {self.stats.get('icons', 0)} icons decoded, "
                f"{self.stats.get('geometry_kinds', 0)} symbol kinds verified against them"
            )
        for note in self.notes:
            lines.append(f"  {note}")
        lines.extend(f"  {finding.render()}" for finding in self.findings)
        return "\n".join(lines)


def symbol_kinds() -> dict[str, tuple[str, bool]]:
    """The kind-to-symbol mapping of the renderer, all four tables merged."""
    mapping: dict[str, tuple[str, bool]] = {}
    for table in (FTA_EVENT_SYMBOLS, FTA_GATE_SYMBOLS, TRANSFER_SYMBOLS, FMEA_SYMBOLS):
        mapping.update(table)
    return mapping


def check(symbols_dir: Path, vendor_dir: Path | None) -> Report:
    """Run the symbol conformance check and return the report.

    Raises SymbolCheckError when the symbol library or the fetched OMG
    files are missing or malformed.
    """
    if not symbols_dir.is_dir():
        raise SymbolCheckError(f"the symbol directory does not exist: {symbols_dir}")
    report = Report()
    mapping = symbol_kinds()

    # Layer 1: the symbol inventory.
    files_on_disk = {p.relative_to(symbols_dir).as_posix() for p in symbols_dir.rglob("*.svg")}
    mapped_files = {symbol_file for symbol_file, _ in mapping.values()}
    report.stats["kinds"] = len(mapping)
    report.stats["files"] = len(files_on_disk)
    report.stats["orphans"] = len(files_on_disk - mapped_files)
    for kind, (symbol_file, _is_raaml) in sorted(mapping.items()):
        if symbol_file not in files_on_disk:
            report.findings.append(
                Finding(
                    symbol_file,
                    f"the symbol file for kind {kind} is missing from the library",
                )
            )
    for orphan in sorted(files_on_disk - mapped_files):
        report.findings.append(
            Finding(orphan, "the symbol file is not mapped to any kind (orphan)")
        )

    # Layer 2: the canvas and stroke conventions of every symbol.
    conventions_verified = 0
    for _kind, (symbol_file, _is_raaml) in sorted(mapping.items()):
        path = symbols_dir / symbol_file
        if not path.is_file():
            continue  # already reported in the inventory layer
        drawing = parse_svg_drawing(path.read_text(), f"{symbols_dir.name}/{symbol_file}")
        if drawing.viewBox != (0.0, 0.0, CANVAS, CANVAS):
            report.findings.append(
                Finding(
                    symbol_file,
                    f"the viewBox is {drawing.viewBox}, expected (0, 0, 96, 96)",
                )
            )
        if drawing.width != CANVAS or drawing.height != CANVAS:
            report.findings.append(
                Finding(
                    symbol_file,
                    f"the canvas is {drawing.width:g}x{drawing.height:g}, expected 96x96",
                )
            )
        for shape in drawing.shapes:
            if (shape.stroke or "").lower() != STROKE_COLOR:
                report.findings.append(
                    Finding(
                        symbol_file,
                        f"the shape {shape.describe()} has stroke {shape.stroke!r}, "
                        "expected #000000",
                    )
                )
            if shape.stroke_width != STROKE_WIDTH:
                report.findings.append(
                    Finding(
                        symbol_file,
                        f"the shape {shape.describe()} has stroke-width "
                        f"{shape.stroke_width}, expected 3",
                    )
                )
        conventions_verified += 1
    report.stats["conventions"] = conventions_verified

    # Layer 3: the OMG icon geometry, skipped with a note when the
    # reference files are not fetched.
    missing = [f for f in ICON_SOURCES if vendor_dir is None or not (vendor_dir / f).is_file()]
    if missing:
        report.geometry_skipped = True
        return report

    icons = load_omg_icons(vendor_dir)
    report.stats["icons"] = len(icons)

    # The icon inventory cross-check against the notation reference.
    icon_of_kind = {
        ICON_KIND_TO_SYMBOL_KIND.get(icon.kind, icon.kind): icon for icon in icons.values()
    }
    for fname, expected in EXPECTED_ICON_KINDS.items():
        for kind in expected:
            if not any(icon.kind == kind and icon.source == fname for icon in icons.values()):
                report.findings.append(
                    Finding(
                        fname,
                        f"the specification carries no icon for kind {kind}; "
                        "the notation reference expects one",
                    )
                )
    for _kind, icon in sorted(icon_of_kind.items()):
        if icon.kind not in EXPECTED_ICON_KINDS.get(icon.source, ()):
            report.findings.append(
                Finding(
                    f"{icon.source}:{icon.kind}",
                    "the specification carries an icon the notation reference does not "
                    "track; update the notation reference and the symbol library",
                )
            )
    omg_backed_kinds = {kind for kind, (_symbol_file, is_raaml) in mapping.items() if not is_raaml}
    for kind in sorted(omg_backed_kinds - set(icon_of_kind)):
        report.findings.append(
            Finding(
                kind,
                "the mapping marks the kind OMG-backed but the specification carries no icon",
            )
        )
    for kind in sorted(set(icon_of_kind) - omg_backed_kinds):
        report.findings.append(
            Finding(
                kind,
                "the specification carries an icon but the mapping marks the kind "
                "as a raaml convention",
            )
        )

    # The geometry comparison of every OMG-backed symbol.
    geometry_kinds = 0
    for kind, icon in sorted(icon_of_kind.items()):
        symbol_file = mapping[kind][0]
        path = symbols_dir / symbol_file
        if not path.is_file():
            continue  # already reported in the inventory layer
        omg_drawing = parse_svg_drawing(icon.svg, f"{icon.source}:{icon.kind} icon")
        raaml_drawing = parse_svg_drawing(path.read_text(), symbol_file)
        if omg_drawing.viewBox != (0.0, 0.0, CANVAS, CANVAS):
            report.findings.append(
                Finding(
                    f"{icon.source}:{icon.kind}",
                    f"the OMG icon has viewBox {omg_drawing.viewBox}, expected "
                    "(0, 0, 96, 96); the notation reference must follow the specification",
                )
            )
        report.findings.extend(_compare_geometry(kind, omg_drawing, raaml_drawing))
        geometry_kinds += 1
    report.stats["geometry_kinds"] = geometry_kinds

    for kind, difference in sorted(EXPECTED_DIFFERENCES.items()):
        if kind in icon_of_kind:
            report.notes.append(f"expected difference ({kind}): {difference.note}")
    return report


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None, default_vendor: Path | None = None) -> int:
    """Run the symbol conformance check command and return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--vendor-dir",
        type=Path,
        default=default_vendor or Path.cwd() / "vendor" / "omg-raaml",
        help="directory with the fetched XMI files",
    )
    parser.add_argument(
        "--symbols",
        type=Path,
        default=SYMBOLS_DIR,
        help="directory with the SVG symbol library (default: the package symbols)",
    )
    args = parser.parse_args(argv)

    try:
        report = check(args.symbols, args.vendor_dir)
    except SymbolCheckError as error:
        print(f"SYMBOL-CHECK: FAIL\n  {error}", file=sys.stderr)
        return 2
    print(report.render())
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
