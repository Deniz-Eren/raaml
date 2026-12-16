# Architecture

## Purpose

Describe the current architecture of raaml: its components, their tasks, and the directory structure.

## Structure

The document has a system overview, the directory structure, component descriptions, and the integration points.

## Formatting Rules

- Write about the current condition only. Put decisions in [DECISIONS.md](DECISIONS.md).
- Use code blocks for directory trees.
- Link to skill files for procedures. Do not write the procedures here.

---

## System Overview

raaml produces and checks Fault Tree Analysis (FTA) and Failure Mode and Effects Analysis (FMEA) files in YAML format. The YAML formats align with the OMG RAAML 1.1 metamodels. The alignment is proven by scripts that parse the OMG XMI reference files and compare them with the YAML schema definitions.

The project is in its early stage. The current components are the command line interface, the JSON Schema documents of the analysis formats, the conformance checker, the instance validator, the diagram renderer with the SVG symbol library and the symbol conformance check, the build and format agents, the specification fetch script, and the metamodel index extractor. The remaining planned work is in [docs/TASKS.md](TASKS.md).

## Directory Structure

```
/
├── AGENTS.md               ← Governance for AI agents
├── README.md               ← Entry point
├── CHANGELOG.md            ← Changes between versions
├── LICENSE.md              ← MIT License
├── SKILL.md                ← The raaml skill (root): the create, read, validate, and diagram workflow
├── .agent-scaffolding.yml  ← Scaffolding configuration
├── pyproject.toml          ← Package metadata, tool pins, ruff and pytest config
├── examples/               ← Example analyses and rendered diagrams of the ledger-sync project (ADR-20)
├── src/raaml/              ← The raaml package (CLI, metamodel parser, conformance checker, instance validator, diagram renderer)
│   ├── metamodel.py        ← XMI parser that produces the metamodel index
│   ├── conformance.py      ← Schema-to-metamodel conformance check
│   ├── conformance-mapping.yaml ← Field mapping and exclusion records
│   ├── validator.py        ← Instance validation of the analysis YAML files
│   ├── diagram.py          ← Diagram renderer: deterministic layouts and the HTML, Mermaid, and Markdown outputs
│   ├── symbol_check.py     ← Symbol conformance check against the OMG stereotype icons
│   ├── symbols/            ← The original SVG symbol library (package data, ADR-22)
│   ├── schemas/            ← The JSON Schema documents of the analysis formats
│   └── templates/          ← The template analysis files written by `raaml new`
├── tests/                  ← pytest tests
├── scripts/
│   ├── build-agent.sh      ← Build, test, and static analysis
│   ├── formatter-agent.sh  ← Format and lint check
│   ├── fetch-omg-specs.sh  ← Fetches the OMG reference files on demand
│   ├── extract-metamodel-index.py ← Extracts the metamodel index from the fetched XMI files
│   ├── check-conformance.py ← Runs the schema-to-metamodel conformance check
│   ├── check-symbols.py    ← Runs the symbol conformance check
│   ├── validate.py         ← Runs the instance validation of the analysis files
│   ├── install-git-hooks.sh
│   └── hooks/              ← Tracked pre-commit and commit-msg hooks
├── vendor/omg-raaml/       ← OMG reference files (fetched, never committed)
└── docs/
    ├── ARCHITECTURE.md     ← This file
    ├── DECISIONS.md        ← ADRs
    ├── CONVENTIONS.md      ← Names, formatting, copyright
    ├── TASKS.md            ← Task records
    ├── VISION.md           ← Mission and principles
    ├── THIRD-PARTY-NOTICES.md
    ├── formats/            ← YAML format and diagram notation definitions
    ├── agents/             ← Subagent definitions
    └── skills/             ← Agent skills
```

## Component Descriptions

