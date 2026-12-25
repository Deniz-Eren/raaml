## Purpose

Record all the tasks of raaml. Give the status and the date for each task.

## Structure

Each task is a checkbox. The checkbox can have a date. The tasks are in groups by category.

## Formatting Rules

- Use `- [ ] <type>: <description>` for the other tasks.
- Use `- [x] COMPLETE YYYY-MM-DD <type>: <description>` for complete tasks.
- Put the tasks below `<!-- [CAT] Category -->` comments.
- Do not remove completed tasks.

<!-- [CAT] Scaffolding -->

- [x] COMPLETE 2026-12-14 scaffold: apply agent-scaffolding 0.4.0
- [x] COMPLETE 2026-12-14 fix: repair the CHANGELOG.md structure that the license attribution commit had spliced
- [x] COMPLETE 2026-12-14 fix: quote the state-management skill description so the YAML frontmatter parses

<!-- [CAT] Specification Analysis -->

- [x] COMPLETE 2026-12-14 analyze: extract the RAAML metamodel (classes, attributes, associations, generalizations, enumerations, stereotypes, tagged values, OCL constraints) from the 8 XMI files in vendor/omg-raaml/ into a machine-readable index file
- [x] COMPLETE 2026-12-14 decide: whether to vendor the UML 20161101 and SysML 20181001 XMI files for full type resolution of RAAML metaclass types (ADR-10: fetch them on demand into the git-ignored vendor directory, never commit)

<!-- [CAT] Schema Design -->

- [x] COMPLETE 2026-12-14 design: FTA YAML schema covering FTATree, TopEvent, the event kinds (Basic, Conditional, Dormant, House, Intermediate, Undeveloped, Zero), the gates (AND, OR, XOR, SEQ, INHIBIT, MAJORITY_VOTE, NOT), TransferIn and TransferOut, and the HouseEventProbability enumeration, aligned with FTA.xmi and FTALib.xmi
- [x] COMPLETE 2026-12-14 design: FMEA YAML schema covering FMEAItem, the function failure kinds (LossOf, Partial, Intermittent, Delayed, Exceeding, DegradationOf, Unintended), FailureMode, Cause, Effect, Hazard, and RPNCalculation fields, aligned with FMEA.xmi, FMEALib.xmi, and GeneralRAAML
- [x] COMPLETE 2026-12-14 design: shared YAML mapping for the CoreRAAML elements (Situation, IDCarrier, RelevantTo, Violates, ControllingMeasure) and the GeneralRAAML elements (Item, FailureMode, Fault, Error, Hazard, Loss, Scenario, UndesiredState, prevention, detection, mitigation) used by both analyses
- [x] COMPLETE 2026-12-14 design: JSON Schema documents for the FTA and FMEA YAML formats, with a common meta-schema for the shared RAAML concepts

<!-- [CAT] Conformance Verification -->

- [x] COMPLETE 2026-12-14 build: XMI parser module in src/raaml/ that reads the OMG XMI files and produces the metamodel index
- [x] COMPLETE 2026-12-15 build: conformance checker that proves every YAML schema field maps to a RAAML metamodel element and reports unmapped fields and uncovered metamodel elements
- [x] COMPLETE 2026-12-15 build: instance validator that checks an FTA or FMEA YAML analysis file against the metamodel (types, multiplicities, OCL constraints where expressible)
- [x] COMPLETE 2026-12-15 decide: conformance claim wording per the COMPLIANCE clause of the RAAML specification (full compliance points versus "based on this specification")
- [x] COMPLETE 2026-12-15 test: golden tests with sample valid FTA and FMEA YAML files and with invalid files that the validator must reject
- [x] COMPLETE 2026-12-16 fix: add the missing trailing newline in scripts/check-conformance.py that ruff reported as W292
- [x] COMPLETE 2026-12-16 fix: enforce Rule 4 for non-HouseEvent probabilities in fta-1.0.schema.json and enforce Rules 7 and 8 across INHIBIT.condition edges in validator.py with unit and golden invalid tests

<!-- [CAT] Skill Implementation -->

- [x] COMPLETE 2026-12-15 skill: create the raaml skill as the root SKILL.md of this project (this project IS the raaml skill; it is not a nested skill in docs/skills/) with the workflow to create, read, and validate FTA and FMEA YAML files with the project tools
- [x] COMPLETE 2026-12-15 build: CLI commands in src/raaml/ to generate template FTA and FMEA YAML files, validate them, and report conformance
- [x] COMPLETE 2026-12-15 docs: example FTA and FMEA YAML files that analyze a small software project and reference its elements

