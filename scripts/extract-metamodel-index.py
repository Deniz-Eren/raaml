#!/usr/bin/env python3
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
"""Extract the OMG RAAML metamodel into a machine-readable JSON index.

Thin command wrapper around the raaml.metamodel module. The parsing logic
lives in src/raaml/metamodel.py so the conformance checker and the
instance validator can reuse it.

Reads the fetched OMG RAAML XMI files in vendor/omg-raaml/ and writes one
JSON index file with the classes, attributes, associations,
generalizations, enumerations, stereotypes, tagged values, and constraints
that the packages define.

The index is a derived artifact of the specification. The specification
license forbids posting copies on network computers (see ADR-8), so the
index is written into the git-ignored vendor directory and is never
committed (see ADR-9). Regenerate it after fetching the reference files:

    scripts/fetch-omg-specs.sh
    scripts/extract-metamodel-index.py

Command: scripts/extract-metamodel-index.py [--vendor-dir DIR] [--output FILE]
  --vendor-dir  Directory with the fetched XMI files.
                Default: vendor/omg-raaml/ next to the repository root.
  --output      Output JSON file. Default: <vendor-dir>/metamodel-index.json
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
try:
    from raaml.metamodel import main
except ModuleNotFoundError:  # allow running from a checkout without the install
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from raaml.metamodel import main

if __name__ == "__main__":
    sys.exit(main(default_vendor=REPO_ROOT / "vendor" / "omg-raaml"))
