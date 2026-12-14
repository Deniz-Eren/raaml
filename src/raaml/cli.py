# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Command line interface for raaml."""

import argparse
import sys
from importlib.metadata import version


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser of the raaml command."""
    parser = argparse.ArgumentParser(
        prog="raaml",
        description="RAAML fault tree and failure mode analyses in YAML.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version('raaml')}",
    )
    # The subcommands for the schema, conformance, and analysis workflows
    # arrive with the tasks recorded in docs/TASKS.md.
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the command line interface and return the exit code."""
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