| Component | Purpose |
|---|---|
| `SKILL.md` | The raaml skill at the repository root: the workflow to create, read, validate, and render diagrams for FTA and FMEA YAML files with the project tools |
| `examples/` | The example FTA and FMEA analyses of the ledger-sync project with their rendered HTML diagrams (`ledger-sync-fta.html`, `ledger-sync-fmea.html`); `tests/test_examples.py` validates the analyses and checks that the HTML outputs stay in sync on every run (see ADR-20, ADR-23) |
| `src/raaml/cli.py` | Command line interface: `raaml new {fta,fmea}` writes a template analysis file; `raaml validate`, `raaml conformance`, and `raaml diagram` delegate to the module commands (see ADR-19); `raaml` prints usage and version |
| `src/raaml/templates/` | The template FTA and FMEA YAML files written by `raaml new`; shipped as package data (see ADR-19) |
| `src/raaml/__main__.py` | `python -m raaml` runner |
| `src/raaml/metamodel.py` | XMI parser module: reads the fetched OMG RAAML XMI files and produces the metamodel index; the conformance checker and the instance validator build on it (see ADR-15) |
| `src/raaml/conformance.py` | Conformance checker: proves against the metamodel index that every schema field has a mapping entry, every target resolves, and every in-scope element is mapped or excluded with a reason (see ADR-16) |
| `src/raaml/conformance-mapping.yaml` | Machine-readable projection of the format mapping tables: field paths, mapping targets, value enums, and exclusion records; shipped as package data |
| `src/raaml/schemas/` | The JSON Schema documents: the FTA format, the FMEA format, and the common meta-schema for the shared RAAML concepts; shipped as package data (see ADR-14) |
| `src/raaml/validator.py` | Instance validator: checks an analysis YAML file against its JSON Schema and the well-formedness rules the schemas cannot express, and cross-checks the kind values against the metamodel index when the reference files are fetched (see ADR-17) |
| `src/raaml/diagram.py` | Diagram renderer: validates an analysis file with the instance validator, computes the deterministic subtree-aligned orthogonal layout for the FTA and the dynamically sized cause-to-effect card chain for the FMEA, and emits standalone HTML (layered HTML+SVG stage), quoted Mermaid flowchart code, or self-contained Markdown per `docs/formats/diagram-notation.md` (see ADR-21, ADR-23) |
| `src/raaml/symbol_check.py` | Symbol conformance check: verifies the symbol library against the canvas and stroke conventions of the notation reference and, when the reference files are fetched, the geometry of every OMG-backed symbol against the decoded OMG stereotype icon (see ADR-22) |
| `src/raaml/symbols/` | The original SVG symbol library: one 96x96 file per event kind, gate kind, transfer node, and FMEA element; shipped as package data (see ADR-22) |
| `scripts/fetch-omg-specs.sh` | Downloads the OMG RAAML reference files into the local, git-ignored `vendor/omg-raaml/` and verifies their SHA-256 checksums |
| `scripts/extract-metamodel-index.py` | Thin command wrapper around `src/raaml/metamodel.py`; writes the machine-readable metamodel index `vendor/omg-raaml/metamodel-index.json` (derived artifact, never committed; see ADR-9) |
| `scripts/check-conformance.py` | Thin command wrapper around `src/raaml/conformance.py`; exits 0 on pass, 1 on findings, 2 on missing inputs |
| `scripts/check-symbols.py` | Thin command wrapper around `src/raaml/symbol_check.py`; the OMG geometry layer skips with a note when the reference files are not fetched |
| `scripts/validate.py` | Thin command wrapper around `src/raaml/validator.py`; exits 0 on pass, 1 on findings, 2 on missing schemas |
| `scripts/build-agent.sh` | Installs the package, runs the tests, and runs ruff |
| `scripts/formatter-agent.sh` | Runs the ruff format and lint checks |
| `vendor/omg-raaml/` | The fetched OMG reference files and their provenance README and checksum anchor; the specification files are never committed |

## Integration Points

| Component | References | Used By |
|---|---|---|
| `AGENTS.md` | `docs/skills/git`, `docs/skills/state-management` | All agent platforms |
| `scripts/install-git-hooks.sh` | `scripts/hooks/pre-commit`, `scripts/hooks/commit-msg` | Local git hooks directory |
| `.agents/skills` | `docs/skills` (symlink) | Agent platforms (skill discovery) |
| `scripts/hooks/pre-commit` | `vendor/omg-raaml/CHECKSUMS.sha256`, `scripts/build-agent.sh`, `scripts/formatter-agent.sh` | Every commit |
| `src/raaml/validator.py` | The package schemas, `raaml.metamodel` (the optional kind cross-check) | `scripts/validate.py`, `src/raaml/cli.py` (`raaml validate` delegation), `src/raaml/diagram.py` |
| `src/raaml/diagram.py` | The instance validator (`raaml.validator`, which resolves the package schemas), the SVG symbol library in `src/raaml/symbols/` | `src/raaml/cli.py` (`raaml diagram` delegation) |
| `src/raaml/symbol_check.py` | The SVG symbol library, `docs/formats/diagram-notation.md`, the decoded OMG icons in `vendor/omg-raaml/` | `scripts/check-symbols.py` |
