# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
"""Instance validator: checks analysis YAML files against their format.

The validator is the runtime enforcement of the analysis formats
(docs/formats/fta-yaml.md, docs/formats/fmea-yaml.md, and
docs/formats/shared-yaml.md). It checks three document shapes,
dispatched by the ``format`` key:

- ``fta-1.0``: one FTATree instance per file.
- ``fmea-1.0``: one FMEAItem instance per file.
- a standalone situations document (no ``format`` key, a ``situations``
  block), checked against the common meta-schema.

Validation runs in three layers (ADR-17):

1. The JSON Schema layer. The document is checked against its format
   schema with the ``jsonschema`` library (draft 2020-12). The three
   schemas are registered from the package schemas directory, so the
   relative ``$id`` references resolve. The schemas state the types, the
   multiplicities, the closed structure, the kind enums, and the
   conditional per-kind rules; the conformance checker (ADR-16) proves
   their alignment with the OMG metamodel.
2. The well-formedness layer. The native rules the schemas cannot
   express, from the well-formedness rules sections of the format
   documents: reference integrity (the top event, the gate inputs,
   outputs, and conditions, and the situation causes resolve to names in
   the document), the single top event, the one-producer rule, the top
   event not an input, acyclicity of the event and gate graph within the
   file and of the transfer reference graph across files, the
   ``TypeIsTransferOut`` constraint of transfer nodes, the
   ``RPN=SEV*DET*OCC`` formula where it is decidable, and duplicate YAML
   keys. This layer runs only when the schema layer passes: the native
   rules assume the shape the schemas guarantee.
3. The metamodel kind check. When the OMG reference files are fetched,
   every ``kind`` value is verified against the metamodel index built
   from them (ADR-15): the FTA event kinds are classes of FTALib.xmi
   under ``Event``, the gate kinds are classes under ``Gate``, the FMEA
   failure mode kinds are classes of FMEALib.xmi under ``FailureMode``,
   the situation kinds are stereotypes of GeneralRAAML.xmi under
   ``Situation`` or classes of GeneralRAAMLLib.xmi under
   ``AnySituation``, and the controlling measure kinds are
   ``ControllingMeasure`` sub-stereotypes of GeneralRAAML.xmi. The
   check skips with a note when the reference files are not fetched or
   ``--no-metamodel-check`` is given.

The transfer nodes of a file are checked for existence, format, and the
``transferOut`` flag; the referenced files are not validated in full
here, because they are validated when the user validates them. The
cross-file cycle check follows the whole transfer chain. The validator
never reads or writes spec-derived artifacts outside the git-ignored
vendor directory (ADR-8, ADR-9).

Command: scripts/validate.py FILE... [--vendor-dir DIR] [--schemas DIR]
                              [--no-metamodel-check]
  FILE          One or more YAML analysis files to validate.
  --vendor-dir  Directory with the fetched XMI files for the metamodel
                kind check. Default: vendor/omg-raaml/ next to the
                repository root for the wrapper script, or
                vendor/omg-raaml/ under the current directory for a
                direct module run.
  --schemas     Directory with the JSON schemas. Default: the package
                schemas.
  --no-metamodel-check
                Skip the metamodel kind cross-check.

Exit code: 0 when every file passes, 1 when any file reports findings
(including a missing input file), 2 when the schemas are missing or
malformed.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012

from raaml import metamodel

SCHEMA_FILES = (
    "fta-1.0.schema.json",
    "fmea-1.0.schema.json",
    "raaml-common-1.0.schema.json",
)
FTA_FORMAT = "fta-1.0"
FMEA_FORMAT = "fmea-1.0"
SITUATIONS_FORMAT = "situations"
PACKAGE_DIR = Path(__file__).resolve().parent

#: Tolerance of the RPN=SEV*DET*OCC formula check (ADR-17).
RPN_REL_TOL = 1e-9
RPN_ABS_TOL = 1e-12


class DuplicateKeyError(ValueError):
    """A YAML mapping repeats a key; the formats require unique names."""

    def __init__(self, key: object, line: int) -> None:
        self.key = key
        self.line = line
        super().__init__(f"duplicate key {key!r} at line {line}")


@dataclass
class Finding:
    """One validation finding: a dotted location and a message."""

    location: str
    message: str

    def render(self) -> str:
        return f"- {self.location or '(document)'}: {self.message}"


@dataclass
class FileResult:
    """The validation result of one file."""

    path: Path
    document_type: str | None = None
    findings: list[Finding] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        """True when the file produced no findings."""
        return not self.findings

    def render(self) -> str:
        lines = [f"  {self.path}: {self.document_type or 'unknown document'}"]
        detail = ", ".join(
            f"{count} {name}{'' if count == 1 else 's'}"
            for name, count in self.stats.items()
            if count
        )
        if detail:
            lines[-1] += f" ({detail})"
        lines.extend(f"    {finding.render()}" for finding in self.findings)
        return "\n".join(lines)


@dataclass
class Report:
    """The validation report of one run over one or more files."""

    results: list[FileResult] = field(default_factory=list)
    metamodel_check: str = "not run"

    @property
    def ok(self) -> bool:
        """True when every file passed."""
        return all(result.ok for result in self.results)

    def render(self) -> str:
        lines = ["VALIDATE: " + ("PASS" if self.ok else "FAIL")]
        for result in self.results:
            lines.append(result.render())
        lines.append(f"  metamodel kind check: {self.metamodel_check}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# YAML loading
# ---------------------------------------------------------------------------


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate mapping keys (ADR-17)."""


