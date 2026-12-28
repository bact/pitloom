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
    is_other_name,
    misnamed_distributions,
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


def _misnamed(folder: Path, name: str, stated: str) -> str:
    """The folder of *name* 1.0 in *folder*, whose metadata states *stated*."""
    site = _install(folder, name, "1.0")
    file = folder / f"{name}-1.0.dist-info" / "METADATA"
    text = file.read_text("utf-8")
    file.write_bytes(text.replace(f"Name: {name}", f"Name: {stated}").encode())
    return site


@pytest.mark.parametrize("here", [False, True], ids=["given", "running"])
def test_a_folder_of_another_package_is_passed_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, here: bool
) -> None:
    """For the next copy under its own name."""
    first = _misnamed(tmp_path / "a", "acme", "NotAcme")
    second = _install(tmp_path / "b", "acme", "2.0")
    if here:
        monkeypatch.syspath_prepend(second)
        monkeypatch.syspath_prepend(first)
    with installed_packages_on(None if here else [first, second]):
        assert _version("acme") == "2.0"
        assert [stated for _, stated in misnamed_distributions("acme")] == ["NotAcme"]
    with installed_packages_on([first]):
        with pytest.raises(importlib.metadata.PackageNotFoundError):
            installed_distribution("acme")
        assert len(misnamed_distributions("acme")) == 1
    with installed_packages_on([second, first]):
        assert not misnamed_distributions("acme")


@pytest.mark.parametrize(
    ("stated", "other"),
    [
        ("Acme.Kit", False),
        ("acme-kit", False),
        ("", False),
        (" ", False),
        ("UNKNOWN", False),
        ("acme", True),
    ],
)
def test_which_name_is_of_another_package(stated: str, other: bool) -> None:
    assert is_other_name(stated, "acme_kit") is other


def test_no_name_finds_nothing(tmp_path: Path) -> None:
    with installed_packages_on([_install(tmp_path, "acme", "1.0")]):
        with pytest.raises(importlib.metadata.PackageNotFoundError):
            installed_distribution("")
