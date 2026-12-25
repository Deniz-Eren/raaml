## Purpose

Record the decisions about the architecture and the strategy of raaml. Give the context, the alternatives, and the consequences.

## Structure

Each decision is a block with the sections `Context`, `Decision`, `Alternatives`, and `Consequences`. You can read the block alone. The blocks are in groups by category. The ADRs are newest first (git log order).

## Formatting Rules

- Heading: `## ADR-N (YYYY-MM-DD): Title`, where N is the next sequential number.
- Subsections: `### Context`, `### Decision`, `### Alternatives`, `### Consequences`.
- The ADRs are newest first (git log order). Put a new ADR at the top of the file, below the `<!-- [CAT] Category -->` comment of its category.
- To replace a decision, add a new ADR that supersedes it. Do not change the old ADR.

<!-- [CAT] Project -->

## ADR-24 (2026-12-25): Write the README for users of the skill and document installation into the agent skills directory

### Context

Before the public release, `README.md` was a developer entry point: it listed the commands, the development environment, and the governance documents, but it did not tell a new visitor what the skill does or how to install it as a skill. The repository root is also the skill directory (it holds `SKILL.md`), so a user installs the skill by cloning the repository into a skills directory such as `~/.agents/skills/raaml` or `<project>/.agents/skills/raaml`. The skill also needs the `raaml` command and the script wrappers, which require the Python package installed in an environment at the skill root.

### Decision

Make `README.md` the public entry point for the users of the raaml skill, under three decisions:

1. The README targets the user of the skill, not the developer of the skill. It expands the FTA and FMEA acronyms and explains what the skill produces, the requirements, how to clone the repository into `.agents/skills/raaml` (user-wide with `~` or per project), how to install the Python tools in a `.venv` at the skill root, how to activate the environment or call `.venv/bin/raaml`, a quick start with an agent and with the CLI, the commands, the examples, the OMG alignment wording, and the user-facing documentation links.
2. Developer and contributor material stays in `AGENTS.md` and `docs/` (architecture, conventions, decisions, tasks, and the project skills). The README gives only a short contributing section that links to them and shows the development setup and the build and format scripts.
3. `SKILL.md` is the agent workflow. Its setup section installs the package at the skill root, distinguishes the minimal install (`pip install -e .`) from the development install (`pip install -e ".[dev]"`), and tells the agent to activate the environment or call `.venv/bin/raaml` directly so the commands work in one-shot shells.

### Alternatives

- Keep the README developer-focused and add a separate user guide. Rejected: new visitors read the README first; a separate guide would not answer what the project is and how to install it.
- Put the installation instructions only in `SKILL.md`. Rejected: users choose how to install the skill before an agent loads `SKILL.md`, and visitors need the installation path before they can use the skill.
- Clone instructions only for a project-level `.agents/skills/` directory. Rejected: a user who wants the skill for all projects installs it under `~/.agents/skills/`; the README documents both.

### Consequences

- A new visitor learns what the skill does, how to install it into `.agents/skills/`, and how to try it without reading the governance documents.
- The contributor procedures keep one source of truth in `AGENTS.md` and `docs/skills/`; the README only links to them.
- The installation commands use `~` or project-relative paths, and the repository URL is the public remote.
- `SKILL.md` and the README agree on the skill-root virtual environment and the command invocation.

## ADR-23 (2026-12-16): Render HTML diagrams with a layered HTML+SVG stage, subtree-aligned orthogonal layouts, and exact symbol anchors

### Context

The initial diagram renderer (ADR-21) placed bare 96x96 inline SVG symbols on a flat grid and drew straight `<line>` edges between outer bounding-box midpoints, emitting raw SVG `<text>` elements only for `TransferIn`, `FailureMode`, and the FMEA `RPN`. A project review exposed structural limits in that approach:

