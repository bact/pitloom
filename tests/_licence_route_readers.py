# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each project route that states a licence, read from inputs written by
hand: what a test of the licence entries compares, route by route.

Only the public readers are called, so a caller runs unchanged on a tree
whose writers differ.

See also: ``test_licence_route_strings.py`` (the entries, as literal
strings) and ``test_licence_route_claims.py`` (the claims behind them).
"""

from __future__ import annotations

from collections.abc import Mapping
from importlib.metadata import version
from pathlib import Path

import hatchling.metadata.core as hatchling_metadata_core
from hatchling.plugin.manager import PluginManager

from pitloom.core.project import ProjectMetadata
from pitloom.extract._core_metadata import folder_metadata_source
from pitloom.extract.project import read_project
from pitloom.extract.project.hatchling import metadata_from_hatchling
from pitloom.extract.project.installed import read_installed_metadata
from pitloom.extract.project.sdist import read_sdist
from pitloom.extract.wheel import read_wheel
from tests._raw_archive import write_raw_tar, write_raw_zip

_TEXTS = Path(__file__).resolve().parent / "fixtures" / "license-texts"
MIT = (_TEXTS / "attrs-26.1.0-LICENSE").read_bytes()
#: Two whole licence texts in one file.
SEVERAL = MIT + b"\n\n" + (_TEXTS.parents[2] / "LICENSE").read_bytes()
#: A licence text with bytes that are no UTF-8 before it.
NOT_UTF8 = b"\xa9 2026 A Person \xff\xfe\n" + MIT
#: The ``Tool`` key today's entry prints, and a claim's ``Tool`` (space form).
TOOL = f"Tool: licenseid=={version('licenseid')}"
CLAIM_TOOL = f"licenseid {version('licenseid')}"

PROJECT = '[project]\nname = "demo"\nversion = "1.0"\n'
POETRY = '[tool.poetry]\nname = "demo"\nversion = "1.0"\n'
HATCH = '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
CLASSIFIER = 'classifiers = ["License :: OSI Approved :: MIT License"]\n'
META = b"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n"

Files = Mapping[str, bytes]
#: The licence, its entry, the concluded licence and its entry.
Stated = tuple["str | None", "str | None", "str | None", "str | None"]


def stated(metadata: ProjectMetadata) -> Stated:
    """What *metadata* records of the licence."""
    return (
        metadata.license_name,
        metadata.provenance.get("license"),
        metadata.license_concluded,
        metadata.provenance.get("license_concluded"),
    )


def _project(directory: Path, body: str, files: Files) -> Path:
    for name, data in files.items():
        (directory / name).write_bytes(data)
    path = directory / "pyproject.toml"
    path.write_bytes(body.encode("utf-8"))
    return path


def from_pyproject(directory: Path, body: str, files: Files) -> Stated:
    """:func:`stated` of :func:`read_pyproject`."""
    return stated(read_pyproject(directory, body, files))


def read_pyproject(directory: Path, body: str, files: Files) -> ProjectMetadata:
    """What the CLI route reads from a ``pyproject.toml`` of *body*
    beside *files*."""
    _project(directory, body, files)
    return read_project(directory, read_config=False)[0]


def from_hook(directory: Path, body: str, files: Files) -> Stated:
    """:func:`stated` of :func:`read_hook`."""
    return stated(read_hook(directory, body, files))


def read_hook(directory: Path, body: str, files: Files) -> ProjectMetadata:
    """What the Hatchling hook reads: Hatchling's own metadata of
    the same project, resolved in memory; nothing is built."""
    _project(directory, HATCH + body, files)
    resolved = hatchling_metadata_core.ProjectMetadata(str(directory), PluginManager())
    return metadata_from_hatchling(resolved, directory)


def from_sdist(
    directory: Path, pkg_info: bytes | None, files: Files, pyproject: str | None = None
) -> Stated:
    """:func:`stated` of :func:`read_archive`."""
    return stated(read_archive(directory, pkg_info, files, pyproject))


def read_archive(
    directory: Path, pkg_info: bytes | None, files: Files, pyproject: str | None = None
) -> ProjectMetadata:
    """What is read from an sdist ``demo-1.0.tar.gz`` written by hand:
    *files*, with a ``PKG-INFO`` of *pkg_info* and a ``pyproject.toml`` of
    *pyproject*, each if given."""
    members = {f"demo-1.0/{name}": data for name, data in files.items()}
    if pkg_info is not None:
        members["demo-1.0/PKG-INFO"] = pkg_info
    if pyproject is not None:
        members["demo-1.0/pyproject.toml"] = pyproject.encode("utf-8")
    path = write_raw_tar(directory / "demo-1.0.tar.gz", members)
    return read_sdist(path, read_config=False).metadata


def from_wheel(directory: Path, metadata: bytes, files: Files) -> Stated:
    """:func:`stated` of :func:`read_built_wheel`."""
    return stated(read_built_wheel(directory, metadata, files))


def read_built_wheel(directory: Path, metadata: bytes, files: Files) -> ProjectMetadata:
    """What is read from a wheel written by hand: ``METADATA`` of
    *metadata* and *files* in its ``licenses/``."""
    info = "demo-1.0.dist-info"
    members = {
        f"{info}/METADATA": metadata,
        f"{info}/WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
        f"{info}/RECORD": b"",
    }
    members.update({f"{info}/licenses/{name}": data for name, data in files.items()})
    path = write_raw_zip(directory / "demo-1.0-py3-none-any.whl", members)
    return read_wheel(path)[0]


def from_installed(directory: Path, pkg_info: bytes) -> Stated:
    """The licence read from the ``PKG-INFO`` of a metadata folder
    ``demo.egg-info`` beside a project."""
    folder = directory / "demo.egg-info"
    folder.mkdir()
    marker = folder / "PKG-INFO"
    marker.write_bytes(pkg_info)
    source = folder_metadata_source("PKG-INFO", "demo.egg-info")
    read = read_installed_metadata(marker, source)
    return (None, None, None, None) if read is None else stated(read)
