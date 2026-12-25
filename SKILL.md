---
name: raaml
description: Create, read, validate, and render diagrams for OMG RAAML fault tree analysis (FTA) and failure mode and effects analysis (FMEA) YAML files with the raaml tools. Use this skill when you write, review, or validate an FTA or FMEA YAML analysis file, when you render an analysis as a diagram, when you need the format rules, or when you need the project's conformance claims about the OMG RAAML specification.
license: MIT
---

# RAAML Skill

This project is the raaml skill. It reads and writes YAML analysis files
that express one Fault Tree Analysis or one Failure Mode and Effects
Analysis, aligned with the OMG RAAML 1.1 metamodels (formal/24-12-01).

The skill directory is the repository root: the directory that contains
this `SKILL.md`. All paths in this skill are relative to it. The format
rules are the normative documents in `docs/formats/`. The tools are the
`raaml` command and the script wrappers in `scripts/`.

## Scope

- One FTA YAML file is one `FTATree` with named events and gates.
- One FMEA YAML file is one `FMEAItem` with its failure mode, causes,
  effects, and RPN calculation. A multi-item study is a set of files.
- Both formats are closed: unknown keys are not permitted.
- The `kind` values and enumeration literals are metamodel element names
  verbatim. Do not translate, shorten, or lowercase them.

## Set up the environment

Use the Python 3.12+ virtual environment at the skill root (the
directory that contains this `SKILL.md`):

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

For development work (the tests, linter, and formatter), install the
development tools instead with `.venv/bin/pip install -e ".[dev]"`.
The dev-environment skill (`docs/skills/dev-environment/SKILL.md`) gives
the full procedure.

Run the commands below from the activated environment
(`source .venv/bin/activate`), or call `.venv/bin/raaml` directly when
the environment is not activated.

## Create an FTA YAML file

1. Optionally write the template: `raaml new fta my-analysis.yaml`. The
   template passes the validator; edit the names and the descriptions.
2. Read the format definition `docs/formats/fta-yaml.md`. It states the
   document structure, the event kinds, the gate kinds, the transfer
   nodes, the probability rules, the well-formedness rules, and the
   mapping table to the OMG metamodel.
3. Start from the normative example `tests/golden/valid/fuel-supply-fta.yaml`,
   or the minimal example `tests/golden/valid/minimal-fta.yaml`.
4. Set `format: fta-1.0`. The required top-level keys are `format`,
   `tree`, and `events`. The key `gates` is optional; a tree with a
   single event needs no gates. No other keys are permitted.
5. Give every event and gate a unique kebab-case name. Every reference
   between elements uses the exact name as the key.
6. Put exactly one event of `kind: TopEvent` in `events`, and name it as
   `tree.topEvent`.
7. Carry the copyright header as a YAML comment, as the example files do.

## Create an FMEA YAML file

1. Optionally write the template: `raaml new fmea my-analysis.yaml`.
2. Read the format definition `docs/formats/fmea-yaml.md`.
3. Start from the normative example
   `tests/golden/valid/fuel-pump-fmea.yaml`.
4. Set `format: fmea-1.0`. The required top-level keys are `format`,
   `item`, and `failureMode`. The keys `causes`, `effects`, and `rpn`
   are optional; `causes` and `effects` are not empty when present.
   No other keys are permitted.
5. Use one of the seven function failure kinds of the FMEA Library as
   the failure mode `kind` value.
6. When you record an RPN, obey the formula `RPN = SEV * DET * OCC`.
   The validator checks the formula where it is decidable.

## Use the shared situation vocabulary

The shared CoreRAAML and GeneralRAAML concepts (situations,
`IDCarrier` identification, `causes` edges, `relevantTo` and `violates`
links, controlling measures) are defined once in
`docs/formats/shared-yaml.md`. The `situations` block belongs to the
standalone situation format, a separate document type. The closed
`fta-1.0` and `fmea-1.0` formats have no `situations` key: both formats
express their own situations through their dedicated blocks.
The invalid files `tests/golden/invalid/situation-cause-unknown.yaml`
and `tests/golden/invalid/situation-cycle.yaml` show the two cause
rules the validator enforces: a cause must name a situation in the same
`situations` map, and the causal graph must be acyclic.

