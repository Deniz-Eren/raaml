# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Tests for the raaml.validator instance validator.

The tests write analysis YAML files into tmp_path and validate them, so
they do not depend on the fetched OMG reference files. The tests that
run the metamodel kind check use a synthetic index, and one test runs
the check against the real index when the vendor files are present and
skips when they are not.
"""

from pathlib import Path

import pytest

from raaml import metamodel, validator
from raaml.validator import SchemaSuite, validate_file, validate_paths

VENDOR = Path("vendor/omg-raaml")

# The normative example of docs/formats/fta-yaml.md.
FTA_EXAMPLE = """\
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
format: fta-1.0
tree:
  name: fuel-supply-failure
  description: Loss of fuel supply to the engine during flight
  transferOut: false
  topEvent: engine-flameout
events:
  engine-flameout:
    kind: TopEvent
    description: The engine stops producing thrust
  low-fuel-pressure:
    kind: IntermediateEvent
    description: The fuel pressure at the engine inlet is too low
  pump-cavitation:
    kind: BasicEvent
    description: The fuel pump ingests vapour and loses prime
    probability: 0.002
  filter-blockage:
    kind: BasicEvent
    description: The fuel filter is blocked by contamination
    probability: 0.005
  standby-pump-off:
    kind: HouseEvent
    description: The operator leaves the standby pump off
    probability: OCCURS
gates:
  pressure-drop:
    kind: OR
    description: Either failure source starves the engine
    inputs: [pump-cavitation, filter-blockage]
    output: low-fuel-pressure
  flameout:
    kind: AND
    description: Low pressure plus the standby pump off starves the engine
    inputs: [low-fuel-pressure, standby-pump-off]
    output: engine-flameout
"""

# The normative example of docs/formats/fmea-yaml.md.
FMEA_EXAMPLE = """\
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
format: fmea-1.0
item:
  name: fuel-pump
  description: The engine fuel pump that delivers fuel at the required pressure
  id: FP-001
failureMode:
  kind: LossOfFunction
  description: The pump delivers no fuel
  detectability: 6
  premitigationDetectabilities: [8]
causes:
  seal-wear:
    description: The pump seal wears out and leaks
    occurrence: 0.002
    premitigationOccurrences: [0.004]
effects:
  engine-flameout:
    description: The engine stops producing thrust; Loss of thrust in flight
    severity: 9
    premitigationSeverities: [9]
rpn:
  RPN: 0.108
  previousRPNValues: [0.288]
"""

# The normative example of docs/formats/shared-yaml.md.
SITUATIONS_EXAMPLE = """\
situations:
  seal-wear-fault:
    kind: Fault
    id: FLT-001
    description: The pump seal wears beyond the tolerance
    relevantTo: [fuel-pump]
  leakage-error:
    kind: Error
    description: The measured flow diverges from the demanded flow
    causes: [seal-wear-fault]
  fuel-starvation-hazard:
    kind: Hazard
    id: HAZ-001
    description: The engine runs lean and may flame out in flight
    causes: [leakage-error]
    relevantTo: [fuel-pump, fuel-lines]
    violates:
      - 'REQ-12: the fuel supply must remain within the envelope for the full flight'
    controllingMeasures:
      seal-inspection:
        kind: Prevention
        description: Inspect the seal at every maintenance interval
        affects: [occurrence]
      filter-redundancy:
        kind: Mitigation
        description: A redundant filter limits the contamination reaching the pump
        affects: [severity]
      flow-monitor:
        kind: Detection
        description: The flow monitor alarms on divergence
        affects: [detectability]
"""

MINIMAL_FTA = """\
format: fta-1.0
tree:
  name: minimal
  topEvent: top
events:
  top:
    kind: TopEvent
"""


def write(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def messages(result) -> list[str]:
    return [f"{finding.location}: {finding.message}" for finding in result.findings]


def make_transfer_tree(tmp_path: Path, name: str, transfer_out: bool = True) -> Path:
    flag = "true" if transfer_out else "false"
    return write(
        tmp_path,
        name,
        f"""\
