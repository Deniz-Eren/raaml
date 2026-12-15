## Purpose

Record the important changes of raaml. The format follows [Keep a Changelog](https://keepachangelog.com).

## Structure

- The `## [Unreleased]` section is at the top. Below it, the releases are newest first (git log order).
- Category headings of level 3 in each section: `### Added`, `### Changed`, `### Deprecated`, `### Removed`, `### Fixed`, and `### Security`. Put a heading into the file only when the section has content for it.

## Formatting Rules

- Release heading: `## [x.y.z] - YYYY-MM-DD`.
- The entries in each category are newest first (git log order).
- Write each entry as a complete sentence with a final period.

## [Unreleased]

### Added

- Adversarial review agent definition `docs/agents/review.md`: a read-only audit of code, tests, and docs against the active task and the OMG RAAML metamodel, for use after the build and format checks pass and before a commit. It verifies mapping claims against the XMI files themselves, audits the conformance checker for drift-hiding passes, checks test falsifiability, and checks the state documents and the governance rules.
- Conformance checker `src/raaml/conformance.py` with the machine-readable mapping document `src/raaml/conformance-mapping.yaml` and the command wrapper `scripts/check-conformance.py`. The check builds the metamodel index in memory from the fetched OMG RAAML XMI files and proves that every field of every JSON Schema has a mapping entry, that every mapping target resolves to a real metamodel element, and that every in-scope metamodel element is mapped or explicitly excluded with a reason. The first run passes with 52 mapped field paths, 113 resolved targets, and 62 recorded exclusions. ADR-16 records the design.
- XMI parser module `src/raaml/metamodel.py` that reads the fetched OMG RAAML XMI files and produces the metamodel index, with the public functions `build_index`, `missing_files`, `write_index`, and `main`. `scripts/extract-metamodel-index.py` is now a thin command wrapper around the module and produces an identical index for the same inputs. The test suite covers the parser with synthetic XMI fixtures and verifies the real vendor files when they are fetched. ADR-15 records the decision.
- JSON Schema documents for the analysis formats in `src/raaml/schemas/`: `fta-1.0.schema.json`, `fmea-1.0.schema.json`, and the common meta-schema `raaml-common-1.0.schema.json` that implements the shared RAAML vocabulary of ADR-13. The schemas are draft 2020-12, closed at every level, and verified against the documented examples and invalid instances. The design and the rule-by-rule division between the schemas and the instance validator are in `docs/formats/json-schemas.md`; ADR-14 records the decisions. The schemas ship with the package through the `package-data` entry in `pyproject.toml`.
- Shared RAAML YAML mapping in `docs/formats/shared-yaml.md`: the vocabulary layer for the CoreRAAML and GeneralRAAML elements both analyses build on. It defines the shared situation block with the verbatim kind values (`FailureMode`, `Fault`, `Error`, `Hazard`, `UndesiredState`, `Scenario`, `Loss`), the `IDCarrier` identification field, the single-statement `causes` causal edges over the `Causality` association, the `relevantTo` and `violates` links with their `ClientIsSituation` constraints, the `controllingMeasures` block with the `Prevention`, `Mitigation`, `Detection`, and `Recommendation` kinds and the `affects` property, and the `Item` boundary consumption. It records the consumption of each shared element by the closed `fta-1.0` and `fmea-1.0` formats, the metamodel elements without a YAML field, the well-formedness rules, and a per-field mapping table to the OMG metamodel. ADR-13 records the representation decisions.
- FMEA YAML format definition in `docs/formats/fmea-yaml.md`: one file per FMEAItem, the seven function failure kinds from the FMEA Library, inlined failure mode, causes, and effects with their Real ratings and pre-mitigation lists, the RPN calculation block with the `RPN=SEV*DET*OCC` rule, the well-formedness rules for the validator, and a per-field mapping table to the OMG RAAML metamodel elements. ADR-12 records the representation decisions, including the documented exclusion of the hazard element that the FMEA Library redefines with multiplicity zero.
- FTA YAML format definition in `docs/formats/fta-yaml.md`: one file per FTATree, named events and gates, the seven gate kinds, the TransferIn and TransferOut nodes, the HouseEventProbability enumeration, the per-kind probability rules, the well-formedness rules for the validator, and a per-field mapping table to the OMG RAAML metamodel elements. ADR-11 records the representation decisions.
- Scaffolding with the agent-scaffolding agent skill 0.4.0. The configuration is in `.agent-scaffolding.yml`.
- OMG RAAML 1.1 reference files under `vendor/omg-raaml/`: 8 XMI metamodel packages, the specification PDF, and SHA-256 checksums, with the fetch and verification script `scripts/fetch-omg-specs.sh`.
- `scripts/extract-metamodel-index.py`: extracts the RAAML metamodel (packages, classes, attributes, associations, generalizations, enumerations, stereotypes, extension properties, constraints, MOF tags, and stereotype applications) from the fetched XMI files into the machine-readable index `vendor/omg-raaml/metamodel-index.json`. The index is a derived artifact and is never committed; see ADR-9.
- ADR-10 records the decision to fetch the UML 20161101 and SysML 20181001 XMI reference files on demand into the git-ignored `vendor/omg-raaml/` directory, for full type resolution of the RAAML metaclass types. The files are never committed, under the same OMG license policy as the RAAML files.

### Changed

- The Pre-Commit checklist in AGENTS.md now requires the adversarial review agent (`docs/agents/review.md`) to report `REVIEW: PASS` after the build and the format checks pass, before each commit.
- `scripts/fetch-omg-specs.sh`: `--check` now reports files that are not fetched yet instead of failing on them; the fetch behavior and the browser user agent are unchanged
- Pre-commit vendor check now verifies only the reference files that are present locally and notes missing ones

### Fixed

- Fixed a non-falsifiable test in the conformance suite: the exclusion ambiguity test asserted a finding that the mapping path emitted as well, so it passed with the exclusion guard deleted. It now asserts the exclusion-specific finding, and the element ambiguity test covers the enumeration guard. Mutation runs confirm both guards fail their tests when deleted.
- Hardened the conformance checker after the adversarial review: association and enumeration mapping targets honor the file constraint and report ambiguity, attribute exclusions resolve their owner class through the same guards as mappings, and named-element targets accept only the documented `name` and `documentation` values. Four new tests cover the guards.
- Corrected the FMEA schema: the description of the `rpn` block attributed the `calculation` association to `AbstractFMEAItem`; the FMEA Library declares it on `FMEAItem` only. The adversarial review surfaced the remaining instance of the error the conformance checker task fixed in the format document.
- Corrected the FMEA format document: the `calculation` association belongs to `FMEAItem` only, not to `AbstractFMEAItem`, as the FMEALib.xmi files declare. The conformance checker surfaced the drift.
- The `state-management` skill now loads without a warning: its description value is quoted, so the colon in it no longer breaks the YAML frontmatter.
- Repaired the CHANGELOG.md structure: the edit that recorded the license attribution fix had spliced the Unreleased entries into the Structure section and cut the category list. The Changed and Fixed entries are back in the `## [Unreleased]` section in their category order, and the category list is whole again.
- Corrected the OMG RAAML license attribution: the specification is under the OMG limited specification license (RAAML-1.1.pdf copyright page), not the MIT License that the About-RAAML web page metadata carries for the web page itself. The reference files are no longer committed; `scripts/fetch-omg-specs.sh` fetches them on demand into the local, git-ignored `vendor/omg-raaml/` directory, because the license forbids posting copies on network computers. The specification blobs that the early commits carried were purged from the local history. See ADR-8.
