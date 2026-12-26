# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The lookup of an installed package, here or in given directories."""

from __future__ import annotations

import importlib.metadata
from pathlib import Path

import pytest

from pitloom.core.installed_packages import (
    installed_distribution,
    installed_packages_on,
)

pytestmark = pytest.mark.platform

_HERE = importlib.metadata.version("packaging")


def _version(name: str) -> str:
    return installed_distribution(name).version


def _install(folder: Path, name: str, version: str) -> str:
    info = folder / f"{name}-{version}.dist-info"
    info.mkdir(parents=True)
    text = f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
    (info / "METADATA").write_bytes(text.encode())
    return str(folder)


def test_only_the_given_directories_are_looked_in(tmp_path: Path) -> None:
    """In their order, the name in any spelling, and as before afterwards,
    also when the block raises."""
    first = _install(tmp_path / "a", "acme_kit", "1.0")
    second = _install(tmp_path / "b", "acme_kit", "2.0")
    with pytest.raises(KeyError), installed_packages_on([first, second]):
        assert _version("Acme-Kit") == "1.0"
        with installed_packages_on([second]):
            assert _version("acme.kit") == "2.0"
        with pytest.raises(importlib.metadata.PackageNotFoundError, match="packaging"):
            installed_distribution("packaging")
        raise KeyError
    assert _version("packaging") == _HERE


def test_none_is_the_running_interpreter() -> None:
    with installed_packages_on(None):
        assert _version("packaging") == _HERE
    with installed_packages_on([]):
        with pytest.raises(importlib.metadata.PackageNotFoundError):
            installed_distribution("packaging")
