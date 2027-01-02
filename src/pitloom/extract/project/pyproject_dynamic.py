# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""PEP 621 ``dynamic`` field resolution for ``pyproject.toml``.

Resolves ``dynamic = [...]`` fields via whichever mechanism the declared
build backend uses. Tries each backend's own resolution logic first
(:mod:`pitloom.extract.project.flit` for ``version``/``description``,
:mod:`pitloom.extract.project.pdm` for ``version`` via ``[tool.pdm.version]``,
:func:`_extract_setuptools_dynamic_version` for
``[tool.setuptools.dynamic]``), then a file beside ``pyproject.toml`` that
states it (:mod:`pitloom.extract.project._version_beside`), falling back to a generic
``__about__.py``/``__version__.py``-file heuristic
(:func:`_extract_dynamic_version`) for ``version`` when the backend
isn't recognised or its own resolution comes up empty -- but never when
setuptools or Hatchling is told where the version is (``attr:``, ``file:``,
``tool.hatch.version.path``) and Pitloom cannot read it there, nor when PDM is
and its pattern is refused
(:func:`~pitloom.extract.project.pdm.pattern_refused`): another file's version
is then a guess against the project's own word.

Called by :func:`pitloom.extract.project.pyproject.read_pyproject` via
:func:`prepare_dynamic_version`.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pitloom.extract.project._hatch_toml import HatchVersionPlace, with_hatch_toml
from pitloom.extract.project._hatch_version import (
    hatch_version,
    own_pattern_version,
    states_hatch_path,
)
from pitloom.extract.project._package_dir import pyproject_package_dirs
from pitloom.extract.project._setup_cfg_directives import (
    read_static_version,
    resolve_attr_directive,
    resolve_version_files,
)
from pitloom.extract.project._static_module import built_version
from pitloom.extract.project._tool_tables import drop_wrong_tables
from pitloom.extract.project._unresolved_version import hatch_own_pattern, table_at
from pitloom.extract.project._version_beside import version_beside
from pitloom.extract.project.flit import resolve_flit_dynamic_metadata
from pitloom.extract.project.pdm import (
    PDM_UNANSWERED,
    pattern_refused,
    resolve_pdm_dynamic_version,
)
from pitloom.extract.project.setuptools import detect_build_backend

if TYPE_CHECKING:
    from pitloom.extract.project.pdm import UnreadVersions


def _resolve_field(
    data: dict[str, Any],
    project_data: dict[str, Any],
    dynamic_fields: list[str],
    field: str,
    value: str | None,
) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """Fold a resolved dynamic *field*'s *value* into *data*/*project_data*,
    dropping it from *dynamic_fields*. No-op (returned unchanged) when
    *value* is falsy."""
    if not value:
        return data, project_data, dynamic_fields
    dynamic_fields = [f for f in dynamic_fields if f != field]
    project_data = {**project_data, field: value, "dynamic": dynamic_fields}
    data = {**data, "project": project_data}
    return data, project_data, dynamic_fields


# pylint: disable-next=too-many-arguments,too-many-locals
def prepare_dynamic_version(
    data: dict[str, Any],
    project_data: dict[str, Any],
    pyproject_path: Path,
    *,
    quiet: bool = False,
    said: set[str] | None = None,
    allow_build: bool | None = None,
    version_used: bool = True,
    patterns_left_out: bool = False,
    refused: str | None = None,
    later: UnreadVersions | None = None,
) -> tuple[dict[str, Any], list[str], str | None, str | None]:
    """Resolve dynamic ``version``/``description`` in project metadata, if
    declared.

    Tries the declared build backend's own resolution logic first
    (:mod:`pitloom.extract.project.flit` for ``version``/``description``,
    :mod:`pitloom.extract.project.pdm` for ``version`` via
    ``[tool.pdm.version]``) -- each knows a convention (Flit: a
    module-level ``__version__``/docstring; PDM: an explicit ``source``
    directive) the generic ``__about__.py``/``__version__.py``-file
    heuristic below can't see. Falls back to that generic heuristic for
    ``version`` when the backend isn't recognised or its own resolution
    comes up empty, except where the module's own docstring says that none is
    guessed.

    ``quiet`` suppresses the Flit/PDM/Hatchling resolvers' own ``WARNING:`` lines
    (default ``False``) -- forwarded to each; see
    :func:`pitloom.extract.project.read_project`'s own ``quiet``. *said*
    gets ``"version"`` when such a line tells that it is not read (or would,
    but for ``quiet``). *allow_build* and *version_used*, for PDM and
    Hatchling, are
    :func:`pitloom.extract.project.read_project`'s too; *later* is
    :func:`~pitloom.extract.project.pdm.resolve_pdm_dynamic_version`'s.
    *patterns_left_out*: *data* is without the ``license-files`` patterns of the
    file, which may take long to match
    (:func:`~pitloom.extract.project._license_files_check.check_costly_patterns`),
    and *refused* what Flit refuses them with, if it does.
    """
    dynamic = project_data.get("dynamic")
    # one of another type is refused by the parser of the table, after this
    dynamic_fields = list(dynamic) if isinstance(dynamic, list) else []
    version_source: str | None = None
    description_source: str | None = None
    if not dynamic_fields:
        return data, dynamic_fields, version_source, description_source

    backend = detect_build_backend(pyproject_path.parent, pyproject_data=data)
    data, place = with_hatch_toml(pyproject_path, data, backend)
    data, dropped = drop_wrong_tables(data, backend, place, quiet=quiet)
    if dropped and said is not None:
        said.add("version")

    if backend == "flit":
        resolved = resolve_flit_dynamic_metadata(
            pyproject_path,
            dynamic_fields,
            quiet=quiet,
            said=said,
            data=data if patterns_left_out else None,
            refused=refused,
        )
        entries: dict[str, str | None] = {}
        for field, (value, entry) in resolved.items():
            data, project_data, dynamic_fields = _resolve_field(
                data, project_data, dynamic_fields, field, value
            )
            entries[field] = entry
        version_source = entries.get("version")
        description_source = entries.get("description")

    # A version that was asked of Git in vain is not guessed from a file.
    unanswered = False
    if backend == "pdm" and "version" in dynamic_fields and version_used:
        version, source = resolve_pdm_dynamic_version(
            pyproject_path.parent,
            data,
            dynamic_fields,
            quiet=quiet,
            said=said,
            allow_build=allow_build,
            own_process=patterns_left_out,
            later=later,
        )
        data, project_data, dynamic_fields = _resolve_field(
            data, project_data, dynamic_fields, "version", version
        )
        if version:
            version_source = source
        unanswered = source == PDM_UNANSWERED

    if "version" in dynamic_fields:
        version, generic_source = _extract_dynamic_version(
            pyproject_path.parent,
            data,
            backend,
            place,
            guess=backend != "pdm"
            or (
                version_used
                and not unanswered
                and not pattern_refused(pyproject_path.parent, data, allow_build)
            ),
            own_pattern=partial(
                own_pattern_version,
                pyproject_path.parent,
                data,
                place,
                allow_build=allow_build,
                version_used=version_used,
                quiet=quiet,
                said=said,
                later=later,
            ),
        )
        data, project_data, dynamic_fields = _resolve_field(
            data, project_data, dynamic_fields, "version", version
        )
        if version:
            version_source = generic_source

    return data, dynamic_fields, version_source, description_source


