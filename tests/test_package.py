# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT

"""Tests for the raaml package exports."""

from importlib.metadata import version

import raaml


def test_package_exports() -> None:
    assert raaml.__all__ == ["__version__", "main"]
    assert callable(raaml.main)


def test_package_version_comes_from_build_config() -> None:
    assert raaml.__version__ == version("raaml")