format: fta-1.0
tree:
  name: {name[: -len(".yaml")]}
  transferOut: {flag}
  topEvent: sub-top
events:
  sub-top:
    kind: TopEvent
""",
    )


# ---------------------------------------------------------------------------
# The normative examples pass
# ---------------------------------------------------------------------------


def test_valid_fta_example_passes(tmp_path: Path) -> None:
    result = validate_file(write(tmp_path, "fuel.yaml", FTA_EXAMPLE))
    assert result.ok, messages(result)
    assert result.document_type == validator.FTA_FORMAT
    assert result.stats == {"event": 5, "gate": 2}


def test_valid_fmea_example_passes(tmp_path: Path) -> None:
    result = validate_file(write(tmp_path, "pump.yaml", FMEA_EXAMPLE))
    assert result.ok, messages(result)
    assert result.document_type == validator.FMEA_FORMAT
    assert result.stats == {"cause": 1, "effect": 1}


def test_valid_situations_example_passes(tmp_path: Path) -> None:
    result = validate_file(write(tmp_path, "situations.yaml", SITUATIONS_EXAMPLE))
    assert result.ok, messages(result)
    assert result.document_type == validator.SITUATIONS_FORMAT
    assert result.stats == {"situation": 3}


def test_minimal_single_event_tree_passes(tmp_path: Path) -> None:
    result = validate_file(write(tmp_path, "minimal.yaml", MINIMAL_FTA))
    assert result.ok, messages(result)


# ---------------------------------------------------------------------------
# Document dispatch and YAML loading
# ---------------------------------------------------------------------------


def test_unknown_format_is_reported(tmp_path: Path) -> None:
    text = MINIMAL_FTA.replace("format: fta-1.0", "format: fta-2.0")
    result = validate_file(write(tmp_path, "bad.yaml", text))
    assert not result.ok
    assert any("unknown format 'fta-2.0'" in message for message in messages(result))


def test_document_without_format_or_situations_is_reported(tmp_path: Path) -> None:
    result = validate_file(write(tmp_path, "junk.yaml", "foo: 1\n"))
    assert not result.ok
    assert any("not a recognized raaml document" in message for message in messages(result))


def test_non_mapping_root_is_reported(tmp_path: Path) -> None:
    result = validate_file(write(tmp_path, "list.yaml", "- 1\n- 2\n"))
    assert not result.ok
    assert any("root is not a mapping" in message for message in messages(result))


def test_malformed_yaml_is_reported(tmp_path: Path) -> None:
    result = validate_file(write(tmp_path, "broken.yaml", "format: [unclosed\n"))
    assert not result.ok
    assert any("YAML parse error" in message for message in messages(result))


def test_duplicate_top_level_key_is_reported(tmp_path: Path) -> None:
    text = MINIMAL_FTA + "\nformat: fta-1.0\n"
    result = validate_file(write(tmp_path, "dup.yaml", text))
    assert not result.ok
    assert any("duplicate key 'format'" in message for message in messages(result))


def test_duplicate_nested_key_is_reported(tmp_path: Path) -> None:
    text = MINIMAL_FTA.replace(
        "events:\n  top:\n    kind: TopEvent\n",
        "events:\n  top:\n    kind: TopEvent\n    kind: TopEvent\n",
    )
    result = validate_file(write(tmp_path, "dup.yaml", text))
    assert not result.ok
    assert any("duplicate key 'kind'" in message for message in messages(result))


def test_complex_mapping_key_is_reported(tmp_path: Path) -> None:
    # A YAML mapping may carry a complex key; the loader must report it
    # as a finding instead of crashing with a TypeError.
    text = """\
