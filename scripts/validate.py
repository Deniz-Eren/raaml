#!/usr/bin/env python3
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
"""Validate FTA, FMEA, and situation YAML analysis files.

Thin command wrapper around the raaml.validator module. The validator
checks the document against its JSON Schema (the types, the
multiplicities, and the closed structure), then the well-formedness
rules the schemas cannot express (reference integrity, the single top
event, acyclicity, the TransferOut constraint of transfer nodes, the
RPN formula), and, when the OMG reference files are fetched, the kind
values against the metamodel index.

The vendor files are fetched on demand and are never committed (ADR-8,
ADR-9); the metamodel kind check skips with a note when they are not
fetched:

    scripts/validate.py analysis.yaml

Command: scripts/validate.py FILE... [--vendor-dir DIR] [--schemas DIR]
                              [--no-metamodel-check]
  FILE          One or more YAML analysis files to validate.
  --vendor-dir  Directory with the fetched XMI files for the metamodel
                kind check. Default: vendor/omg-raaml/ next to the
                repository root.
  --schemas     Directory with the JSON schemas. Default: the package
                schemas.
  --no-metamodel-check
                Skip the metamodel kind cross-check.

Exit code: 0 when every file passes, 1 when any file reports findings,
2 when the schemas are missing or malformed.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
try:
    from raaml.validator import main
except ModuleNotFoundError:  # allow running from a checkout without the install
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from raaml.validator import main

if __name__ == "__main__":
    sys.exit(main(default_vendor=REPO_ROOT / "vendor" / "omg-raaml"))
