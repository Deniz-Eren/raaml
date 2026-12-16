# raaml

Fault Tree Analysis (FTA) and Failure Mode and Effects Analysis (FMEA) in YAML, aligned with the OMG RAAML specification.

The project reads and writes YAML analysis files that break down the failure modes and risks of undesired events in a target software project. The YAML formats are designed to align with the OMG RAAML 1.1 metamodels, and that alignment is checked and proven by scripts against the OMG specification files.

raaml is based on the OMG RAAML 1.1 specification. It does not claim conformance or compliance with the specification: it implements neither the XMI model interchange of Type 1 conformance nor the view specification of Type 2 conformance (see [ADR-18](docs/DECISIONS.md)).

This project is itself an agent skill. The root [SKILL.md](SKILL.md) gives the workflow to create, read, validate, and render diagrams for FTA and FMEA YAML files with the project tools.

## Commands

```bash
raaml new fta FILE.yaml                                  # write a template FTA YAML file
raaml new fmea FILE.yaml                                 # write a template FMEA YAML file
raaml validate FILE.yaml...                              # validate analysis files against the formats
raaml diagram FILE.yaml... [--format html|mermaid|markdown] [--out PATH] # render diagrams
raaml conformance                                        # run the schema-to-metamodel conformance check
```

`raaml conformance` needs the fetched OMG reference files: run `scripts/fetch-omg-specs.sh` first. `raaml validate` and `scripts/check-symbols.py` run without them and skip their OMG reference cross-checks with a note. `raaml diagram` works offline with no fetched reference files.

## Examples

The [examples/](examples/) directory holds example FTA and FMEA YAML files that analyze a small software project and reference its elements, together with their rendered standalone HTML diagrams (`ledger-sync-fta.html` and `ledger-sync-fmea.html`). See [examples/README.md](examples/README.md).

```bash
scripts/build-agent.sh      # build, test, and static analysis
scripts/formatter-agent.sh  # format and lint check
```

## Development Environment

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

For more information, see the [dev-environment skill](docs/skills/dev-environment/SKILL.md).

## Documentation

- [AGENTS.md](AGENTS.md): governance for AI agents (modes, git protocol, pre-commit checklist)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): overview of the system and the directory structure
- [docs/CONVENTIONS.md](docs/CONVENTIONS.md): file names, document formatting, and copyright rules
- [docs/TASKS.md](docs/TASKS.md): task records
- [docs/DECISIONS.md](docs/DECISIONS.md): architecture decision records
- Skills:
  - [create-skill](docs/skills/create-skill/SKILL.md)
  - [dev-environment](docs/skills/dev-environment/SKILL.md)
  - [git](docs/skills/git/SKILL.md)
  - [keepachangelog](docs/skills/keepachangelog/SKILL.md)
  - [pip](docs/skills/pip/SKILL.md)
  - [pytest](docs/skills/pytest/SKILL.md)
  - [ruff](docs/skills/ruff/SKILL.md)
  - [state-management](docs/skills/state-management/SKILL.md)

## License

The MIT License governs this project. See [LICENSE.md](LICENSE.md).

Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>

For third-party attributions, see [docs/THIRD-PARTY-NOTICES.md](docs/THIRD-PARTY-NOTICES.md). The OMG RAAML reference files are not part of this repository; see [vendor/omg-raaml/README.md](vendor/omg-raaml/README.md).