1. SVG `<text>` has no native word wrapping or box sizing in a dependency-free Python renderer, so almost every FTA event, FTA gate, and FMEA item, cause, and effect rendered as an unlabeled blank shape; the two FMEA `<text>` labels that did render were either clipped outside the SVG viewBox (`FailureMode` at `y=228` in a `216`-pixel canvas) or floated outside the box (`RPN` at `y=78` below the item rectangle's bottom edge at `y=72`).
2. `INHIBIT.condition` events (such as `backups-disabled` in the `ledger-sync` example), `TransferOut` markers, event probabilities and priorities, `MAJORITY_VOTE.m`, FMEA ratings (`occurrence`, `detectability`, `severity`, `item.id`), and element descriptions were omitted from the rendered diagrams.
3. Connecting edges to the outer `96x96` symbol bounds left 12-24 pixel gaps around smaller shapes and missed the gate connector stubs (such as the `INHIBIT` vertical stubs at `x=43.856` and horizontal condition stub at `y=48`), while independent per-level centering produced awkward diagonal crossings.
4. Unescaped dynamic strings in HTML and unquoted Mermaid labels risked malformed output when names or descriptions contained XML/HTML or Mermaid syntax characters.

The symbol library (`src/raaml/symbols/`, ADR-22) must remain pure 96x96 geometry with `#000000` stroke width 3 so `scripts/check-symbols.py` continues to prove shape-for-shape alignment against all 14 OMG stereotype icons. The HTML renderer therefore needs an architecture where HTML/CSS manages text wrapping and box placement while SVG draws the crisp geometry and connectors, without adding JavaScript or external dependencies (preserving ADR-21's offline, deterministic guarantees).

### Decision

Extend ADR-21's HTML rendering architecture with five decisions:

1. Layered HTML+SVG stage. Each HTML diagram renders inside a `position: relative` container of exact computed `(width, height)`. A bottom `<svg>` layer draws all orthogonal connector paths, stems, shape frames, and inline SVG symbols from `src/raaml/symbols/`. A top HTML `<div>` layer places absolutely positioned CSS flexbox text boxes and metadata badges over the exact safe inner regions or attached boxes of each node. This gives native multi-line word wrapping, clean typography, selectable text, and hover tooltips with zero JavaScript and zero external assets.
2. Composite IEC 61025 / RAAML FTA event representation and FMEA cards. `TopEvent` and `IntermediateEvent` draw as sized rectangular frames (rounded for `TopEvent`, plain for `IntermediateEvent`) with wrapped HTML title, description, and metadata inside. Non-rectangular FTA events (`BasicEvent`, `ConditionalEvent`, `DormantEvent`, `HouseEvent`, `UndevelopedEvent`, `ZeroEvent`) draw as a rectangular HTML description box above a short stem leading to the 1:1 inline OMG SVG symbol below, with compact probability/status overlaid inside the symbol's safe inner box for open-interior shapes (`BasicEvent`, `ConditionalEvent`, `HouseEvent`) or carried as a badge in the upper description box so internal strokes stay clear (`DormantEvent`, `UndevelopedEvent`, `ZeroEvent`). `TransferIn` renders its triangle with a wrapped target label below; `tree.transferOut: true` renders a `TransferOut` dashed triangle linked horizontally to the `TopEvent`. FMEA `Cause`, `Item`, `FailureMode`, and `Effect` render as dynamically sized HTML+SVG cards embedding each kind's inline symbol icon and all recorded ratings (`OCC`, `DET`, `SEV`, `RPN`, and pre-mitigation/previous values).
3. Exact per-symbol anchor ports, bottom-up subtree-aligned layout, and orthogonal bus routing. Each symbol kind carries its exact geometric anchor coordinates in `96x96` space (including `INHIBIT` vertical stubs at `x=43.856`, `INHIBIT` right condition stub at `(95.856, 48)`, and two-stub gate bridges at `x=28, 68`). FTA uses a deterministic bottom-up subtree-width layout over the spanning tree from `topEvent` (handling shared DAG events cleanly) with orthogonal Manhattan bus routing; `INHIBIT.condition` events branch horizontally off the `INHIBIT` gate's right condition stub. Conservative deterministic character-wrap height estimation reserves full box and canvas bounds so no node or label ever overlaps or clips.
4. Safe escaping and complete Mermaid output. All dynamic values in HTML/SVG pass through `html.escape(..., quote=True)`. Mermaid labels are quoted and escaped, the `NOT` asymmetric shape uses valid Mermaid syntax `id>"label"]`, and `INHIBIT.condition` (`-. condition .->`) and `TransferOut` nodes are emitted in Mermaid and Markdown outputs as well.
5. Multi-file `--out` guard in the CLI. `raaml diagram FILE... --out PATH` accepts a single output file when one input is given, or an existing output directory when multiple inputs with distinct filename stems are given (writing `<stem>.<ext>` per input); passing a non-directory `--out` path or colliding filename stems with multiple input files exits with code 2 rather than silently overwriting a file.

### Alternatives

- Embed HTML inside `<svg>` via `<foreignObject>`. Rejected as the primary HTML mechanism: while `<foreignObject>` keeps markup in one `<svg>` tag, static SVG viewers and some export pipelines ignore `<foreignObject>`, whereas a layered HTML+SVG stage renders reliably in every browser and print-to-PDF workflow for standalone HTML documents.
- Draw multi-line text using manual SVG `<tspan>` wrapping only. Rejected: pure Python cannot query browser font metrics precisely across platforms, so `<tspan>` wrapping remains fragile against horizontal overflow and stroke collisions inside non-rectangular shapes, whereas CSS flexbox boxes with conservative height budgets wrap cleanly and never bleed outside their allocated region.
- Put text directly into the symbol files under `src/raaml/symbols/`. Rejected: it would break the pure-geometry symbol library and the 14-icon OMG geometry proof in `scripts/check-symbols.py` (ADR-22).

### Consequences

- `src/raaml/symbols/` and `scripts/check-symbols.py` stay completely unchanged; the 14-icon OMG geometry proof continues to pass.
- HTML output carries every node's name, wrapped description, and recorded attributes (`probability`, `priority`, `m`, `condition`, `transferOut`, `id`, `OCC`, `DET`, `SEV`, `RPN`) plus the provenance legend; Mermaid output carries quoted node labels plus `INHIBIT.condition` and `TransferOut` edges; Markdown output wraps the Mermaid block with the provenance legend and analysis identification.
- Deterministic layout invariants (all boxes inside canvas bounds, zero node overlap, zero label overlap, and HTML escaping) are directly testable in `tests/test_diagram.py`.
- `docs/formats/diagram-notation.md`, the golden diagram snapshots in `tests/golden/diagram/`, and the committed `examples/*.html` files are updated to match the new layout, and `tests/test_examples.py` verifies that `examples/*.html` stay byte-identical to `raaml diagram` output.

## ADR-22 (2026-12-16): Create original symbol designs that implement the documented notation geometry without copying the OMG artwork

### Context

The diagram renderer (ADR-21) needs SVG symbols for the FTA event kinds, gate kinds, transfer nodes, and FMEA elements. The OMG RAAML specification carries the notation: the fetched XMI files embed 14 SVG stereotype icons as hex-encoded `uml:Image` content — 13 in FTA.xmi (five event kinds: BasicEvent, ConditionalEvent, DormantEvent, HouseEvent, and ZeroEvent; all seven gate kinds: AND, OR, XOR, SEQ, INHIBIT, MAJORITY_VOTE, and NOT; and TransferIn), plus one Undeveloped icon in GeneralRAAML.xmi. All icons are drawn on a 96x96 canvas with stroke `#000000` and width 3, set either as a presentation attribute or in an embedded CSS class. TopEvent, IntermediateEvent, TransferOut, and every FMEA element carry no icon in the specification; FMEA is a tabular method in RAAML and has no graphical notation in the metamodel.

The OMG Use of Specification license (vendor/omg-raaml/README.md) grants the right to use, copy, and distribute the specification as provided under the Copyright Act, but imposes three conditions: (1) the copyright and permission notices must appear on any copies, (2) the specification must not be copied or posted on any network computer, and (3) no modifications may be made to the specification. The license terms apply to the specification files, including the embedded SVG icon artwork. Committing the OMG icon artwork to the repository — even as extracted SVG files — would breach conditions 2 and 3: it would post the specification content on a network computer when the repository reaches a remote, and extracting the icons from the hex-encoded XMI content would constitute a modification of the specification.

The diagram feature needs symbols that are committed with the package (ADR-21 decision 4), renderable offline, and hermetic (the golden tests run without the fetched OMG reference files). The symbol library cannot embed the OMG artwork, but the specification documents the notation geometry: the icons follow standard FTA and RAAML symbol conventions, and their geometry is visible in the specification figures and diagrams. The symbol library can implement original designs that match the documented geometry without copying the OMG artwork bytes.

### Decision

The symbol library in `src/raaml/symbols/` holds original SVG designs that implement the documented notation geometry of the specification, under four decisions:

1. Original designs, not copies. Each symbol file is an original SVG authored for this project, licensed under the MIT License that covers the rest of the raaml package (LICENSE.md). The designs implement the documented geometry: the circle of the basic event, the two concentric diamonds of the dormant event, the house pentagon shape, the curved gate bodies of AND, OR, XOR, and SEQ, the bowtie NOT gate, the flat ellipse of the conditional event, the triangle of the transfer-in node, and the remaining gate and event kinds. The symbol conformance check (scripts/check-symbols.py, a later task) verifies that each symbol's geometry matches the corresponding OMG stereotype icon when the reference files are fetched, comparing shape, stroke width, canvas dimensions, and the documented proportions. The check reads the OMG icons from the fetched XMI files at runtime and compares them to the project symbols; it does not copy or emit the OMG artwork.

2. No OMG icon bytes in the repository. The repository commits only the original raaml symbol files. The OMG icon artwork stays inside the fetched XMI files in the git-ignored vendor directory, where the OMG license permits local informational use. The pre-commit hook verifies the XMI checksums but never extracts or commits the icon content.

3. Documented raaml conventions for the kinds that carry no OMG icon. TopEvent, IntermediateEvent, TransferOut, and the FMEA elements (Item, FailureMode, Cause, Effect; RPN is rendered as a badge with no symbol) have no OMG stereotype icon in the specification. The notation reference (docs/formats/diagram-notation.md, a later task) documents the raaml conventions for these symbols: the rounded rectangle for the top event, the plain rectangle for the intermediate event, the dashed triangle for the transfer-out node, and the FMEA chain node shapes that follow the left-to-right cause-item-effect layout (ADR-21 decision 2). These symbols are raaml conventions, not OMG notation; the notation reference states this explicitly and the legend in the rendered output marks them as raaml conventions, so the diagrams do not claim OMG conformance for the undocumented kinds.

4. The 96x96 canvas and stroke conventions. The original symbol designs use the same 96x96 canvas and the stroke `#000000` with width 3 that the specification icons use, so the geometry comparison in the symbol conformance check is meaningful and the rendered diagrams carry the documented proportions. The canvas size and stroke conventions are recorded in the notation reference.

### Alternatives

- Extract the OMG icons from the hex-encoded XMI content and commit them as SVG files. Rejected: it would post the specification content on a network computer when the repository reaches a remote (license condition 2), and extracting the icons from the XMI would constitute a modification of the specification (license condition 3).
- Derive the symbols at render time from the vendor XMI icons. Rejected: the renderer would stop working without the fetched reference files, breaking the hermetic test requirement and the offline rendering goal (ADR-21 decision 4); emitting the OMG artwork into the rendered output would breach the license conditions on copying and modification.
- Use a third-party open-source symbol library. Rejected: no existing library implements the RAAML-specific notation (the house event, the seven gate kinds, the conditional event ellipse); the geometry would diverge from the documented RAAML notation, and the symbol conformance check would fail.
- Render the undocumented kinds (TopEvent, IntermediateEvent, TransferOut, FMEA elements) without symbols. Rejected: the diagram would be incomplete and less readable; the raaml conventions give the user a clear visual language for the kinds that the specification leaves graphical, and the notation reference documents them.
- Claim OMG conformance for the symbols without the symbol conformance check. Rejected: the ADR-18 based-on wording forbids conformance claims; the symbol conformance check provides the evidence that the original designs implement the documented geometry, and the notation reference records the provenance.

### Consequences

- The symbol library is MIT-licensed project code, committed with the package, and renderable without the fetched OMG reference files.
- The OMG icon artwork stays in the git-ignored vendor directory; the repository never contains the OMG artwork bytes.
- The symbol conformance check (a later task) compares the original designs to the OMG icons at runtime when the reference files are present, proving the geometry alignment without copying the artwork.
- The notation reference documents the symbol geometry, the 96x96 canvas, the stroke conventions, and the raaml conventions for the undocumented kinds, marking them explicitly as raaml conventions and not OMG notation.
- The ADR-18 based-on wording extends to the symbols: the project claims that the symbol designs implement the documented notation geometry, and the notation reference records the provenance and the raaml conventions.
- The rendered diagrams carry the legend that marks the raaml-convention symbols, so the diagrams do not claim OMG conformance for the undocumented kinds.

## ADR-21 (2026-12-16): Render the analysis diagrams with a deterministic in-package renderer that emits HTML, Mermaid, and Markdown

### Context

The Diagram Features task group in docs/TASKS.md needs diagrams of the FTA and FMEA analyses in Markdown and HTML, built from the validated YAML files with the correct symbols per the OMG specification. The specification carries the notation: the fetched XMI files embed 14 SVG stereotype icons as hex-encoded `uml:Image` content — 13 in FTA.xmi (five event kinds, all seven gate kinds, and TransferIn), plus one Undeveloped icon in GeneralRAAML.xmi — all drawn on a 96x96 canvas with stroke `#000000` and width 3, set either as a presentation attribute or in an embedded CSS class. TopEvent, IntermediateEvent, TransferOut, and every FMEA element carry no icon in the specification; FMEA is a tabular method in RAAML. The OMG Use of Specification license (vendor/omg-raaml/README.md) forbids copying or posting the specification on a network computer and forbids modifications, so the OMG icon artwork itself can never be committed; the symbol designs and their provenance are recorded in the companion ADR for the symbol licensing. The renderer needs a home in the package, an output surface, a layout contract, and a dependency posture that fits the hermetic test culture: the golden tests and the examples run without the fetched reference files.

### Decision

The diagram renderer is the package module `src/raaml/diagram.py`, exposed as the `raaml diagram` subcommand, under five decisions:

1. Validation first. The renderer loads every analysis file through the instance validator (ADR-17) and refuses to render a file the validator rejects. A diagram is never drawn from an unvalidated analysis.
2. Deterministic layout. Identical input produces byte-identical output. The FTA layout is a top-down layered tree: the top event at the root, gates between the levels, and the input events below each gate; sibling order follows the document order of the `events` and `gates` maps. The FMEA layout is a left-to-right chain: the causes in document order, the item node carrying its failure mode kind, the effects in document order, and the recorded RPN as an annotation on the item. Transfer nodes draw as their symbol labeled with the target reference; the renderer does not chase references into other files. No random seeds, no time-dependent identifiers, and no hash-order iteration anywhere in the layout.
3. Three self-contained output formats behind `--format`. `html` emits a standalone HTML document with inline SVG: no JavaScript, no external assets, renders offline and in any browser, and carries the symbol legend and the analysis identification (name, description, source file). `mermaid` emits Mermaid flowchart code only: the package does not bundle mermaid.js, so there is no new runtime dependency. Standard Mermaid shapes cannot express the house event, the curved gate bodies of AND, OR, XOR, and SEQ, the bowtie NOT, or the flat ellipse of the conditional event, so the Mermaid emitter maps each kind to the closest standard shape and the exact symbol fidelity is carried by the HTML output; the notation reference (a later task) defines the mapping. `markdown` emits a self-contained Markdown document: the Mermaid block for Markdown renderers, the legend table, and the analysis identification; no external files.
4. Symbol library as package data. The renderer draws from original SVG symbol files in `src/raaml/symbols/`, shipped through the `package-data` entry of `pyproject.toml` like the schemas and the templates (ADR-14, ADR-19). The renderer works without the fetched OMG reference files; the symbol conformance check (a later task) verifies the symbol geometry against the specification icons when the files are present, mirroring the kind cross-check pattern of the validator.
5. CLI delegation and exit codes follow ADR-19: `raaml diagram FILE...` delegates its whole argument list to `raaml.diagram.main`; exit 0 on success, 1 when an analysis file fails validation, and 2 when a package input such as a schema or a symbol asset is missing or malformed, or when an output write fails as `raaml new` does.

### Alternatives

- Bundle or shell out to a JavaScript rendering stack (mermaid-cli, Puppeteer) or to Graphviz. Rejected: it adds a Node or system dependency, breaks the hermetic test runs, and makes the output non-deterministic; a JavaScript-dependent HTML document would not render on GitHub or offline.
- Client-side JavaScript in the emitted HTML that draws the diagram from embedded data. Rejected: it requires JavaScript, breaks offline and GitHub rendering, and moves the layout logic out of the tested Python module.
- Derive the symbols at render time from the vendor XMI icons. Rejected: the renderer would stop working without the fetched reference files, and emitting the OMG artwork would breach the license conditions on copying and modification; the companion provenance ADR records the full rationale.
- Mermaid-only output. Rejected: the exact-symbol requirement fails on the house event, the gate bodies, and the FMEA annotation, which standard Mermaid cannot express.

### Consequences

- The renderer, the symbol library, and the layout are package code with package-data assets; a change to any of them shows up in the golden render snapshots (a later test task) and must keep the output byte-stable.
- No new dependencies: the renderer reuses the validator stack (pyyaml, jsonschema, referencing) and the standard library, and `THIRD-PARTY-NOTICES.md` gains no entry for the renderer itself.
- The diagram feature is hermetic like the golden tests: it runs without the fetched OMG reference files.
- The ADR-18 based-on wording extends to the diagrams: the symbols follow the documented notation geometry of the specification, and the elements that carry no specification symbol use documented raaml conventions that are not claimed as OMG notation.
- `docs/ARCHITECTURE.md`, the component table, and `SKILL.md` must gain the renderer component and the render-a-diagram workflow when the feature lands (later tasks).

## ADR-20 (2026-12-15): Place the example analyses in examples/ and validate them in the hermetic test suite

### Context

The target result in docs/VISION.md states that the skill creates, for a given software project, FTA and FMEA analyses of that project that reference its elements. The task in docs/TASKS.md needs example FTA and FMEA YAML files that analyze a small software project. The golden corpus in `tests/golden/` is the validator fixture set with exact expected findings, and the format documents carry their normative examples inline; the examples need a location, a subject project, and a verification.

### Decision

The examples live in `examples/` at the repository root: `ledger-sync-fta.yaml` and `ledger-sync-fmea.yaml` analyze "ledger-sync", a small fictional command line tool that synchronizes a local expense ledger with a remote accounting server. `examples/README.md` describes the target project and its elements (`config-loader`, `local-store`, `sync-scheduler`, `http-client`, `token-manager`, `retry-policy`, `conflict-resolver`, `backup-writer`) and which analysis references which element. The FTA demonstrates OR and INHIBIT gates, a house event as the inhibit condition, and the per-kind probability rules; the FMEA demonstrates the failure mode, the cause, the effect, and a recorded RPN that satisfies `RPN = SEV * DET * OCC` exactly (7 x 5 x 0.004 = 0.14).

The new test module `tests/test_examples.py` validates every `examples/*.yaml` with the instance validator on every run. The tests run without a metamodel index, so they are hermetic like the golden tests. The kind values of the examples are metamodel element names, so the kind check of `raaml validate` passes when the reference files are fetched and skips with a note otherwise.

### Alternatives

- Place the examples under `docs/examples/`. Rejected: the examples are YAML analysis files, not documentation, and the repository root is where a user looks for them.
- Reuse golden files as examples. Rejected: the golden corpus carries exact expected findings for the invalid fixtures and serves the validator tests; the examples are user-facing and must read as complete analyses.
- Verify the examples only through the CLI in the pre-commit hook. Rejected: a test module makes the verification part of every test run and falsifiable, and it fails when an example drifts from the schemas.

### Consequences

- An example must pass `raaml validate` and the test suite on every change to a format or a schema; drift breaks the build.
- `examples/` is a deliverable directory; it appears in the ARCHITECTURE.md tree and the component table, and the YAML naming convention of CONVENTIONS.md applies to its files.
- The RPN of the FMEA example is an exact product, so the validator formula check is decidable and passes.

## ADR-19 (2026-12-15): Expose the analysis workflow as raaml subcommands and ship the templates as package data

### Context

The validator and the conformance checker are importable module commands (`raaml.validator.main`, `raaml.conformance.main`) with thin wrappers in `scripts/` (ADR-16, ADR-17). The CLI task in docs/TASKS.md needs the three workflow commands in the package: generate a template FTA or FMEA YAML file, validate analysis files, and report conformance. The command surface, the template location, and the overwrite behavior are decisions of this task.

### Decision

The `raaml` command has three subcommands:

1. `raaml new {fta,fmea} PATH` writes the template of the format to PATH. The templates are package data in `src/raaml/templates/fta.yaml` and `src/raaml/templates/fmea.yaml`, shipped through the `package-data` entry of `pyproject.toml`. The command refuses to overwrite an existing file. The templates pass the instance validator as they are (the metamodel kind check skips without the fetched reference files).
2. `raaml validate FILE...` delegates the whole argument list to `raaml.validator.main`.
3. `raaml conformance` delegates the whole argument list to `raaml.conformance.main`.

The delegation keeps the flags in one place: the module parsers own `--vendor-dir`, `--schemas`, `--mapping`, and `--no-metamodel-check`. The CLI does not restate them. argparse.REMAINDER does not capture leading options, so the CLI slices the argument list before its own parser runs. The exit codes of the delegated commands are the module exit codes: 0 when the check passes, 1 when it reports findings (an unreadable analysis file is a finding, not an input error), and 2 when a schema, mapping, or reference input is missing or malformed. `raaml new` exits 0 on success, 1 when it refuses to overwrite, and 2 when the template is missing or the write fails. Running `raaml` with no arguments still prints the help and exits 0.

### Alternatives

- Restate the validation flags on the CLI parser. Rejected: the flags would exist in two parsers and could drift; the module parsers are the single source.
- Generate the templates from code strings. Rejected: the templates are data the user edits like every other YAML deliverable; package data keeps them reviewable and ships them with the wheel.
- Allow overwriting with a `--force` flag. Rejected: not needed yet; the user can remove the file. Adding the flag later does not break the surface.

### Consequences

- `scripts/validate.py` and `scripts/check-conformance.py` remain; they pass the repository vendor directory as the default, while the CLI uses the cwd-relative default of the module commands.
- The templates carry the copyright header required by CONVENTIONS.md and point to `raaml validate`.
- The installed package needs the `templates/*.yaml` package-data entry; the editable install reads the files from `src/raaml/` directly.

## ADR-18 (2026-12-15): Claim "based on this specification" only, never conformance or compliance with OMG RAAML

### Context

The vendoring task in docs/TASKS.md needs the conformance claim wording required by the COMPLIANCE clause of the RAAML specification. The license-level COMPLIANCE clause (RAAML-1.1.pdf, copyright page, page iii) states that software may claim compliance or conformance with the specification if and only if the compliance is of a nature fully matching the applicable compliance points; software that only partially matches may claim only that it was based on this specification, and may not claim compliance or conformance. Chapter 2 of the specification states the applicable compliance points. Type 1 Conformance is RAAML model interchange conformance: a tool that imports and exports conformant XMI for all valid RAAML models. Type 2 Conformance is RAAML View specification conformance: a tool that implements the views specified in RAAML. A tool vendor may choose one method supported by the specification (FMEA, FTA, STPA, GSN, ISO 26262, or RBD) and claim conformance to it. The clause also states that if OMG implements or approves testing suites, a conformance claim requires satisfactorily completing them.

The project matches neither compliance point fully. It has no XMI import or export, so Type 1 does not hold. The YAML formats are metamodel-aligned serializations, not the views the specification specifies, and the formats deliberately exclude metamodel elements (the FMEA hazard element per ADR-12, the gate probability calculation bodies and the constraint blocks per ADR-11), so Type 2 does not hold either. ADR-8 already fixed the direction: the project states that it is based on the RAAML specification and claims compliance only where it fully matches the applicable compliance points. This task fixes the wording and where it applies.

### Decision

raaml claims only that it is "based on" the OMG RAAML specification. It never claims conformance or compliance with the specification. The canonical wording, used in README.md and in all user-facing documents, is:

> raaml is based on the OMG RAAML 1.1 specification. It does not claim conformance or compliance with the specification: it implements neither the XMI model interchange of Type 1 conformance nor the view specification of Type 2 conformance.

The wording rules:

- "based on", "aligned with", and "alignment is proven" are permitted claims. They state the metamodel alignment that the conformance checker proves (ADR-16).
- "conforms to", "is compliant with", "RAAML-conformant", and certification-mark style designations are not permitted claims about the project. They appear only in direct quotations of the specification COMPLIANCE clause or of the license terms.
- The internal names "conformance checker" and "conformance claim" denote the design-time schema-to-metamodel alignment proof. They are not claims of specification conformance, and user-facing documents keep "conformance" out of any sentence that could read as a claim about the project.
- The trademark notice in docs/THIRD-PARTY-NOTICES.md stays: the project is not endorsed by or affiliated with OMG.

A superseding ADR may revisit this decision if the project later adds an XMI import and export that covers all valid RAAML models (Type 1) or implements the specified views in full (Type 2). If OMG implements or approves a testing suite, completing it satisfactorily is an additional condition for any conformance claim.

### Alternatives

- Claim Type 1 conformance on the ground that the YAML formats capture the metamodel. Rejected: Type 1 requires importing and exporting conformant XMI for all valid RAAML models; the project has neither, and the license clause admits a conformance claim only for a full match.
- Claim Type 2 conformance for the FTA and FMEA methods. Rejected: the specification states the views it specifies as its notation views; the YAML formats are metamodel-aligned serializations that deliberately exclude elements (ADR-11, ADR-12). A partial match admits only the "based on" claim.
- Use "conformant" loosely in the README as a synonym for "aligned". Rejected: the COMPLIANCE clause reserves the words "compliance" and "conformance" for full matches, and a loose use of the reserved words is exactly what the clause forbids.

### Consequences

- README.md states the canonical wording; every future user-facing document follows the wording rules of this ADR.
- The conformance checker and the instance validator keep their names; their output describes the alignment proof, not a conformance claim.
- The OMG RAAML entry in docs/THIRD-PARTY-NOTICES.md records the COMPLIANCE clause constraint next to the license summary.
- A future XMI interchange or view-implementation feature reopens this decision with a superseding ADR.

## ADR-17 (2026-12-15): Validate the analysis files in layers: JSON Schema first, then the well-formedness rules, then the metamodel kind check

### Context

The instance validator task (docs/TASKS.md) needs a runtime check of a user's FTA, FMEA, and situation YAML files. ADR-14 fixed the division: the JSON Schemas state the shape (types, multiplicities, closed structure, kind enums, conditional per-kind rules) and delegated the cross-document and cross-file rules to the instance validator, with the `jsonschema` library added as a pinned dependency by this task. ADR-15 moved the XMI parsing into `raaml.metamodel` so the validator can read the metamodel index. The well-formedness rules of the format documents state what the validator must check, and the normative examples of the format documents must pass.

### Decision

The validator (`src/raaml/validator.py`, command wrapper `scripts/validate.py`) checks three document shapes, dispatched by the `format` key: `fta-1.0`, `fmea-1.0`, and a standalone situations document (no `format` key, a `situations` block) checked against the common meta-schema. Validation runs in three layers:

1. The JSON Schema layer, with the `jsonschema` library (pinned `jsonschema==4.26.0`, a runtime dependency recorded in THIRD-PARTY-NOTICES.md). The three schemas are registered from the package schemas directory through the `referencing` registry (pinned `referencing==0.37.0`), so the relative `$id` references resolve.
2. The well-formedness layer, which runs only when the schema layer passes: reference integrity (the top event, the gate inputs, outputs, and INHIBIT conditions, and the situation causes resolve to names in the document), the single top event, the one-producer rule, the top event not an input, acyclicity of the event and gate graph within the file and of the transfer reference graph across files, the `TypeIsTransferOut` constraint of transfer nodes, the `RPN=SEV*DET*OCC` formula where it is decidable (one cause with an occurrence, one failure mode rating, one effect with a severity, and a recorded RPN; compared with `math.isclose`, relative tolerance 1e-9, absolute tolerance 1e-12), and duplicate YAML keys.
3. The metamodel kind check: when the OMG reference files are fetched, every `kind` value is verified against the metamodel index (the FTA event kinds are classes of FTALib.xmi under `Event`; the gate kinds are classes under `Gate`; the FMEA failure mode kinds are classes of FMEALib.xmi under `FailureMode`; the situation kinds are stereotypes of GeneralRAAML.xmi under `Situation` or classes of GeneralRAAMLLib.xmi under `AnySituation`; the controlling measure kinds are `ControllingMeasure` sub-stereotypes of GeneralRAAML.xmi). The check skips with a note when the files are not fetched or `--no-metamodel-check` is given.

FTA well-formedness rule 7 ("Every event except the top event is the `output` of exactly one gate") contradicts the normative example of fta-yaml.md, in which the basic and house events are not the output of any gate and the example is a valid document. The validator implements the minimal reading that keeps the example valid: an event is the output of at most one gate (uniqueness, not existence), and the top event is exempt from the rule and from being an input. The wording of rule 7 in fta-yaml.md and json-schemas.md is updated to this reading in this change.

The transfer nodes of a file are checked for existence, format, and the `transferOut` flag; the referenced files are not validated in full, because they are validated when the user validates them; the cross-file cycle check follows the whole transfer chain. The YAML loader rejects duplicate mapping keys, because PyYAML silently collapses them and the formats require unique names. The multiplicities are enforced by the schemas (conformance-proven against the metamodel) and by the format rules, which are stricter where they differ from the metamodel bounds (for example `Gate.source` is 0 to many in the metamodel, but the format requires at least one input). The exit codes follow the conformance checker: 0 pass, 1 findings (including a missing input file), 2 missing or malformed schemas.

### Alternatives

- Validate without the `jsonschema` library, with hand-written schema enforcement. Rejected: the schemas are the machine-readable formats (ADR-14); a second enforcement would drift from them.
- Require the fetched reference files for every validation. Rejected: the validator would be unusable without the on-demand fetch; the kind check skips with a note instead.
- Validate the referenced transfer files in full. Rejected: duplicated findings and a slow cascade; each file is validated when the user validates it.
- Implement rule 7 literally. Rejected: it would reject the normative example of fta-yaml.md, which two documents call valid.
- Compute the gate probabilities in the validator. Rejected: probability computation is an evaluation feature, not a well-formedness check; the well-formedness rule list of fta-yaml.md is the contract.

### Consequences

- The `jsonschema` and `referencing` libraries are runtime dependencies, pinned in pyproject.toml and attributed in THIRD-PARTY-NOTICES.md. Their transitive dependencies (`attrs`, `jsonschema-specifications`, and `rpds-py`) are not separately attributed: Section 2 of THIRD-PARTY-NOTICES.md records the declared dependencies and build tools, following the existing entries for pytest and its transitive packages.
- The FTA format schema description no longer claims that the gate probability calculations are checked by the instance validator, and the FMEA schema description no longer claims a closed causal structure check: neither is a well-formedness rule (ADR-17 rejects probability computation in the validator).
- The validator is importable (`validate_file`, `validate_paths`, `main`) for the CLI validation command that a later task adds.
- The tests run without the fetched reference files, except the kind-check test against the real index, which skips when the vendor directory is absent.
- The wording of FTA well-formedness rule 7 in fta-yaml.md remains to be clarified by the format owner.

## ADR-16 (2026-12-15): Prove schema-to-metamodel alignment with a mapping document and a coverage-based conformance check

### Context

The format documents ([fta-yaml.md](formats/fta-yaml.md), [fmea-yaml.md](formats/fmea-yaml.md), [shared-yaml.md](formats/shared-yaml.md)) carry human-readable per-field mapping tables to the OMG RAAML metamodel, and the JSON Schemas (ADR-14) implement those formats. The tables can drift from the schemas and from the specification: the checker for the first task of this kind found that [fmea-yaml.md](formats/fmea-yaml.md) attributed the `calculation` association to `AbstractFMEAItem`, while the XMI files declare it on `FMEAItem` only. The alignment must be a repeatable proof, not a reading, and the proof must fail when a schema field loses its metamodel counterpart or when the metamodel gains an element the formats do not account for.

### Decision

The conformance proof lives in three places. `src/raaml/conformance-mapping.yaml` is the machine-readable projection of the mapping tables, shipped as package data, with one entry per field path: `maps_to` targets, `values` for enum-like fields whose values are element names verbatim, `values_enumeration` for fields constrained by a metamodel enumeration, and `document_identification` for the `format` keys that have no metamodel counterpart. `src/raaml/conformance.py` proves three claims against the index built in memory from the vendor XMI files by `raaml.metamodel.build_index`: every field path the schemas define has a mapping entry, every target resolves to a real metamodel element (classes, attributes, stereotypes, extension properties, associations, enumerations), and every in-scope metamodel element is mapped or explicitly excluded with a reason in the document's `excluded` list. `scripts/check-conformance.py` is the command wrapper. The index is never read from or written to disk by the checker (ADR-9): the proof runs against the specification files themselves.

Coverage rules: an attribute target covers the attribute, its owner class, and its named association; a stereotype or extension-property target covers the element and its carrier; an enumeration target covers the enumeration and all of its literals; a class is covered when any transitive subclass is covered, because a subclass instance is an ancestor instance. An element is in scope when it is a named class, a named class attribute, a named stereotype, a non-`base_` extension property, a named enumeration with its literals, or a named association; unnamed elements carry no name and cannot be referenced, so they are out of scope. Exclusions win over inherited coverage, and a contradiction is reported only when a direct mapping claim meets an exclusion. The XMI files write association-end properties as "<role> <Type>"; a mapping target "Gate.source" resolves to the attribute named "source" or starting with "source ", so the notation of the format documents and of the XMI files meet in one rule. UML `NamedElement` name and documentation are external to the RAAML packages and are accepted as `named-element` targets (ADR-10).

The check is a design-time proof over the schemas and the specification; it never runs against a model file. The instance validation of a user's FTA or FMEA file stays a separate task (ADR-14).

### Alternatives

- Parse the mapping tables out of the Markdown format documents. Rejected: Markdown tables are not a stable interface; a machine-readable projection keeps one normative source per target and lets the proof read it without text mining.
- Read the derived `metamodel-index.json` from disk. Rejected: the index is a derived artifact that may be stale; building in memory from the checksum-verified vendor files keeps the proof anchored to the specification.
- Report uncovered elements without an exclusion mechanism. Rejected: many metamodel elements legitimately have no YAML field (constraint blocks, the abstract declarations, the redefined attributes); without recorded exclusions the check would drown in false findings, and the exclusion reason would keep the rationale next to the evidence.

### Consequences

- The first real run passes: 52 field paths mapped, 113 targets resolved, 62 recorded exclusions, zero findings, and it fixed the `calculation` owner error in the FMEA format document.
- A schema field or a metamodel element added later breaks the check until the mapping document is updated, which is the intended drift alarm.
- The instance validator (next task) can reuse the same index and the same resolution rules for element names.

## ADR-15 (2026-12-14): Move the XMI parsing logic into the raaml package as the metamodel module

### Context

The metamodel index extractor lived in the standalone script `scripts/extract-metamodel-index.py` (ADR-9). The next conformance tasks in docs/TASKS.md — the conformance checker that maps the YAML schema fields to metamodel elements, and the instance validator that checks an analysis file against the metamodel — need to read the index programmatically. A script under `scripts/` is not importable from the package or from the tests, and duplicating the parsing logic would fork the interpretation of the XMI files.

### Decision

The parsing logic moves into the package as `src/raaml/metamodel.py`, with the public functions `build_index(vendor_dir)`, `missing_files(vendor_dir)`, `write_index(index, output)`, and `main(argv)`; `MissingReferenceError` names the absent reference files. `build_index` accepts an optional file list so the tests can run on synthetic XMI fixtures instead of the fetched specification files. The script `scripts/extract-metamodel-index.py` becomes a thin command wrapper that calls `raaml.metamodel.main` and keeps its command line and default vendor directory; it falls back to the repository `src/` directory when the package is not installed. The refactored parser produces an index that is identical to the previous one for the same inputs, apart from the `meta.generator` string. The test suite covers the parser with synthetic XMI fixtures (classes, attributes with multiplicities, generalizations, enumerations, stereotypes, extensions, associations, constraints, comments, unresolved references, checksums) and verifies the real vendor files when they are fetched.

### Alternatives

- Keep the logic in the script and import it by path. Rejected: path-based imports are fragile and the script carries a command line interface the package does not need.
- Duplicate the parsing logic inside the conformance checker. Rejected: two interpretations of the XMI files would drift, and the index would lose its single source.

### Consequences

- The conformance checker and the instance validator import `raaml.metamodel` directly.
- The tests run without the fetched specification files; the real-file test skips when the vendor directory is absent.
- Regenerating the index through the script produces the same output as before, so existing index files stay valid.

## ADR-14 (2026-12-14): Enforce the analysis formats with JSON Schema draft 2020-12 documents and a shared common meta-schema

### Context

The FTA format (ADR-11), the FMEA format (ADR-12), and the shared vocabulary (ADR-13) are defined as closed normative documents with per-field mapping tables to the OMG RAAML metamodel. The formats need machine-readable enforcement: the instance validator and the CLI validation command check an analysis file against its format, and the conformance checker proves that every schema field maps to a metamodel element. The shared vocabulary must be expressed once and referenced by the two format schemas, because the Core RAAML and General RAAML concepts (the situation block, the `IDCarrier` identification, the controlling measures) are common to both analyses and to future formats.

### Decision

The JSON Schema task is resolved with these decisions:

- The schemas are JSON Schema draft 2020-12 documents in `src/raaml/schemas/`: `fta-1.0.schema.json`, `fmea-1.0.schema.json`, and `raaml-common-1.0.schema.json`. They ship with the package through the `package-data` entry in `pyproject.toml`. The design and the rule-by-rule enforcement division are documented in [json-schemas.md](formats/json-schemas.md).
- The common meta-schema is the implementation of the ADR-13 vocabulary layer. Its `$defs` block carries the shared building blocks (`nonEmptyString`, `description`, `id`) and the situation vocabulary (`situations`, `situation`, `controllingMeasure`); its root validates a standalone situation document. The two format schemas reference the common schema by the relative `$id` URI for the shared building blocks. The closed `fta-1.0` and `fmea-1.0` formats gain no `situations` key.
- The closed formats are enforced with `additionalProperties: false` at every object level of every schema. The `kind` values and enumeration literals are the metamodel element names verbatim, as the format documents require.
- The per-kind probability rules are conditional schema rules: a `HouseEvent` requires the `probability` field and the `HouseEventProbability` enumeration (`OCCURS`, `NOT_OCCUR`), and a `ZeroEvent` probability must be the constant `0`. The gate-kind rules (the `INHIBIT` single input and `condition`, the `MAJORITY_VOTE` required `m`) are conditional rules as well.
- Rules JSON Schema cannot state are delegated to the instance validator, and the division is recorded rule by rule in json-schemas.md: reference integrity (the `topEvent`, `output`, `inputs`, and `causes` name resolution), the single top event, the one-gate-output rule, acyclicity, the cross-file `TypeIsTransferOut` check, and the `RPN=SEV*DET*OCC` formula arithmetic.
- The `jsonschema` Python library is not added as a dependency with this design. The instance validator task adds it, pins the version, and records it in THIRD-PARTY-NOTICES.md. The schemas were verified against the documented examples and against invalid instances in a disposable environment during the design.

### Alternatives

- JSON Schema draft-07. Rejected: no benefit for these formats; draft 2020-12 is the current standard and the conditional rules read cleanly with `if`/`then`.
- One combined schema for both formats with a discriminator. Rejected: the two formats are closed, separate documents with different top-level keys; a combined schema would weaken the closedness and the error messages.
- A top-level `schemas/` directory in the repository. Rejected: the schemas ship with the package and the CLI reads them from the installed package; `src/raaml/schemas/` is the final location and avoids a later move.
- Expressing every well-formedness rule in the schema, including the cross-reference and arithmetic rules. Rejected: JSON Schema cannot state name resolution across a map, acyclicity, or floating-point products; forcing them would produce fragile schemas that duplicate the validator.
- Vendoring the metamodel alignment into the schemas as custom keywords. Rejected: the alignment proof is the job of the conformance checker against the mapping tables of the format documents; the schemas stay standard JSON Schema so any validator can use them.

### Consequences

- Every format-document field has a schema counterpart, and the conformance checker can read the schema files together with the mapping tables to prove the alignment in both directions.
- The instance validator implements only the rules the division assigns to it, and the rule-by-rule table in json-schemas.md is its specification input.
- The package data must stay in sync with the schema files; a schema change is a format change and follows the same review as a format-document change.
- The `jsonschema` dependency arrives with the instance validator task, with its pin and third-party notice.

## ADR-13 (2026-12-14): Define the shared CoreRAAML and GeneralRAAML mapping as a vocabulary layer, not as new format keys

### Context

The shared mapping task must turn the Core RAAML and General RAAML elements that both analyses build on into a YAML mapping: the Core Profile elements `Situation`, `IDCarrier`, `RelevantTo`, `Violates`, and `ControllingMeasure` (CoreRAAML.xmi), and the General Concepts Profile elements `Item`, `FailureMode`, `Fault`, `Error`, `Hazard`, `Prevention`, `Detection`, and `Mitigation` (GeneralRAAML.xmi), with their library classes in CoreRAAMLLib.xmi and GeneralRAAMLLib.xmi. Both analyses sit on the same root: every FTA event chain ends at `AnySituation`, and every FMEA item chain ends at `AnySituation` through `AbstractRisk` and `Scenario`. The two format documents, fta-yaml.md and fmea-yaml.md, are complete and closed: unknown keys are not permitted, and ADR-12 already excluded the hazard element from the FMEA format. The next tasks implement the formats as JSON Schema documents "with a common meta-schema for the shared RAAML concepts".

### Decision

The mapping is defined in [shared-yaml.md](formats/shared-yaml.md) with these decisions:

- The shared mapping is a vocabulary layer in its own format document. It adds no top-level key to the closed `fta-1.0` and `fmea-1.0` formats. The JSON Schema task implements it as the common meta-schema that the two format schemas reference.
- A situation is one block with a `kind` field whose value is a metamodel element name verbatim: a General Concepts Profile stereotype (`FailureMode`, `Fault`, `Error`, `Hazard`) or a library class (`UndesiredState`, `Scenario`, `Loss`). The kind table gives both forms for the elements that exist in both, the stereotype that marks the situation in tooling and the library class that defines its semantics.
- Causal edges are stated once, through the `causes` field of the preceding situation, the `from` end of the `Causality` association. The three specialized causal associations (`Activation`, `ErrorPropagation`, `ErrorRealization`) inherit from `Causality`, so the generic edge covers them and the format does not restate the specialization.
- The relationships `relevantTo`, `violates`, and `controllingMeasures` are owned by the situation block. In every Core Profile dependency the client is a situation (constraints `ClientIsSituation` for `RelevantTo` and `Violates`, `SupplierIsSituation` for `ControllingMeasure`), so the placement satisfies the constraints by construction and keeps each situation's edges in one place.
- The controlling measure kinds are the GeneralRAAML sub-stereotypes of `ControllingMeasure`: `Prevention`, `Mitigation`, `Detection`, plus `Recommendation` for completeness. The `affects` field carries the `ControllingMeasure.affects` extension property.
- The FMEA `item` block consumes the `Item` stereotype; the `IDCarrier` mapping serves `item.id` and the shared `id` field. The element `member`, `boundaryMember`, `referencedElement`, and the `ElementGroupBasedItem` kind have no field in the closed formats; the mapping table records them so the conformance checker accounts for them.

### Alternatives

- Adding an optional `situations` top-level key to both formats now. Rejected: it reopens the completed, closed formats, and neither format needs the block for its own metamodel structure; the vocabulary serves the shared meta-schema and future analysis formats.
- A separate top-level `relationships` section keyed by dependency. Rejected: it scatters one situation's edges across the file, and the client-is-situation constraints would need a second lookup to verify.
- Modeling the measure kinds as fields on the situation (for example a `prevention` list). Rejected: `Prevention`, `Mitigation`, and `Detection` are profile stereotypes on `ControllingMeasure` dependencies, not attributes of the situation; the stereotype name belongs in the measure `kind` field.
- Restating the specialized causal associations (`Activation`, `ErrorPropagation`, `ErrorRealization`) as separate edge kinds. Rejected: they inherit from `Causality`, and a `causes` edge between a fault and an error situation already states the propagation; extra kinds would duplicate the metamodel's own generalization.

### Consequences

- The conformance checker maps every shared YAML field to a metamodel element by name; the mapping table in shared-yaml.md is its input, and the documented exclusions (the `Item` boundary detail, `PresentIn`, the state machine stereotype `FailureState`, the `Factor` and `Limitation` classes) are accounted for.
- The JSON Schema task implements the shared definitions from this document as the common meta-schema; the FTA and FMEA schemas reference it.
- Future analysis formats, for example a hazard or STPA-style analysis, build on the same situation vocabulary without changing `fta-1.0` or `fmea-1.0`.
- The ADR-12 exclusion of the hazard element from the FMEA format is unchanged; the shared `Hazard` kind is available outside the FMEA format.

## ADR-12 (2026-12-14): Represent one FMEAItem per FMEA YAML file with inlined failure mode, causes, effects, and RPN

### Context

The FMEA schema design task must turn the OMG FMEA metamodel into a YAML format that agents can write and tools can validate. The metamodel root is `FMEAItem` (FMEALib.xmi), which specializes `AbstractFMEAItem` with Real quantitative attributes. An item composes exactly one `FailureMode` (one of the seven abstract function failure classes `LossOfFunction` through `UnintendedFunction`), zero to many ordered `Cause` instances with `occurrence`, zero to many `Effect` instances with `severity`, a `RPNCalculation` whose constraint states `RPN=SEV*DET*OCC`, and `previousRPNValues`. The `Cause`, `Effect`, and `FailureMode` classes carry `premitigation*` list attributes for the pre-mitigation ratings. The metamodel has no container class that groups several items. The FMEA Library redefines `AbstractFMEAItem.harmPotential` with multiplicity [0] and the comment "Pre-existing risk. Not used in FMEA method", while the task description lists Hazard among the covered elements.

### Decision

The format is defined in [fmea-yaml.md](formats/fmea-yaml.md) with these decisions:

- One YAML file is one `FMEAItem`. A multi-item study is a set of files. This follows the ADR-11 rejection of multi-tree containers: a container would have no metamodel counterpart.
- `failureMode` is required in the format, tightening the metamodel multiplicity (0 to 1), because the FMEA method requires the failure mode of the item. The `kind` field carries one of the seven function failure class names verbatim, even though the classes are abstract; they are the method's kind taxonomy.
- The failure mode, causes, and effects are inlined blocks under the item, mirroring the composite associations `AbstractFMEAItem.failureMode`, `.cause`, and `.finalEffect`. The format states each rating once, at its element: `Cause.occurrence`, `FailureMode.detectability`, `Effect.severity`, and the `premitigation*` lists with their verbatim plural names.
- The `rpn` block records `RPN` and `previousRPNValues` (the assessed RPN before mitigation). `RPNCalculation.OCC`, `.DET`, and `.SEV` receive the ratings at evaluation; the validator checks `RPN = SEV × DET × OCC` where exactly one input of each factor exists.
- The hazard element has no YAML field. The FMEA Library itself redefines `harmPotential` with multiplicity [0] and states that pre-existing risk is not used in the FMEA method; the effects carry the consequence semantics, and a `Loss` is recorded as an effect whose description names the loss. The mapping table records this exclusion so the conformance checker accounts for it.
- `item.id` maps to the `IDCarrier` stereotype `Id` extension property (CoreRAAML.xmi) for human-readable identification.

### Alternatives

- An `rpn` block that restates `OCC`, `DET`, and `SEV` verbatim as `RPNCalculation` fields. Rejected: it states every rating twice, once at the element and once in the calculation, and the consistency rule would need to police the duplication.
- A single file holding several FMEA items. Rejected: no metamodel container class exists, the same reason as ADR-11 rejects the multi-tree FTA container.
- A `hazards` map linked from the item, because the task description lists Hazard. Rejected: the FMEA Library redefines `harmPotential` with multiplicity [0] and marks it unused in the FMEA method; a YAML field for it would have no valid metamodel target and would break the provable alignment rule.
- Omitting the `premitigation*` attributes as evaluator internals. Rejected: unlike the FTA gate calculations, these are plain data attributes on `Cause`, `FailureMode`, and `Effect`, so the format records them and the conformance checker sees them covered.

### Consequences

- The conformance checker maps every YAML field to a metamodel element by name; the mapping table in the format document is its input. The four documented exclusions (harmPotential, the scenario structure, the RPNCalculation input attributes, and the constraint body) are accounted for in the mapping table.
- The JSON Schema task in docs/TASKS.md implements this format with the shared meta-schema for the common RAAML concepts.
- The instance validator enforces the well-formedness rules, including the single-input RPN product check.
- A study that needs hazards must model them outside the FMEA format, for example in a later analysis format built on the shared mapping task.

## ADR-11 (2026-12-14): Represent one FTATree per FTA YAML file with named events and gates

### Context

The FTA schema design task must turn the OMG FTA metamodel into a YAML format that agents can write and tools can validate. The metamodel is a UML class model: `FTATree`, the `Event` hierarchy (`TopEvent` through `ZeroEvent`), and the `Gate` hierarchy (`AND` through `NOT`) are instances linked by the input, output, and condition associations in `FTALib.xmi`; the FTA Profile in `FTA.xmi` expresses the event kinds, the gate kinds, and the transfer nodes (`TransferIn`, `TransferOut`) as stereotypes; `HouseEventProbability` is an enumeration with the literals `OCCURS` and `NOT_OCCUR`. YAML has no objects or references, so the format must choose how to express the event/gate graph, the kind discriminator, and the transfer nodes.

### Decision

The format is defined in [fta-yaml.md](formats/fta-yaml.md) with these decisions:

- One YAML file is one `FTATree`. The `tree.topEvent` field names the top event.
- `events` and `gates` are maps from unique names to definitions. The `kind` field carries the metamodel element name verbatim: `TopEvent` through `ZeroEvent` for events, `AND` through `NOT` for gates, `OCCURS` and `NOT_OCCUR` for the house event probability.
- The bipartite event/gate graph is stated once: `gates.*.inputs` lists the input events (`Gate.source`) and `gates.*.output` names the event the gate produces (`Gate.target`). The event-side associations `Event.source` and `Event.target` are derived from them.
- `TransferIn` is a gate input entry of the form `tree: <path>`; `TransferOut` is the boolean `tree.transferOut`. The instance validator enforces the constraint `TypeIsTransferOut` from `FTA.xmi`.
- `HouseEvent.probability` carries the `HouseEventProbability` enumeration; the other event kinds carry the inherited `FTAElement.probability` Real.
- The gate probability calculations live in the `FTALib.xmi` operation bodies and the `*ConstraintBlock` classes. They have no YAML counterpart; the format records the calculation rules for the evaluator.

### Alternatives

- A nested tree document that inlines gates under events. Rejected: it states every edge twice, and it makes DAG reuse and transfer references awkward.
- One file holding several trees. Rejected: `FTATree` is one tree with one top event, and a multi-tree container would have no metamodel counterpart.
- Lowercased or short kind values (`basic`, `and`). Rejected: verbatim names map 1:1 to the metamodel element names, so the conformance checker compares values without a translation table.

### Consequences

- The conformance checker maps every YAML field to a metamodel element by name; the mapping table in the format document is its input.
- The JSON Schema task in docs/TASKS.md implements this format as schema documents with a common meta-schema.
- The instance validator must enforce the well-formedness rules of the format document, including `TypeIsTransferOut`.
- The `format` key is document identification without a metamodel counterpart; the conformance checker must treat it as such.

## ADR-10 (2026-12-14): Fetch the UML and SysML XMI reference files on demand for full type resolution

### Context

The metamodel index (ADR-9) records 119 references that stay unresolved because they point into the UML 20161101 and SysML 20181001 packages: 91 references into `UML.xmi` (stereotype extension bases such as `base_Class` and `base_Dependency`, generalization bases, and metamodel-reference imports), 22 into `PrimitiveTypes.xmi` (the attribute types `Integer`, `Real`, and `String`), and 6 into `SysML.xmi`. The conformance checker must report unmapped fields and uncovered metamodel elements, and the instance validator must check attribute types and multiplicities. Without the target files, these references stay dangling and the alignment proof stays open at every boundary that crosses into UML or SysML.

The measured sizes on 2026-12-14 are: `UML.xmi` 1,901,856 bytes, `PrimitiveTypes.xmi` 2,880 bytes, and `SysML.xmi` 437,071 bytes.

### Decision

The vendoring decision task in docs/TASKS.md resolves as follows: fetch the three files on demand into the local, git-ignored `vendor/omg-raaml/` directory, under the same license policy as ADR-8. UML and SysML are OMG specifications under the same OMG limited specification license: they may be used locally for informational purposes, but they must never be committed or pushed. The work extends `scripts/fetch-omg-specs.sh` with the three remote paths, adds their SHA-256 anchors to `CHECKSUMS.sha256`, and updates `vendor/omg-raaml/README.md` and `docs/THIRD-PARTY-NOTICES.md` with the source and license summaries. After the fetch, the extractor resolves every import and reference, and the conformance checker can require zero unresolved references as a verification condition.

### Alternatives

- Commit the files for offline reproducibility. Rejected: the license condition travels with the copies, and any push would post them on a network computer (ADR-8).
- Do not fetch them; treat the 119 references as declared external anchors that are verified by name only. Rejected: a name-only anchor does not prove that the referenced UML and SysML elements exist and are the metaclasses the RAAML packages import, and the project rule requires a provable alignment with the OMG metamodel.
- Fetch only `PrimitiveTypes.xmi`. Rejected: it resolves 22 of the 119 references and leaves the stereotype bases and generalizations dangling, and the two large files together add only about 2.3 MB.

### Consequences

- `scripts/fetch-omg-specs.sh`, `CHECKSUMS.sha256`, the vendor README, and `docs/THIRD-PARTY-NOTICES.md` must be extended before the conformance build tasks run.
- The local vendor directory grows by about 2.3 MB.
- The conformance checker can report zero unresolved references as a verification condition.
- If a future RAAML package revision changes its imports, revisit this decision with a superseding ADR.

## ADR-9 (2026-12-14): The metamodel index is a derived artifact and is never committed

### Context

The metamodel analysis task needed a machine-readable index of the RAAML
metamodel extracted from the 8 XMI files. The index reproduces substantial
specification content: class and attribute names, OCL constraint bodies, and
comment bodies. Under the OMG limited specification license recorded in ADR-8,
condition 2 forbids copying or posting the specification on any network
computer. A committed index would carry the same risk as a committed
specification file, because the license conditions travel with the copies.

### Decision

`scripts/extract-metamodel-index.py` (MIT, committed) parses the fetched XMI
files and writes the index to `vendor/omg-raaml/metamodel-index.json`, inside
the git-ignored vendor directory. The index is never committed. It is
deterministic for a fixed set of input files, and its `meta.source_files`
section records the SHA-256 checksum of every input, so the index is anchored
to the same checksums as the specification files. Regenerate it after
`scripts/fetch-omg-specs.sh`. The index records 119 references that stay
unresolved because they point into the UML and SysML packages; they are the
input for the vendoring decision task in docs/TASKS.md.

### Alternatives

- Commit the index. Rejected: it is derived from the specification, and the
  license conditions travel with the copies.
- Keep no index and parse the XMI files inside the conformance checker only.
  Rejected: a standalone index supports the schema design work and review
  without re-parsing the XMI files each time.

### Consequences

- The index exists only on machines that ran the fetch and extract scripts.
- The pre-commit hook does not verify the index itself; the checksums of the
  source XMI files anchor its inputs.
- The unresolved references in the index quantify what full type resolution
  would require from the UML and SysML packages.

## ADR-8 (2026-12-14): Correct the OMG RAAML license attribution and fetch the reference files on demand

### Context

ADR-3 recorded that OMG declares the RAAML specification under the MIT License. That claim came from the JSON-LD metadata on the About-RAAML web page. There, the `dc:terms/license` predicate belongs to the About web page itself, not to the specification. The copyright page of RAAML-1.1.pdf (formal/24-12-01) states the actual terms: an OMG limited specification license that permits informational use, copying, and distribution under the Copyright Act, but forbids posting copies on any network computer, resale, and modification. Committing the specification files would post copies on a network computer as soon as the repository reaches a remote.

### Decision

This ADR supersedes the license facts and the vendoring mechanism of ADR-3. The reference files are no longer committed. `scripts/fetch-omg-specs.sh` fetches them on demand into the local, git-ignored `vendor/omg-raaml/` directory. The repository keeps only the checksum anchor, the provenance README, the local `.gitignore`, and the fetch script. The attribution quotes the license terms from the PDF copyright page. The conformance work must respect the COMPLIANCE clause: the project states that it is based on the RAAML specification, and it claims compliance only where it fully matches the applicable compliance points. The specification blobs that the early commits carried were purged from the local history in the same session, before the first push to any remote.

### Alternatives

- Keep the files committed and keep the repository private. Rejected: the license condition travels with the copies, and any push or clone on another machine would post them.
- Keep only the XMI files committed. Rejected: the XMI files carry no separate license grant, and the conservative reading places them under the same specification terms.
- Delete the reference files entirely. Rejected: the conformance verification needs them locally, and the license permits local informational use.

### Consequences

- A fresh clone must run `scripts/fetch-omg-specs.sh` before the conformance work. The pre-commit hook notes missing files and fails on checksum mismatches.
- The repository stays pushable: it contains no copies of the specification.
- The early commit messages mention the OMG reference files, but their trees no longer contain them. This ADR and the correction commit explain the change.

<!-- [CAT] Tooling -->

## ADR-7 (2026-12-14): Build agent skips the test step until the test suite exists

### Context

The build agent and the pre-commit hook land before the project skeleton (Phase 4 of the bootstrap). pytest exits with code 5 when it collects no tests, which would block the Phase 3 commit or report a false failure.

### Decision

`scripts/build-agent.sh` skips the test step while the `tests/` directory does not exist, and it prints an explicit skip line. The build and the lint steps always run. The conditional is removed when the test suite lands with the skeleton. The formatter and lint steps only examine source directories that exist.

### Alternatives

- Let the commit fail until the tests exist. Rejected: it blocks the scaffolding phases by design.
- Add an empty test in Phase 3. Rejected: it blurs the boundary to the boilerplate phase.

### Consequences

- The Phase 3 commit passes with an explicit test skip, not a false pass.
- After Phase 4, every commit runs the full suite.

## ADR-6 (2026-12-14): Ruff configuration parameters

### Context

The tool-configs module starts from the tool defaults, adds few parameters with a clear cause, verifies the config against the installed tool, and records the deviations.

### Decision

Keep the ruff defaults and add three parameters: `line-length = 100` (the default 88 is tight for the analysis tooling code), `target-version = "py312"` (matches `requires-python`), and `lint.select = [E, W, F, I, UP, B]` (the default rule sets plus isort, pyupgrade, and bugbear). The config is verified against ruff 0.17.7 with the project sources and with a violation sample that the config must flag.

### Alternatives

- The default config with no parameters. Rejected: no import-order or pyupgrade enforcement.
- More rule sets (for example ANN type annotations). Rejected for now: keep the deviation set small; extend later with an ADR if the need is clear.

### Consequences

- `ruff format` is the formatter (black compatible), line length 100.
- Import order and unused imports are lint errors.
- The verified config lives in `pyproject.toml` under `[tool.ruff]`.

## ADR-5 (2026-12-14): Exact version pins for the development tools

### Context

All contributors and agents must run the same tool versions, and the build backend must support the PEP 639 `license = "MIT"` field.

### Decision

Pin the development tools exactly in `[project.optional-dependencies] dev`: `pytest==9.2.0` and `ruff==0.17.7` (the versions installed on 2026-12-14). The build backend is `setuptools>=77` for PEP 639 license support. The runtime dependency is `pyyaml>=6` (6.0.4 installed). Upgrade a pin only as a deliberate change with an ADR.

### Alternatives

- Loose version ranges. Rejected: different machines could resolve different versions.
- A lock file tool (pip-tools or uv). Rejected for now: the pin list is small; revisit if the dependency tree grows.

### Consequences

- The development environment is reproducible from `pyproject.toml` alone.
- Tool upgrades are explicit, reviewable changes.

## ADR-4 (2026-12-14): Native Python venv development environment

### Context

The dev_environment module resolves `auto` to native for a Python-only project. The system Python is 3.14.4, and the project needs Python 3.12+.

### Decision

Use a native Python virtual environment at `.venv/`, created with `python3 -m venv .venv`, with the dependencies from `pyproject.toml`. The `.python-version` file records 3.14. The smoke test is `import raaml` plus the version check from `importlib.metadata`.

### Alternatives

- A containerized environment (Podman or Docker). Rejected: overhead without benefit for a single-language project.
- No environment. Rejected: it loses the isolation of the pinned tool versions.

### Consequences

- The scripts in `scripts/` run the tools through `.venv`.
- The setup and troubleshooting steps are in the dev-environment skill.

<!-- [CAT] Project -->

## ADR-3 (2026-12-14): Vendor the OMG RAAML specification files

### Context

The YAML schemas of this project must be proven aligned with the OMG RAAML metamodel. The metamodel exists only as XMI files on OMG.org. The site rejects the default curl user agent, so downloads need a browser user agent. OMG declares the RAAML specification under the MIT License in the OMG specification metadata. The FTA and FMEA packages import the CoreRAAML and GeneralRAAML packages, so those are required for a complete verification.

### Decision

Vendor 8 XMI metamodel packages and the RAAML 1.1 PDF as immutable reference files in `vendor/omg-raaml/`, anchored by SHA-256 checksums in `CHECKSUMS.sha256`. Fetch and verify them with `scripts/fetch-omg-specs.sh`. The git pre-commit hook verifies the checksums on every commit. Attribution and trademark notices are in `docs/THIRD-PARTY-NOTICES.md` and `vendor/omg-raaml/README.md`. The path `vendor` is in `exclude_paths`, so the text checks of the verification do not examine the immutable third-party files.

### Alternatives

- Fetch the files on demand only. Rejected: the verification would not be reproducible offline, and there would be no integrity anchor.
- Vendor only the four files FTA, FMEA, and their libraries. Rejected: the FTA and FMEA profiles import CoreRAAML and GeneralRAAML, so the verification would be incomplete.
- Use a git submodule. Rejected: OMG provides no repository, and the extra ceremony gives no benefit over checksums.

### Consequences

- The repository grows by about 4 MB.
- Conformance work is reproducible offline against fixed bytes.
- Accidental changes to the reference files are detected by the checksum verification in the pre-commit hook.

## ADR-2 (2026-12-14): Project type, languages, and layout

### Context

The project produces and consumes YAML data files and needs tooling to parse the OMG XMI specifications and to verify schema alignment. The type, the language version, and the code layout must be fixed before the first code.

### Decision

The project type is `software`. The implementation language is Python 3.12+ (developed and tested on Python 3.14). The analysis files are YAML. The code uses the `src/` layout with the package `raaml`. The name `raaml` does not collide with a Python standard library or common third-party module name. Every source file carries the copyright line and the SPDX line `SPDX-License-Identifier: MIT`.

### Alternatives

- A documentation-only project. Rejected: the conformance requirement needs executable verification scripts.
- A flat layout with the package at the repository root. Rejected: the `src/` layout prevents accidental imports from the working directory and matches the Python packaging guidance.

### Consequences

- The package is installed with an editable install (`pip install -e .`).
- Imports in tests always test the installed package.
- Source, script, and configuration files carry the copyright and SPDX headers.

<!-- [CAT] Governance -->

## ADR-1 (2026-12-14): Adopt agent-scaffolding

### Context

The project must have governance, documentation, and agent instructions that work with all AI agents.

### Decision

Apply the agent-scaffolding agent skill 0.4.0 with the configuration in `.agent-scaffolding.yml`. The commit mode is AUTONOMOUS.

### Alternatives

- Documents and agent instructions that you write for each project
- Instructions for one platform only (for example only `CLAUDE.md` or only `.github/copilot-instructions.md`)

### Consequences

- `AGENTS.md` is the supreme authority for agent behavior.
- Procedures are only in `docs/skills/`.
- The state documents (`TASKS.md`, `CHANGELOG.md`, and `DECISIONS.md`) are up to date before each commit.