def _construct_mapping_unique(loader, node, deep=False):
    mapping: dict = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            hash(key)
        except TypeError:
            raise yaml.YAMLError(
                f"the mapping key at line {key_node.start_mark.line + 1} is not a scalar"
            ) from None
        if key in mapping:
            raise DuplicateKeyError(key, key_node.start_mark.line + 1)
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueKeyLoader.add_constructor("tag:yaml.org,2002:map", _construct_mapping_unique)


def _yaml_error_text(error: yaml.YAMLError) -> str:
    mark = getattr(error, "problem_mark", None)
    if mark is not None:
        return f"{error.problem} (line {mark.line + 1})"
    return str(error)


def load_document(path: Path) -> tuple[dict | None, list[Finding]]:
    """Load one YAML document; return (document, findings).

    The document is None when the file cannot be read or does not parse,
    repeats a key, or is not a mapping; the findings say why.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        return None, [Finding("", f"cannot read file: {error}")]
    try:
        document = yaml.load(text, Loader=_UniqueKeyLoader)
    except DuplicateKeyError as error:
        return None, [Finding("", str(error))]
    except yaml.YAMLError as error:
        return None, [Finding("", f"YAML parse error: {_yaml_error_text(error)}")]
    if not isinstance(document, dict):
        return None, [Finding("", "the document root is not a mapping")]
    return document, []


# ---------------------------------------------------------------------------
# The JSON Schema layer
# ---------------------------------------------------------------------------


class SchemaSuite:
    """The three format schemas with a registry that resolves $id references."""

    def __init__(self, schemas_dir: Path | None = None) -> None:
        directory = schemas_dir or PACKAGE_DIR / "schemas"
        resources: list[tuple[str, Resource]] = []
        schemas: dict[str, dict] = {}
        for filename in SCHEMA_FILES:
            path = directory / filename
            if not path.is_file():
                raise FileNotFoundError(f"schema file not found: {path}")
            contents = json.loads(path.read_text(encoding="utf-8"))
            Draft202012Validator.check_schema(contents)
            schemas[filename] = contents
            resource = Resource.from_contents(contents, default_specification=DRAFT202012)
            resources.append((contents.get("$id", filename), resource))
        registry = Registry().with_resources(resources)
        self._validators = {
            FTA_FORMAT: Draft202012Validator(schemas[SCHEMA_FILES[0]], registry=registry),
            FMEA_FORMAT: Draft202012Validator(schemas[SCHEMA_FILES[1]], registry=registry),
            SITUATIONS_FORMAT: Draft202012Validator(schemas[SCHEMA_FILES[2]], registry=registry),
        }

    def validate(self, document_type: str, document: dict) -> list[Finding]:
        """Check one document; return the findings with dotted locations."""
        validator = self._validators[document_type]
        findings = []
        ordered = sorted(validator.iter_errors(document), key=lambda error: _path_key(error))
        for error in ordered:
            findings.append(Finding(_dotted(error.absolute_path), error.message))
        return findings


def _path_key(error) -> list:
    return [str(part) for part in error.absolute_path]


def _dotted(path) -> str:
    """Join a JSON path into a dotted location, escaping dots in keys."""
    parts = [str(item).replace("\\", "\\\\").replace(".", "\\.") for item in path]
    return ".".join(parts)


# ---------------------------------------------------------------------------
# Document dispatch
# ---------------------------------------------------------------------------


def _dispatch(document: dict) -> tuple[str | None, Finding | None]:
    """Return (document type, finding); exactly one of the two is None."""
    fmt = document.get("format")
    if fmt == FTA_FORMAT:
        return FTA_FORMAT, None
    if fmt == FMEA_FORMAT:
        return FMEA_FORMAT, None
    if fmt is None:
        if "situations" in document:
            return SITUATIONS_FORMAT, None
        return None, Finding(
            "",
            "the document has no 'format' key and no 'situations' block; "
            "not a recognized raaml document",
        )
    return None, Finding(
        "",
        f"unknown format {fmt!r}; expected {FTA_FORMAT}, {FMEA_FORMAT}, or a situations document",
    )


def _stats(document_type: str, document: dict) -> dict[str, int]:
    # Best-effort counts for the report. This runs before the schema
    # layer, so a document that is missing a required key must not
    # crash here; the schema findings report the missing key.
    if document_type == FTA_FORMAT:
        keys = {"event": "events", "gate": "gates"}
    elif document_type == FMEA_FORMAT:
        keys = {"cause": "causes", "effect": "effects"}
    else:
        keys = {"situation": "situations"}
    stats: dict[str, int] = {}
    for label, key in keys.items():
        value = document.get(key, {})
        stats[label] = len(value) if isinstance(value, dict) else 0
    return stats


# ---------------------------------------------------------------------------
# The well-formedness layer: FTA
# ---------------------------------------------------------------------------


def _find_cycle(graph: dict[str, list[str]]) -> list[str] | None:
    """Return one cycle as [start, ..., start], or None when acyclic.

    An iterative depth-first search with three states; the cycle is
    reconstructed from the current path. The iterative form keeps deep
    graphs within the Python recursion limit.
    """
    unvisited, open_state, done = 0, 1, 2
    state: dict[str, int] = {}
    for root in list(graph):
        if state.get(root) == done:
            continue
        stack: list[tuple[str, int]] = [(root, 0)]
        path: list[str] = []
        while stack:
            node, child_index = stack[-1]
            if child_index == 0:
                state[node] = open_state
                path.append(node)
            successors = graph.get(node, [])
            advanced = False
            while child_index < len(successors):
                successor = successors[child_index]
                child_index += 1
                stack[-1] = (node, child_index)
                mark = state.get(successor, unvisited)
                if mark == open_state:
                    start = path.index(successor)
                    return path[start:] + [successor]
                if mark == unvisited:
                    stack.append((successor, 0))
                    advanced = True
                    break
            if not advanced:
                stack.pop()
                state[node] = done
                path.pop()
    return None


def _transfer_tree_values(document: dict) -> list[str]:
    """The transfer tree paths stated in a loaded FTA document."""
    values = []
    gates = document.get("gates")
    if not isinstance(gates, dict):
        return values
    for gate in gates.values():
        if not isinstance(gate, dict):
            continue
        for entry in gate.get("inputs", []):
            if isinstance(entry, dict) and isinstance(entry.get("tree"), str):
                values.append(entry["tree"])
    return values


def _check_transfer_nodes(document: dict, path: Path) -> tuple[list[Finding], dict]:
    """Check the transfer nodes of the document (rule 10 and cycles).

    Return (findings, file graph). A first-level referenced file is
    checked for existence, format, and the ``transferOut`` flag; the
    referenced files are not validated in full. The file graph collects
    the transfer references of the whole chain: every referenced file
    that is a loadable FTA document is expanded until no new file
    appears, so the cross-file cycle check sees cycles at any depth.
    """
    findings: list[Finding] = []
    file_graph: dict[str, list[str]] = {}
    source_node = str(path.resolve())
    source_edges = file_graph.setdefault(source_node, [])
    queue: list[tuple[Path, dict]] = []
    gates = document.get("gates", {})
    for gate_name, gate in gates.items():
        for index, entry in enumerate(gate["inputs"]):
            if not isinstance(entry, dict):
                continue
            tree_value = entry["tree"]
            target = path.parent / tree_value
            location = f"gates.{gate_name}.inputs.{index}.tree"
            if not target.is_file():
                findings.append(Finding(location, f"file not found: {tree_value}"))
                continue
            resolved_target = str(target.resolve())
            source_edges.append(resolved_target)
            referenced, load_findings = load_document(target)
            if referenced is None:
                findings.append(
                    Finding(
                        location,
                        f"the referenced file is not readable: {load_findings[0].message}",
                    )
                )
                continue
            if referenced.get("format") != FTA_FORMAT:
                findings.append(
                    Finding(location, f"the referenced file is not a {FTA_FORMAT} document")
                )
                continue
            ref_tree = referenced.get("tree")
            if not isinstance(ref_tree, dict) or ref_tree.get("transferOut") is not True:
                findings.append(
                    Finding(
                        location,
                        "TypeIsTransferOut: the referenced file must set tree.transferOut to true",
                    )
                )
            # Follow the chain for the cross-file acyclicity check, even
            # when the transferOut flag is missing: the reference
            # structure is checked, the flag is a finding of its own.
            queue.append((target, referenced))

    # The source document's own edges are complete after the loop above;
    # expanding the chain starts from the first-level references.
    expanded = {source_node}
    while queue:
        target, referenced = queue.pop()
        node = str(target.resolve())
        if node in expanded:
            continue
        expanded.add(node)
        edges = file_graph.setdefault(node, [])
        for tree_value in _transfer_tree_values(referenced):
            nxt = (target.parent / tree_value).resolve()
            nxt_str = str(nxt)
            if nxt_str not in edges:
                edges.append(nxt_str)
            if not nxt.is_file() or nxt_str in expanded:
                continue
            deeper, _ = load_document(nxt)
            if deeper is not None and deeper.get("format") == FTA_FORMAT:
                queue.append((nxt, deeper))
    return findings, file_graph


def _check_fta(document: dict, path: Path) -> list[Finding]:
    """Check the FTA well-formedness rules the schemas cannot express."""
    findings: list[Finding] = []
    events = document["events"]
    gates = document.get("gates", {})
    top = document["tree"]["topEvent"]

    # Rule 2: the top event names an event in the events map.
    if top not in events:
        findings.append(Finding("tree.topEvent", f"names unknown event {top!r}"))

    # Rule 3: exactly one event has kind TopEvent and it is tree.topEvent.
    tops = [name for name, event in events.items() if event.get("kind") == "TopEvent"]
    if len(tops) != 1:
        findings.append(
            Finding("events", f"exactly one event must have kind TopEvent; found {len(tops)}")
        )
    elif tops[0] != top:
        findings.append(Finding("tree.topEvent", f"does not name the TopEvent event {tops[0]!r}"))

    # Rule 6: the gate inputs and output resolve; rule 7: the top event is
    # not an input; the INHIBIT conditions resolve (type Event).
    for gate_name, gate in gates.items():
        # Rule 9: an INHIBIT gate has exactly one input event; the
        # schema states the count but cannot state the event aspect.
        if gate["kind"] == "INHIBIT" and not isinstance(gate["inputs"][0], str):
            findings.append(
                Finding(
                    f"gates.{gate_name}.inputs.0",
                    "an INHIBIT gate requires exactly one input event, not a transfer node",
                )
            )
        for index, entry in enumerate(gate["inputs"]):
            if not isinstance(entry, str):
                continue
            if entry not in events:
                findings.append(
                    Finding(f"gates.{gate_name}.inputs.{index}", f"names unknown event {entry!r}")
                )
            elif entry == top:
                findings.append(
                    Finding(
                        f"gates.{gate_name}.inputs.{index}",
                        "the top event cannot be an input of a gate",
                    )
                )
        if gate["output"] not in events:
            findings.append(
                Finding(f"gates.{gate_name}.output", f"names unknown event {gate['output']!r}")
            )
        for index, condition in enumerate(gate.get("condition", [])):
            if condition not in events:
                findings.append(
                    Finding(
                        f"gates.{gate_name}.condition.{index}",
                        f"names unknown event {condition!r}",
                    )
                )
            elif condition == top:
                findings.append(
                    Finding(
                        f"gates.{gate_name}.condition.{index}",
                        "the top event cannot be a condition of a gate",
                    )
                )

    # Rule 7 (ADR-17 interpretation): an event is the output of at most
    # one gate. The normative example of fta-yaml.md keeps leaf events
    # that no gate produces, so the rule states uniqueness, not
    # existence; the top event is exempt, as the rule states.
    producers: dict[str, list[str]] = {}
    for gate_name, gate in gates.items():
        output = gate["output"]
        if output in events:
            producers.setdefault(output, []).append(gate_name)
    for name in sorted(producers):
        if name == top:
            continue
        gate_names = producers[name]
        if len(gate_names) > 1:
            listed = ", ".join(sorted(gate_names))
            findings.append(
                Finding(
                    f"events.{name}",
                    f"is the output of {len(gate_names)} gates ({listed}); "
                    "an event may be the output of at most one gate",
                )
            )

    # Rule 8: the event and gate graph is acyclic within the file.
    graph: dict[str, list[str]] = {}
    for gate_name, gate in gates.items():
        gate_node = f"gate:{gate_name}"
        graph.setdefault(gate_node, [])
        for entry in gate["inputs"]:
            if isinstance(entry, str):
                graph.setdefault(f"event:{entry}", []).append(gate_node)
        for condition in gate.get("condition", []):
            if isinstance(condition, str):
                graph.setdefault(f"event:{condition}", []).append(gate_node)
        output = gate["output"]
        if output in events:
            graph[gate_node].append(f"event:{output}")
    cycle = _find_cycle(graph)
    if cycle is not None:
        findings.append(Finding("", "the event and gate graph has a cycle: " + " -> ".join(cycle)))

    # Rule 10 and the cross-file acyclicity: the transfer nodes.
    transfer_findings, file_graph = _check_transfer_nodes(document, path)
    findings.extend(transfer_findings)
    cycle = _find_cycle(file_graph)
    if cycle is not None:
        rendered = " -> ".join(os.path.relpath(node, path.parent) for node in cycle)
        findings.append(Finding("", "the transfer references have a cycle: " + rendered))

    return findings


# ---------------------------------------------------------------------------
# The well-formedness layer: FMEA
# ---------------------------------------------------------------------------


def _check_fmea(document: dict) -> list[Finding]:
    """Check the FMEA well-formedness rules the schemas cannot express."""
    findings: list[Finding] = []
    causes = document.get("causes", {})
    effects = document.get("effects", {})
    failure_mode = document["failureMode"]
    rpn = document.get("rpn", {})

    # Rule 6: RPN=SEV*DET*OCC where it is decidable, which is when the
    # item has exactly one cause with an occurrence, one failure mode
    # rating, one effect with a severity, and a recorded RPN. The
    # metamodel does not fix the aggregation across multiple causes or
    # effects; that is a method choice of the evaluator.
    if len(causes) != 1 or len(effects) != 1:
        return findings
    cause = next(iter(causes.values()))
    effect = next(iter(effects.values()))
    if (
        "occurrence" not in cause
        or "detectability" not in failure_mode
        or "severity" not in effect
        or "RPN" not in rpn
    ):
        return findings
    recorded = rpn["RPN"]
    expected = effect["severity"] * failure_mode["detectability"] * cause["occurrence"]
    if not math.isclose(recorded, expected, rel_tol=RPN_REL_TOL, abs_tol=RPN_ABS_TOL):
        findings.append(
            Finding(
                "rpn.RPN",
                f"the recorded value {recorded!r} does not equal severity x "
                f"detectability x occurrence = {expected!r} (RPN=SEV*DET*OCC)",
            )
        )
    return findings


# ---------------------------------------------------------------------------
# The well-formedness layer: situations
# ---------------------------------------------------------------------------


def _check_situations(document: dict) -> list[Finding]:
    """Check the shared situation rules the schemas cannot express."""
    findings: list[Finding] = []
    situations = document.get("situations", {})
    graph: dict[str, list[str]] = {f"situation:{name}": [] for name in situations}
    for name, situation in situations.items():
        for index, target in enumerate(situation.get("causes", [])):
            if target not in situations:
                findings.append(
                    Finding(
                        f"situations.{name}.causes.{index}",
                        f"names unknown situation {target!r}",
                    )
                )
            else:
                graph[f"situation:{name}"].append(f"situation:{target}")
    cycle = _find_cycle(graph)
    if cycle is not None:
        rendered = " -> ".join(node.split(":", 1)[1] for node in cycle)
        findings.append(Finding("situations", "the causal graph has a cycle: " + rendered))
    return findings


# ---------------------------------------------------------------------------
# The metamodel kind check
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _KindSpec:
    """Where a kind value is resolved in the metamodel index."""

    file: str
    root: str | None
    as_stereotype: bool


FTA_EVENT_KINDS = (_KindSpec("FTALib.xmi", "Event", False),)
FTA_GATE_KINDS = (_KindSpec("FTALib.xmi", "Gate", False),)
FMEA_FAILURE_KINDS = (_KindSpec("FMEALib.xmi", "FailureMode", False),)
SITUATION_KINDS = (
    _KindSpec("GeneralRAAML.xmi", "Situation", True),
    _KindSpec("GeneralRAAMLLib.xmi", "AnySituation", False),
)
MEASURE_KINDS = (_KindSpec("GeneralRAAML.xmi", "ControllingMeasure", True),)


def _generalization_names(record: dict) -> list[str]:
    return [
        gen["name"]
        for gen in record.get("generalizations", [])
        if isinstance(gen, dict) and gen.get("name")
    ]


def _chain_reaches(record: dict, root: str, records: list[dict]) -> bool:
    """True when root is in the transitive generalization chain of record."""
    by_name = {rec.get("name"): rec for rec in records}
    seen: set[str] = set()
    frontier = _generalization_names(record)
    while frontier:
        current = frontier.pop()
        if current == root:
            return True
        if current in seen:
            continue
        seen.add(current)
        parent = by_name.get(current)
        if parent is not None:
            frontier.extend(_generalization_names(parent))
    return False


def _kind_matches(value: str, spec: _KindSpec, index: dict) -> bool:
    key = "stereotypes" if spec.as_stereotype else "classes"
    records = index.get(key, [])
    for record in records:
        if record.get("name") != value or record.get("file") != spec.file:
            continue
        if spec.root is None or _chain_reaches(record, spec.root, records):
            return True
    return False


def _describe_specs(specs: tuple[_KindSpec, ...]) -> str:
    descriptions = []
    for spec in specs:
        word = "stereotype" if spec.as_stereotype else "class"
        if spec.root:
            descriptions.append(f"a {word} of {spec.file} under {spec.root}")
        else:
            descriptions.append(f"a {word} of {spec.file}")
    return " or ".join(descriptions)


def _check_kinds(
    values: list[tuple[str, str]], specs: tuple[_KindSpec, ...], index: dict
) -> list[Finding]:
    """Check kind values against the metamodel index; return findings."""
    description = _describe_specs(specs)
    findings = []
    for location, value in values:
        if not any(_kind_matches(value, spec, index) for spec in specs):
            findings.append(Finding(location, f"{value!r} is not {description}"))
    return findings


def _fta_event_kind_values(document: dict) -> list[tuple[str, str]]:
    return [(f"events.{name}.kind", event["kind"]) for name, event in document["events"].items()]


def _fta_gate_kind_values(document: dict) -> list[tuple[str, str]]:
    return [
        (f"gates.{name}.kind", gate["kind"]) for name, gate in document.get("gates", {}).items()
    ]


def _fmea_kind_values(document: dict) -> list[tuple[str, str]]:
    return [("failureMode.kind", document["failureMode"]["kind"])]


def _situation_kind_values(document: dict) -> list[tuple[str, str]]:
    return [
        (f"situations.{name}.kind", situation["kind"])
        for name, situation in document.get("situations", {}).items()
    ]


def _measure_kind_values(document: dict) -> list[tuple[str, str]]:
    values = []
    for name, situation in document.get("situations", {}).items():
        measures = situation.get("controllingMeasures", {})
        for measure_name, measure in measures.items():
            values.append(
                (f"situations.{name}.controllingMeasures.{measure_name}.kind", measure["kind"])
            )
    return values


# ---------------------------------------------------------------------------
# The validation entry points
# ---------------------------------------------------------------------------


def validate_file(
    path: Path, *, suite: SchemaSuite | None = None, index: dict | None = None
) -> FileResult:
    """Validate one YAML analysis file and return its result."""
    suite = suite or SchemaSuite()
    result = FileResult(path=path)
    document, findings = load_document(path)
    result.findings.extend(findings)
    if document is None:
        return result

    document_type, dispatch_finding = _dispatch(document)
    result.document_type = document_type
    if dispatch_finding is not None:
        result.findings.append(dispatch_finding)
        return result

    result.stats = _stats(document_type, document)
    schema_findings = suite.validate(document_type, document)
    result.findings.extend(schema_findings)
    if schema_findings:
        # The native rules assume the shape the schemas guarantee; they
        # run on the next validation, after the shape is correct.
        return result

    if document_type == FTA_FORMAT:
        result.findings.extend(_check_fta(document, path))
    elif document_type == FMEA_FORMAT:
        result.findings.extend(_check_fmea(document))
    else:
        result.findings.extend(_check_situations(document))

    if index is not None:
        if document_type == FTA_FORMAT:
            result.findings.extend(
                _check_kinds(_fta_event_kind_values(document), FTA_EVENT_KINDS, index)
            )
            result.findings.extend(
                _check_kinds(_fta_gate_kind_values(document), FTA_GATE_KINDS, index)
            )
        elif document_type == FMEA_FORMAT:
            result.findings.extend(
                _check_kinds(_fmea_kind_values(document), FMEA_FAILURE_KINDS, index)
            )
        else:
            result.findings.extend(
                _check_kinds(_situation_kind_values(document), SITUATION_KINDS, index)
            )
            result.findings.extend(
                _check_kinds(_measure_kind_values(document), MEASURE_KINDS, index)
            )
    return result


def validate_paths(
    paths: list[Path],
    *,
    suite: SchemaSuite | None = None,
    index: dict | None = None,
    metamodel_check: str = "not run",
) -> Report:
    """Validate a list of files and return the aggregated report."""
    suite = suite or SchemaSuite()
    report = Report(metamodel_check=metamodel_check)
    for path in paths:
        report.results.append(validate_file(path, suite=suite, index=index))
    return report


def main(argv: list[str] | None = None, default_vendor: Path | None = None) -> int:
    """Run the instance validation command and return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path, help="YAML analysis files to validate")
    parser.add_argument(
        "--vendor-dir",
        type=Path,
        default=default_vendor or Path.cwd() / "vendor" / "omg-raaml",
        help="directory with the fetched XMI files for the metamodel kind check",
    )
    parser.add_argument(
        "--schemas",
        type=Path,
        default=None,
        help="directory with the JSON schemas (default: the package schemas)",
    )
    parser.add_argument(
        "--no-metamodel-check",
        action="store_true",
        help="skip the metamodel kind cross-check",
    )
    args = parser.parse_args(argv)

    try:
        suite = SchemaSuite(args.schemas)
    except (FileNotFoundError, json.JSONDecodeError, SchemaError) as error:
        print(f"VALIDATE: FAIL\n  {error}", file=sys.stderr)
        return 2

    index: dict | None = None
    if args.no_metamodel_check:
        note = "skipped (--no-metamodel-check)"
    elif metamodel.missing_files(args.vendor_dir):
        note = "skipped (run scripts/fetch-omg-specs.sh to enable the metamodel kind check)"
    else:
        try:
            index = metamodel.build_index(args.vendor_dir)
        except metamodel.MissingReferenceError as error:
            print(f"VALIDATE: FAIL\n  {error}", file=sys.stderr)
            return 2
        note = f"verified against the {len(metamodel.DEFAULT_FILES)} reference files"

    try:
        report = validate_paths(args.files, suite=suite, index=index, metamodel_check=note)
    except Unresolvable as error:
        print(f"VALIDATE: FAIL\n  unresolvable schema reference: {error}", file=sys.stderr)
        return 2
    print(report.render())
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
