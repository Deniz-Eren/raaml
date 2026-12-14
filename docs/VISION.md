## Purpose

Define the long-term vision and the principles of raaml.

## Structure

The document has the mission, the principles, and the target result.

## Formatting Rules

- Use short and clear language.
- Look at the vision again and update it when the direction of the project changes. Record the change as an ADR in [DECISIONS.md](DECISIONS.md).

## Mission

Agent skill project that implements OMG RAAML fault tree analysis (FTA) and failure mode and effects analysis (FMEA) in YAML, with schemas proven aligned to the OMG XMI specifications.

## Principles

- **Single source of truth:** each procedure is in one skill file.
- **Always correct:** you do not commit a change that breaks the build, the tests, or the checks of the documents.
- **Traceable:** each decision is an ADR, and you give each AI-assisted commit the tag `Assisted-by:`.
- **Provable conformance:** the alignment of the YAML schemas with OMG RAAML is demonstrated by scripts against the vendored XMI specifications. A claim of alignment without a checking script does not count.
- **Immutable references:** the OMG specification files in vendor/omg-raaml/ are verbatim copies, anchored by SHA-256 checksums. Verification always runs against the same bytes.

## Target Result

Done looks like this:

- An agent skill that, given a software project, creates FTA and FMEA YAML analyses of that project. The analyses break down undesired events into failure modes, causes, and risks, and they reference the elements of the target project.
- YAML schemas for both formats exist as machine-readable schema documents. Every schema field traces to a RAAML metamodel element in the OMG XMI specifications.
- A conformance script proves the schema-to-metamodel alignment and fails on any drift. A validator checks concrete YAML analysis files against the metamodel.
- The verification is reproducible offline from the vendored, checksum-anchored specification files.
