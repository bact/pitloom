# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for Python project metadata from pyproject.toml.

Supports ``[project]`` (PEP 517/518/621) and ``[tool.poetry]`` sections.
When both are present, ``[project]`` values take precedence and
``[tool.poetry]`` fills any gaps.

See also: :mod:`pitloom.extract.project.pyproject_dynamic` for PEP 621
``dynamic`` field resolution (``prepare_dynamic_version()``, called from
:func:`read_pyproject` below), and
:mod:`pitloom.extract.project._pyproject_license` for ``project.license``
and the licence classifiers, and
:mod:`pitloom.extract.project._pyproject_fields` for the ``[project]``
fields read from :class:`pyproject_metadata.StandardMetadata`.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

from pitloom.core._project_toml import load_project_toml
from pitloom.core.config import PitloomConfig, parse_pitloom_config
from pitloom.core.internal_error import InternalError
from pitloom.core.lock_origin import LockOrigin, PriorLockRead
from pitloom.core.project import ProjectMetadata, merge_project_metadata
from pitloom.core.requirements import normalize_dependency_specifier
from pitloom.extract._extract_utils import field_declared
from pitloom.extract.authors import states_authors
from pitloom.extract.lock.common import (
    POETRY_LOCK_SOURCE_NAME,
    several_versions_entries,
    several_versions_names,
    unsupported_entries,
    unsupported_names,
)
from pitloom.extract.lock.poetry import extract_poetry_lock_dependencies
from pitloom.extract.lock.poetry_hash import extract_poetry_lock_hashes
from pitloom.extract.project._license_files_check import check_costly_patterns
from pitloom.extract.project._optional_dependencies import static_extras
from pitloom.extract.project._poetry_extras import (
    defer_to_poetry_lists,
    poetry_backend_reads,
    poetry_lists_read,
    warn_unread_poetry_fields,
)
from pitloom.extract.project._poetry_fields import is_table, read_poetry_section
from pitloom.extract.project._project_unnamed import name_refusal, say_poetry_unread
from pitloom.extract.project._pyproject_deep import hold_deep_requirements
from pitloom.extract.project._pyproject_fields import (
    PROJECT_DEPENDENCIES_ORIGIN,
    build_provenance,
    confine_readme_file,
    extract_authors,
    extract_readme,
    pyproject_entry,
    strip_missing_readme,
)
from pitloom.extract.project._pyproject_license import (
    confine_license_file,
    license_table_file,
    project_classifiers,
    pyproject_licences,
    stated_pyproject_license,
)
from pitloom.extract.project._pyproject_parse import (
    parse_standard_metadata_with_retry,
)
from pitloom.extract.project._setuptools_dynamic import read_setuptools_dynamic
from pitloom.extract.project._setuptools_dynamic_fields import (
    fill_dynamic_fields,
    wanted_setup_files,
)
from pitloom.extract.project._unresolved_version import dynamic_version_source
from pitloom.extract.project.poetry import extract_poetry_metadata
from pitloom.extract.project.pyproject_dynamic import prepare_dynamic_version
from pitloom.extract.project.setuptools import detect_build_backend
from pitloom.messages import CodedValueError, code_of
from pitloom.messages.lock_files import Said
from pitloom.messages.metadata import (
    METADATA_INVALID,
    METADATA_USE,
    PROJECT_NAME_MISSING,
    TYPE_ERROR_LINE,
)

if TYPE_CHECKING:
    from pitloom.extract.project.pdm import UnreadVersions


def _read_pyproject_fallback(
    data: dict[str, Any],
    pyproject_path: Path,
    pitloom_config: PitloomConfig,
    *,
    include_locked_dependencies: bool,
    quiet: bool = False,
    lists_read: bool = True,
) -> tuple[ProjectMetadata, PitloomConfig]:
    """Handle fallback when [project] section is absent or missing a name."""
    poetry_meta = _try_read_poetry(
        data,
        pyproject_path.parent,
        include_locked_dependencies=include_locked_dependencies,
        quiet=quiet,
        lists_read=lists_read,
    )
    if poetry_meta is not None:
        return poetry_meta, pitloom_config
    return ProjectMetadata(name=""), pitloom_config


def _project_name(project_data: object, pyproject_path: Path) -> str:
    """The stripped ``name`` of the ``[project]`` table *project_data* of
    *pyproject_path* (``""`` when it is absent or blank).

    Raises:
        pitloom.messages.CodedValueError: *project_data* is no table, or
            ``name`` is present and no string (``metadata-invalid``).
    """
    if not isinstance(project_data, dict):
        raise CodedValueError(
            METADATA_INVALID,
            line=TYPE_ERROR_LINE,
            file=pyproject_path,
            field="[project]",
            got=project_data,
            expected="table",
        )
    name = project_data.get("name")
    if name is not None and not isinstance(name, str):
        raise CodedValueError(
            METADATA_INVALID,
            line=TYPE_ERROR_LINE,
            file=pyproject_path,
            field="project.name",
            got=name,
            expected="string",
        )
    return (name or "").strip()