format: fta-1.0
? [complex, key]
: value
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
"""
    result = validate_file(write(tmp_path, "complex.yaml", text))
    assert not result.ok
    assert any("is not a scalar" in message for message in messages(result))


def test_invalid_utf8_file_is_a_finding(tmp_path: Path) -> None:
    # A file that is not valid UTF-8 must be reported as a finding,
    # not as an uncaught UnicodeDecodeError.
    path = tmp_path / "latin.yaml"
    path.write_bytes("format: fta-1.0\nname: caf\u00e9\n".encode("latin-1"))
    result = validate_file(path)
    assert not result.ok
    assert any("cannot read file" in message for message in messages(result))


def test_missing_input_file_is_a_finding(tmp_path: Path) -> None:
    result = validate_file(tmp_path / "nope.yaml")
    assert not result.ok
    assert any("cannot read file" in message for message in messages(result))


def test_schema_failure_hides_the_native_layer(tmp_path: Path) -> None:
    # A HouseEvent with a numeric probability fails the schema; the
    # dangling topEvent reference (a native rule) is not reported in the
    # same run, because the native layer assumes the schema shape.
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: nowhere
events:
  top:
    kind: TopEvent
  switch:
    kind: HouseEvent
    probability: 1.0
gates:
  g:
    kind: OR
    inputs: [switch]
    output: top
"""
    result = validate_file(write(tmp_path, "bad.yaml", text))
    assert not result.ok
    found = messages(result)
    assert any("OCCURS" in message for message in found)
    assert not any("names unknown event" in message for message in found)


# ---------------------------------------------------------------------------
# FTA well-formedness rules
# ---------------------------------------------------------------------------


def test_top_event_must_exist(tmp_path: Path) -> None:
    text = MINIMAL_FTA.replace("topEvent: top", "topEvent: ghost")
    result = validate_file(write(tmp_path, "t.yaml", text))
    assert not result.ok
    assert any(
        "tree.topEvent: names unknown event 'ghost'" in message for message in messages(result)
    )


def test_exactly_one_top_event_is_required(tmp_path: Path) -> None:
    two_tops = """\
format: fta-1.0
tree:
  name: t
  topEvent: top-a
events:
  top-a:
    kind: TopEvent
  top-b:
    kind: TopEvent
"""
    result = validate_file(write(tmp_path, "two.yaml", two_tops))
    assert not result.ok
    assert any("found 2" in message for message in messages(result))

    no_top = """\
format: fta-1.0
tree:
  name: t
  topEvent: leaf
events:
  leaf:
    kind: BasicEvent
"""
    result = validate_file(write(tmp_path, "none.yaml", no_top))
    assert not result.ok
    assert any("found 0" in message for message in messages(result))


def test_top_event_name_must_match_the_top_event(tmp_path: Path) -> None:
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: pressure
events:
  top:
    kind: TopEvent
  pressure:
    kind: IntermediateEvent
  pump:
    kind: BasicEvent
gates:
  g:
    kind: OR
    inputs: [pump]
    output: pressure
  h:
    kind: OR
    inputs: [pressure]
    output: top
"""
    result = validate_file(write(tmp_path, "mismatch.yaml", text))
    assert not result.ok
    assert any("does not name the TopEvent event 'top'" in message for message in messages(result))


def test_gate_input_and_output_must_resolve(tmp_path: Path) -> None:
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
  pump:
    kind: BasicEvent
gates:
  g:
    kind: OR
    inputs: [pump, ghost]
    output: nowhere
"""
    result = validate_file(write(tmp_path, "dangling.yaml", text))
    assert not result.ok
    found = messages(result)
    assert any("gates.g.inputs.1: names unknown event 'ghost'" in message for message in found)
    assert any("gates.g.output: names unknown event 'nowhere'" in message for message in found)


def test_top_event_cannot_be_an_input(tmp_path: Path) -> None:
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
  b:
    kind: BasicEvent
gates:
  g:
    kind: OR
    inputs: [top]
    output: b
"""
    result = validate_file(write(tmp_path, "cycle-input.yaml", text))
    assert not result.ok
    found = messages(result)
    assert any(
        "gates.g.inputs.0: the top event cannot be an input of a gate" in message
        for message in found
    )
    assert len(found) == 1


def test_leaf_events_need_no_producer(tmp_path: Path) -> None:
    # The interpretation of rule 7 (ADR-17): the normative example of
    # fta-yaml.md keeps basic and house events that no gate produces, so
    # the rule states uniqueness of the producer, not its existence.
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
  b:
    kind: BasicEvent
    probability: 0.1
gates:
  g:
    kind: OR
    inputs: [b]
    output: top
"""
    result = validate_file(write(tmp_path, "leaf.yaml", text))
    assert result.ok, messages(result)


