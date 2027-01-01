# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dynamic ``[project]`` version that a file beside ``pyproject.toml``
states: ``setup.cfg`` or ``setup.py``, which setuptools keeps it from, and an
unpacked sdist's ``PKG-INFO``, which hatchling and setuptools-scm read before
they ask an SCM.

See also: :mod:`pitloom.extract.project.pyproject_dynamic` (the caller),
:mod:`pitloom.extract.project._pkg_info` (that file) and
:mod:`pitloom.extract.project._unresolved_version` (a version no file states).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.pep440 import parse_version
from pitloom.extract.project._pkg_info import pkg_info_version
from pitloom.extract.project._setup_files import SetupFiles
from pitloom.extract.project._setuptools_options import SetupOption
from pitloom.extract.project._unresolved_version import has_scm_table, table_at

__all__ = ["VersionBeside", "version_beside"]


class VersionBeside(NamedTuple):
    """The *version* a file beside ``pyproject.toml`` states and its
    provenance *entry*, ``None`` for none. *directed*: a setuptools ``attr:``
    or ``file:`` says where the version is, so no other file is asked."""

    version: str | None
    entry: str | None
    directed: bool = False


def _names_a_file(option: SetupOption) -> bool:
    """Whether *option*, a ``version``, is an ``attr:`` or a ``file:``: with
    no value when it could not be read, else of the file it names."""
    if option.value is None:
        return not option.placeholder
    source = None if option.claim is None else option.claim.source
    return source is not None and source.kind == cm.KIND_PACKAGE_FILE


def _from_setup_files(project_dir: Path, data: dict[str, Any]) -> VersionBeside:
    """The version ``setup.cfg`` or ``setup.py`` states, as setuptools
    merges them; none where ``pyproject.toml`` (*data*) gives another way to
    it. Quiet, but for a file over its cap: a version not found is said
    once, by the caller's own line."""
    dynamic = table_at(data, "tool", "setuptools", "dynamic")
    if "version" in dynamic:
        directive = table_at(dynamic, "version")
        return VersionBeside(None, None, "attr" in directive or "file" in directive)
    if has_scm_table(data):
        return VersionBeside(None, None)
    files = SetupFiles(project_dir, frozenset({"version"}), quiet=True)
    option = files.merged().get("version")
    if option is None:
        return VersionBeside(None, None)
    # ``UNKNOWN`` is no version, nor is another text the standard refuses.
    if parse_version(option.value) is None:
        return VersionBeside(None, None, _names_a_file(option))
    return VersionBeside(str(option.value), option.source)


def version_beside(
    project_dir: Path, data: dict[str, Any], backend: str | None
) -> VersionBeside:
    """What the files beside *data*, a parsed ``pyproject.toml`` in
    *project_dir* built by *backend*, state of its dynamic version. The
    ``PKG-INFO`` of an unpacked sdist, made by a build, is asked after a
    directive that could not be read."""
    directed = False
    if backend in (None, "setuptools"):
        found = _from_setup_files(project_dir, data)
        if found.version:
            return found
        directed = found.directed
    name = table_at(data, "project").get("name")
    return VersionBeside(*pkg_info_version(project_dir, name), directed)