def _extract_setuptools_dynamic_version(
    project_dir: Path,
    pyproject_data: dict[str, Any],
) -> tuple[str | None, str | None]:
    """Resolve ``[tool.setuptools.dynamic] version = {attr = "..."}`` or
    ``{file = "..."}`` -- setuptools' own dynamic-version directive,
    reachable even when a ``[project]`` table is present (unlike
    :mod:`pitloom.extract.project.setuptools`'s ``read_setuptools()``, which
    only runs when there's no usable ``[project]`` table at all).
    ``pyproject-metadata``'s backend-agnostic ``StandardMetadata`` has no
    concept of this setuptools-specific table, so nothing else resolves
    it on this path.

    Delegates to :mod:`pitloom.extract.project._setup_cfg_directives`'
    ``attr:``/``file:`` resolvers -- the exact same AST-scan/file-read
    logic ``read_setuptools()`` already uses for ``setup.cfg``'s
    ``version = attr: ...``/``version = file: ...`` directives, not a
    second, drifting implementation of the same resolution.
    """
    dynamic = table_at(pyproject_data, "tool", "setuptools", "dynamic")
    version_directive = dynamic.get("version")
    if not isinstance(version_directive, dict):
        return None, None

    what = "pyproject.toml tool.setuptools.dynamic.version"
    attr = version_directive.get("attr")
    if isinstance(attr, str) and attr:
        package_dirs = pyproject_package_dirs(pyproject_data, project_dir)
        return resolve_attr_directive(attr, project_dir, what, package_dirs)

    # one path or a list; a blank entry, or one that is no string, is no file
    listed = version_directive.get("file")
    names = listed if isinstance(listed, list) else [listed]
    paths = [name for name in names if isinstance(name, str) and name.strip()]
    return resolve_version_files(paths, project_dir, what, built_version)


def _extract_dynamic_version(
    project_dir: Path,
    pyproject_data: dict[str, Any],
    backend: str | None,
    place: HatchVersionPlace,
    *,
    guess: bool = True,
    own_pattern: Callable[[], tuple[str | None, str | None]] | None = None,
) -> tuple[str | None, str | None]:
    """Resolve a dynamic version from setuptools' own dynamic-version config,
    a file beside ``pyproject.toml`` that states it to *backend*, Hatchling's
    config (*place* says where that is), or common file-path conventions; of a
    Hatchling project, whose build reads no other file, none is guessed.

    ``guess=False``: stop after the setuptools directive and the file beside,
    with neither ``tool.hatch.version.path`` nor a conventional file.
    *own_pattern*: reads the version of a Hatchling project that states a
    ``pattern`` of its own
    (:func:`~pitloom.extract.project._hatch_version.own_pattern_version`).

    Returns ``(version, provenance_source)`` or ``(None, None)`` if not
    found, or if *backend* is told where it is and it cannot be read there.
    """
    version, source = _extract_setuptools_dynamic_version(project_dir, pyproject_data)
    if version:
        return version, source

    beside = version_beside(project_dir, pyproject_data, backend)
    if beside.version or beside.directed or not guess:
        return beside.version, beside.entry

    hatchling = backend == "hatchling"
    own = own_pattern if hatchling and states_hatch_path(pyproject_data) else None
    if own and hatch_own_pattern(pyproject_data):
        return own()

    version, source = hatch_version(project_dir, pyproject_data, place)
    if version or hatchling:
        return version, source

    package_name = pyproject_data.get("project", {}).get("name", "").replace("-", "_")
    for name in (
        f"src/{package_name}/__about__.py",
        f"src/{package_name}/__version__.py",
        "src/__about__.py",
        "src/__version__.py",
        f"{package_name}/__about__.py",
        f"{package_name}/__version__.py",
        "__about__.py",
        "__version__.py",
    ):
        version, source = read_static_version(
            project_dir, name, "__version__", "dynamic version"
        )
        if version:
            return version, source

    return None, None