## Read an analysis file

- The `format` key names the format version: `fta-1.0` or `fmea-1.0`.
- Every field maps to a metamodel element in the mapping table of the
  format document. The mapping table is normative.
- A field without a metamodel counterpart is documented as document
  identification.

## Validate an analysis file

Run the instance validator on one or more YAML files:

```bash
raaml validate analysis.yaml
```

The script wrapper `scripts/validate.py FILE...` runs the same
validator with the repository vendor directory as the default.

The validator checks three layers (ADR-17):

1. The JSON Schema of the format: types, multiplicities, and the closed
   structure.
2. The well-formedness rules that the schemas cannot express: reference
   integrity, the single top event, acyclicity, the transfer-node
   constraint, and the RPN formula.
3. The metamodel kind cross-check, when the OMG reference files are
   fetched. The check skips with a note when they are not fetched.

To enable the kind cross-check, fetch the reference files first:

```bash
scripts/fetch-omg-specs.sh
raaml validate analysis.yaml
```

Exit code: 0 when every file passes, 1 when any file reports findings,
2 when the schemas are missing or malformed.

## Render a diagram

Render a validated analysis file as a diagram:

```bash
raaml diagram examples/ledger-sync-fta.yaml --format html --out diagram.html
```

The command validates the file first with the same instance validator as
`raaml validate`, then renders the diagram. The `--format` flag chooses
the output:

- `html` (the default): a standalone HTML document with inline SVG and a
  legend, with no external dependencies.
- `mermaid`: Mermaid flowchart code, for embedding in Markdown renderers
  that support Mermaid.
- `markdown`: a self-contained Markdown document with a Mermaid block and
  a legend.

The `--out` flag writes the output to the given file path, or into an
existing directory (as `<stem>.<ext>`, requiring distinct stems for
multiple inputs); without `--out`, the renderer prints to stdout. The
rendered example diagrams are in `examples/` (`ledger-sync-fta.html`
and `ledger-sync-fmea.html`).

The diagram rules are in `docs/formats/diagram-notation.md`: the
kind-to-symbol mapping table, the layout rules for the FTA tree and the
FMEA chain, and the output format rules. The symbol library in
`src/raaml/symbols/` holds the original SVG symbols (ADR-22); the symbol
conformance check `scripts/check-symbols.py` verifies their geometry
against the OMG stereotype icons when the reference files are fetched, and
skips with a note when they are not. The renderer itself has no runtime
dependencies beyond the package and works without the fetched reference
files (ADR-21).

Exit code: 0 on success, 1 when an analysis file fails validation, and 2
when a package input is missing or an output write fails.

## Check the conformance proof

The conformance checker proves that every schema field maps to a real
metamodel element and that every in-scope metamodel element is mapped or
explicitly excluded (ADR-16). It is a design-time check over the schemas
and the specification; it never runs against a model file:

```bash
scripts/fetch-omg-specs.sh
raaml conformance
```

The script wrapper `scripts/check-conformance.py` runs the same check.

## Boundaries

- The OMG reference files in `vendor/omg-raaml/` are fetched on demand
  and are never committed. The specification license forbids posting
  copies on network computers. See `vendor/omg-raaml/README.md`.
- The validator does not compute probabilities. It checks the recorded
  values and the RPN formula only (ADR-17).
- raaml is based on the OMG RAAML 1.1 specification. It does not claim
  conformance or compliance with the specification (ADR-18). Use the
  same wording in every document you write for this project.

## References

- Format definitions: `docs/formats/fta-yaml.md`,
  `docs/formats/fmea-yaml.md`, `docs/formats/shared-yaml.md`,
  `docs/formats/json-schemas.md`, `docs/formats/diagram-notation.md`
- Decisions: `docs/DECISIONS.md` (ADR-11 to ADR-23 cover the formats,
  the schemas, the validator, the claim wording, the CLI, the examples,
  the diagram rendering, the symbol provenance, and the layered HTML+SVG stage)
- Golden corpus: `tests/golden/valid/`, `tests/golden/invalid/`, and
  `tests/golden/diagram/`
- Examples: `examples/` — complete analyses of the ledger-sync project
  that the test suite validates, with their rendered HTML diagrams
- Governance: `AGENTS.md`
