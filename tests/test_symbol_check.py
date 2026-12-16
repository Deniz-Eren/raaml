# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Tests for the raaml.symbol_check symbol conformance checker.

The tests build synthetic SVG drawings and a synthetic XMI package so
they do not depend on the fetched OMG reference files. They cover the
path flattening (arcs against cubic approximations, relative commands),
the shape comparison tolerance, the CSS class resolution of the OMG
icon exports, the symbol inventory findings, the canvas and stroke
convention findings, the icon inventory drift findings, and the skip
path when the reference files are not fetched. The tests that run the
full geometry comparison against the real vendor files skip when the
files are not present.
"""

import math
import shutil
from pathlib import Path

import pytest

from raaml import symbol_check
from raaml.symbol_check import (
    TOLERANCE,
    Shape,
    SymbolCheckError,
    _parse_css,
    _point_segment_distance,
    _polyline_distance,
    check,
    flatten_path,
    load_omg_icons,
    main,
    parse_svg_drawing,
    shapes_match,
)

VENDOR = Path("vendor/omg-raaml")
SYMBOLS = Path("src/raaml/symbols")
HAS_VENDOR = (VENDOR / "FTA.xmi").is_file() and (VENDOR / "GeneralRAAML.xmi").is_file()

SVG_OPEN = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96px" height="96px">'


def _svg(body: str) -> str:
    return f"{SVG_OPEN}{body}</svg>"


def _point_shape(points: tuple[tuple[float, float], ...], closed: bool = False) -> Shape:
    return Shape("polygon", "points", points=points, closed=closed)


def _hex_svg(svg: str) -> str:
    """Encode SVG text the way the OMG XMI files do: one byte per token, no leading zero."""
    return " ".join(f"{byte:x}" for byte in svg.encode("utf-8"))


def _synthetic_xmi(icons: dict[str, str]) -> str:
    """A minimal XMI package whose profile carries one icon per kind."""
    elements = []
    for index, (kind, svg) in enumerate(sorted(icons.items())):
        elements.append(
            f'        <packagedElement xmi:type="uml:Stereotype" '
            f'xmi:id="st{index}" name="{kind}">\n'
            f'            <icon xmi:type="uml:Image" xmi:id="ic{index}" '
            f'content="{_hex_svg(svg)}" format="SVG" location="C:\\icons\\{kind}.svg"/>\n'
            f"        </packagedElement>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<xmi:XMI xmlns:xmi="http://www.omg.org/spec/XMI/20131001"\n'
        '         xmlns:uml="http://www.omg.org/spec/UML/20161101">\n'
        '    <uml:Profile xmi:type="uml:Profile" xmi:id="prof" name="Synthetic Profile"\n'
        '                 URI="https://example.org/synthetic">\n'
        + "\n".join(elements)
        + "\n    </uml:Profile>\n</xmi:XMI>\n"
    )


def _write_vendor(tmp_path: Path, icons: dict[str, str]) -> Path:
    vendor = tmp_path / "vendor"
    vendor.mkdir()
    (vendor / "FTA.xmi").write_text(_synthetic_xmi(icons))
    (vendor / "GeneralRAAML.xmi").write_text(_synthetic_xmi({}))
    return vendor


# ---------------------------------------------------------------------------
# Path flattening
# ---------------------------------------------------------------------------


def test_flatten_path_arc_matches_cubic_approximation():
    """The exact arc of the raaml AND dome matches the OMG cubic approximation."""
    arc = flatten_path("M 20 80 L 20 44 A 28 28 0 0 1 76 44 L 76 80 Z")
    # The OMG icon draws the same dome with two cubic Beziers whose control
    # offset 15.464 is the 0.5523 approximation of the quarter-circle arc.
    cubic = flatten_path("M76,80H20V44c0-15.464,12.536-28,28-28h0c15.464,0,28,12.536,28,28V80z")
    distance = _polyline_distance(arc, True, cubic, True)
    assert distance <= TOLERANCE


def test_flatten_path_relative_and_implicit_commands():
    """Relative, implicit-lineto, and close commands flatten like absolute ones."""
    relative = flatten_path("M10,10 h20 v10 z")
    absolute = flatten_path("M10,10 L30,10 L30,20 Z")
    assert relative == absolute


def test_flatten_path_rejects_malformed_data():
    with pytest.raises(SymbolCheckError):
        flatten_path(None)
    with pytest.raises(SymbolCheckError):
        flatten_path("M10")  # missing the y argument
    with pytest.raises(SymbolCheckError):
        flatten_path("10 20 L30 30")  # starts with a number


# ---------------------------------------------------------------------------
# Shape comparison
# ---------------------------------------------------------------------------


def test_shapes_match_within_tolerance():
    a = _point_shape(((0.0, 0.0), (10.0, 0.0), (10.0, 10.0)), closed=True)
    b = _point_shape(((0.01, 0.0), (10.0, 0.01), (9.99, 10.0)), closed=True)
    assert shapes_match(a, b)


def test_shapes_match_rejects_real_offsets():
    a = _point_shape(((0.0, 0.0), (10.0, 0.0), (10.0, 10.0)), closed=True)
    b = _point_shape(((0.0, 0.0), (10.0, 0.0), (10.0, 11.0)), closed=True)
    assert not shapes_match(a, b)


def test_open_polyline_does_not_match_closed_polygon():
    """An open polyline misses its closing edge, so it is not the same shape."""
    closed = _point_shape(((48.0, 48.0), (14.2, 4.5), (81.8, 4.5)), closed=True)
    opened = Shape("polyline", "points", points=closed.points, closed=False)
    assert not shapes_match(closed, opened)
    assert not shapes_match(opened, closed)


def test_deduplicate_keeps_the_closed_representative():
    """The OMG NOT duplicate pair must leave one closed shape, not an open one."""
    closed = _point_shape(((48.0, 48.0), (14.2, 4.5), (81.8, 4.5)), closed=True)
    opened = Shape("polyline", "points", points=closed.points, closed=False)
    # Open first: the closed duplicate must replace the open representative.
    (kept,) = symbol_check._deduplicate([opened, closed])
    assert kept.closed
    # Closed first: the open duplicate must be dropped.
    (kept,) = symbol_check._deduplicate([closed, opened])
    assert kept.closed


def test_shapes_match_rejects_different_families():
    circle = Shape("circle", "circle", (48.0, 48.0, 41.0))
    points = _point_shape(((7.0, 48.0), (48.0, 89.0), (89.0, 48.0)), closed=True)
    assert not shapes_match(circle, points)


def test_line_match_allows_swapped_endpoints():
    a = Shape("line", "line", (48.0, 0.0, 48.0, 16.0))
    b = Shape("line", "line", (48.0, 16.0, 48.0, 0.0))
    assert shapes_match(a, b)


def test_point_segment_distance_projects_onto_the_segment():
    # The point (5, 5) projects onto the interior of the segment (0,0)-(10,0).
    assert _point_segment_distance((5.0, 5.0), (0.0, 0.0), (10.0, 0.0)) == 5.0
    # The point (15, 3) is nearest to the segment end (10, 0), not to the line y=0.
    assert _point_segment_distance((15.0, 3.0), (0.0, 0.0), (10.0, 0.0)) == pytest.approx(
        math.dist((15.0, 3.0), (10.0, 0.0))
    )


# ---------------------------------------------------------------------------
# SVG parsing
# ---------------------------------------------------------------------------


def test_css_class_resolution_reads_the_omg_export_styles():
    drawing = parse_svg_drawing(
        _svg(
            '<style type="text/css">.st0{fill:none;stroke:#000000;stroke-width:3;}'
            '</style><polygon class="st0" points="48,75 5,48 48,21 91,48"/>'
        ),
        "synthetic",
    )
    (shape,) = drawing.shapes
    assert shape.fill == "none"
    assert shape.stroke == "#000000"
    assert shape.stroke_width == 3.0


def test_parse_css_parses_declarations():
    classes = _parse_css(".a{fill:none;stroke:red}.b{ stroke-width : 2 }")
    assert classes["a"] == {"fill": "none", "stroke": "red"}
    assert classes["b"] == {"stroke-width": "2"}


def test_parse_svg_drawing_rejects_unsupported_elements():
    with pytest.raises(SymbolCheckError):
        parse_svg_drawing(_svg("<text x='0'>hi</text>"), "synthetic")
    with pytest.raises(SymbolCheckError):
        parse_svg_drawing("<svg><circle/></svg>", "synthetic")  # no viewBox
    with pytest.raises(SymbolCheckError):
        parse_svg_drawing("<not svg/>", "synthetic")  # no svg root


def test_parse_svg_drawing_reads_the_canvas():
    drawing = parse_svg_drawing(_svg('<circle cx="48" cy="48" r="41" fill="none"/>'), "synthetic")
    assert drawing.width == 96.0
    assert drawing.height == 96.0
    assert drawing.viewBox == (0.0, 0.0, 96.0, 96.0)


# ---------------------------------------------------------------------------
# OMG icon extraction
# ---------------------------------------------------------------------------


def test_load_omg_icons_decodes_hex_content(tmp_path):
    circle = _svg('<circle fill="none" stroke="#000000" stroke-width="3" cx="48" cy="48" r="41"/>')
    vendor = _write_vendor(tmp_path, {"BasicEvent": circle})
    icons = load_omg_icons(vendor)
    assert set(icons) == {"BasicEvent"}
    icon = icons["BasicEvent"]
    assert icon.source == "FTA.xmi"
    assert icon.location == "BasicEvent.svg"
    assert "<circle" in icon.svg


def test_load_omg_icons_rejects_missing_files(tmp_path):
    with pytest.raises(SymbolCheckError):
        load_omg_icons(tmp_path)


def test_load_omg_icons_rejects_unnamed_owner(tmp_path):
    vendor = tmp_path / "vendor"
    vendor.mkdir()
    svg = _svg('<circle cx="1" cy="1" r="1"/>')
    broken = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<xmi:XMI xmlns:xmi="http://www.omg.org/spec/XMI/20131001">\n'
        f'    <icon xmi:type="uml:Image" xmi:id="ic" content="{_hex_svg(svg)}"/>\n'
        "</xmi:XMI>\n"
    )
    (vendor / "FTA.xmi").write_text(broken)
    (vendor / "GeneralRAAML.xmi").write_text(_synthetic_xmi({}))
    with pytest.raises(SymbolCheckError):
        load_omg_icons(vendor)


# ---------------------------------------------------------------------------
# The check: inventory, conventions, and drift
# ---------------------------------------------------------------------------


def _copy_symbols(tmp_path: Path) -> Path:
    target = tmp_path / "symbols"
    shutil.copytree(SYMBOLS, target)
    return target


def test_inventory_reports_missing_files(tmp_path):
    symbols = _copy_symbols(tmp_path)
    (symbols / "fta" / "basic-event.svg").unlink()
    report = check(symbols, None)
    locations = [finding.location for finding in report.findings]
    assert "fta/basic-event.svg" in locations
    assert not report.ok


def test_inventory_reports_orphans(tmp_path):
    symbols = _copy_symbols(tmp_path)
    (symbols / "fta" / "stray.svg").write_text(_svg('<circle cx="1" cy="1" r="1"/>'))
    report = check(symbols, None)
    locations = [finding.location for finding in report.findings]
    assert "fta/stray.svg" in locations
    assert report.stats["orphans"] == 1


def test_conventions_report_wrong_stroke_width(tmp_path):
    symbols = _copy_symbols(tmp_path)
    path = symbols / "fta" / "basic-event.svg"
    path.write_text(path.read_text().replace('stroke-width="3"', 'stroke-width="5"'))
    report = check(symbols, None)
    assert not report.ok
    assert any("stroke-width" in finding.message for finding in report.findings)


def test_conventions_report_wrong_canvas(tmp_path):
    symbols = _copy_symbols(tmp_path)
    path = symbols / "fta" / "basic-event.svg"
    path.write_text(path.read_text().replace('viewBox="0 0 96 96"', 'viewBox="0 0 48 48"'))
    report = check(symbols, None)
    assert not report.ok
    assert any("viewBox" in finding.message for finding in report.findings)


def test_check_skips_geometry_when_vendor_missing(tmp_path):
    symbols = _copy_symbols(tmp_path)
    report = check(symbols, tmp_path / "not-fetched")
    assert report.ok
    assert report.geometry_skipped
    assert "skipped" in report.render()


def test_icon_inventory_drift_is_a_finding(tmp_path):
    """An icon the notation does not track must be reported, not swallowed."""
    symbols = _copy_symbols(tmp_path)
    extra = _svg(
        '<rect x="12" y="24" width="72" height="48" rx="8" fill="none" '
        'stroke="#000000" stroke-width="3"/>'
    )
    vendor = _write_vendor(tmp_path, {"TopEvent": extra})
    report = check(symbols, vendor)
    assert not report.ok
    rendered = report.render()
    assert "does not track" in rendered
    assert "raaml convention" in rendered


def test_missing_expected_icon_is_a_finding(tmp_path):
    """A vendor package that lost an expected icon must be reported."""
    symbols = _copy_symbols(tmp_path)
    circle = _svg('<circle cx="48" cy="48" r="41" fill="none" stroke="#000000" stroke-width="3"/>')
    vendor = _write_vendor(tmp_path, {"BasicEvent": circle})
    report = check(symbols, vendor)
    assert not report.ok
    assert any("carries no icon for kind" in finding.message for finding in report.findings)


# ---------------------------------------------------------------------------
# The check: the real library and the real vendor files
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not HAS_VENDOR, reason="the OMG reference files are not fetched")
def test_full_check_passes_on_the_real_library():
    report = check(SYMBOLS, VENDOR)
    assert report.ok, report.render()
    assert report.stats["icons"] == 14
    assert report.stats["geometry_kinds"] == 14
    assert report.stats["orphans"] == 0
    assert any("MAJORITY_VOTE" in note for note in report.notes)


@pytest.mark.skipif(not HAS_VENDOR, reason="the OMG reference files are not fetched")
def test_tampered_symbol_fails_the_geometry_layer(tmp_path):
    symbols = _copy_symbols(tmp_path)
    path = symbols / "fta" / "basic-event.svg"
    path.write_text(path.read_text().replace('r="41"', 'r="38"'))
    report = check(symbols, VENDOR)
    assert not report.ok
    assert any("BasicEvent" in finding.location for finding in report.findings)


@pytest.mark.skipif(not HAS_VENDOR, reason="the OMG reference files are not fetched")
def test_open_polyline_replaces_closed_triangle_fails(tmp_path):
    """The reviewer repro: an open triangle in place of a closed one is a defect."""
    symbols = _copy_symbols(tmp_path)
    path = symbols / "fta" / "not-gate.svg"
    path.write_text(
        path.read_text().replace(
            '<polygon points="48,48 14.2,4.5 81.8,4.5"',
            '<polyline points="48,48 14.2,4.5 81.8,4.5"',
        )
    )
    report = check(symbols, VENDOR)
    assert not report.ok
    assert any("NOT" in finding.location for finding in report.findings)


@pytest.mark.skipif(not HAS_VENDOR, reason="the OMG reference files are not fetched")
def test_extra_polyline_behind_the_expected_difference_fails(tmp_path):
    """A second polyline in the MAJORITY_VOTE symbol must not hide behind the filter."""
    symbols = _copy_symbols(tmp_path)
    path = symbols / "fta" / "majority-vote-gate.svg"
    path.write_text(
        path.read_text().replace(
            "</svg>",
            '  <polyline points="10,10 20,20" fill="none" '
            'stroke="#000000" stroke-width="3"/>\n</svg>',
        )
    )
    report = check(symbols, VENDOR)
    assert not report.ok
    assert any("expected difference" in finding.message for finding in report.findings)


@pytest.mark.skipif(not HAS_VENDOR, reason="the OMG reference files are not fetched")
def test_main_returns_zero_and_renders_on_pass():
    code = main([])
    assert code == 0


@pytest.mark.skipif(not HAS_VENDOR, reason="the OMG reference files are not fetched")
def test_main_returns_one_on_findings(tmp_path, capsys):
    symbols = _copy_symbols(tmp_path)
    (symbols / "fta" / "basic-event.svg").unlink()
    code = main(["--symbols", str(symbols)])
    assert code == 1
    assert "SYMBOL-CHECK: FAIL" in capsys.readouterr().out


def test_main_returns_two_on_malformed_symbols(tmp_path, capsys):
    code = main(["--symbols", str(tmp_path / "missing")])
    assert code == 2
    assert "SYMBOL-CHECK: FAIL" in capsys.readouterr().err