<!-- [CAT] Documentation -->

- [x] COMPLETE 2026-12-15 docs: write the FTA and FMEA YAML format reference in docs/ with the per-field mapping to the OMG metamodel elements
- [x] COMPLETE 2026-12-25 docs: rewrite README.md for users of the skill (what it does, requirements, clone into .agents/skills/raaml, tool setup, quick start, commands, examples, OMG alignment, documentation links) and record the audience decision in ADR-24
- [x] COMPLETE 2026-12-25 fix: align SKILL.md setup with the skill-root virtual environment and direct command paths, link examples/README.md to docs/VISION.md, correct the ADR-22 symbol geometry descriptions, point the create-skill procedure at docs/ARCHITECTURE.md and docs/skills/ for the project skill index, and align the README and SKILL.md diagram `--out` wording with the CLI

<!-- [CAT] Diagram Features -->

- [x] COMPLETE 2026-12-16 decide: record an ADR for the diagram rendering approach: a Python renderer that emits standalone HTML with inline SVG, Mermaid code, and Markdown wrappers from a validated analysis file, with a deterministic layout and no runtime dependencies
- [x] COMPLETE 2026-12-16 decide: record an ADR for the symbol provenance and licensing: the OMG specification embeds 14 SVG stereotype icons (hex-encoded in the XMI files) that the OMG license forbids to copy or modify, so the symbol library holds original designs that implement the documented notation geometry, and the kinds without an OMG icon (TopEvent, IntermediateEvent, TransferOut, and the FMEA elements) get documented raaml conventions that are not claimed as OMG notation
- [x] COMPLETE 2026-12-16 design: write the diagram notation reference docs/formats/diagram-notation.md with the normative kind-to-symbol mapping table for the eight FTA event kinds, the seven gate kinds, the transfer nodes, and the FMEA elements, the layout rules for the FTA tree and the FMEA chain, and the Markdown and HTML embedding rules
- [x] COMPLETE 2026-12-16 build: create the SVG symbol library in src/raaml/symbols/ with one original 96x96 file per event kind, gate kind, transfer node, and FMEA element, shipped as package data through the package-data entry in pyproject.toml
- [x] COMPLETE 2026-12-16 build: implement the renderer module src/raaml/diagram.py that loads and validates an analysis file with the existing validator, computes the deterministic layered tree layout for the FTA and the cause-to-effect chain layout for the FMEA, and emits the HTML, Mermaid, and Markdown outputs
- [x] COMPLETE 2026-12-16 build: add the CLI command raaml diagram FILE... with the --format and --out flags, delegating its whole argument list to the renderer module command as the validate and conformance commands do (ADR-19 pattern)
- [x] COMPLETE 2026-12-16 build: add the symbol conformance check scripts/check-symbols.py that verifies each symbol's geometry against the matching OMG stereotype icon in the fetched XMI files and skips with a note when the reference files are not fetched, mirroring the kind cross-check pattern of the instance validator
- [x] COMPLETE 2026-12-16 test: add golden tests for the diagram renderer in tests/test_diagram.py with deterministic output snapshots for the golden and example files, the symbol usage per kind, the FMEA chain layout, and the error paths for invalid input
- [x] COMPLETE 2026-12-16 docs: add the render-a-diagram workflow section to SKILL.md, update docs/ARCHITECTURE.md with the new components, add rendered example diagrams to examples/, and record the change in CHANGELOG.md
- [x] COMPLETE 2026-12-16 refactor: redesign the HTML diagram renderer around a layered HTML+SVG stage with exact symbol anchors, subtree-aligned orthogonal FTA bus routing (including INHIBIT.condition and TransferOut), dynamically sized FMEA cards with all ratings, HTML/Mermaid escaping, multi-file --out handling, and ADR-23
- [x] COMPLETE 2026-12-16 fix: align README.md, docs/ARCHITECTURE.md, docs/CONVENTIONS.md, docs/formats/diagram-notation.md, docs/formats/json-schemas.md, examples/README.md, build/formatter script coverage of scripts/, SPDX headers, trailing newlines, and example HTML sync tests
