# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Command line interface for raaml."""

import argparse
import sys
from importlib import resources
from importlib.metadata import version
from pathlib import Path

from raaml import conformance, diagram, validator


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
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    new = subparsers.add_parser("new", help="write a template analysis file")
    new.add_argument(
        "format",
        choices=("fta", "fmea"),
        help="the analysis format of the template",
    )
    new.add_argument(
        "path",
        type=Path,
        help="the YAML file to write; the command refuses to overwrite it",
    )

    subparsers.add_parser(
        "validate",
        help="validate FTA, FMEA, and situation YAML analysis files",
    )
    subparsers.add_parser(
        "conformance",
        help="check the schema fields against the RAAML metamodel",
    )

    subparsers.add_parser(
        "diagram",
        help="render an analysis file as a diagram",
    )

    return parser


def write_template(fmt: str, path: Path) -> int:
    """Write the template of one format to the path and return the exit code."""
    if path.exists():
        print(f"NEW: FAIL\n  {path}: file exists; refusing to overwrite", file=sys.stderr)
        return 1
    try:
        text = (
            resources.files("raaml")
            .joinpath("templates", f"{fmt}.yaml")
            .read_text(encoding="utf-8")
        )
    except FileNotFoundError:
        print(f"NEW: FAIL\n  the {fmt} template is missing from the package", file=sys.stderr)
        return 2
    try:
        path.write_text(text, encoding="utf-8")
    except OSError as error:
        print(f"NEW: FAIL\n  {path}: {error}", file=sys.stderr)
        return 2
    print(f"NEW: PASS\n  wrote the {fmt} template to {path}")
    return 0


# The validate, conformance, and diagram commands delegate their whole
# argument list to the module commands, so the flags live in one place only
# (ADR-19). argparse.REMAINDER does not capture leading options, so the
# delegation happens before the parser sees the arguments.
DELEGATED = {
    "validate": validator.main,
    "conformance": conformance.main,
    "diagram": diagram.main,
}


def main(argv: list[str] | None = None) -> int:
    """Run the command line interface and return the exit code."""
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw and raw[0] in DELEGATED:
        return DELEGATED[raw[0]](raw[1:])
    parser = build_parser()
    args = parser.parse_args(raw)
    if args.command == "new":
        return write_template(args.format, args.path)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