def _note_unresolved_version(
    metadata: ProjectMetadata,
    data: dict[str, Any],
    pyproject_path: Path,
    later: UnreadVersions,
) -> None:
    """Record in *metadata* where *data* says the version that was not read is:
    the source *later* holds, with its line, else what the backend reads."""
    if later:
        setting, metadata.unresolved_version_line = later[0]
        metadata.unresolved_version = (str(pyproject_path), setting)
        return
    backend = detect_build_backend(pyproject_path.parent, pyproject_data=data)
    metadata.unresolved_version = dynamic_version_source(pyproject_path, data, backend)


# pylint: disable-next=too-many-locals
def read_pyproject(
    pyproject_path: Path,
    *,
    include_locked_dependencies: bool = True,
    quiet: bool = False,
    read_config: bool = True,
    allow_build: bool | None = None,
    version_used: bool = True,
) -> tuple[ProjectMetadata, PitloomConfig]:
    """Read project metadata from a ``pyproject.toml`` file.

    Parses the ``[project]`` section via ``pyproject-metadata``, resolves
    dynamic versions, and reads Pitloom-specific settings from ``[tool.pitloom]``.

    ``include_locked_dependencies`` (default ``True``) is forwarded to
    :func:`_try_read_poetry`: ``poetry.lock`` is read only when it is true,
    and a build-stage caller passes ``False``.

    ``quiet`` suppresses this read's own ``WARNING:`` lines, for a second read
    of a file whose warnings the first already logged.

    Without ``read_config``, ``[tool.pitloom]`` is not parsed and the
    defaults are returned: an explicit config replaces it.

    ``allow_build`` and ``version_used`` are
    :func:`~pitloom.extract.project.read_project`'s.

    Raises:
        FileNotFoundError: *pyproject_path* does not exist.
        ValueError: the file is not valid TOML, or its metadata (``[project]``
            is no table, ``name`` is no string) or ``[tool.pitloom]``
            settings are invalid.
    """
    data: dict[str, Any] = load_project_toml(
        pyproject_path, kind="pyproject.toml", use=METADATA_USE
    )

    project_data: dict[str, Any] = data.get("project", {})
    # A ``[project]`` that is no table is refused below.
    stated_dynamic = (
        project_data.get("dynamic") if isinstance(project_data, dict) else None
    )
    # Without read_config an explicit config replaces [tool.pitloom], so a
    # fault in it must not fail the read.
    pitloom_config = (
        parse_pitloom_config(data, source=str(pyproject_path), path=pyproject_path)
        if read_config
        else PitloomConfig()
    )

    name = _project_name(project_data, pyproject_path)
    if not project_data or not name:
        return _read_pyproject_fallback(
            data,
            pyproject_path,
            pitloom_config,
            include_locked_dependencies=include_locked_dependencies,
            quiet=quiet,
            lists_read=version_used,
        )

    # First: a backend's own reader, which may give the version, matches them too.
    whole = data
    data, refused = check_costly_patterns(data, pyproject_path.parent, quiet=quiet)

    said: set[str] = set()
    later: UnreadVersions = []
    data, dynamic_fields, version_source, description_source = prepare_dynamic_version(
        data,
        data["project"],
        pyproject_path,
        quiet=quiet,
        said=said,
        patterns_left_out=data is not whole,
        allow_build=allow_build,
        version_used=version_used,
        refused=None if refused is None else refused.flit,
        later=later,
    )
    data, readme_override = strip_missing_readme(project_data, pyproject_path, data)
    data = confine_readme_file(data, pyproject_path.parent, quiet=quiet)
    data, outside = confine_license_file(data, pyproject_path.parent, quiet=quiet)
    data, held = hold_deep_requirements(data, quiet=quiet)

    # with the ones the retry drops beside a PEP 639 string
    classifiers = project_classifiers(data["project"])
    std, data = parse_standard_metadata_with_retry(
        data,
        pyproject_path,
        dynamic_fields,
        quiet=quiet,
        refused=refused.error if refused else None,
    )

    license_name, license_prov = stated_pyproject_license(
        std.license, std.classifiers, pyproject_path.parent
    )

    project_data = data.get("project", {})
    provenance = build_provenance(
        project_data, version_source, license_prov, description_source
    )
    # Presence-gated, not truthy-gated -- see AGENTS.md's "``None``/absent
    # vs ``[]``/``{}``" rule: `requires-python = ""` resolves to an empty (falsy)
    # SpecifierSet, PEP 621's equivalent of Poetry's `python = "*"`.
    if field_declared(project_data, "requires-python"):
        provenance["requires_python"] = pyproject_entry(
            "requires_python", "project.requires-python"
        )

    authors = extract_authors(std, project_data)
    if not states_authors(project_data.get("authors") or [], authors):
        provenance.pop("authors", None)
    metadata = ProjectMetadata(
        name=std.name,
        version=str(std.version) if std.version else None,
        description=std.description,
        readme=extract_readme(std, readme_override),
        requires_python=str(std.requires_python) if std.requires_python else None,
        license_name=license_name,
        stated_licences=pyproject_licences(std.license, classifiers),
        license_table_file=license_table_file(
            getattr(std.license, "text", None),
            getattr(std.license, "file", None),
            pyproject_path.parent,
        ),
        licence_files_tried=outside,
        keywords=std.keywords or [],
        authors=authors,
        urls=std.urls or {},
        dependencies=held.restore_dependencies(
            [normalize_dependency_specifier(str(d)) for d in std.dependencies]
        ),
        provenance=provenance,
    )
    if "version" in dynamic_fields and "version" not in said:
        _note_unresolved_version(metadata, data, pyproject_path, later)
    if "dependencies" in provenance:
        metadata.record_dependencies_origin(PROJECT_DEPENDENCIES_ORIGIN)
    # Before the merge: a non-empty list wins it whole, as a static one.
    setup_files = wanted_setup_files(data, pyproject_path.parent, quiet=quiet)
    dynamic = read_setuptools_dynamic(
        data, pyproject_path.parent, quiet=quiet, setup_files=setup_files
    )
    dynamic.add_dependencies(metadata)
    fill_dynamic_fields(metadata, data, pyproject_path.parent, setup_files, quiet=quiet)
    metadata, from_poetry, base_source = fill_from_poetry(
        metadata,
        data,
        pyproject_path.parent,
        include_locked_dependencies=include_locked_dependencies,
        quiet=quiet,
        lists_used=version_used,
    )
    dynamic.add_extras(
        metadata,
        held.restore_optional(
            {
                extra: [str(r) for r in reqs]
                for extra, reqs in std.optional_dependencies.items()
            }
        ),
        declared=field_declared(project_data, "optional-dependencies")
        and not from_poetry,
        complete=static_extras(stated_dynamic),
        base_source=base_source,
        checked=from_poetry,
        quiet=quiet,
    )

    return metadata, pitloom_config


