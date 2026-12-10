# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a project's dependencies are stated is a typed fact on
:class:`pitloom.core.project.ProjectMetadata`; the extras note is built
from it, and reads a provenance string only for a caller that set none.

See also: tests/extract/project/test_optional_dependencies.py (the lists
and the provenance each route gives).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import tarfile
from collections.abc import Callable
from pathlib import Path

import hatchling.metadata.core as hatchling_metadata_core
import pytest
from hatchling.plugin.manager import PluginManager

from pitloom.core.field_origin import FieldOrigin
from pitloom.core.project import ProjectMetadata, merge_project_metadata
from pitloom.extract.project import _optional_dependencies
from pitloom.extract.project._optional_dependencies import (
    add_optional_dependencies,
    extras_table,
)
from pitloom.extract.project.hatchling import metadata_from_hatchling
from pitloom.extract.project.pyproject import read_pyproject
from pitloom.extract.project.sdist import read_sdist
from tests._dependencies_entry import entry_keys, stated_text

from ..conftest import write_pyproject

pytestmark = pytest.mark.platform  # files

_ORIGIN = FieldOrigin("pyproject.toml", "project.dependencies")
_TEXT = stated_text("pyproject.toml", "project.dependencies")
_HEAD = '[project]\nname = "demo"\nversion = "1.0"\n'
_EXTRAS = '[project.optional-dependencies]\ndev = ["b"]\n'


def test_the_origin_and_its_string_are_recorded_together() -> None:
    metadata = ProjectMetadata(name="demo")
    assert metadata.stated_dependencies_origin() is None
    metadata.record_dependencies_origin(_ORIGIN)
    assert metadata.provenance["dependencies"] == _TEXT
    assert metadata.stated_dependencies_origin() == _ORIGIN


@pytest.mark.parametrize("later", ["Source: wheel metadata", None])
def test_an_origin_is_not_used_once_its_string_changed(later: str | None) -> None:
    """A string set or removed after the origin was recorded is the newer
    statement: the origin no longer stands for it."""
    metadata = ProjectMetadata(name="demo")
    metadata.record_dependencies_origin(_ORIGIN)
    if later is None:
        del metadata.provenance["dependencies"]
    else:
        metadata.provenance["dependencies"] = later
    assert metadata.stated_dependencies_origin() is None
    add_optional_dependencies(
        metadata, {}, declared=True, own=extras_table("setup.cfg", "x")
    )
    # A string a caller set names a source of its own: one claim each.
    texts = [stated_text("setup.cfg", "x")]
    if later is not None:
        wheel = "Source: wheel metadata | Kind: manifest | Asserter: originator"
        texts.insert(0, wheel + " | Basis: declared")
    assert metadata.provenance["dependencies"] == "\n".join(texts)


@pytest.mark.parametrize("declared", [True, False])
def test_a_merge_carries_the_origin_with_its_string(declared: bool) -> None:
    """The side whose dependencies provenance is kept gives the origin."""
    primary = ProjectMetadata(name="demo")
    if declared:  # an empty list, declared
        primary.record_dependencies_origin(FieldOrigin("a.toml", "x"))
    secondary = ProjectMetadata(name="demo", dependencies=["a"])
    secondary.record_dependencies_origin(_ORIGIN)
    merged = merge_project_metadata(primary, secondary)
    kept = FieldOrigin("a.toml", "x") if declared else _ORIGIN
    assert merged.stated_dependencies_origin() == kept


def test_a_merge_keeps_no_origin_for_a_string_set_without_one() -> None:
    """The kept side states its dependencies by a string only: the other
    side's origin does not come with it."""
    primary = ProjectMetadata(name="demo", provenance={"dependencies": "Source: x"})
    secondary = ProjectMetadata(name="demo", dependencies=["a"])
    secondary.record_dependencies_origin(_ORIGIN)
    merged = merge_project_metadata(primary, secondary)
    assert merged.provenance["dependencies"] == "Source: x"
    assert merged.dependencies_origin is None


