# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Tests for the raaml.conformance checker.

The tests build synthetic schemas and a synthetic metamodel index so they
do not depend on the fetched OMG reference files. One test runs the full
proof against the real schemas, the real mapping, and the real vendor
files when they are present, and skips when they are not.
"""

from pathlib import Path

import pytest

from raaml import conformance, metamodel
from raaml.conformance import MappingError, check, collect_fields, load_mapping, resolve_target

VENDOR = Path("vendor/omg-raaml")

SCHEMAS = {
    "gadget-1.0.schema.json": {
        "type": "object",
        "additionalProperties": False,
        "required": ["format", "widget"],
        "properties": {
            "format": {"const": "gadget-1.0"},
            "widget": {
                "type": "object",
                "properties": {
                    "kind": {"enum": ["Gadget", "Sprocket"]},
                    "source": {"type": "string"},
                    "label": {"type": "string"},
                    "grade": {"enum": ["A", "B"]},
                },
            },
            "widgets": {
                "type": "object",
                "additionalProperties": {"$ref": "#/$defs/widget"},
            },
            "links": {
                "type": "array",
                "items": {"anyOf": [{"type": "string"}, {"$ref": "#/$defs/node"}]},
            },
            "cycle": {"$ref": "#/$defs/cycleNode"},
        },
        "$defs": {
            "widget": {"type": "object", "properties": {"name": {"type": "string"}}},
            "node": {"type": "object", "properties": {"target": {"type": "string"}}},
            "cycleNode": {
                "type": "object",
                "properties": {"next": {"$ref": "#/$defs/cycleNode"}},
            },
        },
    },
    "gadget-common-1.0.schema.json": {
        "type": "object",
        "properties": {
            "ext": {"$ref": "gadget-1.0.schema.json#/$defs/widget"},
        },
    },
}


def synthetic_index() -> dict:
    """A small metamodel index with the shapes the checker resolves."""
    return {
        "classes": [
            {
                "name": "Widget",
                "file": "GadgetLib.xmi",
                "attributes": [
                    {"name": "source Thing", "association": {"name": "link"}},
                    {"name": "size"},
                ],
                "generalizations": [],
            },
            {
                "name": "Gadget",
                "file": "GadgetLib.xmi",
                "attributes": [],
                "generalizations": [{"name": "Widget", "resolved": True}],
            },
            {
                "name": "Sprocket",
                "file": "GadgetLib.xmi",
                "attributes": [],
                "generalizations": [{"name": "Widget", "resolved": True}],
            },
            {"name": "Thing", "file": "GadgetLib.xmi", "attributes": [], "generalizations": []},
            {"name": "Base", "file": "GadgetLib.xmi", "attributes": [], "generalizations": []},
            {
                "name": "Leaf",
                "file": "GadgetLib.xmi",
                "attributes": [],
                "generalizations": [{"name": "Base", "resolved": True}],
            },
        ],
        "stereotypes": [
            {
                "name": "Marker",
                "file": "Gadget.xmi",
                "properties": [{"name": "tag"}, {"name": "base_Class"}],
            },
        ],
        "associations": [{"name": "link", "file": "GadgetLib.xmi"}],
        "enumerations": [
            {
                "name": "WidgetGrade",
                "file": "GadgetLib.xmi",
                "literals": [{"name": "A"}, {"name": "B"}],
            },
            {
                "name": "OtherGrade",
                "file": "GadgetLib.xmi",
                "literals": [{"name": "X"}],
            },
        ],
    }


def synthetic_mapping() -> dict:
    """A complete mapping for the synthetic schemas; covers every element."""
    return {
        "version": 1,
        "schemas": {
            "gadget-1.0": {
                "doc": "docs/formats/gadget.md",
                "fields": {
                    "format": {"document_identification": True},
                    "widget": {"maps_to": [{"class": "Widget"}]},
                    "widget.kind": {
                        "maps_to": [{"class": "Gadget"}, {"class": "Sprocket"}],
                        "values": ["Gadget", "Sprocket"],
                    },
                    "widget.source": {"maps_to": [{"attribute": "Widget.source"}]},
                    "widget.label": {"maps_to": [{"named-element": "documentation"}]},
                    "widget.grade": {
                        "maps_to": [{"enumeration": "WidgetGrade"}],
                        "values_enumeration": "WidgetGrade",
                    },
                    "widgets.*": {"maps_to": [{"class": "Widget"}]},
                    "widgets.*.name": {"maps_to": [{"named-element": "name"}]},
                    "links": {"maps_to": [{"association": "link"}]},
                    "links[]": {"maps_to": [{"class": "Sprocket"}]},
                    "links[].target": {"maps_to": [{"attribute": "Widget.size"}]},
                    "cycle": {"maps_to": [{"class": "Widget"}]},
                    "cycle.next": {"maps_to": [{"class": "Widget"}]},
                },
            },
            "gadget-common-1.0": {
                "doc": "docs/formats/gadget-common.md",
                "fields": {
                    "ext": {"maps_to": [{"class": "Widget"}]},
                    "ext.name": {"maps_to": [{"named-element": "name"}]},
                },
            },
        },
        "excluded": [
            {"class": "Thing", "reason": "test: no field"},
            {"stereotype": "Marker", "reason": "test: no field"},
            {"class": "Base", "reason": "test: no field"},
            {"class": "Leaf", "reason": "test: no field"},
            {"enumeration": "OtherGrade", "reason": "test: no field"},
        ],
    }


# ---------------------------------------------------------------------------
# Field extraction
# ---------------------------------------------------------------------------


def test_collect_fields_walks_objects_maps_and_arrays() -> None:
    fields = collect_fields(SCHEMAS["gadget-1.0.schema.json"], "gadget-1.0.schema.json", SCHEMAS)
    assert set(fields) == {
        "format",
        "widget",
        "widget.kind",
        "widget.source",
        "widget.label",
        "widget.grade",
        "widgets.*",
        "widgets.*.name",
        "links",
        "links[]",
        "links[].target",
        "cycle",
        "cycle.next",
    }
    # Map containers are not fields; their entries are addressed through .*
    assert "widgets" not in fields
    # The string item branch of links contributes nothing; only the object
    # branch is emitted, as links[] and its properties.
    # The cycle field is recorded once as a leaf; recursion stops there.
    assert fields["cycle.next"].schema == {}


def test_collect_fields_resolves_external_refs_and_enums() -> None:
    fields = collect_fields(
        SCHEMAS["gadget-common-1.0.schema.json"], "gadget-common-1.0.schema.json", SCHEMAS
    )
    assert set(fields) == {"ext", "ext.name"}
    gadget = collect_fields(SCHEMAS["gadget-1.0.schema.json"], "gadget-1.0.schema.json", SCHEMAS)
    assert gadget["widget.kind"].enums == frozenset({"Gadget", "Sprocket"})
    assert gadget["widget.grade"].enums == frozenset({"A", "B"})


# ---------------------------------------------------------------------------
# Mapping document validation
# ---------------------------------------------------------------------------


def test_load_mapping_rejects_unknown_top_level_key(tmp_path: Path) -> None:
    path = tmp_path / "mapping.yaml"
    path.write_text("version: 1\nschemas: {}\njunk: true\n", encoding="utf-8")
    with pytest.raises(MappingError, match="unknown top-level key"):
        load_mapping(path)


def test_load_mapping_rejects_unknown_field_key(tmp_path: Path) -> None:
    path = tmp_path / "mapping.yaml"
    path.write_text(
        "version: 1\nschemas:\n  s-1.0:\n    fields:\n      a:\n"
        "        maps_to: [{class: X}]\n        junk: 1\n",
        encoding="utf-8",
    )
    with pytest.raises(MappingError, match="unknown field key"):
        load_mapping(path)


def test_load_mapping_rejects_multi_kind_target(tmp_path: Path) -> None:
    path = tmp_path / "mapping.yaml"
    path.write_text(
        "version: 1\nschemas:\n  s-1.0:\n    fields:\n      a:\n"
        "        maps_to: [{class: X, stereotype: Y}]\n",
        encoding="utf-8",
    )
    with pytest.raises(MappingError, match="exactly one"):
        load_mapping(path)


def test_load_mapping_rejects_exclusion_without_reason(tmp_path: Path) -> None:
    path = tmp_path / "mapping.yaml"
    path.write_text("version: 1\nschemas: {}\nexcluded:\n  - {class: X}\n", encoding="utf-8")
    with pytest.raises(MappingError, match="reason"):
        load_mapping(path)


def test_package_mapping_loads() -> None:
    mapping = load_mapping()
    assert set(mapping["schemas"]) == {"fta-1.0", "fmea-1.0", "raaml-common-1.0"}
    assert mapping["excluded"]


# ---------------------------------------------------------------------------
# Target resolution
# ---------------------------------------------------------------------------


def test_resolve_target_normalizes_association_end_names() -> None:
    index = synthetic_index()
    keys, findings = resolve_target({"attribute": "Widget.source"}, index, "test")
    assert not findings
    assert keys == ["attr:Widget.source Thing", "class:Widget", "assoc:link"]


def test_resolve_target_reports_unknown_elements() -> None:
    index = synthetic_index()
    _, findings = resolve_target({"attribute": "Widget.missing"}, index, "test")
    assert findings and "not found" in findings[0]
    _, findings = resolve_target({"class": "Nope"}, index, "test")
    assert findings and "class 'Nope' not found" in findings[0]
    _, findings = resolve_target({"class": "Widget", "file": "Wrong.xmi"}, index, "test")
    assert findings and "not found in Wrong.xmi" in findings[0]
    _, findings = resolve_target({"association": "nope"}, index, "test")
    assert findings and "association 'nope' not found" in findings[0]
    _, findings = resolve_target(
        {"extension-property": {"stereotype": "Marker", "name": "nope"}}, index, "test"
    )
    assert findings and "extension property 'nope' not found" in findings[0]
    _, findings = resolve_target({"enumeration": "Nope"}, index, "test")
    assert findings and "enumeration 'Nope' not found" in findings[0]


def test_resolve_target_named_element_is_external() -> None:
    keys, findings = resolve_target({"named-element": "name"}, synthetic_index(), "test")
    assert keys == ["external"]
    assert not findings


def test_resolve_target_rejects_unknown_named_element_values() -> None:
    _, findings = resolve_target({"named-element": "documentation2"}, synthetic_index(), "test")
    assert findings and "unknown named-element" in findings[0]


def test_association_and_enumeration_targets_honor_the_file_constraint() -> None:
    index = synthetic_index()
    keys, findings = resolve_target({"association": "link", "file": "GadgetLib.xmi"}, index, "test")
    assert not findings and keys == ["assoc:link"]
    _, findings = resolve_target({"association": "link", "file": "Wrong.xmi"}, index, "test")
    assert findings and "not found in Wrong.xmi" in findings[0]
    keys, findings = resolve_target(
        {"enumeration": "WidgetGrade", "file": "GadgetLib.xmi"}, index, "test"
    )
    assert not findings and keys[0] == "enum:WidgetGrade"
    _, findings = resolve_target({"enumeration": "WidgetGrade", "file": "Wrong.xmi"}, index, "test")
    assert findings and "not found in Wrong.xmi" in findings[0]


def test_ambiguous_element_names_are_reported() -> None:
    index = synthetic_index()
    index["classes"].append(
        {"name": "Widget", "file": "OtherLib.xmi", "attributes": [], "generalizations": []}
    )
    _, findings = resolve_target({"class": "Widget"}, index, "test")
    assert findings and "ambiguous" in findings[0]
    keys, findings = resolve_target({"class": "Widget", "file": "GadgetLib.xmi"}, index, "test")
    assert not findings and keys == ["class:Widget"]
    index["associations"].append({"name": "link", "file": "OtherLib.xmi"})
    _, findings = resolve_target({"association": "link"}, index, "test")
    assert findings and "ambiguous" in findings[0]
    keys, findings = resolve_target({"association": "link", "file": "GadgetLib.xmi"}, index, "test")
    assert not findings and keys == ["assoc:link"]
    index["enumerations"].append(
        {"name": "WidgetGrade", "file": "OtherLib.xmi", "literals": [{"name": "C"}]}
    )
    _, findings = resolve_target({"enumeration": "WidgetGrade"}, index, "test")
    assert findings and "ambiguous" in findings[0]
    keys, findings = resolve_target(
        {"enumeration": "WidgetGrade", "file": "GadgetLib.xmi"}, index, "test"
    )
    assert not findings and keys[0] == "enum:WidgetGrade"


def test_ambiguous_attribute_exclusion_is_reported() -> None:
    index = synthetic_index()
    index["classes"][0]["attributes"].append({"name": "size Extra", "association": None})
    mapping = synthetic_mapping()
    mapping["excluded"].append({"attribute": "Widget.size", "reason": "test: ambiguous"})
    report = check(mapping, SCHEMAS, index)
    # Assert the exclusion-specific finding: the links[].target mapping of
    # the synthetic mapping emits a generic "matches 2 attributes" finding
    # of its own, which must not satisfy this assertion.
    assert any(
        "exclusion attribute 'Widget.size' matches 2 attributes" in item for item in report.broken
    )


# ---------------------------------------------------------------------------
# The check
# ---------------------------------------------------------------------------


def test_synthetic_check_passes() -> None:
    report = check(synthetic_mapping(), SCHEMAS, synthetic_index())
    assert report.ok, report.render()
    assert report.stats["mapped"] == 15
    assert report.stats["external"] == 3


def test_unmapped_field_is_reported() -> None:
    mapping = synthetic_mapping()
    del mapping["schemas"]["gadget-1.0"]["fields"]["widget.source"]
    report = check(mapping, SCHEMAS, synthetic_index())
    assert not report.ok
    assert "gadget-1.0: widget.source" in report.unmapped


def test_stale_mapping_entry_is_reported() -> None:
    mapping = synthetic_mapping()
    mapping["schemas"]["gadget-1.0"]["fields"]["widget.nonexistent"] = {
        "maps_to": [{"class": "Widget"}]
    }
    report = check(mapping, SCHEMAS, synthetic_index())
    assert not report.ok
    assert any("field path the schema does not define" in item for item in report.broken)


def test_unknown_mapping_section_is_reported() -> None:
    mapping = synthetic_mapping()
    mapping["schemas"]["nope-1.0"] = {"fields": {}}
    report = check(mapping, SCHEMAS, synthetic_index())
    assert not report.ok
    assert any("has no schema file" in item for item in report.broken)


def test_broken_targets_are_reported() -> None:
    mapping = synthetic_mapping()
    fields = mapping["schemas"]["gadget-1.0"]["fields"]
    fields["widget.source"] = {"maps_to": [{"attribute": "Widget.missing"}]}
    fields["widget.grade"] = {"maps_to": [{"enumeration": "Nope"}]}
    report = check(mapping, SCHEMAS, synthetic_index())
    assert not report.ok
    assert any("attribute 'Widget.missing' not found" in item for item in report.broken)
    assert any("enumeration 'Nope' not found" in item for item in report.broken)


def test_uncovered_elements_are_reported() -> None:
    mapping = synthetic_mapping()
    mapping["excluded"] = [item for item in mapping["excluded"] if item.get("class") != "Thing"]
    report = check(mapping, SCHEMAS, synthetic_index())
    assert not report.ok
    assert "class:Thing" in report.uncovered


def test_inheritance_covers_ancestor_classes() -> None:
    schemas = {
        "min-1.0.schema.json": {
            "type": "object",
            "properties": {"leaf": {"type": "object", "properties": {"kind": {"enum": ["Leaf"]}}}},
        }
    }
    mapping = {
        "version": 1,
        "schemas": {
            "min-1.0": {
                "doc": "docs/formats/min.md",
                "fields": {"leaf.kind": {"maps_to": [{"class": "Leaf"}], "values": ["Leaf"]}},
            }
        },
        "excluded": [],
    }
    report = check(mapping, schemas, synthetic_index())
    # Leaf is mapped; Base is its ancestor and covered through inheritance.
    assert "class:Base" not in report.uncovered
    # The ancestor exclusion does not create a contradiction; only direct
    # mapping claims do.
    assert not any("class:Base" in item for item in report.contradictions)


def test_contradiction_between_mapping_and_exclusion_is_reported() -> None:
    mapping = synthetic_mapping()
    mapping["excluded"].append({"class": "Widget", "reason": "test: contradiction"})
    report = check(mapping, SCHEMAS, synthetic_index())
    assert not report.ok
    assert "class:Widget: both mapped and excluded" in report.contradictions


def test_value_mismatch_against_targets_and_enum_is_reported() -> None:
    mapping = synthetic_mapping()
    mapping["schemas"]["gadget-1.0"]["fields"]["widget.kind"]["values"] = ["Gadget"]
    report = check(mapping, SCHEMAS, synthetic_index())
    assert not report.ok
    assert any("do not match the class/stereotype targets" in item for item in report.mismatches)

    mapping = synthetic_mapping()
    mapping["schemas"]["gadget-1.0"]["fields"]["widget.grade"]["values_enumeration"] = "OtherGrade"
    report = check(mapping, SCHEMAS, synthetic_index())
    assert not report.ok
    assert any(
        "differs from enumeration 'OtherGrade' literals" in item for item in report.mismatches
    )


def test_values_enumeration_unknown_is_broken() -> None:
    mapping = synthetic_mapping()
    mapping["schemas"]["gadget-1.0"]["fields"]["widget.grade"]["values_enumeration"] = "Nope"
    report = check(mapping, SCHEMAS, synthetic_index())
    assert not report.ok
    assert any("values_enumeration 'Nope' not found" in item for item in report.broken)


def test_main_returns_two_without_vendor_files(tmp_path: Path) -> None:
    assert conformance.main(["--vendor-dir", str(tmp_path)]) == 2


@pytest.mark.skipif(
    not all((VENDOR / f).is_file() for f in metamodel.DEFAULT_FILES),
    reason="OMG RAAML reference files are not fetched; run scripts/fetch-omg-specs.sh",
)
def test_real_schemas_conform_to_real_metamodel() -> None:
    """The proof: the package schemas and mapping conform to the real index."""
    schemas = conformance.load_schemas()
    mapping = load_mapping()
    index = metamodel.build_index(VENDOR)
    report = check(mapping, schemas, index)
    assert report.ok, report.render()