def test_event_with_two_producers_is_reported(tmp_path: Path) -> None:
    make_transfer_tree(tmp_path, "ext.yaml")
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
  x:
    kind: BasicEvent
  y:
    kind: BasicEvent
  b:
    kind: IntermediateEvent
gates:
  gx:
    kind: OR
    inputs:
      - tree: ext.yaml
    output: x
  gy:
    kind: OR
    inputs:
      - tree: ext.yaml
    output: y
  gb1:
    kind: OR
    inputs: [x]
    output: b
  gb2:
    kind: AND
    inputs: [y]
    output: b
"""
    result = validate_file(write(tmp_path, "two-producers.yaml", text))
    assert not result.ok
    found = messages(result)
    assert any("events.b: is the output of 2 gates" in message for message in found)
    # Everything else in the document is well-formed.
    assert len(found) == 1


def test_condition_entries_must_resolve(tmp_path: Path) -> None:
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
  b:
    kind: BasicEvent
    probability: 0.1
gates:
  g:
    kind: INHIBIT
    inputs: [b]
    condition: [ghost]
    output: top
"""
    result = validate_file(write(tmp_path, "inhibit.yaml", text))
    assert not result.ok
    assert any(
        "gates.g.condition.0: names unknown event 'ghost'" in message
        for message in messages(result)
    )


def test_inhibit_gate_requires_an_input_event(tmp_path: Path) -> None:
    # Rule 9: an INHIBIT gate has exactly one input event. The schema
    # states the count; the event aspect (not a transfer node) is a
    # native rule.
    make_transfer_tree(tmp_path, "ext.yaml")
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
gates:
  g:
    kind: INHIBIT
    inputs:
      - tree: ext.yaml
    output: top
"""
    result = validate_file(write(tmp_path, "inhibit.yaml", text))
    assert not result.ok
    found = messages(result)
    assert any("an INHIBIT gate requires exactly one input event" in message for message in found)
    assert len(found) == 1


def test_in_file_cycle_is_reported(tmp_path: Path) -> None:
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
  a:
    kind: IntermediateEvent
  b:
    kind: IntermediateEvent
gates:
  g1:
    kind: OR
    inputs: [b]
    output: a
  g2:
    kind: OR
    inputs: [a]
    output: b
"""
    result = validate_file(write(tmp_path, "cycle.yaml", text))
    assert not result.ok
    found = messages(result)
    assert any("the event and gate graph has a cycle" in message for message in found)


# ---------------------------------------------------------------------------
# FTA transfer nodes
# ---------------------------------------------------------------------------


def test_transfer_node_missing_file(tmp_path: Path) -> None:
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
gates:
  g:
    kind: OR
    inputs:
      - tree: missing.yaml
    output: top
"""
    result = validate_file(write(tmp_path, "main.yaml", text))
    assert not result.ok
    assert any(
        "gates.g.inputs.0.tree: file not found: missing.yaml" in message
        for message in messages(result)
    )


def test_transfer_node_must_set_transfer_out(tmp_path: Path) -> None:
    make_transfer_tree(tmp_path, "ext.yaml", transfer_out=False)
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
gates:
  g:
    kind: OR
    inputs:
      - tree: ext.yaml
    output: top
"""
    result = validate_file(write(tmp_path, "main.yaml", text))
    assert not result.ok
    assert any(
        "TypeIsTransferOut: the referenced file must set tree.transferOut to true" in message
        for message in messages(result)
    )


def test_transfer_node_rejects_non_fta_reference(tmp_path: Path) -> None:
    write(tmp_path, "ext.yaml", FMEA_EXAMPLE)
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
gates:
  g:
    kind: OR
    inputs:
      - tree: ext.yaml
    output: top
