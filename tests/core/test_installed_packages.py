# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The lookup of an installed package, here or in given directories."""

from __future__ import annotations

import importlib.metadata
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import installed_packages
from pitloom.core.installed_packages import (
    installed_distribution,
    installed_packages_on,
    is_other_name,
    misnamed_folders,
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
        assert misnamed_folders("acme") == [
            (str(tmp_path / "a" / "acme-1.0.dist-info"), "NotAcme")
        ]
    with installed_packages_on([first]):
        with pytest.raises(importlib.metadata.PackageNotFoundError):
            installed_distribution("acme")
        assert len(misnamed_folders("acme")) == 1
    with installed_packages_on([second, first]):
        assert not misnamed_folders("acme")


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


@pytest.mark.parametrize(
    ("stated", "name"),
    [("two words", "two_words"), ("a+b", "a-b"), ("two_words", "two words")],
)
def test_a_name_no_tool_takes_today_is_read_as_its_folder_spells_it(
    stated: str, name: str
) -> None:
    assert not is_other_name(stated, name)
    assert is_other_name(stated, f"{name}x")


@pytest.mark.parametrize("content", [None, b""], ids=["absent", "empty"])
def test_a_folder_with_no_metadata_is_the_last_choice(
    tmp_path: Path, content: bytes | None
) -> None:
    """What an uninstall left: a later copy is used, else the folder is."""
    left = tmp_path / "a" / "acme-1.0.dist-info"
    left.mkdir(parents=True)
    if content is not None:
        (left / "METADATA").write_bytes(content)
    other = _misnamed(tmp_path / "b", "acme", "notacme")
    whole = _install(tmp_path / "c", "acme", "2.0")
    with installed_packages_on([str(left.parent), other, whole]):
        assert _version("acme") == "2.0"
        assert [stated for _, stated in misnamed_folders("acme")] == ["notacme"]
    with installed_packages_on([str(left.parent), str(left.parent)]):
        assert installed_distribution("acme").read_text("METADATA") == (
            None if content is None else ""
        )


def test_a_copy_that_is_refused_is_not_passed_over(tmp_path: Path) -> None:
    """What it holds is not known. A folder is refused as a file on each
    system."""
    (tmp_path / "a" / "acme-1.0.dist-info" / "METADATA").mkdir(parents=True)
    whole = _install(tmp_path / "b", "acme", "2.0")
    with installed_packages_on([str(tmp_path / "a"), whole]):
        assert installed_distribution("acme").read_text("METADATA") is None


def test_a_long_description_is_not_parsed(tmp_path: Path) -> None:
    """Nor does a ``Name:`` in it state the name; a folded one is one line."""
    site = _install(tmp_path, "acme", "1.0")
    file = tmp_path / "acme-1.0.dist-info" / "METADATA"
    file.write_bytes(b"Version: 1.0\n\nName: other\n")
    with installed_packages_on([site]):
        assert not misnamed_folders("acme")
        file.write_bytes(b"Name: not\n acme\nVersion: 1.0\n")
        assert [stated for _, stated in misnamed_folders("acme")] == ["not acme"]
        file.write_bytes(b"Name: \xe9\nVersion: 1.0\n")
        assert not misnamed_folders("acme")


def test_a_misnamed_copy_of_no_folder_is_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Of a finder that is not Python's."""

    class _Nowhere(importlib.metadata.Distribution):
        def read_text(self, filename: str) -> str | None:
            return "Name: other\n" if filename == "METADATA" else None

        def locate_file(self, path: object) -> Any:
            return None

    def _found(**_: object) -> list[importlib.metadata.Distribution]:
        return [_Nowhere()]

    monkeypatch.setattr(installed_packages, "distributions", _found)
    assert misnamed_folders("acme") == [("unknown", "other")]


def test_no_name_finds_nothing(tmp_path: Path) -> None:
    with installed_packages_on([_install(tmp_path, "acme", "1.0")]):
        with pytest.raises(importlib.metadata.PackageNotFoundError):
            installed_distribution("")


def test_a_package_is_looked_for_once_within_one_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """And again outside it, or in another; one not found, each time."""
    one = _install(tmp_path / "a", "acme", "1.0")
    two = _install(tmp_path / "b", "acme", "2.0")
    asked: list[str] = []
    library = importlib.metadata.distributions

    def distributions(**context: Any) -> Any:
        asked.append(context["name"])
        return library(**context)

    monkeypatch.setattr(installed_packages, "distributions", distributions)
    with installed_packages_on([one]):
        assert [_version("acme") for _ in range(3)] == ["1.0"] * 3
        assert asked == ["acme"]
        with installed_packages_on([two]):
            assert _version("acme") == "2.0"
        assert _version("acme") == "1.0"
        assert asked == ["acme"] * 2
        for _ in range(2):
            with pytest.raises(importlib.metadata.PackageNotFoundError):
                installed_distribution("absent")
    assert asked == ["acme"] * 2 + ["absent"] * 2
    for _ in range(2):
        installed_distribution("packaging")
    assert asked[-2:] == ["packaging"] * 2


def test_a_package_found_is_remembered_by_the_name_asked_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Python finds some old eggs by one spelling only: what one spelling finds
    is no answer for another."""
    site = _install(tmp_path, "ns_acme", "1.0")
    library = importlib.metadata.distributions

    def distributions(**context: Any) -> Any:
        return library(**context) if context["name"] == "ns.acme" else iter(())

    monkeypatch.setattr(installed_packages, "distributions", distributions)
    with installed_packages_on([site]):
        assert _version("ns.acme") == "1.0"
        with pytest.raises(importlib.metadata.PackageNotFoundError):
            installed_distribution("ns-acme")
        assert _version("ns.acme") == "1.0"
