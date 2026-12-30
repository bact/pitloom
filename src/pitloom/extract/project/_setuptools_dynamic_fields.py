# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``dynamic`` fields of a ``[project]`` table, but for the version and
the requirements, that setuptools fills from ``setup.cfg`` and ``setup.py``:
those ``[tool.setuptools.dynamic]`` has no key for.

A value of ``setup.cfg`` is read as written: one with a ``%`` is not read, with
a ``WARNING:`` (:mod:`pitloom.extract.project._setup_cfg_keys`).

See also: :mod:`pitloom.extract.project._setuptools_dynamic` (the
requirements), :mod:`pitloom.extract.project._version_beside` (the version) and
:mod:`pitloom.extract.project._setuptools_build` (the fields made of the
options).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Final

from pitloom.core.project import ProjectMetadata
from pitloom.extract._core_metadata import first_license
from pitloom.extract.project._setup_files import SetupFiles
from pitloom.extract.project._setuptools_build import build_setuptools_project
from pitloom.extract.project._setuptools_conflicts import (
    ConflictReport,
    record_setuptools_conflicts,
)
from pitloom.extract.project._setuptools_dynamic import SETUP_OPTION
from pitloom.extract.project._setuptools_options import LICENCE_OPTIONS, known_options
from pitloom.extract.project._unresolved_version import table_at
from pitloom.extract.project.setuptools import detect_build_backend

__all__ = ["fill_dynamic_fields", "wanted_setup_files"]

#: ``[project]`` field -> the setuptools options that state it.
_OPTIONS: Final = {
    "description": ("description",),
    "readme": ("long_description",),
    "requires-python": ("python_requires",),
    "license": ("license_expression", "license"),
    "classifiers": ("classifiers",),
    "authors": ("author", "author_email"),
    "keywords": ("keywords",),
    "urls": ("url", "project_urls"),
}

#: ``[project]`` field -> its attribute of
#: :class:`~pitloom.core.project.ProjectMetadata`, its provenance key too.
_ATTRIBUTES: Final = {
    "description": "description",
    "readme": "readme",
    "requires-python": "requires_python",
    "authors": "authors",
    "keywords": "keywords",
    "urls": "urls",
}


def _dynamic_fields(data: dict[str, Any], project_dir: Path) -> list[str]:
    """The fields of :data:`_OPTIONS` that *data*, a parsed ``pyproject.toml``
    in *project_dir*, leaves to the two files; none under another backend."""
    listed = table_at(data, "project").get("dynamic")
    if not isinstance(listed, list):
        return []
    table = table_at(data, "tool", "setuptools", "dynamic")
    fields = [name for name in _OPTIONS if name in listed and name not in table]
    backend = detect_build_backend(project_dir, pyproject_data=data) if fields else ""
    return fields if backend in (None, "setuptools") else []


def _options(fields: list[str]) -> frozenset[str]:
    return frozenset(option for name in fields for option in _OPTIONS[name])


def wanted_setup_files(
    data: dict[str, Any], project_dir: Path, *, quiet: bool = False
) -> SetupFiles:
    """The two files in *project_dir*, to be read for the dynamic fields of
    *data*, the requirements included."""
    listed = table_at(data, "project").get("dynamic")
    names = listed if isinstance(listed, list) else []
    wanted = {option for name, option in SETUP_OPTION.items() if name in names}
    fields = _dynamic_fields(data, project_dir)
    return SetupFiles(project_dir, wanted | _options(fields), quiet=quiet)


def fill_dynamic_fields(
    metadata: ProjectMetadata,
    data: dict[str, Any],
    project_dir: Path,
    files: SetupFiles,
    *,
    quiet: bool = False,
) -> None:
    """Fill the fields of *metadata*, read from the ``[project]`` of *data*,
    that it lists in ``dynamic`` with what *files*, in *project_dir*, state of
    them, a disagreement of the two recorded as in a project with no such
    table. *quiet* silences the ``WARNING:`` lines."""
    fields = _dynamic_fields(data, project_dir)
    if not fields:
        return
    wanted = _options(fields)
    py = {key: option for key, option in files.py().items() if key in wanted}
    computed = any(key in py and py[key].unknown for key in LICENCE_OPTIONS[:-1])
    cfg, py = known_options(files.cfg(wanted, raw=True), py)
    found, licence_from = build_setuptools_project(cfg, py, quiet=quiet)
    record_setuptools_conflicts(
        found,
        cfg,
        py,
        ConflictReport(str(project_dir), quiet),
        licence_from=licence_from,
    )
    for name in fields:
        attribute = _ATTRIBUTES.get(name)
        if attribute is not None:
            setattr(metadata, attribute, getattr(found, attribute))
            _take_record(metadata, found, attribute)
    if computed:
        # A build has the computed licence, not that of the classifiers.
        metadata.license_name = None
        if "license" in metadata.provenance:
            del metadata.provenance["license"]
    _fill_licence(metadata, found, "license" in fields)


def _take_record(metadata: ProjectMetadata, found: ProjectMetadata, key: str) -> None:
    """Take the provenance and the conflicts of the field *key* of *found*."""
    if key in found.provenance:
        metadata.provenance[key] = found.provenance[key]
    if key in found.field_conflicts:
        metadata.field_conflicts[key] = found.field_conflicts[key]


def _fill_licence(
    metadata: ProjectMetadata, found: ProjectMetadata, dynamic: bool
) -> None:
    """Take the licence of *found* when *metadata* states none or a
    placeholder, or when ``license`` is *dynamic*, before the classifier
    *metadata* took it from; and what each file says of it either way."""
    candidates = [found.license_name, metadata.license_name]
    if not dynamic:
        candidates.reverse()
    index = first_license(candidates)
    if index is not None and index == int(not dynamic):
        metadata.license_name = found.license_name
        _take_record(metadata, found, "license")
    metadata.stated_licences += found.stated_licences
