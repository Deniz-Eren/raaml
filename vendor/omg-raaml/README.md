# OMG RAAML Specification Files (Vendored Reference)

This directory holds verbatim copies of the OMG RAAML specification files
that this project verifies its YAML schemas against. The files are
**immutable**: do not edit them. `CHECKSUMS.sha256` anchors their content.

## Source

- Specification: [RAAML 1.1](https://www.omg.org/spec/RAAML/1.1/About-RAAML)
  (Risk Analysis and Modeling Methodology Language), Object Management
  Group, Inc. (OMG).
- Machine-readable metamodel packages: RAAML `20240219` release,
  `https://www.omg.org/spec/RAAML/20240219/`.
- Downloaded with `scripts/fetch-omg-specs.sh` on 2026-12-14. OMG.org
  rejects the default curl user agent, so the script sends a browser user
  agent.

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
| `RAAML-1.1.pdf` | The normative specification text (RAAML 1.1), for human reference |

The other RAAML 1.1 packages (GSN, STPA, RBD, ISO26262,
GeneralRAAMLSecurity) cover other analysis methods and are not vendored.

## License and attribution

- OMG declares the RAAML specification under the **MIT License** in the
  OMG specification metadata
  (<https://www.omg.org/techprocess/ab/SpecificationMetadata/MITLicense>,
  linked from the About-RAAML page above). The OMG intellectual property
  rights policy is at <https://www.omg.org/ipr>.
- Copyright © Object Management Group, Inc. All rights reserved in the
  original.
- **Trademark notice:** OMG, Object Management Group, UML, and SysML are
  trademarks or registered trademarks of Object Management Group, Inc. in
  the United States and other countries. They are used in this project for
  attribution and normative reference only. This project is not endorsed by
  or affiliated with OMG.
- See `docs/THIRD-PARTY-NOTICES.md` for the full attribution entries.

## Verification

```bash
scripts/fetch-omg-specs.sh --check
```

The command verifies every file against `CHECKSUMS.sha256`. A checksum
mismatch means a file was changed or corrupted; repair it with
`scripts/fetch-omg-specs.sh`, which re-downloads and re-verifies. The
git pre-commit hook runs the check on every commit.
