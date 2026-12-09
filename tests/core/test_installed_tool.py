# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``Tool`` text of a library (:mod:`pitloom.core.installed_tool`)."""

from importlib.metadata import PackageNotFoundError, version

import pytest

from pitloom.core import installed_tool as module
from pitloom.core.installed_tool import installed_tool


def test_an_installed_library_is_named_with_its_version() -> None:
    """The space form, ``<name> <version>`` (owner's ruling 1 of
    2026-12-09: ``fickling 0.1.3``), never ``name==version``."""
    assert installed_tool("pytest") == f"pytest {version('pytest')}"
    assert "==" not in installed_tool("pytest")


def test_a_library_with_no_distribution_metadata_is_named_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_distribution(name: str) -> str:
        raise PackageNotFoundError(name)

    monkeypatch.setattr(module, "version", no_distribution)
    assert installed_tool("pytest") == "pytest"
