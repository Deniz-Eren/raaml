## Purpose

Define the conventions of raaml for file names, document formatting, and copyright headers.

## Structure

The conventions are in groups by category: file names, document formatting, document purposes, and copyright headers.

## Formatting Rules

- You must obey all conventions. A convention with the mark "recommended" is an alternative.
- Record each deviation as an ADR in [DECISIONS.md](DECISIONS.md).

---

## File Names

| Type | Rule | Examples |
|---|---|---|
| Scaffolding documents in `docs/` | UPPERCASE. One word or a hyphenated name. | `TASKS.md`, `THIRD-PARTY-NOTICES.md` |
| Other documents | A clear name | `user-guide.md` |
| Skills | `docs/skills/<lowercase-name>/SKILL.md`. The directory name is the same as the frontmatter `name` | `docs/skills/git/SKILL.md` |
| Agent definitions | `docs/agents/<lowercase-kebab>.md` | `docs/agents/build.md` |
| Python modules and packages | `lowercase_with_underscores.py` inside `src/raaml/` | `src/raaml/cli.py` |
| Test modules | `test_<name>.py` inside `tests/` | `tests/test_cli.py` |
| YAML analysis files | Kebab-case names with the analysis type | `example-fta.yaml`, `example-fmea.yaml` |

## Document Formatting

- All generated markdown files in `docs/` (but not in `docs/skills/` or `docs/agents/`) start with these three headings, in this sequence:

  ```
  ## Purpose
  ## Structure
  ## Formatting Rules
  ```

- Do not put markdown links in backticks.
- Procedures are only in skill files. Other documents link to them.
- Python code obeys `ruff format` (line length 100) and `ruff check`. The configuration is in `pyproject.toml`.

## Document Purposes

| File | Contains | Must NOT contain |
|---|---|---|
| `ARCHITECTURE.md` | The current structure and components | Decisions or causes |
| `DECISIONS.md` | ADRs (dated, append-only) | The current structure |
| `TASKS.md` | Tasks with their status | General information |
| `CHANGELOG.md` (root) | The important changes, in groups by version | Descriptions of the current architecture |
| `VISION.md` | The mission and principles | Tasks |
| `CONVENTIONS.md` | Names, formatting, and copyright rules | Decisions |
| `THIRD-PARTY-NOTICES.md` | Third-party attribution | Internal architecture |

## Copyright Headers

License: **MIT License**. Copyright line: Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>

Each file with comments starts with the copyright line in the comment syntax of its language, followed by the SPDX line `SPDX-License-Identifier: MIT`.

| Files | Header |
|---|---|
| Python (`.py`) | `# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>` then `# SPDX-License-Identifier: MIT` |
| Shell (`.sh`, git hooks) | `# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>` then `# SPDX-License-Identifier: MIT` |
| TOML (`pyproject.toml`) | `# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>` then `# SPDX-License-Identifier: MIT` |
| YAML (`.yaml`, `.yml`) | `# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>` then `# SPDX-License-Identifier: MIT` |
| SVG / HTML (`.svg`, `.html`) | `<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->` then `<!-- SPDX-License-Identifier: MIT -->` |
| Mermaid (`.mermaid`) | `%% Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>` then `%% SPDX-License-Identifier: MIT` |

**Exclusions:** markdown, `.gitignore`, `.python-version`, license files, JSON, `.agent-scaffolding.yml`, and the immutable third-party files in `vendor/`.