class PoetryFill(NamedTuple):
    """*metadata* filled from ``[tool.poetry]``; *lists*: its dependency
    lists, self-references checked, replace ``[project]``'s
    (:func:`~pitloom.extract.project._poetry_extras.defer_to_poetry_lists`);
    *base_source*: ``Poetry`` when it gave the base list, else ``None``."""

    metadata: ProjectMetadata
    lists: bool = False
    base_source: str | None = None


def fill_from_poetry(
    metadata: ProjectMetadata,
    data: dict[str, Any],
    project_dir: Path,
    *,
    include_locked_dependencies: bool,
    quiet: bool = False,
    lists_used: bool = True,
) -> PoetryFill:
    """*metadata*, read from ``[project]``, with its gaps filled from
    ``[tool.poetry]`` (``[project]`` fields win): the one gap-fill of the
    CLI and the Hatchling hook.

    Only a Poetry build backend, or none declared, reads ``[tool.poetry]``
    (:func:`~pitloom.extract.project._poetry_extras.poetry_backend_reads`);
    for any other, a ``[tool.poetry]`` key that would fill a gap is
    reported with one ``WARNING:`` and only ``poetry.lock`` is applied.
    *include_locked_dependencies* and *quiet* are :func:`_try_read_poetry`'s.
    Without *lists_used*, no line tells of a dependency: the caller takes none.
    """
    read_fields = poetry_backend_reads(data)
    if not read_fields:
        warn_unread_poetry_fields(
            metadata, data, project_dir / "pyproject.toml", quiet=quiet
        )
    poetry_meta = _try_read_poetry(
        data,
        project_dir,
        include_locked_dependencies=include_locked_dependencies,
        quiet=quiet,
        read_fields=read_fields,
        lists_read=lists_used and poetry_lists_read(metadata, data),
    )
    empty = not metadata.dependencies
    from_poetry = defer_to_poetry_lists(metadata, poetry_meta, data)
    if poetry_meta is not None:
        metadata = merge_project_metadata(metadata, poetry_meta)
    filled = empty and bool(metadata.dependencies)
    return PoetryFill(metadata, from_poetry, "Poetry" if filled else None)


