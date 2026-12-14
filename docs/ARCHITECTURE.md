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

The project is in its early stage. The current components are the command line interface, the JSON Schema documents of the analysis formats, the build and format agents, the specification fetch script, and the metamodel index extractor. The conformance checker and the instance validator are planned; see [docs/TASKS.md](TASKS.md).

## Directory Structure

```
/
├── AGENTS.md               ← Governance for AI agents
├── README.md               ← Entry point
├── CHANGELOG.md            ← Changes between versions
├── LICENSE.md              ← MIT License
├── .agent-scaffolding.yml  ← Scaffolding configuration
├── pyproject.toml          ← Package metadata, tool pins, ruff and pytest config
├── src/raaml/              ← The raaml package (CLI, metamodel parser)
│   ├── metamodel.py        ← XMI parser that produces the metamodel index
│   └── schemas/            ← The JSON Schema documents of the analysis formats
├── tests/                  ← pytest tests
├── scripts/
│   ├── build-agent.sh      ← Build, test, and static analysis
│   ├── formatter-agent.sh  ← Format and lint check
│   ├── fetch-omg-specs.sh  ← Fetches the OMG reference files on demand
│   ├── extract-metamodel-index.py ← Extracts the metamodel index from the fetched XMI files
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
    ├── formats/            ← YAML format definitions
    ├── agents/             ← Subagent definitions
    └── skills/             ← Agent skills
```

## Component Descriptions

| Component | Purpose |
|---|---|
| `src/raaml/cli.py` | Command line interface: `raaml` prints usage and version; analysis subcommands are planned |
| `src/raaml/__main__.py` | `python -m raaml` runner |
| `src/raaml/metamodel.py` | XMI parser module: reads the fetched OMG RAAML XMI files and produces the metamodel index; the conformance checker and the instance validator build on it (see ADR-15) |
| `src/raaml/schemas/` | The JSON Schema documents: the FTA format, the FMEA format, and the common meta-schema for the shared RAAML concepts; shipped as package data (see ADR-14) |
| `scripts/fetch-omg-specs.sh` | Downloads the OMG RAAML reference files into the local, git-ignored `vendor/omg-raaml/` and verifies their SHA-256 checksums |
| `scripts/extract-metamodel-index.py` | Thin command wrapper around `src/raaml/metamodel.py`; writes the machine-readable metamodel index `vendor/omg-raaml/metamodel-index.json` (derived artifact, never committed; see ADR-9) |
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
