# raaml

Fault Tree Analysis (FTA) and Failure Mode and Effects Analysis (FMEA) in YAML for AI coding agents, aligned with the OMG RAAML 1.1 specification.

raaml is an agent skill that helps an AI coding agent create, validate, and render FTA and FMEA analyses of a software project. You describe the system or the undesired event, and the agent produces YAML analysis files that break down failure modes, causes, effects, and risks and reference the elements of your project. raaml also ships the `raaml` command line tool and Python package that validate the YAML files and render them as diagrams.

## What you get

- **FTA analyses** (`fta-1.0`): one YAML file per fault tree, with the eight event kinds, seven gate kinds, transfer nodes, and probability rules of the OMG RAAML FTA metamodel.
- **FMEA analyses** (`fmea-1.0`): one YAML file per FMEA item, with the failure mode, causes, effects, ratings, and the RPN calculation.
- **Validation**: `raaml validate` checks each file against its JSON Schema and the well-formedness rules (reference integrity, acyclicity, transfer nodes, the RPN formula, and more).
- **Diagrams**: `raaml diagram` renders a validated analysis as standalone HTML, Mermaid, or Markdown.
- **Examples**: complete analyses of a small software project, with rendered HTML diagrams, in [examples/](examples/).
- **Optional OMG alignment checks**: scripts prove the schema-to-metamodel alignment and the symbol geometry against the OMG RAAML specification files, which you fetch locally because the specification license forbids redistributing them.

## Requirements

- Python 3.12 or newer
- Git
- An AI coding agent that discovers skills in `.agents/skills/<name>/SKILL.md`

## Install the skill

The repository root is the skill directory: it contains `SKILL.md`, the format documents, the tools, and the examples. Clone the repository into your agent's skills directory.

For your user account (all projects):

```bash
mkdir -p ~/.agents/skills
git clone https://github.com/Deniz-Eren/raaml.git ~/.agents/skills/raaml
```

For one project:

```bash
mkdir -p .agents/skills
git clone https://github.com/Deniz-Eren/raaml.git .agents/skills/raaml
```

If your agent reads skills from another directory, clone the repository there instead; the repository root is the skill directory.

Then install the Python tools in a virtual environment at the skill root. Change to the directory you cloned into, for example:

```bash
cd ~/.agents/skills/raaml
python3 -m venv .venv
.venv/bin/pip install -e .
```

Activate the environment before you run the commands, or call `.venv/bin/raaml` directly:

```bash
source .venv/bin/activate
raaml --version
```

