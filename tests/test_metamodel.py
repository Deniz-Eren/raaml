# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Tests for the raaml.metamodel XMI parser.

The tests build a synthetic XMI package so they do not depend on the
fetched OMG reference files. One test runs against the real vendor files
when they are present and skips when they are not.
"""

import json
from pathlib import Path

import pytest

from raaml.metamodel import (
    DEFAULT_FILES,
    MissingReferenceError,
    build_index,
    missing_files,
    write_index,
)

SYNTHETIC_XMI = """<?xml version="1.0" encoding="UTF-8"?>
<xmi:XMI
    xmlns:xmi="http://www.omg.org/spec/XMI/20131001"
    xmlns:mofext="http://www.omg.org/spec/MOF/20131001"
    xmlns:uml="http://www.omg.org/spec/UML/20161101"
    xmlns:raaml="https://www.omg.org/spec/RAAML/20240219/Core">
    <uml:Profile xmi:type="uml:Profile" xmi:id="prof1" name="Synthetic Profile"
                 URI="https://example.org/synthetic">
        <packagedElement xmi:type="uml:Stereotype" xmi:id="stereo1" name="Hazard"
                         isAbstract="true">
            <ownedComment xmi:type="uml:Comment" xmi:id="cmt1"
                          body="A hazard document comment.">
                <annotatedElement xmi:idref="stereo1"/>
            </ownedComment>
            <ownedRule xmi:type="uml:Constraint" xmi:id="con1" name="HazardIsSituation">
                <constrainedElement xmi:idref="stereo1"/>
                <specification xmi:type="uml:OpaqueExpression" xmi:id="spec1">
                    <body>self.base_Class.oclIsKindOf(Situation)</body>
                    <language>OCL2.0</language>
                </specification>
            </ownedRule>
            <ownedAttribute xmi:type="uml:Property" xmi:id="prop1" name="base_Element"
                            visibility="private" association="assoc1">
                <type href="http://www.omg.org/spec/UML/20161101/UML.xmi#Element"/>
            </ownedAttribute>
        </packagedElement>
        <packagedElement xmi:type="uml:Extension" xmi:id="ext1" name="HazardExtension">
            <memberEnd xmi:idref="prop1"/>
            <ownedEnd xmi:type="uml:ExtensionEnd" xmi:id="prop2" name="extension_Hazard"
                      type="stereo1" aggregation="composite"/>
        </packagedElement>
        <packagedElement xmi:type="uml:Association" xmi:id="assoc1" name="HazardAssoc">
            <memberEnd xmi:idref="prop1"/>
            <ownedEnd xmi:type="uml:Property" xmi:id="prop3" name="hazardEnd"
                      type="stereo1"/>
        </packagedElement>
    </uml:Profile>
    <uml:Package xmi:type="uml:Package" xmi:id="pkg1" name="Synthetic">
        <packagedElement xmi:type="uml:Class" xmi:id="cls1" name="FaultTree">
            <ownedAttribute xmi:type="uml:Property" xmi:id="prop4" name="topEvent"
                            type="cls2" visibility="public">
                <lowerValue xmi:type="uml:LiteralInteger" xmi:id="lv1" value="1"/>
                <upperValue xmi:type="uml:LiteralUnlimitedNatural" xmi:id="uv1"
                            value="*"/>
            </ownedAttribute>
            <generalization xmi:type="uml:Generalization" xmi:id="gen1">
                <general href="http://www.omg.org/spec/UML/20161101/UML.xmi#Class"/>
            </generalization>
        </packagedElement>
        <packagedElement xmi:type="uml:Class" xmi:id="cls2" name="TopEvent"/>
        <packagedElement xmi:type="uml:Enumeration" xmi:id="enum1"
                         name="HouseEventProbability">
            <ownedLiteral xmi:type="uml:EnumerationLiteral" xmi:id="lit1"
                          name="OCCURS"/>
            <ownedLiteral xmi:type="uml:EnumerationLiteral" xmi:id="lit2"
                          name="NOT_OCCUR">
                <specification xmi:type="uml:LiteralInteger" xmi:id="sv1" value="1"/>
            </ownedLiteral>
        </packagedElement>
        <packagedElement xmi:type="uml:Class" xmi:id="cls3" name="Unattached"/>
    </uml:Package>
    <raaml:Hazard base_Class="cls1"/>
    <mofext:Tag xmi:id="tag1" name="namespace" value="synthetic" element="pkg1"/>
