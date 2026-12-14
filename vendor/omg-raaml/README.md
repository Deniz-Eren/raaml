# OMG RAAML Specification Files (Local Reference, Fetched On Demand)

This directory is the local fetch target for the OMG RAAML specification
files that this project verifies its YAML schemas against. The specification
files are **not committed to the repository**: the license of the
specification forbids copying or posting it on any network computer (see
below). Only `README.md`, `CHECKSUMS.sha256`, and the local `.gitignore`
are tracked. The files on disk are **immutable**: do not edit them.
`CHECKSUMS.sha256` anchors their content.

## Source

- Specification: [RAAML 1.1](https://www.omg.org/spec/RAAML/1.1/About-RAAML)
  (Risk Analysis and Assessment Modeling Language), OMG document number
  formal/24-12-01, Object Management Group, Inc. (OMG).
- Machine-readable metamodel packages: RAAML `20240219` release,
  `https://www.omg.org/spec/RAAML/20240219/`.
- Fetched with `scripts/fetch-omg-specs.sh`. OMG.org rejects the default
  curl user agent, so the script sends a browser user agent.

## Files and why they are here

| File | Role |
|---|---|
| `FTA.xmi` | FTA profile: stereotypes, tagged values, and OCL constraints for fault tree analysis |
| `FTALib.xmi` | FTA library: the fault tree metaclass definitions (events, gates, developments) |
| `FMEA.xmi` | FMEA profile: stereotypes, tagged values, and OCL constraints for failure mode and effects analysis |
| `FMEALib.xmi` | FMEA library: the FMEA metaclass definitions (items, functions, failure modes, effects, causes) |
| `CoreRAAML.xmi` | Core RAAML package. Required: the FTA and FMEA profiles import it |
| `CoreRAAMLLib.xmi` | Core RAAML library package. Required: imported by the packages above |
| `GeneralRAAML.xmi` | General RAAML package. Required: the FTA and FMEA profiles import it |
| `GeneralRAAMLLib.xmi` | General RAAML library package. Required: imported by the packages above |
| `RAAML-1.1.pdf` | The normative specification text (RAAML 1.1), for human reference. Its copyright page holds the license terms |

The other RAAML 1.1 packages (GSN, STPA, RBD, ISO26262,
GeneralRAAMLSecurity) cover other analysis methods and are not fetched.

## Copyright

From the copyright page of RAAML-1.1.pdf:

- Copyright © 2024, Aerospace Corporation
- Copyright © 2024, Dassault Systemes
- Copyright © 2024, Ford Motor Company
- Copyright © 2024, Gesellschaft für Systems Engineering
- Copyright © 2022-2024, Object Management Group, Inc.

## License

The license is the OMG "Use of Specification" terms stated on the copyright
page of RAAML-1.1.pdf. **It is not an MIT license.** (The JSON-LD metadata on
the About-RAAML web page links an MIT license term, but that predicate
describes the About web page itself, not the specification. The PDF copyright
page governs.)

The copyright holders grant a fully paid up, non-exclusive, nontransferable,
perpetual, worldwide license (without the right to sublicense) to use the
specification to create and distribute software and special purpose
specifications based upon it, and to use, copy, and distribute the
specification as provided under the Copyright Act, provided that:

1. both the copyright notice and the permission notice appear on any copies
   of the specification;
2. the use of the specification is for informational purposes, and it will
   **not be copied or posted on any network computer** or broadcast in any
   media, and will not be otherwise resold or transferred for commercial
   purposes;
3. **no modifications** are made to the specification.

The limited permission terminates automatically on breach, and on termination
all copies must be destroyed. The fetch-into-this-directory policy of this
project exists to satisfy condition 2: the files stay on the local machine and
are never committed or pushed.

The full terms, including the patent, warranty, and government restricted
rights legends, are on the copyright page (pages ii-iii) of RAAML-1.1.pdf.

## Compliance clause

The COMPLIANCE clause of the specification states that software may claim
compliance with the specification only if its compliance fully matches the
applicable compliance points stated in the specification. Software that only
partially matches may claim only that it was **based on** the specification.
This project's conformance wording must respect this clause.

## Trademark notice

SysML®, UML®, XMI®, OMG®, Object Management Group®, and the other OMG marks
named on the copyright page of RAAML-1.1.pdf are registered trademarks of
Object Management Group, Inc. The complete list is at
<https://www.omg.org/legal/tm_list.htm>. This project uses them for
attribution and normative reference only. This project is not endorsed by or
affiliated with OMG.

## Derived index

`scripts/extract-metamodel-index.py` parses the fetched XMI files and writes
the machine-readable metamodel index `metamodel-index.json` into this
directory. The index is a derived artifact of the specification and follows
the same policy: it is git-ignored and never committed. Its `meta.source_files`
section records the SHA-256 checksum of every input file. Regenerate it after
fetching or re-fetching the reference files.

## Verification

```bash
scripts/fetch-omg-specs.sh --check
```

The command verifies every fetched file against `CHECKSUMS.sha256` and
reports files that are not fetched yet. A checksum mismatch means a file was
changed or corrupted; repair it with `scripts/fetch-omg-specs.sh`, which
re-downloads and re-verifies. The git pre-commit hook verifies the fetched
files on every commit. See `docs/THIRD-PARTY-NOTICES.md` for the attribution
entries.