def _refused_after(data: dict[str, Any], project_dir: Path) -> bool:
    """Whether :func:`~pitloom.extract.project.read_project` refuses
    *project_dir* for the name *data* does not give, and says so."""
    setup = (project_dir / name for name in ("setup.cfg", "setup.py"))
    if any(path.exists() for path in setup):
        return False
    return name_refusal(data, project_dir / "pyproject.toml") is not None


def _try_read_poetry(
    data: dict[str, Any],
    project_dir: Path,
    *,
    include_locked_dependencies: bool = True,
    quiet: bool = False,
    read_fields: bool = True,
    lists_read: bool = True,
) -> ProjectMetadata | None:
    """Return poetry metadata when ``[tool.poetry]`` is present, else ``None``.

    Without *read_fields*, ``[tool.poetry]``'s own fields are not read:
    only ``poetry.lock`` (:func:`_read_poetry_lock`; ``None`` when it is not
    read either). *lists_read* is
    :func:`~pitloom.extract.project.poetry.extract_poetry_metadata`'s.

    When *include_locked_dependencies* is true, also reads a sibling
    ``poetry.lock`` for the resolved transitive-dependency graph
    (source-stage only; see :mod:`pitloom.extract.lock.poetry`).
    The Hatchling build hook's metadata gap-fill path
    (:func:`pitloom.extract.project.hatchling._poetry_fallback_metadata`) passes
    ``include_locked_dependencies=False``: that path runs at build/embed
    time, where a stale or unrelated ``poetry.lock`` must never influence
    the emitted SBOM.

    A malformed ``[tool.poetry]`` section (e.g. missing ``name`` -- common
    for a PEP 621 ``[project]``-primary layout that keeps ``[tool.poetry]``
    only for non-metadata settings) does not, on its own, suppress
    ``poetry.lock`` reading: the two are independent, and a project can
    have a perfectly good lock file even when its ``[tool.poetry]`` gap-fill
    metadata can't be extracted.
    """
    # Presence, not truthiness: a falsy non-table (`poetry = []`) must
    # reach extract_poetry_metadata()'s wrong-type warning.
    poetry = read_poetry_section(data, project_dir / "pyproject.toml", quiet=quiet)
    if poetry is None or poetry == {}:
        return None
    lock = _read_poetry_lock(project_dir) if include_locked_dependencies else None
    if not read_fields:
        return lock
    try:
        metadata = extract_poetry_metadata(
            data, project_dir, quiet=quiet, lists_read=lists_read
        )
    except InternalError:
        raise  # a bug, not a gap-fill failure (an InternalError is a ValueError)
    except ValueError as exc:
        # Not quiet-gated: reachable only with include_locked_dependencies,
        # which resolve_project_with_lockfile()'s peek never passes, so
        # this is the warning's one emission, never a repeat. The
        # skipped gap-fill and the applied poetry.lock are the entry's
        # `did`. A non-table [tool.poetry] was said by extract itself; a
        # missing name the project is refused for is said by that error.
        if (
            lock is not None
            and lock.locked_dependencies_origin is not None
            and is_table(poetry)
            and not (
                code_of(exc) == PROJECT_NAME_MISSING.code
                and _refused_after(data, project_dir)
            )
        ):
            say_poetry_unread(project_dir, exc)
        return lock
    if lock is not None:
        metadata.prior_lock_read = lock.prior_lock_read
        if lock.locked_dependencies_origin is not None:
            metadata.locked_dependencies = lock.locked_dependencies
            metadata.record_lock_origin(lock.locked_dependencies_origin)
            metadata.locked_dependency_hashes = lock.locked_dependency_hashes
    return metadata


def _read_poetry_lock(project_dir: Path) -> ProjectMetadata | None:
    """What *project_dir*'s ``poetry.lock`` gives, as metadata with no name:
    its pins, their origin and hashes, or none of them for a lock that is
    unusable (said); either way ``prior_lock_read``, so that the cascade does
    not read it again. ``None`` with no ``poetry.lock``."""
    if not os.path.lexists(project_dir / POETRY_LOCK_SOURCE_NAME):
        return None
    said: Said = set()
    with unsupported_entries() as skipped, several_versions_entries() as several:
        locked_dependencies = extract_poetry_lock_dependencies(project_dir, said)
    metadata = ProjectMetadata(
        name="",
        prior_lock_read=PriorLockRead(POETRY_LOCK_SOURCE_NAME, frozenset(said)),
    )
    if locked_dependencies is not None:
        metadata.locked_dependencies = locked_dependencies
        metadata.record_lock_origin(
            LockOrigin(
                POETRY_LOCK_SOURCE_NAME,
                "resolved_lockfile",
                unsupported=unsupported_names(skipped),
                several_versions=several_versions_names(several),
            )
        )
        hashes = extract_poetry_lock_hashes(project_dir, locked_dependencies)
        metadata.locked_dependency_hashes = hashes or {}
    return metadata