The agent follows the same setup when it loads [SKILL.md](SKILL.md). The development tools (tests, linter, and formatter) are installed separately with `.venv/bin/pip install -e ".[dev]"`; see [Contributing](#contributing).

## Quick start

Ask your agent to use the skill, for example:

> Use the raaml skill to create an FTA and an FMEA for the payment service in this repository. Validate both files and render an HTML diagram for each.

The agent reads [SKILL.md](SKILL.md), writes the YAML files, runs the validator, and can render the diagrams.

You can also use the command line directly:

```bash
raaml new fta my-analysis.yaml
# edit my-analysis.yaml
raaml validate my-analysis.yaml
raaml diagram my-analysis.yaml --format html --out my-analysis.html
```

A minimal FTA file looks like this; [docs/formats/fta-yaml.md](docs/formats/fta-yaml.md) gives the full format:

```yaml
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
format: fta-1.0
tree:
  name: my-tree
  topEvent: top-event
events:
  top-event:
    kind: TopEvent
    description: The undesired event at the top of the tree
  basic-failure:
    kind: BasicEvent
    description: A basic failure that needs no further development
    probability: 0.001
gates:
  top-gate:
    kind: OR
    inputs: [basic-failure]
    output: top-event
```

## Commands

| Command | What it does |
|---|---|
| `raaml new fta FILE.yaml` | Write a template FTA analysis file |
| `raaml new fmea FILE.yaml` | Write a template FMEA analysis file |
| `raaml validate FILE.yaml...` | Validate one or more analysis files; exits 0 on pass, 1 on findings, 2 on missing or malformed schemas |
| `raaml diagram FILE.yaml... [--format html\|mermaid\|markdown] [--out PATH]` | Render validated analyses as diagrams; `html` is the default and is a standalone file with inline SVG and a legend |
| `raaml conformance` | Prove the schema-to-metamodel alignment (needs the fetched OMG reference files) |

`raaml new` refuses to overwrite an existing file. `raaml diagram` prints to stdout when `--out` is omitted. `--out` writes to the given file path for one input, or into an existing directory (as `<stem>.<ext>`, requiring distinct stems for multiple inputs). `raaml validate` and `raaml diagram` work offline without the fetched OMG reference files.

## Examples

The [examples/](examples/) directory analyzes a small project called `ledger-sync`:

- [ledger-sync-fta.yaml](examples/ledger-sync-fta.yaml): a fault tree for the top event `ledger-data-lost`.
- [ledger-sync-fmea.yaml](examples/ledger-sync-fmea.yaml): an FMEA item for the `http-client`.
- [ledger-sync-fta.html](examples/ledger-sync-fta.html) and [ledger-sync-fmea.html](examples/ledger-sync-fmea.html): the rendered standalone diagrams; open them in a browser.

See [examples/README.md](examples/README.md) for the project elements and the regeneration commands.

```bash
raaml validate examples/ledger-sync-fta.yaml examples/ledger-sync-fmea.yaml
raaml diagram examples/ledger-sync-fta.yaml --format html --out ledger-sync-fta.html
```

## Alignment with OMG RAAML

raaml is based on the OMG RAAML 1.1 specification (formal/24-12-01). It does not claim conformance or compliance with the specification: it implements neither the XMI model interchange of Type 1 conformance nor the view specification of Type 2 conformance (see [ADR-18](docs/DECISIONS.md)).

The YAML schemas are checked against the OMG metamodel by scripts. The OMG specification files are not part of this repository; the specification license forbids posting copies on network computers. Fetch them locally into the git-ignored `vendor/omg-raaml/` directory to run the full checks from the activated environment:

```bash
scripts/fetch-omg-specs.sh
raaml conformance
scripts/check-symbols.py
```

Without the fetched files, the validator and the symbol check skip their OMG cross-checks with a note. See [vendor/omg-raaml/README.md](vendor/omg-raaml/README.md) for the source and license terms.

## Documentation

- [SKILL.md](SKILL.md): the workflow your agent follows to create, read, validate, and render analyses
- Format references: [FTA YAML](docs/formats/fta-yaml.md), [FMEA YAML](docs/formats/fmea-yaml.md), [shared RAAML vocabulary](docs/formats/shared-yaml.md), [JSON schemas](docs/formats/json-schemas.md), [diagram notation](docs/formats/diagram-notation.md)
- [examples/README.md](examples/README.md): the example analyses and their diagrams
- [docs/DECISIONS.md](docs/DECISIONS.md): architecture decision records, including the conformance wording
- [docs/THIRD-PARTY-NOTICES.md](docs/THIRD-PARTY-NOTICES.md): third-party attributions

## Contributing

Development setup, build, test, and format procedures are in [AGENTS.md](AGENTS.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/CONVENTIONS.md](docs/CONVENTIONS.md), and the [dev-environment skill](docs/skills/dev-environment/SKILL.md).

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
scripts/install-git-hooks.sh
scripts/build-agent.sh
scripts/formatter-agent.sh
```

## License

The MIT License governs this project. See [LICENSE.md](LICENSE.md).

Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>

For third-party attributions, see [docs/THIRD-PARTY-NOTICES.md](docs/THIRD-PARTY-NOTICES.md). The OMG RAAML reference files are not part of this repository; see [vendor/omg-raaml/README.md](vendor/omg-raaml/README.md).