def _static(tmp_path: Path) -> ProjectMetadata:
    write_pyproject(tmp_path, _HEAD + 'dependencies = ["a"]\n' + _EXTRAS)
    return read_pyproject(tmp_path / "pyproject.toml")[0]


def _hook(tmp_path: Path) -> ProjectMetadata:
    write_pyproject(tmp_path, _HEAD + 'dependencies = ["a"]\n' + _EXTRAS)
    hatch = hatchling_metadata_core.ProjectMetadata(str(tmp_path), PluginManager())
    return metadata_from_hatchling(hatch, tmp_path)


def _sdist(tmp_path: Path) -> ProjectMetadata:
    data = (_HEAD + 'dependencies = ["a"]\n' + _EXTRAS).encode()
    path = tmp_path / "demo-1.0.tar.gz"
    with tarfile.open(path, "w:gz") as tf:
        info = tarfile.TarInfo(name="demo-1.0/pyproject.toml")
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))
    return read_sdist(path)[0]


def _poetry(tmp_path: Path) -> ProjectMetadata:
    write_pyproject(
        tmp_path,
        _HEAD
        + 'dynamic = ["dependencies"]\n'
        + _EXTRAS
        + '[tool.poetry.dependencies]\na = "*"\n',
    )
    return read_pyproject(tmp_path / "pyproject.toml")[0]


def _dynamic(tmp_path: Path) -> ProjectMetadata:
    (tmp_path / "requirements.txt").write_text("a\n", encoding="utf-8")
    (tmp_path / "dev.txt").write_text("b\n", encoding="utf-8")
    write_pyproject(
        tmp_path,
        _HEAD + 'dynamic = ["dependencies", "optional-dependencies"]\n'
        '[build-system]\nrequires = ["setuptools"]\n'
        'build-backend = "setuptools.build_meta"\n'
        '[tool.setuptools.dynamic]\ndependencies = {file = ["requirements.txt"]}\n'
        'optional-dependencies = {dev = {file = ["dev.txt"]}}\n',
    )
    return read_pyproject(tmp_path / "pyproject.toml")[0]


def _poetry_lists_setuptools_extras(tmp_path: Path) -> ProjectMetadata:
    """``[project]`` states an empty list and gives way to Poetry's; the
    extras are a setuptools dynamic table."""
    (tmp_path / "dev.txt").write_text("b\n", encoding="utf-8")
    write_pyproject(
        tmp_path,
        _HEAD + 'dependencies = []\ndynamic = ["optional-dependencies"]\n'
        "[tool.setuptools.dynamic]\n"
        'optional-dependencies = {dev = {file = ["dev.txt"]}}\n'
        '[tool.poetry.dependencies]\na = "*"\n',
    )
    return read_pyproject(tmp_path / "pyproject.toml")[0]


@pytest.mark.parametrize(
    ("route", "source", "fields"),
    [
        (_static, "pyproject.toml", "project.dependencies"),
        (_hook, "Hatchling build backend", "project.dependencies"),
        (_sdist, "pyproject.toml", "project.dependencies"),
        (_poetry, "pyproject.toml", "tool.poetry.dependencies"),
        (_dynamic, "pyproject.toml", "tool.setuptools.dynamic.dependencies"),
        (_poetry_lists_setuptools_extras, "pyproject.toml", "tool.poetry.dependencies"),
    ],
    ids=["static", "hook", "sdist", "poetry", "setuptools-dynamic", "poetry-lists"],
)
def test_no_reader_route_reads_the_string_back(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    route: Callable[[Path], ProjectMetadata],
    source: str,
    fields: str,
) -> None:
    """With extras after a stated base list, each route builds the note
    from the origin its reader recorded."""

    def refuse(value: str) -> dict[str, str]:
        raise AssertionError(f"provenance string read back: {value}")

    monkeypatch.setattr(_optional_dependencies, "parse_provenance_value", refuse)
    metadata = route(tmp_path)
    assert len(metadata.dependencies) == 2  # the base list and the extra
    text = metadata.provenance["dependencies"]
    assert text.startswith(f"Source: {source} | ")
    assert entry_keys(text).startswith(f"{fields}, ")
    assert metadata.stated_dependencies_origin() is not None