"""
    result = validate_file(write(tmp_path, "main.yaml", text))
    assert not result.ok
    assert any(
        "the referenced file is not a fta-1.0 document" in message for message in messages(result)
    )


def test_valid_transfer_passes(tmp_path: Path) -> None:
    make_transfer_tree(tmp_path, "ext.yaml")
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
gates:
  g:
    kind: OR
    inputs:
      - tree: ext.yaml
    output: top
"""
    result = validate_file(write(tmp_path, "main.yaml", text))
    assert result.ok, messages(result)


def test_transfer_cycle_across_files_is_reported(tmp_path: Path) -> None:
    write(
        tmp_path,
        "b.yaml",
        """\
format: fta-1.0
tree:
  name: b
  transferOut: true
  topEvent: top-b
events:
  top-b:
    kind: TopEvent
gates:
  gb:
    kind: OR
    inputs:
      - tree: a.yaml
    output: top-b
""",
    )
    write(
        tmp_path,
        "a.yaml",
        """\
format: fta-1.0
tree:
  name: a
  topEvent: top-a
events:
  top-a:
    kind: TopEvent
gates:
  ga:
    kind: OR
    inputs:
      - tree: b.yaml
    output: top-a
""",
    )
    result = validate_file(tmp_path / "a.yaml")
    assert not result.ok
    assert any(
        "the transfer references have a cycle: a.yaml -> b.yaml -> a.yaml" in message
        for message in messages(result)
    )


def test_transfer_cycle_at_depth_two_is_reported(tmp_path: Path) -> None:
    # The cycle a -> b -> c -> a spans three files; the validator must
    # follow the whole transfer chain, not only the first level.
    write(
        tmp_path,
        "b.yaml",
        """\
format: fta-1.0
tree:
  name: b
  transferOut: true
  topEvent: top-b
events:
  top-b:
    kind: TopEvent
gates:
  gb:
    kind: OR
    inputs:
      - tree: c.yaml
    output: top-b
""",
    )
    write(
        tmp_path,
        "c.yaml",
        """\
format: fta-1.0
tree:
  name: c
  transferOut: true
  topEvent: top-c
events:
  top-c:
    kind: TopEvent
gates:
  gc:
    kind: OR
    inputs:
      - tree: a.yaml
    output: top-c
""",
    )
    write(
        tmp_path,
        "a.yaml",
        """\
format: fta-1.0
tree:
  name: a
  topEvent: top-a
events:
  top-a:
    kind: TopEvent
gates:
  ga:
    kind: OR
    inputs:
      - tree: b.yaml
    output: top-a
""",
    )
    result = validate_file(tmp_path / "a.yaml")
    assert not result.ok
    assert any(
        "the transfer references have a cycle: a.yaml -> b.yaml -> c.yaml -> a.yaml" in message
        for message in messages(result)
    )


def test_transfer_self_reference_is_a_cycle(tmp_path: Path) -> None:
    text = """\
format: fta-1.0
tree:
  name: self
  transferOut: true
  topEvent: top
events:
  top:
    kind: TopEvent
gates:
  g:
    kind: OR
    inputs:
      - tree: self.yaml
    output: top
"""
    result = validate_file(write(tmp_path, "self.yaml", text))
    assert not result.ok
    assert any("the transfer references have a cycle" in message for message in messages(result))


# ---------------------------------------------------------------------------
# FMEA well-formedness rules
# ---------------------------------------------------------------------------


def test_fmea_rpn_mismatch_is_reported(tmp_path: Path) -> None:
    text = FMEA_EXAMPLE.replace("RPN: 0.108", "RPN: 0.5")
    result = validate_file(write(tmp_path, "pump.yaml", text))
    assert not result.ok
    assert any(
        "rpn.RPN:" in message and "RPN=SEV*DET*OCC" in message for message in messages(result)
    )


def test_fmea_rpn_float_tolerance(tmp_path: Path) -> None:
    # 9 * 7 * 0.1 = 6.300000000000001 in binary floating point; the
    # recorded 6.3 must pass within the tolerance (ADR-17).
    text = """\
format: fmea-1.0
item:
  name: widget
failureMode:
  kind: PartialFunction
  detectability: 7
causes:
  wear:
    occurrence: 0.1
effects:
  drift:
    severity: 9
rpn:
  RPN: 6.3
"""
    result = validate_file(write(tmp_path, "widget.yaml", text))
    assert result.ok, messages(result)


