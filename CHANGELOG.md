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

- Scaffolding with the agent-scaffolding agent skill 0.4.0. The configuration is in `.agent-scaffolding.yml`.
- OMG RAAML 1.1 reference files under `vendor/omg-raaml/`: 8 XMI metamodel packages, the specification PDF, and SHA-256 checksums, with the fetch and verification script `scripts/fetch-omg-specs.sh`.
