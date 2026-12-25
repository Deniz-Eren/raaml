# Example Analyses: ledger-sync

This directory holds the example analyses of raaml. They analyze a small
software project and reference its elements, as the target result of the
project defines in [docs/VISION.md](../docs/VISION.md).

## The target project: ledger-sync

`ledger-sync` is a small command line tool that synchronizes a local
expense ledger with a remote accounting server. It has these elements:

| Element | Role |
|---|---|
| `config-loader` | Reads and validates the sync configuration file |
| `local-store` | The local SQLite file that holds the ledger |
| `sync-scheduler` | Decides when a sync run starts |
| `http-client` | Calls the remote accounting API |
| `token-manager` | Obtains and refreshes the API access token |
| `retry-policy` | Retries failed requests with backoff |
| `conflict-resolver` | Merges divergent edits of the same record |
| `backup-writer` | Copies the local store to a backup location on a schedule |

## The analyses

| File | Format | Analyzes |
|---|---|---|
| `ledger-sync-fta.yaml` | `fta-1.0` | The top event `ledger-data-lost`: the local ledger permanently loses records. The tree breaks the loss into store damage (with an INHIBIT gate over the `backups-disabled` house event) and sync aborts, and it references the `local-store`, the `http-client`, the `token-manager`, and the `backup-writer` |
| `ledger-sync-fmea.yaml` | `fmea-1.0` | The `http-client` item: the `LossOfFunction` failure mode, the `token-not-refreshed` cause of the `token-manager`, the `run-aborts` effect at the system border, and the recorded RPN `7 x 5 x 0.004 = 0.14` |

Both files are valid instances of their format: the test suite
(`tests/test_examples.py`) validates them with the instance validator on
every run, and you can check them yourself:

```bash
raaml validate examples/ledger-sync-fta.yaml examples/ledger-sync-fmea.yaml
```

The metamodel kind check of the validator runs when the OMG reference
files are fetched (`scripts/fetch-omg-specs.sh`); otherwise it skips
with a note.

## The rendered diagrams

The directory also holds the rendered HTML diagrams of the two
analyses, `ledger-sync-fta.html` and `ledger-sync-fmea.html`. They are
standalone documents using a layered HTML+SVG stage and a legend; open
them in a browser with no network access. The renderer output carries no
copyright header; the committed files prepend the project copyright and
SPDX header and end with a trailing newline, and `tests/test_examples.py`
verifies on every run that they match the YAML sources. Regenerate them
from the repository root with:

```bash
{ printf '%s\n%s\n' '<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->' '<!-- SPDX-License-Identifier: MIT -->'
  raaml diagram examples/ledger-sync-fta.yaml --format html; } > examples/ledger-sync-fta.html
{ printf '%s\n%s\n' '<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->' '<!-- SPDX-License-Identifier: MIT -->'
  raaml diagram examples/ledger-sync-fmea.yaml --format html; } > examples/ledger-sync-fmea.html
```

The diagram rules, including the Mermaid and Markdown output formats,
are in `docs/formats/diagram-notation.md`.