def test_fmea_rpn_not_decidable_with_multiple_causes(tmp_path: Path) -> None:
    # The aggregation across multiple causes is a method choice; the
    # formula is checked only where it is decidable.
    text = """\
format: fmea-1.0
item:
  name: widget
failureMode:
  kind: PartialFunction
  detectability: 7
causes:
  wear:
    occurrence: 0.1
  corrosion:
    occurrence: 0.2
effects:
  drift:
    severity: 9
rpn:
  RPN: 999
"""
    result = validate_file(write(tmp_path, "widget.yaml", text))
    assert result.ok, messages(result)


def test_fmea_rpn_not_decidable_without_severity(tmp_path: Path) -> None:
    # The effect has no severity, so the formula is not decidable even
    # though the cause has an occurrence and the failure mode has a
    # detectability; a recorded RPN must not crash the check.
    text = """\
format: fmea-1.0
item:
  name: widget
failureMode:
  kind: PartialFunction
  detectability: 7
causes:
  wear:
    occurrence: 0.1
effects:
  drift:
    description: No severity recorded
rpn:
  RPN: 999
"""
    result = validate_file(write(tmp_path, "widget.yaml", text))
    assert result.ok, messages(result)


def test_fmea_rpn_not_decidable_without_ratings(tmp_path: Path) -> None:
    text = """\
format: fmea-1.0
item:
  name: widget
failureMode:
  kind: PartialFunction
causes:
  wear:
    description: no occurrence recorded
effects:
  drift:
    severity: 9
rpn:
  RPN: 999
"""
    result = validate_file(write(tmp_path, "widget.yaml", text))
    assert result.ok, messages(result)


# ---------------------------------------------------------------------------
# Situation well-formedness rules
# ---------------------------------------------------------------------------


def test_situation_cause_must_resolve(tmp_path: Path) -> None:
    text = """\
situations:
  a:
    kind: Fault
  b:
    kind: Error
    causes: [ghost]
"""
    result = validate_file(write(tmp_path, "s.yaml", text))
    assert not result.ok
    assert any(
        "situations.b.causes.0: names unknown situation 'ghost'" in message
        for message in messages(result)
    )


def test_situation_cycle_is_reported(tmp_path: Path) -> None:
    text = """\
situations:
  a:
    kind: Fault
    causes: [b]
  b:
    kind: Error
    causes: [a]
"""
    result = validate_file(write(tmp_path, "s.yaml", text))
    assert not result.ok
    assert any(
        "the causal graph has a cycle: a -> b -> a" in message for message in messages(result)
    )


# ---------------------------------------------------------------------------
# The metamodel kind check
# ---------------------------------------------------------------------------


def synthetic_index() -> dict:
    """A small metamodel index with the shapes the kind check resolves."""
    return {
        "classes": [
            {"name": "Event", "file": "FTALib.xmi", "generalizations": []},
            {
                "name": "TopEvent",
                "file": "FTALib.xmi",
                "generalizations": [{"name": "Event", "resolved": True}],
            },
            {"name": "Gate", "file": "FTALib.xmi", "generalizations": []},
            {
                "name": "OR",
                "file": "FTALib.xmi",
                "generalizations": [{"name": "Gate", "resolved": True}],
            },
            {"name": "FailureMode", "file": "FMEALib.xmi", "generalizations": []},
            {
                "name": "LossOfFunction",
                "file": "FMEALib.xmi",
                "generalizations": [{"name": "FailureMode", "resolved": True}],
            },
            {"name": "AnySituation", "file": "GeneralRAAMLLib.xmi", "generalizations": []},
            {
                "name": "Fault",
                "file": "GeneralRAAMLLib.xmi",
                "generalizations": [{"name": "AnySituation", "resolved": True}],
            },
        ],
        "stereotypes": [
            {"name": "Situation", "file": "CoreRAAML.xmi", "generalizations": []},
            {
                "name": "Fault",
                "file": "GeneralRAAML.xmi",
                "generalizations": [{"name": "Situation", "resolved": True}],
            },
            {"name": "ControllingMeasure", "file": "CoreRAAML.xmi", "generalizations": []},
            {
                "name": "Prevention",
                "file": "GeneralRAAML.xmi",
                "generalizations": [{"name": "ControllingMeasure", "resolved": True}],
            },
        ],
    }


