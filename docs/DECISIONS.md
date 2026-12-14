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
