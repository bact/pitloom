# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Entry points for resolving a project's metadata and Pitloom config.

:func:`read_project` reads a project directory (``pyproject.toml``, else
``setup.cfg``/``setup.py``) or an sdist archive (.tar.gz, .zip), so the CLI
and the library resolve project metadata the same way.
:func:`resolve_project_with_lockfile` also decides the lock/pin cascade from
a ``use_lockfile`` setting that may be unset.
"""

from __future__ import annotations

import dataclasses
import logging
from pathlib import Path

from pitloom.core._project_toml import load_project_toml
from pitloom.core.config import (
    PYPROJECT_SOURCE,
    PitloomConfig,
    pyproject_config_applies,
    select_project_config,
)
from pitloom.core.current_dir import current_dir
from pitloom.core.project import (
    ProjectMetadata,
    is_sdist_archive,
    merge_project_metadata,
)
from pitloom.core.quote_source import quote_source
from pitloom.extract._core_metadata import folder_metadata_source
from pitloom.extract._license import apply_in_package_license_files
from pitloom.extract._license_detect import read_license_sources
from pitloom.extract.lock import apply_locked_dependencies
from pitloom.extract.project._installed_copies import (
    InstalledCopy,
    record_copies_left_out,
)
from pitloom.extract.project._installed_reconcile import reconcile_installed_metadata
from pitloom.extract.project._readable import refuse_unreadable_project
from pitloom.extract.project.installed import (
    _discover_candidate,
    parse_marker_file,
)
from pitloom.extract.project.pyproject import read_pyproject
from pitloom.extract.project.sdist import read_sdist
from pitloom.extract.project.setuptools import read_setuptools
from pitloom.messages import CodedFileNotFoundError, CodedValueError, emit
from pitloom.messages.metadata import (
    METADATA_INVALID,
    METADATA_USE,
    PROJECT_NAME_MISSING,
    PROJECT_NO_NAME_LINE,
    PYPROJECT_NAME_LINE,
)
from pitloom.messages.targets import (
    PROJECT_NOT_FOUND,
    PROJECT_NOT_FOUND_LINE,
    input_exists,
    input_not_found,
)

log = logging.getLogger(__name__)


def _say_fallback(pyproject_path: Path, has_project: bool) -> None:
    """Say why *pyproject_path* gave no metadata and setup.cfg/setup.py are
    read instead. A ``[project]`` table (*has_project*) with no usable name
    is a refusal of PEP 621, a ``WARNING:``; none at all (a legacy layout
    declaring only ``[build-system]``) is the normal case for a setuptools
    project: absent data, said at ``DEBUG`` only."""
    if has_project:
        emit(
            log,
            METADATA_INVALID,
            logging.WARNING,
            line=PROJECT_NO_NAME_LINE,
            file=pyproject_path,
        )
    else:
        log.debug(
            "%s has no [project] table and no [tool.poetry] fallback; "
            "reading setup.cfg/setup.py instead",
            quote_source(pyproject_path),
        )


# pylint: disable-next=too-many-arguments
def _fallback_to_setuptools(
    project_path: Path,
    metadata: ProjectMetadata,
    pitloom_config: PitloomConfig,
    setup_cfg: Path,
    setup_py: Path,
    pyproject_path: Path,
    *,
    quiet: bool,
    read_config: bool,
) -> tuple[ProjectMetadata, PitloomConfig, Path]:
    """``pyproject.toml`` exists but resolved no usable metadata -- no
    ``[project]`` table (e.g. a custom/legacy build backend declaring only
    ``[build-system]``) and no ``[tool.poetry]`` fallback either -- while
    ``setup.cfg``/``setup.py`` hold the project's real metadata. Prefer
    that over the otherwise nameless/versionless stub ``read_pyproject()``
    returns; the same shape ``_models_wheel.py``'s file-discovery dispatch
    already treats as "no static pyproject.toml config" (see
    ``has_resolvable_pyproject_config()``).
    """
    data = load_project_toml(pyproject_path, kind="pyproject.toml", use=METADATA_USE)
    if not quiet:
        _say_fallback(pyproject_path, "project" in data)
    # read_pyproject() may already have resolved locked_dependencies from
    # poetry.lock (the unparseable-[tool.poetry] path that leads here).
    # merge_project_metadata() carries that result over to the setuptools
    # metadata (``name`` stays read_setuptools()'s) so a lower-priority
    # lock/pin format cannot win the cascade in poetry.lock's place.
    pre_setuptools_metadata = metadata
    # Decide first: setup.cfg's [tool:pitloom] is parsed only when it is the
    # one that applies, as for an sdist -- an unused one cannot fail the run.
    pyproject_applies = read_config and pyproject_config_applies(data)
    metadata, setuptools_pitloom_config = read_setuptools(
        project_path, quiet=quiet, read_config=read_config and not pyproject_applies
    )
    metadata = merge_project_metadata(
        primary=metadata, secondary=pre_setuptools_metadata
    )
    # pyproject.toml's [tool.pitloom] still applies when declared, though
    # metadata came from setup.cfg/setup.py; else setup.cfg's [tool:pitloom].
    # The rule an sdist archive shares. Without read_config both are
    # placeholders for a config the caller replaces.
    pitloom_config, source = select_project_config(
        pitloom_config, pyproject_applies, lambda: setuptools_pitloom_config
    )
    if source == PYPROJECT_SOURCE:
        return metadata, pitloom_config, pyproject_path
    return metadata, pitloom_config, setup_cfg if setup_cfg.exists() else setup_py


def _require_project_name(
    pyproject_path: Path, metadata: ProjectMetadata, *, required: bool
) -> None:
    """Refuse a ``[project]`` table with no name (*metadata* has none), called
    only when no setup.cfg or setup.py can name the project: PEP 621 requires
    ``name``, and an empty-named package would drop the table's version and
    dependencies. Not *required* (a config-only read), nothing is checked.

    A file with no ``[project]`` table (``[build-system]`` only) is left to
    the caller: it names nothing, but is no PEP 621 error.

    Raises:
        pitloom.messages.CodedValueError: ``project-name-missing``.
    """
    if not required or metadata.name:
        return
    data = load_project_toml(pyproject_path, kind="pyproject.toml", use=METADATA_USE)
    if "project" in data:
        raise CodedValueError(
            PROJECT_NAME_MISSING, line=PYPROJECT_NAME_LINE, file=pyproject_path
        )


# pylint: disable-next=too-many-arguments
def read_project(
    project_path: Path,
    *,
    include_locked_dependencies: bool = True,
    include_installed_metadata: bool = True,
    include_license_files: bool = True,
    quiet: bool = False,
    read_config: bool = True,
    require_name: bool = True,
    allow_build: bool | None = None,
    version_used: bool = True,
) -> tuple[ProjectMetadata, PitloomConfig, Path | None]:
    """Resolve project metadata and Pitloom config from *project_path*.

    If *project_path* is a source distribution archive (.tar.gz, .zip),
    extracts metadata from its internal PKG-INFO or pyproject.toml, and the
    config from its root ``pyproject.toml``/``setup.cfg``, as for the
    unpacked directory (see :func:`pitloom.extract.project.sdist.read_sdist`).
    Otherwise, treats *project_path* as a directory and tries
    ``pyproject.toml`` first, then ``setup.cfg``/``setup.py``.

    For a directory (not an sdist), the resolved dependencies of a sibling
    lock/pin file are overlaid onto the result by
    :func:`pitloom.extract.lock.cascade.apply_locked_dependencies`, whichever
    metadata source won: some lock formats (``Pipfile.lock``, pinned
    ``requirements.txt``) pair with a bare ``setup.py``.

    Args:
        project_path: Project root directory or sdist archive path.
        include_locked_dependencies: Whether to read any lock/pin file's
            resolved dependencies at all, ``poetry.lock`` included (default
            ``True``). Pass ``False`` from a build-stage caller (source-stage
            lock data must not reach a build-stage SBOM) or one that discards
            the metadata (``embed-wheel``, a config-only read). It gates both
            :func:`~pitloom.extract.project.pyproject.read_pyproject`'s
            ``poetry.lock`` read and the cascade for every other format.
        include_installed_metadata: Whether to search *project_path* for an
            in-tree ``.egg-info``/``.dist-info`` (see
            :mod:`pitloom.extract.project.installed`) and reconcile it into
            the result (default ``True``). Independent of
            *include_locked_dependencies*; pass ``False`` from a caller that
            discards the metadata, to skip the filesystem search.
        include_license_files: Whether to read the project's own licence
            files and copyright notices once every metadata source is
            settled (default ``True``;
            :func:`~pitloom.extract._license.apply_in_package_license_files`).
            Pass ``False`` from a caller that discards the licence, so no
            line speaks of a licence the output does not use.
        quiet: Suppress this read's own ``WARNING:`` lines (default
            ``False``). For a caller whose result is discarded or whose
            warnings another read of the same *project_path* emits (a
            config peek, a registry peek) -- never for the one read whose
            metadata is used.
        read_config: Whether to parse the project's own ``[tool.pitloom]``
            (default ``True``). Pass ``False`` when an explicit config
            replaces it: the defaults are returned instead, so a fault in
            the replaced config cannot fail the read.
        require_name: Whether a ``pyproject.toml`` ``[project]`` table with
            no name (and no setup.cfg or setup.py to name the project)
            raises ``project-name-missing`` (default ``True``). Pass
            ``False`` only from a config-only read that discards the
            metadata (an ID registry or ``url-credentials`` peek): the
            name gates the SBOM, not the ``[tool.pitloom]`` config.
        allow_build: Whether the user allowed a build of the project
            (``--allow-build``, ``BuildOptions.allow``): a PDM version that
            runs code of the project (a ``version_format``, a filter in the
            repository's Git settings), or a regular expression of the
            project's own (``pattern``, ``tag_regex``, a Mercurial
            ``tag_filter``), is then resolved, never of a Git URL's
            clone. ``None`` (default): not, by a caller with no option for it.
        version_used: ``False`` for a caller that takes no version from this
            read (``embed-wheel``: it is the wheel's): PDM is not asked for a
            dynamic one, and no line tells of it.

    Returns:
        A 3-tuple of:

        * :class:`~pitloom.core.project.ProjectMetadata` -- resolved project
          metadata.
        * :class:`~pitloom.core.config.PitloomConfig` -- resolved
          ``[tool.pitloom]`` settings.
        * The config file path used; for an sdist, ``<archive>/<member>``
          (e.g. ``x.tar.gz/pyproject.toml``), or ``None`` when the archive
          has no config member (or *read_config* is off).

    Raises:
        FileNotFoundError: If *project_path* does not exist, or no valid
            project config is found (a
            :class:`~pitloom.messages.CodedFileNotFoundError`,
            ``project-not-found``).
        pitloom.messages.CodedOSError: The system refuses *project_path*
            (``file-unreadable``, ``dir-unlistable``).
        ValueError: If config is malformed, or (with *require_name*) a
            ``[project]`` table has no name
            (:class:`~pitloom.messages.CodedValueError`,
            ``project-name-missing``).
    """
    if not input_exists(project_path):
        raise input_not_found("project path", project_path)
    refuse_unreadable_project(project_path)

    if is_sdist_archive(project_path):
        return _read_sdist_project(
            project_path,
            read_config=read_config,
            include_license_files=include_license_files,
        )

    setup_cfg = project_path / "setup.cfg"
    setup_py = project_path / "setup.py"

    config_path: Path | None
    pyproject_path = project_path / "pyproject.toml"
    if pyproject_path.exists():
        metadata, pitloom_config = read_pyproject(
            pyproject_path,
            include_locked_dependencies=include_locked_dependencies,
            quiet=quiet,
            read_config=read_config,
            allow_build=allow_build,
            version_used=version_used,
        )
        if not metadata.name and (setup_cfg.exists() or setup_py.exists()):
            metadata, pitloom_config, config_path = _fallback_to_setuptools(
                project_path,
                metadata,
                pitloom_config,
                setup_cfg,
                setup_py,
                pyproject_path,
                quiet=quiet,
                read_config=read_config,
            )
        else:
            _require_project_name(pyproject_path, metadata, required=require_name)
            config_path = pyproject_path
    elif setup_cfg.exists() or setup_py.exists():
        metadata, pitloom_config = read_setuptools(
            project_path, quiet=quiet, read_config=read_config
        )
        config_path = setup_cfg if setup_cfg.exists() else setup_py
    else:
        if not project_path.is_absolute():
            # A removed current directory still stats as "." but lists
            # nothing: say it is gone, not that it holds no project.
            current_dir()
        raise CodedFileNotFoundError(
            PROJECT_NOT_FOUND, line=PROJECT_NOT_FOUND_LINE, path=project_path
        )

    if include_locked_dependencies:
        apply_locked_dependencies(metadata, project_path)

    if include_installed_metadata and metadata.name:
        metadata = _apply_installed_metadata(metadata, project_path, quiet=quiet)
    if include_license_files:
        _apply_license_files(metadata, project_path)
    return metadata, pitloom_config, config_path


def _read_sdist_project(
    sdist_path: Path, *, read_config: bool, include_license_files: bool
) -> tuple[ProjectMetadata, PitloomConfig, Path | None]:
    """:func:`read_project`'s result for the sdist archive *sdist_path*."""
    contents = read_sdist(
        sdist_path,
        read_config=read_config,
        include_license_files=include_license_files,
    )
    contents.metadata.files = contents.files
    member = contents.config_member
    return (
        contents.metadata,
        contents.config,
        None if member is None else sdist_path / member,
    )


def _apply_license_files(metadata: ProjectMetadata, project_path: Path) -> None:
    """Read *project_path*'s own licence files and copyright notices into
    *metadata* once every metadata source is settled, as an sdist's reader
    does: a licence file never fills a placeholder another source states a
    licence over (:func:`~pitloom.extract._license.apply_in_package_license_files`)."""
    found = read_license_sources(project_path)
    apply_in_package_license_files(
        metadata, found.members, project=project_path, tried=found.tried
    )


def _apply_installed_metadata(
    metadata: ProjectMetadata, project_path: Path, *, quiet: bool
) -> ProjectMetadata:
    """Search *project_path* for an in-tree installed-metadata candidate
    (see :mod:`pitloom.extract.project.installed`) and reconcile it into
    *metadata*, if found. Returns *metadata* unchanged when nothing is
    found.

    Uses :func:`~pitloom.extract.project.installed._discover_candidate`, not
    the tuple-returning
    :func:`~pitloom.extract.project.installed.find_installed_metadata_candidate`,
    so the winning candidate's already-parsed :class:`email.message.Message`
    is reused rather than parsed again.
    """
    candidate = _discover_candidate(project_path, metadata.name, quiet=quiet)
    if candidate is None:
        return metadata
    source = folder_metadata_source(candidate.marker_path.name, candidate.label)
    installed = parse_marker_file(candidate.message, source, candidate.marker_path)
    merged = reconcile_installed_metadata(
        metadata, installed, project_path, quiet=quiet
    )
    passed_over = [
        InstalledCopy(one.marker_path.name, one.label, one.message)
        for one in candidate.passed_over
    ]
    record_copies_left_out(merged, installed, passed_over, project_path, quiet=quiet)
    return merged


def resolve_project_with_lockfile(
    project_path: Path,
    use_lockfile: bool | None,
    explicit_config: PitloomConfig | None = None,
    *,
    allow_build: bool | None = None,
) -> tuple[ProjectMetadata, PitloomConfig, Path | None]:
    """Resolve project metadata, deciding the lock/pin cascade from
    *use_lockfile* itself when given, else from *explicit_config*'s
    ``use-lockfile``, else from the project's own ``[tool.pitloom]
    use-lockfile``.

    *explicit_config* (``--config``, ``pitloom_config=``) replaces the
    project's own ``[tool.pitloom]``, which is then not parsed, and is
    returned as the config; the returned path is still the project's own.
    A *use_lockfile* that decided is the returned config's ``use_lockfile``.
    A given *use_lockfile* that has no effect (an sdist) is settled by the
    caller's inert-option check, not here. *allow_build* is
    :func:`read_project`'s.

    ``[tool.pitloom] use-lockfile`` is known only after a read, so with
    *use_lockfile* ``None`` this first reads with
    ``include_locked_dependencies=False`` (the "peek": no lock-file I/O) and
    reads again only when that config turns the cascade on. The second read
    is ``quiet=True``: the peek already logged the warnings of the same
    file, and each event gets one line. An sdist skips the peek, since
    :func:`read_project` ignores *include_locked_dependencies* for an
    archive. In the on-cascade directory case the project is parsed twice,
    and one with an in-tree ``.egg-info``/``.dist-info`` also searches it
    twice (see
    ``working-docs/implementation/lock-file-cascade-opt-out.md``).

    Shared by :func:`pitloom.assemble.generate_project_sbom`,
    :func:`pitloom.assemble.enrich_model` and
    ``pitloom.cli.options_resolve._resolve_project_generation_settings``.
    """
    # An explicit config replaces the project's own, which is then not
    # parsed: a fault in it cannot fail a run that does not use it.
    read_config = explicit_config is None
    if is_sdist_archive(project_path):
        return _with_config(
            read_project(project_path, read_config=read_config), explicit_config
        )

    if use_lockfile is None and explicit_config is not None:
        use_lockfile = explicit_config.use_lockfile
    if use_lockfile is not None:
        return _with_config(
            read_project(
                project_path,
                include_locked_dependencies=use_lockfile,
                read_config=read_config,
                allow_build=allow_build,
            ),
            explicit_config,
            use_lockfile,
        )

    # include_installed_metadata stays True on the peek: with
    # use-lockfile false, peeked_metadata is the returned metadata, so
    # disabling it would suppress installed-metadata reconciliation too
    # (see working-docs/implementation/installed-dist-info-source.md).
    peeked_metadata, peeked_config, peeked_path = read_project(
        project_path, include_locked_dependencies=False, allow_build=allow_build
    )
    if peeked_config.use_lockfile:
        return read_project(project_path, quiet=True, allow_build=allow_build)
    return peeked_metadata, peeked_config, peeked_path


def _with_config(
    resolved: tuple[ProjectMetadata, PitloomConfig, Path | None],
    explicit_config: PitloomConfig | None,
    use_lockfile: bool | None = None,
) -> tuple[ProjectMetadata, PitloomConfig, Path | None]:
    """*resolved* with its config replaced by *explicit_config*, if given,
    and the config's ``use_lockfile`` by *use_lockfile*, if given."""
    metadata, config, path = resolved
    if explicit_config is not None:
        config = explicit_config
    if use_lockfile is not None and use_lockfile != config.use_lockfile:
        config = dataclasses.replace(config, use_lockfile=use_lockfile)
    return metadata, config, path


__all__ = [
    "read_project",
    "resolve_project_with_lockfile",
]