def test_metamodel_kind_check_flags_kinds_missing_from_the_index(tmp_path: Path) -> None:
    text = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
  b:
    kind: BasicEvent
gates:
  g:
    kind: OR
    inputs: [b]
    output: top
"""
    # The synthetic index has no BasicEvent class, so the event kind of
    # b fails the check while TopEvent and the OR gate pass.
    result = validate_file(write(tmp_path, "t.yaml", text), index=synthetic_index())
    assert not result.ok
    found = messages(result)
    assert any("events.b.kind: 'BasicEvent' is not" in message for message in found)
    assert not any("events.top.kind" in message for message in found)
    assert not any("gates.g.kind" in message for message in found)


def test_metamodel_kind_check_rejects_unknown_kinds(tmp_path: Path) -> None:
    index = synthetic_index()
    index["classes"] = [record for record in index["classes"] if record["name"] != "TopEvent"]
    result = validate_file(write(tmp_path, "minimal.yaml", MINIMAL_FTA), index=index)
    assert not result.ok
    assert any(
        "events.top.kind: 'TopEvent' is not a class of FTALib.xmi under Event" in message
        for message in messages(result)
    )


def test_metamodel_kind_check_covers_situation_kinds(tmp_path: Path) -> None:
    text = """\
situations:
  a:
    kind: Fault
    controllingMeasures:
      m:
        kind: Prevention
