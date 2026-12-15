#!/usr/bin/env python3
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
"""Check the YAML schema fields against the RAAML metamodel.

Thin command wrapper around the raaml.conformance module. The check
proves, against the metamodel index built from the fetched OMG RAAML XMI
files, that every field of every JSON schema has a mapping entry in
src/raaml/conformance-mapping.yaml, that every mapping target resolves to
a real metamodel element, and that every in-scope metamodel element is
mapped or explicitly excluded with a reason.

The vendor files are fetched on demand and are never committed (ADR-8,
ADR-9):

    scripts/fetch-omg-specs.sh
    scripts/check-conformance.py

Command: scripts/check-conformance.py [--vendor-dir DIR] [--schemas DIR] [--mapping FILE]
  --vendor-dir  Directory with the fetched XMI files.
                Default: vendor/omg-raaml/ next to the repository root.
  --schemas     Directory with the JSON schemas. Default: the package schemas.
  --mapping     Conformance mapping file. Default: the package mapping.

Exit code: 0 when the check passes, 1 when it reports findings, 2 when the
inputs are missing or malformed.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
try:
    from raaml.conformance import main
except ModuleNotFoundError:  # allow running from a checkout without the install
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from raaml.conformance import main

if __name__ == "__main__":
    sys.exit(main(default_vendor=REPO_ROOT / "vendor" / "omg-raaml"))