</xmi:XMI>
"""

UNRESOLVED_XMI = """<?xml version="1.0" encoding="UTF-8"?>
<xmi:XMI xmlns:xmi="http://www.omg.org/spec/XMI/20131001"
         xmlns:uml="http://www.omg.org/spec/UML/20161101">
    <uml:Package xmi:type="uml:Package" xmi:id="p" name="P">
        <packagedElement xmi:type="uml:Class" xmi:id="c" name="C">
            <ownedAttribute xmi:type="uml:Property" xmi:id="a" name="attr"
                            type="external"/>
        </packagedElement>
    </uml:Package>
</xmi:XMI>
"""


@pytest.fixture(name="vendor")
def vendor_fixture(tmp_path: Path) -> Path:
    vendor = tmp_path / "vendor"
    vendor.mkdir()
    (vendor / "Synthetic.xmi").write_text(SYNTHETIC_XMI, encoding="utf-8")
    (vendor / "External.xmi").write_text(UNRESOLVED_XMI, encoding="utf-8")
    return vendor


def test_build_index_extracts_classes_and_attributes(vendor: Path) -> None:
    index = build_index(vendor, files=("Synthetic.xmi", "External.xmi"))
    names = {c["name"]: c for c in index["classes"]}
    assert set(names) == {"FaultTree", "TopEvent", "Unattached", "C"}
    fault_tree = names["FaultTree"]
    assert fault_tree["abstract"] is False
    assert fault_tree["package"] == ["Synthetic"]
    top = fault_tree["attributes"][0]
    assert top["name"] == "topEvent"
    assert top["type"] == {
        "id": "cls2",
        "name": "TopEvent",
        "kind": "uml:Class",
        "file": "Synthetic.xmi",
        "resolved": True,
    }
    assert top["multiplicity"] == {"lower": 1, "upper": "*"}
    unresolved_attr = names["C"]["attributes"][0]
    assert unresolved_attr["type"] == {"id": "external", "resolved": False}


def test_build_index_extracts_generalizations(vendor: Path) -> None:
    index = build_index(vendor, files=("Synthetic.xmi",))
    fault_tree = next(c for c in index["classes"] if c["name"] == "FaultTree")
    gens = fault_tree["generalizations"]
    assert len(gens) == 1
    assert gens[0] == {
        "href": "http://www.omg.org/spec/UML/20161101/UML.xmi#Class",
        "resolved": False,
    }


def test_build_index_extracts_enumerations(vendor: Path) -> None:
    index = build_index(vendor, files=("Synthetic.xmi",))
    enum = next(e for e in index["enumerations"] if e["name"] == "HouseEventProbability")
    literals = {lit["name"]: lit for lit in enum["literals"]}
    assert literals["OCCURS"]["specification_value"] is None
    assert literals["NOT_OCCUR"]["specification_value"] == 1.0


def test_build_index_extracts_stereotypes_and_extensions(vendor: Path) -> None:
    index = build_index(vendor, files=("Synthetic.xmi",))
    assert len(index["stereotypes"]) == 1
    hazard = index["stereotypes"][0]
    assert hazard["name"] == "Hazard"
    assert hazard["abstract"] is True
    assert hazard["documentation"] == "A hazard document comment."
    assert [p["name"] for p in hazard["properties"]] == ["base_Element"]
    assert hazard["extension_bases"] == [
        {
            "id": "prop1",
            "name": "base_Element",
            "type": {
                "href": "http://www.omg.org/spec/UML/20161101/UML.xmi#Element",
                "resolved": False,
            },
        }
    ]
    assert len(index["extensions"]) == 1
    ext = index["extensions"][0]
    assert ext["base_member"] == "prop1"
    assert ext["base_property"]["name"] == "base_Element"
    assert ext["stereotype"]["name"] == "Hazard"


def test_build_index_extracts_associations(vendor: Path) -> None:
    index = build_index(vendor, files=("Synthetic.xmi",))
    assert len(index["associations"]) == 1
    assoc = index["associations"][0]
    assert assoc["name"] == "HazardAssoc"
    assert assoc["members"] == [
        {
            "id": "prop1",
            "name": "base_Element",
            "kind": "uml:Property",
            "file": "Synthetic.xmi",
            "resolved": True,
        }
    ]
    assert [e["name"] for e in assoc["owned_ends"]] == ["hazardEnd"]


def test_build_index_extracts_constraints(vendor: Path) -> None:
    index = build_index(vendor, files=("Synthetic.xmi",))
    assert len(index["constraints"]) == 1
    con = index["constraints"][0]
    assert con["name"] == "HazardIsSituation"
    assert con["language"] == "OCL2.0"
    assert "oclIsKindOf(Situation)" in con["body"]
    assert con["constrained_element"]["name"] == "Hazard"


def test_build_index_collects_unattached_comments(vendor: Path) -> None:
    index = build_index(vendor, files=("Synthetic.xmi",))
    assert index["comments"] == []  # the only comment attaches to the stereotype


def test_build_index_counts_unresolved_references(vendor: Path) -> None:
    index = build_index(vendor, files=("Synthetic.xmi", "External.xmi"))
    # Unresolved: the UML type href of base_Element (recorded in the
    # stereotype property, the extension base property, and the extension
    # base attachment: 3), the generalization href into UML, and the
    # external property type in External.xmi. Expected: 5.
    assert index["stats"]["unresolved_references"] == 5
    assert index["stats"]["totals"]["classes"] == 4
    assert index["stats"]["totals"]["stereotypes"] == 1


def test_build_index_records_source_checksums(vendor: Path) -> None:
    index = build_index(vendor, files=("Synthetic.xmi",))
    assert "Synthetic.xmi" in index["meta"]["source_files"]
    assert len(index["meta"]["source_files"]["Synthetic.xmi"]) == 64


def test_build_index_raises_when_files_are_missing(vendor: Path) -> None:
    with pytest.raises(MissingReferenceError) as excinfo:
        build_index(vendor, files=DEFAULT_FILES)
    assert set(excinfo.value.missing) == set(DEFAULT_FILES)


def test_missing_files_reports_absent_names(vendor: Path) -> None:
    assert missing_files(vendor, files=("Synthetic.xmi", "Nope.xmi")) == ["Nope.xmi"]


def test_write_index_round_trips(vendor: Path, tmp_path: Path) -> None:
    index = build_index(vendor, files=("Synthetic.xmi",))
    output = tmp_path / "index.json"
    write_index(index, output)
    loaded = json.loads(output.read_text(encoding="utf-8"))
    assert loaded["stats"]["totals"]["classes"] == index["stats"]["totals"]["classes"]


@pytest.mark.skipif(
    not all((Path("vendor/omg-raaml") / f).is_file() for f in DEFAULT_FILES),
    reason="OMG RAAML reference files are not fetched; run scripts/fetch-omg-specs.sh",
)
def test_build_index_over_real_vendor_files() -> None:
    index = build_index(Path("vendor/omg-raaml"))
    totals = index["stats"]["totals"]
    assert totals["classes"] > 50
    assert totals["stereotypes"] > 10
    assert totals["constraints"] > 10
    assert index["stats"]["duplicate_ids"] == 0