"""
    result = validate_file(write(tmp_path, "s.yaml", text), index=synthetic_index())
    assert result.ok, messages(result)

    index = synthetic_index()
    index["stereotypes"] = [
        record for record in index["stereotypes"] if record["name"] != "Prevention"
    ]
    result = validate_file(write(tmp_path, "s.yaml", text), index=index)
    assert not result.ok
    assert any(
        "is not a stereotype of GeneralRAAML.xmi under ControllingMeasure" in message
        for message in messages(result)
    )


@pytest.mark.skipif(
    not all((VENDOR / f).is_file() for f in metamodel.DEFAULT_FILES),
    reason="OMG RAAML reference files are not fetched; run scripts/fetch-omg-specs.sh",
)
def test_metamodel_kind_check_with_real_index(tmp_path: Path) -> None:
    index = metamodel.build_index(VENDOR)
    result = validate_file(write(tmp_path, "fuel.yaml", FTA_EXAMPLE), index=index)
    assert result.ok, messages(result)

    fmea = validate_file(write(tmp_path, "pump.yaml", FMEA_EXAMPLE), index=index)
    assert fmea.ok, messages(fmea)

    situations = validate_file(write(tmp_path, "s.yaml", SITUATIONS_EXAMPLE), index=index)
    assert situations.ok, messages(situations)

    # A negative control: with the FTALib classes removed, the event and
    # gate kinds no longer resolve.
    stripped = {**index, "classes": [c for c in index["classes"] if c["file"] != "FTALib.xmi"]}
    result = validate_file(write(tmp_path, "fuel2.yaml", FTA_EXAMPLE), index=stripped)
    assert not result.ok
    assert any(
        "is not a class of FTALib.xmi under Event" in message for message in messages(result)
    )
    assert any("is not a class of FTALib.xmi under Gate" in message for message in messages(result))


# ---------------------------------------------------------------------------
# The command line and the report
# ---------------------------------------------------------------------------


def test_main_exit_codes(tmp_path: Path) -> None:
    good = write(tmp_path, "minimal.yaml", MINIMAL_FTA)
    assert validator.main([str(good)]) == 0
    assert validator.main([str(good), "--no-metamodel-check"]) == 0

    bad = write(tmp_path, "bad.yaml", "format: fta-1.0\n")
    assert validator.main([str(bad)]) == 1

    assert validator.main([str(good), "--schemas", str(tmp_path)]) == 2

    # A schemas directory whose documents are valid JSON but invalid
    # schemas exits with code 2, not with a traceback.
    broken = tmp_path / "schemas"
    broken.mkdir()
    for name in ("fta-1.0.schema.json", "fmea-1.0.schema.json", "raaml-common-1.0.schema.json"):
        (broken / name).write_text('{"type": "nonsense"}', encoding="utf-8")
    assert validator.main([str(good), "--schemas", str(broken)]) == 2


def test_validate_paths_aggregates(tmp_path: Path) -> None:
    good = write(tmp_path, "minimal.yaml", MINIMAL_FTA)
    bad = write(tmp_path, "bad.yaml", MINIMAL_FTA.replace("topEvent: top", "topEvent: ghost"))
    report = validate_paths([good, bad])
    assert not report.ok
    assert len(report.results) == 2
    assert report.results[0].ok
    assert not report.results[1].ok
    rendered = report.render()
    assert rendered.startswith("VALIDATE: FAIL")
    assert "names unknown event 'ghost'" in rendered


def test_report_render_pass(tmp_path: Path) -> None:
    result = validate_file(write(tmp_path, "minimal.yaml", MINIMAL_FTA))
    report = validate_paths([result.path])
    rendered = report.render()
    assert rendered.startswith("VALIDATE: PASS")
    assert "minimal.yaml: fta-1.0 (1 event)" in rendered


def test_schema_suite_loads_package_schemas() -> None:
    suite = SchemaSuite()
    assert suite.validate(validator.FTA_FORMAT, {"format": "fta-1.0"})  # findings for the rest


@pytest.mark.parametrize(
    "kind",
    [
        "TopEvent",
        "BasicEvent",
        "ConditionalEvent",
        "DormantEvent",
        "IntermediateEvent",
        "UndevelopedEvent",
    ],
)
def test_non_house_event_rejects_house_event_probability(tmp_path: Path, kind: str) -> None:
    """Rule 4: only HouseEvent may use OCCURS / NOT_OCCUR."""
    if kind == "TopEvent":
        body = (
            "format: fta-1.0\n"
            "tree:\n  name: t\n  topEvent: top\n"
            "events:\n  top:\n    kind: TopEvent\n    probability: OCCURS\n"
        )
    else:
        body = (
            "format: fta-1.0\n"
            "tree:\n  name: t\n  topEvent: top\n"
            f"events:\n  top:\n    kind: TopEvent\n  ev:\n    kind: {kind}\n"
            "    probability: NOT_OCCUR\n"
        )
    result = validate_file(write(tmp_path, "bad-prob.yaml", body))
    assert not result.ok
    assert any("not of type 'number'" in msg for msg in messages(result))


def test_inhibit_condition_cycle_is_rejected(tmp_path: Path) -> None:
    """Rule 8: cycles that pass through INHIBIT.condition are rejected."""
    body = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
  a:
    kind: IntermediateEvent
  b:
    kind: IntermediateEvent
  leaf:
    kind: BasicEvent
gates:
  g1:
    kind: INHIBIT
    inputs: [leaf]
    condition: [b]
    output: a
  g2:
    kind: OR
    inputs: [a]
    output: b
  g3:
    kind: OR
    inputs: [a]
    output: top
"""
    result = validate_file(write(tmp_path, "cond-cycle.yaml", body))
    assert not result.ok
    assert any("cycle" in msg for msg in messages(result))


def test_inhibit_condition_cannot_reference_top_event(tmp_path: Path) -> None:
    """Rule 7: the top event cannot be a condition of an INHIBIT gate."""
    body = """\
format: fta-1.0
tree:
  name: t
  topEvent: top
events:
  top:
    kind: TopEvent
  mid:
    kind: IntermediateEvent
  leaf:
    kind: BasicEvent
gates:
  g1:
    kind: INHIBIT
    inputs: [leaf]
    condition: [top]
    output: mid
"""
    result = validate_file(write(tmp_path, "cond-top.yaml", body))
    assert not result.ok
    assert any("cannot be a condition of a gate" in msg for msg in messages(result))
