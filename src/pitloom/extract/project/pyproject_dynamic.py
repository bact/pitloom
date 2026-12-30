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
setuptools is told where the version is (``attr:`` or ``file:``) and Pitloom
cannot read it there, nor when PDM is and its pattern is refused
(:func:`~pitloom.extract.project.pdm.pattern_refused`): another file's version
is then a guess against the project's own word.

Called by :func:`pitloom.extract.project.pyproject.read_pyproject` via
:func:`prepare_dynamic_version`.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from pitloom.extract.project._package_dir import pyproject_package_dirs
from pitloom.extract.project._setup_cfg_directives import (
    directive_source,
    read_listed_file,
)
from pitloom.extract.project._unresolved_version import table_at
from pitloom.extract.project._version_beside import version_beside
from pitloom.extract.project.flit import resolve_flit_dynamic_metadata
from pitloom.extract.project.pdm import pattern_refused, resolve_pdm_dynamic_version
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

    ``quiet`` suppresses the Flit/PDM resolvers' own ``WARNING:`` lines
    (default ``False``) -- forwarded to both; see
    :func:`pitloom.extract.project.read_project`'s own ``quiet``. *said*
    gets ``"version"`` when such a line tells that it is not read (or would,
    but for ``quiet``). *allow_build* and *version_used*, for PDM, are
    :func:`pitloom.extract.project.read_project`'s too; *later* is
    :func:`~pitloom.extract.project.pdm.resolve_pdm_dynamic_version`'s.
    """
    dynamic_fields = list(project_data.get("dynamic", []))
    version_source: str | None = None
    description_source: str | None = None
    if not dynamic_fields:
        return data, dynamic_fields, version_source, description_source

    backend = detect_build_backend(pyproject_path.parent, pyproject_data=data)

    if backend == "flit":
        resolved = resolve_flit_dynamic_metadata(
            pyproject_path, dynamic_fields, quiet=quiet, said=said
        )
        for field, (value, entry) in resolved.items():
            data, project_data, dynamic_fields = _resolve_field(
                data, project_data, dynamic_fields, field, value
            )
            if field == "version":
                version_source = entry
            else:
                description_source = entry

    if backend == "pdm" and "version" in dynamic_fields and version_used:
        version, source = resolve_pdm_dynamic_version(
            pyproject_path.parent,
            data,
            dynamic_fields,
            quiet=quiet,
            said=said,
            allow_build=allow_build,
            later=later,
        )
        data, project_data, dynamic_fields = _resolve_field(
            data, project_data, dynamic_fields, "version", version
        )
        if version:
            version_source = source

    if "version" in dynamic_fields:
        version, generic_source = _extract_dynamic_version(
            pyproject_path.parent,
            data,
            backend,
            guess=backend != "pdm"
            or not version_used
            or not pattern_refused(pyproject_path.parent, data, allow_build),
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

    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.project._setup_cfg_directives import (
        _resolve_cfg_version_file_directive,
        resolve_attr_directive,
    )

    what = "pyproject.toml tool.setuptools.dynamic.version"
    attr = version_directive.get("attr")
    if isinstance(attr, str) and attr:
        package_dirs = pyproject_package_dirs(pyproject_data, project_dir)
        return resolve_attr_directive(attr, project_dir, what, package_dirs)

    file_list = version_directive.get("file")
    if file_list:
        # setuptools accepts either a single path or a list here. A real
        # setuptools build concatenates every listed file's content with
        # "\n" (setuptools.config.expand.read_files) -- reproducing that
        # exactly isn't worth it here: _resolve_cfg_version_file_directive
        # already rejects multi-line content as unresolvable, so a
        # genuine multi-file list would fail there too either way. So only
        # the first non-blank string entry is read; blank entries are
        # skipped as setuptools skips them, and a non-string is no file.
        names = file_list if isinstance(file_list, list) else [file_list]
        path = next((n for n in names if isinstance(n, str) and n.strip()), None)
        if path is None:
            return None, None
        return _resolve_cfg_version_file_directive(path, project_dir, what)

    return None, None


def _extract_dynamic_version(
    project_dir: Path,
    pyproject_data: dict[str, Any],
    backend: str | None = None,
    *,
    guess: bool = True,
) -> tuple[str | None, str | None]:
    """Resolve a dynamic version from setuptools' own dynamic-version config,
    a file beside ``pyproject.toml`` that states it to *backend*, Hatchling's
    config, or common file-path conventions.

    ``guess=False``: stop after the setuptools directive and the file beside,
    with neither ``tool.hatch.version.path`` nor a conventional file.

    Returns ``(version, provenance_source)`` or ``(None, None)`` if not
    found, or if setuptools is told where it is and it cannot be read there.
    """
    version, source = _extract_setuptools_dynamic_version(project_dir, pyproject_data)
    if version:
        return version, source

    beside = version_beside(project_dir, pyproject_data, backend)
    if beside.version or beside.directed or not guess:
        return beside.version, beside.entry

    hatch_version_path = (
        pyproject_data.get("tool", {}).get("hatch", {}).get("version", {}).get("path")
    )
    if isinstance(hatch_version_path, str) and hatch_version_path:
        version, source = _read_dynamic_version(
            project_dir, hatch_version_path, "tool.hatch.version.path"
        )
        if version:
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
        version, source = _read_dynamic_version(project_dir, name, "dynamic version")
        if version:
            return version, source

    return None, None


def _read_dynamic_version(
    project_dir: Path, name: str, what: str
) -> tuple[str | None, str | None]:
    """``(version, provenance_source)`` from the ``__version__ = "x.y.z"``
    line of the file *name*, read for *what* inside *project_dir* only
    (:func:`~pitloom.extract.project._setup_cfg_directives.read_listed_file`:
    capped, warned when present but not read); ``(None, None)`` when none."""
    _, text = read_listed_file(project_dir, name, what)
    for line in (text or "").splitlines():
        if "__version__" in line and "=" in line:
            # partition() on a line already confirmed to contain "="
            # always finds the separator.
            _, _, value = line.partition("=")
            version = value.strip().strip('"').strip("'")
            if not version:
                return None, None
            return version, directive_source(
                name, "dynamic_extraction", "__version__", project_dir
            )
    return None, None
