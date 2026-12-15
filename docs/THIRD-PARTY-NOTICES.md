## Purpose

Record the third-party open-source software, files, snippets, and libraries that raaml uses. Give the license attribution and the compliance notices.

## Structure

Two numbered sections group the entries. Section 1 lists copied files and snippets in the repository. Section 2 lists external dependencies and build tools. Each entry gives a short summary with the source, the license type, and the function or file path of the component. An optional Section 3 gives the trademark notices.

## Formatting Rules

- Do not copy full license text blocks into this document. Write a short summary of the license type. Give the license name or SPDX identifier, the copyright holder, and a link to the license text or upstream repository.
- In Section 1 (copied files and snippets), record `Component(s) Used`, `Source`, and `Source License` as a short summary.
- In Section 2 (dependencies and build tools), record `Function`, `Source`, and `License` as a short summary.
- Do not erase entries. Add an entry when you add a third-party component, and keep source URLs accurate.

---

This document records the third-party open-source software, files, snippets, and libraries that this project uses. We give thanks to the open-source community for its work.

The notices, terms, and links below give the attribution for their open-source licenses. **Note:** these licenses apply only to the third-party files and dependencies in this document. They do not change the primary license of this project. The primary license is in [LICENSE.md](../LICENSE.md).

## 1. Copied Files and Snippets

### conventionalcommits.org

* **Component(s) Used:** [skills/git/references/COMMITS.md](skills/git/references/COMMITS.md)
* **Source:** [conventionalcommits.org (v1.0.0)](https://github.com/conventional-commits/conventionalcommits.org/blob/master/content/v1.0.0/index.md)
* **Source License:** MIT License (`MIT`, Copyright (c) 2018 Conventional Changelog). The full license text is in the conventionalcommits.org repository at the source link above.

### agentskills

* **Component(s) Used:** [skills/create-skill/references/SKILLS.mdx](skills/create-skill/references/SKILLS.mdx)
* **Source:** [github.com/agentskills/agentskills](https://github.com/agentskills/agentskills/blob/main/docs/specification.mdx)
* **Source License:** Apache License 2.0 (`Apache-2.0`, Copyright 2025 Anthropic, PBC). The full license text is in the agentskills repository at the source link above.

### Semantic Versioning 2.0.0

* **Component(s) Used:** [skills/git/references/semver.md](skills/git/references/semver.md)
* **Source:** [github.com/semver/semver.md](https://github.com/semver/semver/blob/master/semver.md)
* **Source License:** Creative Commons Attribution 3.0 Unported (`CC-BY-3.0`). The full license text is at [creativecommons.org/licenses/by/3.0](https://creativecommons.org/licenses/by/3.0/legalcode).

### keepachangelog.com

* **Component(s) Used:** [skills/keepachangelog/SKILL.md](skills/keepachangelog/SKILL.md)
* **Source:** [keepachangelog.com](https://keepachangelog.com)
* **Note:** The skill describes the Keep a Changelog format with its own words. No text is copied from the source.

### OMG RAAML specification files

* **Component(s) Used:** fetched on demand by [scripts/fetch-omg-specs.sh](../scripts/fetch-omg-specs.sh) into the local, git-ignored [vendor/omg-raaml/](../vendor/omg-raaml/) directory. The specification files are never committed. The checksum anchor is [vendor/omg-raaml/CHECKSUMS.sha256](../vendor/omg-raaml/CHECKSUMS.sha256).
* **Source:** [OMG RAAML 1.1](https://www.omg.org/spec/RAAML/1.1/About-RAAML), Object Management Group, Inc.
* **Source License:** OMG limited specification license, stated on the copyright page of RAAML-1.1.pdf. It is **not** an MIT license. It permits informational use, copying, and distribution under the Copyright Act, and forbids posting copies on any network computer, resale, and modification. Copyright © 2024 Aerospace Corporation; © 2024 Dassault Systemes; © 2024 Ford Motor Company; © 2024 Gesellschaft für Systems Engineering; © 2022-2024 Object Management Group, Inc. The full terms are on the copyright page of RAAML-1.1.pdf. The COMPLIANCE clause of the license permits a compliance or conformance claim only for software that fully matches the applicable compliance points; this project claims only that it is based on the specification (ADR-18 in [DECISIONS.md](DECISIONS.md)). See [vendor/omg-raaml/README.md](../vendor/omg-raaml/README.md) and Section 3.

## 2. Dependencies and Build Tools

### PyYAML

* **Function:** Parses and serializes the FTA and FMEA YAML files.
* **Source:** [pyyaml.org](https://pyyaml.org) / [github.com/yaml/pyyaml](https://github.com/yaml/pyyaml)
* **License:** MIT License (`MIT`).

### jsonschema

* **Function:** JSON Schema draft 2020-12 validation of the analysis YAML documents in the instance validator.
* **Source:** [github.com/python-jsonschema/jsonschema](https://github.com/python-jsonschema/jsonschema)
* **License:** MIT License (`MIT`).

### referencing

* **Function:** JSON reference resolution that lets the instance validator register the package schemas and resolve their relative `$id` references.
* **Source:** [github.com/python-jsonschema/referencing](https://github.com/python-jsonschema/referencing)
* **License:** MIT License (`MIT`).

### pytest

* **Function:** Test framework for the project test suite.
* **Source:** [docs.pytest.org](https://docs.pytest.org) / [github.com/pytest-dev/pytest](https://github.com/pytest-dev/pytest)
* **License:** MIT License (`MIT`).

### ruff

* **Function:** Linter and code formatter for the Python sources.
* **Source:** [docs.astral.sh/ruff](https://docs.astral.sh/ruff/) / [github.com/astral-sh/ruff](https://github.com/astral-sh/ruff)
* **License:** MIT License (`MIT`).

### setuptools

* **Function:** PEP 517 build backend for the package.
* **Source:** [github.com/pypa/setuptools](https://github.com/pypa/setuptools)
* **License:** MIT License (`MIT`).

## 3. Trademarks

OMG, Object Management Group, UML, and SysML are trademarks or registered trademarks of Object Management Group, Inc. in the United States and other countries. This project references them for attribution and normative reference only. This project is not endorsed by or affiliated with OMG.
