# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""XMI parser that produces the OMG RAAML metamodel index.

Reads the fetched OMG RAAML XMI files and produces one JSON-compatible
index structure with the classes, attributes, associations,
generalizations, enumerations, stereotypes, tagged values, and constraints
that the packages define. The conformance checker and the instance
validator build on this index; see docs/TASKS.md.

The index is a derived artifact of the specification. The specification
license forbids posting copies on network computers (see ADR-8), so the
index is written into the git-ignored vendor directory and is never
committed (see ADR-9). Regenerate it after fetching the reference files:

    scripts/fetch-omg-specs.sh
    scripts/extract-metamodel-index.py

Command: scripts/extract-metamodel-index.py [--vendor-dir DIR] [--output FILE]
  --vendor-dir  Directory with the fetched XMI files.
                Default: vendor/omg-raaml/ under the current directory.
  --output      Output JSON file. Default: <vendor-dir>/metamodel-index.json
"""

import argparse
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

XMI_NS = "http://www.omg.org/spec/XMI/20131001"
A_ID = f"{{{XMI_NS}}}id"
A_TYPE = f"{{{XMI_NS}}}type"
A_IDREF = f"{{{XMI_NS}}}idref"

RAAML_NS_PREFIX = "https://www.omg.org/spec/RAAML/"
SYSML_NS_MARKER = "SysML"

DEFAULT_FILES = (
    "CoreRAAML.xmi",
    "CoreRAAMLLib.xmi",
    "GeneralRAAML.xmi",
    "GeneralRAAMLLib.xmi",
    "FTA.xmi",
    "FTALib.xmi",
    "FMEA.xmi",
    "FMEALib.xmi",
)

CONTAINER_KINDS = ("uml:Package", "uml:Profile")
MEMBER_KINDS = (
    "uml:Class",
    "uml:Enumeration",
    "uml:Stereotype",
    "uml:Association",
    "uml:Extension",
    "uml:PackageImport",
    "uml:ProfileApplication",
)


class MissingReferenceError(FileNotFoundError):
    """Raised when one or more XMI reference files are not fetched."""

    def __init__(self, missing: list[str]) -> None:
        self.missing = missing
        super().__init__("missing reference files: " + ", ".join(missing))


def split_tag(tag: str) -> tuple[str, str]:
    """Split an ElementTree tag into (namespace, local name)."""
    if tag.startswith("{"):
        ns, _, local_name = tag[1:].partition("}")
        return ns, local_name
    return "", tag


def local(tag: str) -> str:
    return split_tag(tag)[1]


def child(el, name: str):
    """First direct child element with the given local name, or None."""
    for c in el:
        if local(c.tag) == name:
            return c
    return None


def children(el, name: str):
    return [c for c in el if local(c.tag) == name]


def ref_id(idx: dict, ref: str | None):
    """Resolve an xmi:id reference against the cross-file index."""
    if ref is None:
        return None
    entry = idx.get(ref)
    if entry is None:
        return {"id": ref, "resolved": False}
    return {
        "id": ref,
        "name": entry["name"],
        "kind": entry["kind"],
        "file": entry["file"],
        "resolved": True,
    }


def ref_href(idx: dict, href: str | None):
    """Resolve an href reference; RAAML fragments resolve like id refs."""
    if not href:
        return None
    fragment = href.split("#", 1)[1] if "#" in href else ""
    if fragment and fragment in idx:
        ref = ref_id(idx, fragment)
        ref["href"] = href
        return ref
    return {"href": href, "resolved": False}


def collect_id_map(parsed: list[tuple[str, ET.Element]]) -> tuple[dict, int]:
    """Build the cross-file map xmi:id -> {name, kind, file}."""
    idx: dict[str, dict] = {}
    duplicates = 0
    for fname, root in parsed:
        for el in root.iter():
            ident = el.get(A_ID)
            if not ident:
                continue
            if ident in idx:
                duplicates += 1
                continue
            idx[ident] = {
                "name": el.get("name"),
                "kind": el.get(A_TYPE) or local(el.tag),
                "file": fname,
            }
    return idx, duplicates


def type_ref(prop, idx: dict):
    """Type of a Property: an id attribute or a <type href> child."""
    ref = prop.get("type")
    if ref:
        return ref_id(idx, ref)
    type_el = child(prop, "type")
    if type_el is not None and type_el.get("href"):
        return ref_href(idx, type_el.get("href"))
    return None


def multiplicity(prop) -> dict:
    """Lower and upper bounds as stated in the XMI file.

    Null when the file does not state a bound; '*' means unlimited.
    """
    lower = None
    upper = None
    lower_el = child(prop, "lowerValue")
    if lower_el is not None:
        value = lower_el.get("value")
        lower = int(value) if value is not None else 0
    upper_el = child(prop, "upperValue")
    if upper_el is not None:
        value = upper_el.get("value")
        if value is None:
            value = "*" if "Unlimited" in (upper_el.get(A_TYPE) or "") else "0"
        try:
            upper = int(value)
        except ValueError:
            upper = value
    return {"lower": lower, "upper": upper}


def generalizations(el, idx: dict) -> list:
    gens = []
    for gen_el in children(el, "generalization"):
        general = gen_el.get("general")
        if general:
            gens.append(ref_id(idx, general))
        else:
            general_child = child(gen_el, "general")
            if general_child is not None:
                gens.append(ref_href(idx, general_child.get("href")))
    return gens


def property_rec(prop, fname: str, path: list, owner: str | None, idx: dict) -> dict:
    kind = prop.get(A_TYPE)
    rec = {
        "id": prop.get(A_ID),
        "name": prop.get("name"),
        "file": fname,
        "package": list(path),
        "kind": "port" if kind == "uml:Port" else "property",
        "visibility": prop.get("visibility"),
        "aggregation": prop.get("aggregation"),
        "type": type_ref(prop, idx),
        "multiplicity": multiplicity(prop),
        "association": ref_id(idx, prop.get("association")),
        "owner": owner,
        "documentation": None,
    }
    return rec


def element_rec(el, fname: str, path: list) -> dict:
    return {
        "id": el.get(A_ID),
        "name": el.get("name"),
        "file": fname,
        "package": list(path),
        "abstract": el.get("isAbstract") == "true",
        "documentation": None,
    }


def constraint_rec(el, fname: str, path: list, idx: dict) -> dict:
    constrained = child(el, "constrainedElement")
    constrained_ref = None
    if constrained is not None:
        if constrained.get(A_IDREF):
            constrained_ref = ref_id(idx, constrained.get(A_IDREF))
        else:
            constrained_ref = ref_href(idx, constrained.get("href"))
    spec = child(el, "specification")
    body = None
    language = None
    if spec is not None:
        body_el = child(spec, "body")
        if body_el is not None:
            body = body_el.text or ""
        language_el = child(spec, "language")
        if language_el is not None:
            language = (language_el.text or "").strip() or None
    return {
        "id": el.get(A_ID),
        "name": el.get("name"),
        "file": fname,
        "package": list(path),
        "constrained_element": constrained_ref,
        "language": language,
        "body": body,
        "documentation": None,
    }


def comment_rec(el, fname: str, idx: dict) -> dict:
    annotated = child(el, "annotatedElement")
    target = None
    if annotated is not None:
        if annotated.get(A_IDREF):
            target = ref_id(idx, annotated.get(A_IDREF))
        else:
            target = ref_href(idx, annotated.get("href"))
    return {
        "id": el.get(A_ID),
        "file": fname,
        "body": el.get("body"),
        "annotated_element": target,
    }


def collect_profile_names(parsed: list[tuple[str, ET.Element]]) -> dict[str, str]:
    """Map profile URI to profile name across all files."""
    names: dict[str, str] = {}
    for _, root in parsed:
        for el in root.iter():
            if el.get(A_TYPE) == "uml:Profile" and el.get("URI"):
                names[el.get("URI")] = el.get("name")
    return names


def extract_file(fname: str, root: ET.Element, idx: dict, profile_names: dict) -> dict:
    """Extract all records that one XMI file defines."""
    out: dict[str, list] = {
        "packages": [],
        "imports": [],
        "profile_applications": [],
        "classes": [],
        "enumerations": [],
        "stereotypes": [],
        "associations": [],
        "extensions": [],
        "constraints": [],
        "tagged_values": [],
        "stereotype_applications": [],
    }
    prop_map: dict[str, dict] = {}
    comments: list[dict] = []
    seen_constraints: set[str] = set()
    seen_comments: set[str] = set()

    def walk(el, path: list) -> None:
        for c in el:
            kind = c.get(A_TYPE)
            if kind in CONTAINER_KINDS:
                name = c.get("name")
                out["packages"].append(
                    {
                        "id": c.get(A_ID),
                        "name": name,
                        "kind": "profile" if kind == "uml:Profile" else "package",
                        "uri": c.get("URI"),
                        "file": fname,
                        "parent": list(path) if path else None,
                        "documentation": None,
                    }
                )
                walk(c, path + [name])
            elif kind == "uml:Class":
                rec = element_rec(c, fname, path)
                rec["attributes"] = []
                for prop in children(c, "ownedAttribute"):
                    pkind = prop.get(A_TYPE)
                    if pkind not in ("uml:Property", "uml:Port"):
                        continue
                    prec = property_rec(prop, fname, path, rec["id"], idx)
                    rec["attributes"].append(prec)
                    if prec["id"]:
                        prop_map[prec["id"]] = prec
                rec["generalizations"] = generalizations(c, idx)
                out["classes"].append(rec)
            elif kind == "uml:Stereotype":
                rec = element_rec(c, fname, path)
                rec["properties"] = []
                for prop in children(c, "ownedAttribute"):
                    pkind = prop.get(A_TYPE)
                    if pkind not in ("uml:Property", "uml:Port"):
                        continue
                    prec = property_rec(prop, fname, path, rec["id"], idx)
                    rec["properties"].append(prec)
                    if prec["id"]:
                        prop_map[prec["id"]] = prec
                rec["generalizations"] = generalizations(c, idx)
                out["stereotypes"].append(rec)
            elif kind == "uml:Enumeration":
                rec = element_rec(c, fname, path)
                rec["literals"] = []
                for literal in children(c, "ownedLiteral"):
                    spec = child(literal, "specification")
                    value = None
                    if spec is not None and spec.get("value") is not None:
                        try:
                            value = float(spec.get("value"))
                        except ValueError:
                            value = spec.get("value")
                    rec["literals"].append(
                        {
                            "id": literal.get(A_ID),
                            "name": literal.get("name"),
                            "specification_value": value,
                        }
                    )
                rec["generalizations"] = generalizations(c, idx)
                out["enumerations"].append(rec)
            elif kind == "uml:Association":
                rec = element_rec(c, fname, path)
                rec["members"] = [ref_id(idx, m.get(A_IDREF)) for m in children(c, "memberEnd")]
                rec["owned_ends"] = []
                for end in children(c, "ownedEnd"):
                    prec = property_rec(end, fname, path, rec["id"], idx)
                    rec["owned_ends"].append(prec)
                    if prec["id"]:
                        prop_map[prec["id"]] = prec
                out["associations"].append(rec)
            elif kind == "uml:Extension":
                members = [m.get(A_IDREF) for m in children(c, "memberEnd")]
                owned_end = child(c, "ownedEnd")
                stereotype_ref = None
                owned_end_id = None
                if owned_end is not None:
                    owned_end_id = owned_end.get(A_ID)
                    stereotype_ref = ref_id(idx, owned_end.get("type"))
                rec = {
                    "id": c.get(A_ID),
                    "file": fname,
                    "package": list(path),
                    "members": members,
                    "stereotype": stereotype_ref,
                    "base_member": None,
                    "base_property": None,
                    "documentation": None,
                }
                for m in members:
                    if m != owned_end_id:
                        rec["base_member"] = m
                        break
                out["extensions"].append(rec)
            elif kind == "uml:PackageImport":
                imported = child(c, "importedPackage")
                out["imports"].append(
                    {
                        "id": c.get(A_ID),
                        "file": fname,
                        "package": list(path),
                        "role": local(c.tag),
                        "imported": ref_href(
                            idx, imported.get("href") if imported is not None else None
                        ),
                        "documentation": None,
                    }
                )
            elif kind == "uml:ProfileApplication":
                applied = child(c, "appliedProfile")
                out["profile_applications"].append(
                    {
                        "id": c.get(A_ID),
                        "file": fname,
                        "package": list(path),
                        "applied_profile": ref_href(
                            idx, applied.get("href") if applied is not None else None
                        ),
                        "documentation": None,
                    }
                )

    # The root element of each file is the package or profile it defines.
    # Other top-level elements (MOF tags, stereotype applications) are
    # handled by the sweeps below.
    for top in root:
        kind = top.get(A_TYPE)
        if kind in CONTAINER_KINDS and local(top.tag) in ("Profile", "Package"):
            out["packages"].append(
                {
                    "id": top.get(A_ID),
                    "name": top.get("name"),
                    "kind": "profile" if kind == "uml:Profile" else "package",
                    "uri": top.get("URI"),
                    "file": fname,
                    "parent": None,
                    "documentation": None,
                }
            )
            walk(top, [top.get("name")])

    # Sweeps over every element: constraints, comments, MOF tags, and the
    # stereotype applications that carry no xmi:type attribute.
    for el in root.iter():
        kind = el.get(A_TYPE)
        ident = el.get(A_ID)
        if kind == "uml:Constraint":
            if ident in seen_constraints:
                continue
            seen_constraints.add(ident)
            out["constraints"].append(constraint_rec(el, fname, [], idx))
        elif kind == "uml:Comment":
            if ident in seen_comments:
                continue
            seen_comments.add(ident)
            comments.append(comment_rec(el, fname, idx))
        elif kind == "mofext:Tag":
            out["tagged_values"].append(
                {
                    "id": ident,
                    "file": fname,
                    "name": el.get("name"),
                    "value": el.get("value"),
                    "element": ref_id(idx, el.get("element")),
                }
            )
        elif kind is None:
            ns, name = split_tag(el.tag)
            base = el.get("base_Class")
            if base and (ns.startswith(RAAML_NS_PREFIX) or SYSML_NS_MARKER in ns):
                out["stereotype_applications"].append(
                    {
                        "id": ident,
                        "file": fname,
                        "profile": profile_names.get(ns, "SysML" if SYSML_NS_MARKER in ns else ns),
                        "stereotype": name,
                        "base_element": ref_id(idx, base),
                    }
                )

    # Resolve the base property of each extension (the metaclass the
    # stereotype applies to) and attach it to the stereotype record.
    stere_by_id = {s["id"]: s for s in out["stereotypes"]}
    for ext in out["extensions"]:
        base_member = ext["base_member"]
        if base_member:
            prop = prop_map.get(base_member)
            ext["base_property"] = (
                {"id": base_member, "name": prop["name"], "type": prop["type"]}
                if prop
                else {"id": base_member, "name": None, "type": None}
            )
        stereotype = ext["stereotype"]
        if stereotype and stereotype.get("resolved"):
            target = stere_by_id.get(stereotype["id"])
            if target is not None:
                target.setdefault("extension_bases", []).append(ext["base_property"])

    # Attach comment bodies as documentation; keep unattached comments.
    doc_map: dict[str, list[str]] = {}
    unattached: list[dict] = []
    for comment in comments:
        body = comment.pop("body", None)
        if not body:
            continue
        target = comment.get("annotated_element")
        target_id = target.get("id") if target else None
        if target_id:
            doc_map.setdefault(target_id, []).append(body)
        else:
            unattached.append(comment)

    def attachDocumentation(records) -> None:
        for rec in records:
            docs = doc_map.get(rec.get("id"))
            if docs:
                rec["documentation"] = "\n\n".join(docs)

    for key, records in out.items():
        if key in ("tagged_values", "stereotype_applications"):
            continue
        attachDocumentation(records)
        for rec in records:
            for field in ("attributes", "properties", "owned_ends"):
                if field in rec:
                    attachDocumentation(rec[field])

    out["_comments"] = unattached
    out["_comment_count"] = len(comments)
    out["_prop_count"] = len(prop_map)
    return out


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def missing_files(vendor_dir: Path, files=DEFAULT_FILES) -> list[str]:
    """Names of the reference files that vendor_dir does not hold."""
    return [f for f in files if not (vendor_dir / f).is_file()]


def build_index(vendor_dir: Path, files=DEFAULT_FILES) -> dict:
    """Parse the XMI files in vendor_dir and return the metamodel index."""
    missing = missing_files(vendor_dir, files)
    if missing:
        raise MissingReferenceError(missing)

    parsed: list[tuple[str, ET.Element]] = []
    for fname in files:
        path = vendor_dir / fname
        parsed.append((fname, ET.parse(path).getroot()))

    idx, duplicate_ids = collect_id_map(parsed)
    profile_names = collect_profile_names(parsed)

    index: dict = {
        "meta": {
            "generator": "raaml.metamodel (scripts/extract-metamodel-index.py)",
            "specification": ("OMG RAAML 20240219 metamodel packages (RAAML 1.1, formal/24-12-01)"),
            "source_files": {fname: sha256_of(vendor_dir / fname) for fname, _ in parsed},
            "notes": [
                "Multiplicity bounds are null when the XMI file does not "
                "state them; '*' means unlimited (UML defaults apply).",
                "The 8 XMI files contain no uml:TaggedValue elements. The "
                "mofext:Tag entries under 'tagged_values' are namespace "
                "prefix markers. Stereotype extension properties (see "
                "stereotypes[].properties) carry the tagged-value role.",
                "Constraints include OCL 2.0 invariants and the JavaScript "
                "gate semantics of the FTA library; see the language field.",
                "An enumeration literal without a specification_value uses "
                "the UML default (0.0 for Real).",
                "References with 'resolved': false point outside the 8 "
                "RAAML packages (for example into UML or SysML).",
            ],
        },
        "packages": [],
        "imports": [],
        "profile_applications": [],
        "classes": [],
        "enumerations": [],
        "stereotypes": [],
        "associations": [],
        "extensions": [],
        "constraints": [],
        "tagged_values": [],
        "stereotype_applications": [],
        "comments": [],
        "stats": {},
    }

    per_file_stats: dict[str, dict] = {}
    for fname, root in parsed:
        extracted = extract_file(fname, root, idx, profile_names)
        unattached = extracted.pop("_comments")
        comment_count = extracted.pop("_comment_count")
        prop_count = extracted.pop("_prop_count")
        for key, records in extracted.items():
            index[key].extend(records)
        index["comments"].extend(unattached)
        per_file_stats[fname] = {key: len(records) for key, records in extracted.items()}
        per_file_stats[fname]["properties"] = prop_count
        per_file_stats[fname]["comments_total"] = comment_count

    index["stats"] = {
        "files": per_file_stats,
        "totals": {
            key: len(index[key])
            for key in (
                "packages",
                "imports",
                "profile_applications",
                "classes",
                "enumerations",
                "stereotypes",
                "associations",
                "extensions",
                "constraints",
                "tagged_values",
                "stereotype_applications",
                "comments",
            )
        },
        "duplicate_ids": duplicate_ids,
        "unresolved_references": count_unresolved(index),
    }
    return index


def count_unresolved(index: dict) -> int:
    """Count reference fields that point outside the 8 RAAML packages."""

    def walk(node):
        count = 0
        if isinstance(node, dict):
            if node.get("resolved") is False:
                count += 1
            for value in node.values():
                count += walk(value)
        elif isinstance(node, list):
            for value in node:
                count += walk(value)
        return count

    body = {k: v for k, v in index.items() if k not in ("meta", "stats")}
    return walk(body)


def write_index(index: dict, output: Path) -> None:
    """Write the index as JSON to output."""
    output.write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None, default_vendor: Path | None = None) -> int:
    """Run the index extraction command and return the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--vendor-dir",
        type=Path,
        default=default_vendor or Path.cwd() / "vendor" / "omg-raaml",
        help="directory with the fetched XMI files",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="output JSON file (default: <vendor-dir>/metamodel-index.json)",
    )
    args = parser.parse_args(argv)

    missing = missing_files(args.vendor_dir)
    if missing:
        print("error: missing reference files: " + ", ".join(missing), file=sys.stderr)
        print(
            "run scripts/fetch-omg-specs.sh first; the reference files are "
            "fetched on demand and are not part of the repository",
            file=sys.stderr,
        )
        return 1

    output = args.output or (args.vendor_dir / "metamodel-index.json")
    index = build_index(args.vendor_dir)
    write_index(index, output)

    totals = index["stats"]["totals"]
    print(f"wrote: {output}")
    print(
        "packages: {packages}  classes: {classes}  stereotypes: {stereotypes}  "
        "associations: {associations}  enumerations: {enumerations}  "
        "constraints: {constraints}  tagged values: {tagged_values}  "
        "stereotype applications: {stereotype_applications}  "
        "unattached comments: {comments}  unresolved references: "
        "{unresolved}".format(**totals, unresolved=index["stats"]["unresolved_references"])
    )
    return 0
