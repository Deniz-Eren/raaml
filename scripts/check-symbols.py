#!/usr/bin/env python3
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
"""Check the symbol geometry against the OMG stereotype icons.

Thin command wrapper around the raaml.symbol_check module. The check
verifies that every symbol of the library follows the 96x96 canvas and
the stroke conventions of the diagram notation reference, and, when the
OMG reference files are fetched, that the geometry of every OMG-backed
symbol matches the decoded OMG stereotype icon shape for shape within
the tolerance of the notation reference. The one documented difference,
the MAJORITY_VOTE M letterform, is reported as an expected difference
(ADR-22). The OMG icon artwork stays in the git-ignored vendor directory
and is never committed or copied into the library (ADR-8, ADR-9).

The vendor files are fetched on demand and are never committed; the OMG
geometry layer skips with a note when they are not fetched:

    scripts/fetch-omg-specs.sh
    scripts/check-symbols.py

Command: scripts/check-symbols.py [--vendor-dir DIR] [--symbols DIR]
  --vendor-dir  Directory with the fetched XMI files.
                Default: vendor/omg-raaml/ next to the repository root.
  --symbols     Directory with the SVG symbol library. Default: the
                package symbols directory.

Exit code: 0 when the check passes or the OMG geometry layer skips with
a note, 1 when it reports findings, 2 when the inputs are missing or
malformed.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
try:
    from raaml.symbol_check import main
except ModuleNotFoundError:  # allow running from a checkout without the install
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from raaml.symbol_check import main

if __name__ == "__main__":
    sys.exit(main(default_vendor=REPO_ROOT / "vendor" / "omg-raaml"))
