# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""raaml: OMG RAAML fault tree and failure mode analyses in YAML.

The package skeleton lands with the project scaffolding. The FTA and FMEA
schema, conformance verification, and CLI modules follow in the tasks
recorded in docs/TASKS.md.
"""

from importlib.metadata import version

from raaml.cli import main

__all__ = ["__version__", "main"]

__version__ = version("raaml")
