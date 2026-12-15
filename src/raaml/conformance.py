# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
"""Conformance checker: the YAML schema fields against the RAAML metamodel.

The field mapping tables in docs/formats/ state, for every field of every
YAML schema, which metamodel element it maps to. This module holds the
machine-readable projection of those tables
(src/raaml/conformance-mapping.yaml) and proves three things against the
live metamodel index:

1. Every field of every JSON schema has a mapping entry (no unmapped
   fields).
2. Every mapping target resolves to a real metamodel element (no broken
   mappings), and every enumerated field value is named verbatim after a
   metamodel class or stereotype.
3. Every in-scope metamodel element is either mapped or explicitly excluded
   with a reason (no uncovered elements).

The metamodel index is derived from the vendor XMI files (ADR-9). It is
built in memory from vendor/omg-raaml/ and never read from or written to
disk here; the check therefore always runs against the specification
files themselves.

Coverage scope. An element is in scope when it is a named class, a named
class attribute, a named stereotype, a stereotype extension property whose
name does not start with "base_", a named enumeration with its literals, or
a named association. Unnamed elements (anonymous constraint-block
references, unnamed associations) carry no name and cannot be referenced,
so they are out of scope.

Coverage rules. A class target covers the class. An attribute target covers
the attribute, its owner class, and its named association. A stereotype
target covers the stereotype. An extension-property target covers the
property and its stereotype. An enumeration target covers the enumeration
and all of its literals. A class is also covered when any of its
transitive subclasses is covered: expressing an instance of a subclass
expresses the instance of every ancestor. Explicit exclusions win over
direct and inherited coverage; an element that is both covered and excluded
is reported as a contradiction.

Attribute names. The XMI files write association-end properties as
"<role> <Type>" (for example "source Event"). A mapping target
"Gate.source" resolves to the attribute whose name is "source" or starts
with "source ", so the notation of the format documents and the notation
of the XMI files meet in one rule.

The check is a design-time proof, not an instance validation: it runs
against the schemas and the specification, never against a model file.
The instance validator is a separate task (docs/TASKS.md).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from raaml import metamodel

SCHEMA_FILES = (
    "fta-1.0.schema.json",
    "fmea-1.0.schema.json",
    "raaml-common-1.0.schema.json",
)
MAPPING_FILENAME = "conformance-mapping.yaml"
PACKAGE_DIR = Path(__file__).resolve().parent

#: Schema keys whose values are conditional constraints, not fields.
_NON_FIELD_KEYS = frozenset({"if", "then", "else", "not", "propertyNames"})

#: Target kinds accepted in a mapping entry.
_TARGET_KINDS = (
    "class",
    "attribute",
    "stereotype",
    "extension-property",
    "association",
    "enumeration",
    "named-element",
)

#: Field entry keys accepted in the mapping document.
_FIELD_KEYS = frozenset({"maps_to", "values", "values_enumeration", "document_identification"})

#: The valid values of a named-element target: the UML NamedElement concepts
#: the format documents map name and description fields to.
NAMED_ELEMENTS = frozenset({"name", "documentation"})

#: Exclusion entry keys accepted in the mapping document.
_EXCLUSION_KEYS = frozenset(
    {
        "class",
        "attribute",
        "stereotype",
        "extension-property",
        "association",
        "enumeration",
        "reason",
    }
)


class MappingError(ValueError):
    """The mapping document is malformed."""


@dataclass
class FieldInfo:
    """One field path of one schema and the enums its schema allows."""

    path: str
    schema: dict
    enums: frozenset[str]


@dataclass
class Report:
    """Result of one conformance run."""

    fields: dict[str, dict[str, FieldInfo]] = field(default_factory=dict)
    unmapped: list[str] = field(default_factory=list)
    broken: list[str] = field(default_factory=list)
    mismatches: list[str] = field(default_factory=list)
    contradictions: list[str] = field(default_factory=list)
    uncovered: list[str] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        """True when the run produced no findings."""
        return not (
            self.unmapped or self.broken or self.mismatches or self.contradictions or self.uncovered
        )

    def render(self) -> str:
        """Return the human-readable report."""
        lines = ["CONFORMANCE: " + ("PASS" if self.ok else "FAIL")]
        for schema_id in sorted(self.fields):
            lines.append(f"  {schema_id}: {len(self.fields[schema_id])} field path(s)")
        lines.append(
            f"  fields mapped: {self.stats.get('mapped', 0)}, "
            f"document identification: {self.stats.get('doc', 0)}, "
            f"unmapped: {len(self.unmapped)}"
        )
        lines.append(
            f"  mapping targets: {self.stats.get('targets', 0)} resolved, "
            f"{self.stats.get('external', 0)} external (UML NamedElement), "
            f"broken: {len(self.broken)}"
        )
        lines.append(
            f"  value checks: {self.stats.get('values', 0)}, mismatches: {len(self.mismatches)}"
        )
        lines.append(
            f"  metamodel coverage: {self.stats.get('covered', 0)} covered, "
            f"{self.stats.get('excluded', 0)} excluded, "
            f"{len(self.uncovered)} uncovered, "
            f"{len(self.contradictions)} contradiction(s)"
        )
        for title, findings in (
            ("unmapped fields", self.unmapped),
            ("broken mapping targets", self.broken),
            ("value mismatches", self.mismatches),
            ("contradictions", self.contradictions),
            ("uncovered metamodel elements", self.uncovered),
        ):
            if findings:
                lines.append(f"  {title}:")
                lines.extend(f"    - {item}" for item in findings)
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Schema loading and field extraction
# ---------------------------------------------------------------------------


def schema_id(filename: str) -> str:
    """Return the schema id of a schema file name."""
    return filename[: -len(".schema.json")] if filename.endswith(".schema.json") else filename


def load_schemas(schemas_dir: Path | None = None) -> dict[str, dict]:
    """Load the JSON schemas, keyed by full file name."""
    directory = schemas_dir or PACKAGE_DIR / "schemas"
    schemas: dict[str, dict] = {}
    for filename in SCHEMA_FILES:
        path = directory / filename
        if not path.is_file():
            raise FileNotFoundError(f"schema file not found: {path}")
        schemas[filename] = json.loads(path.read_text(encoding="utf-8"))
    return schemas


def _ref_key(file_name: str, fragment: str) -> str:
    return f"{file_name}#{fragment}"


def _resolve_ref(
    ref: str, schemas: dict[str, dict], file_name: str, stack: frozenset[str]
) -> tuple[dict | None, frozenset[str]]:
    """Follow one $ref. Return (node, stack) or (None, stack) on a cycle."""
    file_part, _, fragment = ref.partition("#")
    file_name = file_part or file_name
    if file_name not in schemas:
        raise MappingError(f"unknown schema file in $ref: {ref}")
    node = schemas[file_name]
    for part in (segment for segment in fragment.split("/") if segment):
        if not isinstance(node, dict) or part not in node:
            raise MappingError(f"$ref target not found: {ref}")
        node = node[part]
    key = _ref_key(file_name, fragment)
    if key in stack:
        return None, stack
    return node, stack | {key}


def _resolve_chain(
    node, file_name: str, schemas: dict[str, dict], stack: frozenset[str]
) -> tuple[dict | None, frozenset[str]]:
    """Follow the $ref chain of a node; stop at cycles."""
    while isinstance(node, dict) and "$ref" in node:
        node, stack = _resolve_ref(node["$ref"], schemas, file_name, stack)
        if node is None:
            return None, stack
    return node, stack


def _collect_enums(node) -> frozenset[str]:
    """Collect every enum literal in a schema subtree, skipping conditionals."""
    values: set[str] = set()
    stack = [node]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            for key, value in current.items():
                if key in _NON_FIELD_KEYS:
                    continue
                if key == "enum" and isinstance(value, list):
                    values.update(item for item in value if isinstance(item, str))
                else:
                    stack.append(value)
        elif isinstance(current, list):
            stack.extend(current)
    return frozenset(values)


def _is_object_like(node, file_name: str, schemas: dict[str, dict], stack: frozenset[str]) -> bool:
    """True when the node (after $ref resolution) describes an object."""
    resolved, _ = _resolve_chain(node, file_name, schemas, stack)
    if not isinstance(resolved, dict):
        return False
    return bool(
        resolved.get("properties") or resolved.get("additionalProperties") or resolved.get("items")
    )


def collect_fields(
    document: dict, file_name: str, schemas: dict[str, dict]
) -> dict[str, FieldInfo]:
    """Return every field path of a schema document.

    A path names an object instance, a leaf field, an array field, a map
    value (``.*``), or an object array item (``[]``). Pure map containers
    are not fields: their entries are addressed through ``.*``. Recursion
    stops where a $ref target is already on the resolution stack.
    """
    out: dict[str, FieldInfo] = {}
    _walk(document, "", file_name, schemas, frozenset(), out)
    return out


def _walk(
    node,
    path: str,
    file_name: str,
    schemas: dict[str, dict],
    stack: frozenset[str],
    out: dict[str, FieldInfo],
) -> None:
    node, stack = _resolve_chain(node, file_name, schemas, stack)
    if node is None:
        # A cycle: the field exists in the document, but its subtree is
        # already covered by an ancestor path. Record it as a leaf.
        if path:
            out[path] = FieldInfo(path=path, schema={}, enums=frozenset())
        return
    if not isinstance(node, dict):
        return
    has_props = isinstance(node.get("properties"), dict)
    add_props = node.get("additionalProperties")
    is_map = isinstance(add_props, dict)
    is_array = isinstance(node.get("items"), dict)
    if path and (has_props or is_array or not (has_props or is_map or is_array)):
        out[path] = FieldInfo(path=path, schema=node, enums=_collect_enums(node))
    if has_props:
        for key, sub in node["properties"].items():
            _walk(sub, f"{path}.{key}" if path else str(key), file_name, schemas, stack, out)
    if is_map:
        _walk(add_props, f"{path}.*" if path else "*", file_name, schemas, stack, out)
    if is_array:
        items = node["items"]
        branches = [items]
        for branch in list(items.get("anyOf", [])) + list(items.get("oneOf", [])):
            if isinstance(branch, dict):
                branches.append(branch)
        for branch in branches:
            if _is_object_like(branch, file_name, schemas, stack):
                _walk(branch, f"{path}[]", file_name, schemas, stack, out)


# ---------------------------------------------------------------------------
# Mapping document
# ---------------------------------------------------------------------------


def load_mapping(path: Path | None = None) -> dict:
    """Load and structurally validate the conformance mapping document."""
    mapping_path = path or PACKAGE_DIR / MAPPING_FILENAME
    document = yaml.safe_load(mapping_path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise MappingError("the mapping document must be a mapping")
    for key in document:
        if key not in {"version", "schemas", "excluded"}:
            raise MappingError(f"unknown top-level key in the mapping document: {key}")
    schemas = document.get("schemas")
    if not isinstance(schemas, dict):
        raise MappingError("the mapping document needs a 'schemas' mapping")
    for schema_key, entry in schemas.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("fields"), dict):
            raise MappingError(f"schema {schema_key}: needs a 'fields' mapping")
        for path, field_entry in entry["fields"].items():
            _validate_field_entry(schema_key, path, field_entry)
    excluded = document.get("excluded", [])
    if not isinstance(excluded, list):
        raise MappingError("'excluded' must be a list")
    for item in excluded:
        _validate_exclusion(item)
    return document


def _validate_field_entry(schema_key: str, path: str, entry) -> None:
    if not isinstance(entry, dict):
        raise MappingError(f"{schema_key} / {path}: field entry must be a mapping")
    for key in entry:
        if key not in _FIELD_KEYS:
            raise MappingError(f"{schema_key} / {path}: unknown field key '{key}'")
    targets = entry.get("maps_to")
    if targets is not None:
        if not isinstance(targets, list) or not targets:
            raise MappingError(f"{schema_key} / {path}: 'maps_to' must be a non-empty list")
        for target in targets:
            _validate_target(schema_key, path, target)
    values = entry.get("values")
    if values is not None:
        if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
            raise MappingError(f"{schema_key} / {path}: 'values' must be a list of names")
    if "values_enumeration" in entry and not isinstance(entry["values_enumeration"], str):
        raise MappingError(f"{schema_key} / {path}: 'values_enumeration' must be a name")


def _validate_target(schema_key: str, path: str, target) -> None:
    if not isinstance(target, dict) or len(target) < 1:
        raise MappingError(f"{schema_key} / {path}: target must be a mapping")
    kinds = [key for key in target if key in _TARGET_KINDS]
    if len(kinds) != 1:
        raise MappingError(f"{schema_key} / {path}: target needs exactly one of {_TARGET_KINDS}")
    kind = kinds[0]
    extra = set(target) - set(kinds) - {"file"}
    if extra:
        raise MappingError(f"{schema_key} / {path}: unknown target keys {sorted(extra)}")
    if kind == "extension-property":
        spec = target["extension-property"]
        if not isinstance(spec, dict) or not {"stereotype", "name"} <= set(spec):
            raise MappingError(
                f"{schema_key} / {path}: extension-property needs stereotype and name"
            )
    elif not isinstance(target[kinds[0]], str):
        raise MappingError(f"{schema_key} / {path}: target kind '{kind}' needs a string value")


def _validate_exclusion(item) -> None:
    if not isinstance(item, dict):
        raise MappingError("exclusion entry must be a mapping")
    kinds = [key for key in item if key in _EXCLUSION_KEYS - {"reason"}]
    if len(kinds) != 1:
        raise MappingError("exclusion entry needs exactly one element kind and a reason")
    if not isinstance(item.get("reason"), str) or not item["reason"]:
        raise MappingError("exclusion entry needs a non-empty reason")
    kind = kinds[0]
    if kind == "extension-property":
        spec = item["extension-property"]
        if not isinstance(spec, dict) or not {"stereotype", "name"} <= set(spec):
            raise MappingError("exclusion extension-property needs stereotype and name")
    elif not isinstance(item[kind], str):
        raise MappingError(f"exclusion kind '{kind}' needs a string value")


# ---------------------------------------------------------------------------
# Target resolution against the index
# ---------------------------------------------------------------------------


def _classes_named(index: dict, name: str) -> list[dict]:
    return [rec for rec in index.get("classes", []) if rec.get("name") == name]


def _attribute_matches(attr_name: str, target_name: str) -> bool:
    """Match '<role> <Type>' XMI names against the '<role>' mapping name."""
    return attr_name == target_name or attr_name.startswith(target_name + " ")


def _resolve_class(target: dict, index: dict, where: str) -> tuple[dict | None, str | None]:
    name = target.get("class", "")
    wanted_file = target.get("file")
    matches = [
        rec
        for rec in _classes_named(index, name)
        if not wanted_file or rec.get("file") == wanted_file
    ]
    if not matches:
        return None, f"{where}: class '{name}' not found" + (
            f" in {wanted_file}" if wanted_file else ""
        )
    if len(matches) > 1:
        files = sorted({rec.get("file", "?") for rec in matches})
        return None, f"{where}: class '{name}' is ambiguous across {files}; set file"
    return matches[0], None


def _resolve_attribute(target: dict, index: dict, where: str) -> tuple[dict | None, str | None]:
    spec = target.get("attribute")
    if not isinstance(spec, str) or "." not in spec:
        return None, f"{where}: attribute target needs 'Owner.name', got {spec!r}"
    owner_name, _, attr_name = spec.rpartition(".")
    owner, error = _resolve_class({"class": owner_name, "file": target.get("file")}, index, where)
    if owner is None:
        return None, error
    matches = [
        a
        for a in owner.get("attributes", [])
        if a.get("name") and _attribute_matches(a["name"], attr_name)
    ]
    if not matches:
        return None, f"{where}: attribute '{spec}' not found on class '{owner_name}'"
    if len(matches) > 1:
        return None, f"{where}: attribute '{spec}' matches {len(matches)} attributes; be specific"
    return {"owner": owner, "attribute": matches[0]}, None


def _resolve_stereotype(target: dict, index: dict, where: str) -> tuple[dict | None, str | None]:
    name = target.get("stereotype", "")
    wanted_file = target.get("file")
    matches = [
        rec
        for rec in index.get("stereotypes", [])
        if rec.get("name") == name and (not wanted_file or rec.get("file") == wanted_file)
    ]
    if not matches:
        return None, f"{where}: stereotype '{name}' not found" + (
            f" in {wanted_file}" if wanted_file else ""
        )
    if len(matches) > 1:
        files = sorted({rec.get("file", "?") for rec in matches})
        return None, f"{where}: stereotype '{name}' is ambiguous across {files}; set file"
    return matches[0], None


def resolve_target(target: dict, index: dict, where: str) -> tuple[dict, list[str]]:
    """Resolve one mapping target.

    Return (coverage keys, findings). Coverage keys use the forms
    ``class:<name>``, ``attr:<Owner>.<attr>``, ``stereo:<name>``,
    ``ext:<Stereotype>.<property>``, ``assoc:<name>``, ``enum:<name>``,
    and ``enumlit:<Enum>.<literal>``.
    """
    keys: list[str] = []
    kind = next(key for key in _TARGET_KINDS if key in target)
    if kind == "class":
        owner, error = _resolve_class(target, index, where)
        if owner is None:
            return [], [error or where]
        keys.append(f"class:{owner['name']}")
    elif kind == "attribute":
        resolved, error = _resolve_attribute(target, index, where)
        if resolved is None:
            return [], [error or where]
        owner, attr = resolved["owner"], resolved["attribute"]
        keys.append(f"attr:{owner['name']}.{attr['name']}")
        keys.append(f"class:{owner['name']}")
        association = (attr.get("association") or {}).get("name")
        if association:
            keys.append(f"assoc:{association}")
    elif kind == "stereotype":
        record, error = _resolve_stereotype(target, index, where)
        if record is None:
            return [], [error or where]
        keys.append(f"stereo:{record['name']}")
    elif kind == "extension-property":
        spec = target["extension-property"]
        record, error = _resolve_stereotype({"stereotype": spec["stereotype"]}, index, where)
        if record is None:
            return [], [error or where]
        if not any(prop.get("name") == spec["name"] for prop in record.get("properties", [])):
            return [], [
                f"{where}: extension property '{spec['name']}' not found on "
                f"stereotype '{spec['stereotype']}'"
            ]
        keys.append(f"ext:{spec['stereotype']}.{spec['name']}")
        keys.append(f"stereo:{spec['stereotype']}")
    elif kind == "association":
        name = target["association"]
        wanted_file = target.get("file")
        matches = [
            rec
            for rec in index.get("associations", [])
            if rec.get("name") == name and (not wanted_file or rec.get("file") == wanted_file)
        ]
        if not matches:
            return [], [
                f"{where}: association '{name}' not found"
                + (f" in {wanted_file}" if wanted_file else "")
            ]
        if len(matches) > 1:
            files = sorted({rec.get("file", "?") for rec in matches})
            return [], [f"{where}: association '{name}' is ambiguous across {files}; set file"]
        keys.append(f"assoc:{name}")
    elif kind == "enumeration":
        name = target["enumeration"]
        wanted_file = target.get("file")
        matches = [
            rec
            for rec in index.get("enumerations", [])
            if rec.get("name") == name and (not wanted_file or rec.get("file") == wanted_file)
        ]
        if not matches:
            return [], [
                f"{where}: enumeration '{name}' not found"
                + (f" in {wanted_file}" if wanted_file else "")
            ]
        if len(matches) > 1:
            files = sorted({rec.get("file", "?") for rec in matches})
            return [], [f"{where}: enumeration '{name}' is ambiguous across {files}; set file"]
        keys.append(f"enum:{name}")
        for literal in matches[0].get("literals", []):
            if literal.get("name"):
                keys.append(f"enumlit:{name}.{literal['name']}")
    elif kind == "named-element":
        # UML NamedElement name and documentation: outside the RAAML
        # packages, accepted as external by design (ADR-10). Only the two
        # documented values are valid; anything else is a mapping defect.
        value = target["named-element"]
        if value not in NAMED_ELEMENTS:
            return [], [
                f"{where}: unknown named-element '{value}'; use one of {sorted(NAMED_ELEMENTS)}"
            ]
        return ["external"], []
    return keys, []


# ---------------------------------------------------------------------------
# Coverage
# ---------------------------------------------------------------------------


def _in_scope(index: dict) -> set[str]:
    """Every element that must be mapped or explicitly excluded."""
    scope: set[str] = set()
    for record in index.get("classes", []):
        if not record.get("name"):
            continue
        scope.add(f"class:{record['name']}")
        for attr in record.get("attributes", []):
            if attr.get("name"):
                scope.add(f"attr:{record['name']}.{attr['name']}")
    for record in index.get("stereotypes", []):
        if not record.get("name"):
            continue
        scope.add(f"stereo:{record['name']}")
        for prop in record.get("properties", []):
            name = prop.get("name")
            if name and not name.startswith("base_"):
                scope.add(f"ext:{record['name']}.{name}")
    for record in index.get("enumerations", []):
        if not record.get("name"):
            continue
        scope.add(f"enum:{record['name']}")
        for literal in record.get("literals", []):
            if literal.get("name"):
                scope.add(f"enumlit:{record['name']}.{literal['name']}")
    for record in index.get("associations", []):
        if record.get("name"):
            scope.add(f"assoc:{record['name']}")
    return scope


def _ancestors(index: dict) -> dict[str, set[str]]:
    """Transitive ancestor class names, by class name."""
    parents: dict[str, list[str]] = {}
    for record in index.get("classes", []):
        name = record.get("name")
        if not name:
            continue
        parents[name] = [
            gen["name"]
            for gen in record.get("generalizations", [])
            if isinstance(gen, dict) and gen.get("name")
        ]
    ancestors: dict[str, set[str]] = {}

    def walk(name: str, seen: set[str]) -> set[str]:
        if name in ancestors:
            return ancestors[name]
        if name in seen:
            return set()
        seen = seen | {name}
        result: set[str] = set()
        for parent in parents.get(name, []):
            result.add(parent)
            result |= walk(parent, seen)
        ancestors[name] = result
        return result

    for name in parents:
        walk(name, set())
    return ancestors


def _exclusion_keys(item: dict, index: dict, where: str) -> tuple[set[str], list[str]]:
    """Resolve an exclusion entry to the keys it removes from coverage."""
    keys: set[str] = set()
    findings: list[str] = []
    if "class" in item:
        owner, error = _resolve_class(item, index, where)
        if owner is None:
            return set(), [error or where]
        keys.add(f"class:{owner['name']}")
        for attr in owner.get("attributes", []):
            if attr.get("name"):
                keys.add(f"attr:{owner['name']}.{attr['name']}")
    elif "attribute" in item:
        spec = item["attribute"]
        owner_name, _, attr_name = spec.rpartition(".")
        owner, error = _resolve_class({"class": owner_name, "file": item.get("file")}, index, where)
        if owner is None:
            return set(), [error or where]
        matches = [
            a
            for a in owner.get("attributes", [])
            if a.get("name") and _attribute_matches(a["name"], attr_name)
        ]
        if not matches:
            return set(), [f"{where}: exclusion attribute '{spec}' not found"]
        if len(matches) > 1:
            return set(), [
                f"{where}: exclusion attribute '{spec}' matches {len(matches)} "
                "attributes; be specific"
            ]
        keys.add(f"attr:{owner['name']}.{matches[0]['name']}")
    elif "stereotype" in item:
        record, error = _resolve_stereotype(item, index, where)
        if record is None:
            return set(), [error or where]
        keys.add(f"stereo:{record['name']}")
        for prop in record.get("properties", []):
            name = prop.get("name")
            if name and not name.startswith("base_"):
                keys.add(f"ext:{record['name']}.{name}")
    elif "extension-property" in item:
        spec = item["extension-property"]
        keys.add(f"ext:{spec['stereotype']}.{spec['name']}")
    elif "association" in item:
        keys.add(f"assoc:{item['association']}")
    elif "enumeration" in item:
        name = item["enumeration"]
        record = next(
            (rec for rec in index.get("enumerations", []) if rec.get("name") == name), None
        )
        if record is None:
            return set(), [f"{where}: exclusion enumeration '{name}' not found"]
        keys.add(f"enum:{name}")
        for literal in record.get("literals", []):
            if literal.get("name"):
                keys.add(f"enumlit:{name}.{literal['name']}")
    return keys, findings


# ---------------------------------------------------------------------------
# The check
# ---------------------------------------------------------------------------


def check(mapping: dict, schemas: dict[str, dict], index: dict) -> Report:
    """Run the conformance check and return the report."""
    report = Report()
    report.fields = {
        schema_id(name): collect_fields(doc, name, schemas) for name, doc in sorted(schemas.items())
    }

    mapping_schemas = mapping.get("schemas", {})
    known_ids = {schema_id(name) for name in schemas}
    mapping_fields: dict[tuple[str, str], dict] = {}
    covered: set[str] = set()
    external = 0
    targets_total = 0

    for key, entry in sorted(mapping_schemas.items()):
        if key not in known_ids:
            report.broken.append(f"mapping section '{key}' has no schema file")
            continue
        for path, field_entry in sorted(entry.get("fields", {}).items()):
            if path not in report.fields[key]:
                report.broken.append(
                    f"{key} / {path}: mapping entry for a field path the schema does not define"
                )
                continue
            mapping_fields[(key, path)] = field_entry

    # Unmapped fields: every extracted path needs an entry.
    for key, paths in sorted(report.fields.items()):
        for path in sorted(paths):
            if (key, path) not in mapping_fields:
                report.unmapped.append(f"{key}: {path}")

    # Resolve every target and collect coverage.
    for (key, path), field_entry in sorted(mapping_fields.items()):
        where = f"{key} / {path}"
        if field_entry.get("document_identification"):
            if field_entry.get("maps_to"):
                report.mismatches.append(f"{where}: document identification combined with maps_to")
            report.stats["doc"] = report.stats.get("doc", 0) + 1
            continue
        targets = field_entry.get("maps_to") or []
        if not targets:
            report.unmapped.append(f"{where}: no maps_to and no document identification")
            continue
        for target in targets:
            targets_total += 1
            keys, findings = resolve_target(target, index, where)
            report.broken.extend(findings)
            if keys == ["external"]:
                external += 1
            else:
                covered.update(keys)

    # Value checks.
    for (key, path), field_entry in sorted(mapping_fields.items()):
        info = report.fields[key][path]
        values = field_entry.get("values")
        enum_name = field_entry.get("values_enumeration")
        if values is None and enum_name is None:
            continue
        report.stats["values"] = report.stats.get("values", 0) + 1
        if values is not None:
            target_names = {
                target[kind]
                for target in field_entry.get("maps_to", [])
                for kind in ("class", "stereotype")
                if kind in target
            }
            if set(values) != target_names:
                report.mismatches.append(
                    f"{key} / {path}: values {sorted(values)} do not match the "
                    f"class/stereotype targets {sorted(target_names)}"
                )
            if not info.enums:
                report.mismatches.append(
                    f"{key} / {path}: values declared but the schema has no enum"
                )
            elif set(values) != set(info.enums):
                report.mismatches.append(
                    f"{key} / {path}: values {sorted(values)} differ from the "
                    f"schema enum {sorted(info.enums)}"
                )
        if enum_name is not None:
            record = next(
                (rec for rec in index.get("enumerations", []) if rec.get("name") == enum_name), None
            )
            if record is None:
                report.broken.append(f"{key} / {path}: values_enumeration '{enum_name}' not found")
            else:
                literals = {lit["name"] for lit in record.get("literals", []) if lit.get("name")}
                if not info.enums:
                    report.mismatches.append(
                        f"{key} / {path}: values_enumeration but the schema has no enum"
                    )
                elif set(info.enums) != literals:
                    report.mismatches.append(
                        f"{key} / {path}: schema enum {sorted(info.enums)} differs from "
                        f"enumeration '{enum_name}' literals {sorted(literals)}"
                    )

    # Exclusions.
    excluded: set[str] = set()
    for item in mapping.get("excluded", []):
        kind = next(k for k in _EXCLUSION_KEYS - {"reason"} if k in item)
        spec = item[kind]
        where = f"excluded {kind} {spec if isinstance(spec, str) else spec.get('name')}"
        keys, findings = _exclusion_keys(item, index, where)
        report.broken.extend(findings)
        excluded.update(keys)

    scope = _in_scope(index)
    # A contradiction is a direct mapping claim against an explicit
    # exclusion; exclusions win over inherited coverage by design.
    for kind in sorted(scope & covered & excluded):
        report.contradictions.append(f"{kind}: both mapped and excluded")

    # Inherited coverage: a class covered through its subclasses.
    ancestors = _ancestors(index)
    direct_classes = {k.split(":", 1)[1] for k in covered if k.startswith("class:")}
    inherited: set[str] = set()
    for name in ancestors:
        if name in direct_classes:
            inherited |= ancestors[name]
    covered |= {f"class:{name}" for name in inherited}

    report.uncovered = sorted(scope - covered - excluded)

    report.stats["targets"] = targets_total
    report.stats["external"] = external
    report.stats["mapped"] = len(mapping_fields)
    report.stats["covered"] = len(scope & covered)
    report.stats["excluded"] = len(scope & excluded)
    return report


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None, default_vendor: Path | None = None) -> int:
    """Run the conformance check command and return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--vendor-dir",
        type=Path,
        default=default_vendor or Path.cwd() / "vendor" / "omg-raaml",
        help="directory with the fetched XMI files",
    )
    parser.add_argument(
        "--schemas",
        type=Path,
        default=None,
        help="directory with the JSON schemas (default: the package schemas)",
    )
    parser.add_argument(
        "--mapping",
        type=Path,
        default=None,
        help="conformance mapping file (default: the package mapping)",
    )
    args = parser.parse_args(argv)

    try:
        schemas = load_schemas(args.schemas)
        mapping = load_mapping(args.mapping)
        index = metamodel.build_index(args.vendor_dir)
    except metamodel.MissingReferenceError as error:
        print(f"CONFORMANCE: SKIP\n  {error}", file=sys.stderr)
        return 2
    except (FileNotFoundError, MappingError) as error:
        print(f"CONFORMANCE: FAIL\n  {error}", file=sys.stderr)
        return 2

    report = check(mapping, schemas, index)
    print(report.render())
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
