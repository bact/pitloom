# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where `loom id generate`/`import` write the registry: the target
resolution and the config hint.

See also: :mod:`pitloom.cli.id` (the commands).
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

from pitloom.core.config import (
    PitloomConfig,
    pyproject_config_applies,
    read_pitloom_config,
)
from pitloom.core.current_dir import absolute_path
from pitloom.core.given_path import GivenPath, TypedPath, keep_spelling
from pitloom.core.internal_error import reraise_internal
from pitloom.core.walk_rules import PROJECT_FILES
from pitloom.extract.project import read_project
from pitloom.extract.project.setuptools import read_pyproject_toml
from pitloom.extract.project.setuptools_cfg import setup_cfg_has_config
from pitloom.id_registry import DATASET_PACKAGE_TYPE
from pitloom.messages import CodedValueError, code_of, emit, say_summary
from pitloom.messages.id_registry import CONFIG_HINT_ADD, CONFIG_HINT_CHANGE
from pitloom.messages.metadata import PROJECT_NAME_MISSING
from pitloom.messages.options import (
    OPTION_MISSING,
    OPTION_NO_EFFECT,
    SETTINGS_UNREAD_LINE,
)
from pitloom.messages.targets import is_input_file
from pitloom.messages.url_credentials import say_mode_unread

log = logging.getLogger("pitloom.id_registry")

#: The config table name and its file. A ``setup.cfg`` project selects
#: ``[tool:pitloom]``; anything else (a ``pyproject.toml``, or no config
#: file yet) selects ``[tool.pitloom]``. Every hint
#: (:func:`_log_config_hint`, the "no registry declared" ERROR) builds from
#: these names instead of re-deriving the selection.
_SETUP_CFG_TABLE = "[tool:pitloom]"
_PYPROJECT_TABLE = "[tool.pitloom]"
_TABLE_CONFIG_FILE = {
    _SETUP_CFG_TABLE: "setup.cfg",
    _PYPROJECT_TABLE: "pyproject.toml",
}


class _ConfigSlot(NamedTuple):
    """Where :func:`_log_config_hint` points: the config table, and
    whether that table already sets an ``id-registry``."""

    table: str
    has_key: bool


def _read_project_config(project_dir: Path) -> tuple[PitloomConfig, str]:
    """The project's own ``[tool.pitloom]``/``[tool:pitloom]`` config, and
    which table it would live in -- resolved the same way
    :func:`pitloom.extract.project.read_project` selects between
    ``pyproject.toml``'s ``[tool.pitloom]`` and ``setup.cfg``'s
    ``[tool:pitloom]`` for every other Pitloom surface (see
    ``AGENTS.md``'s "Usage surfaces": a hand-rolled pyproject.toml-only
    read here would silently diverge from that selection).

    Returns the defaults and ``_PYPROJECT_TABLE`` when *project_dir* has no
    ``pyproject.toml``/``setup.cfg``/``setup.py`` at all -- nothing to
    read, not an error.
    """
    if not any(is_input_file(project_dir / name) for name in PROJECT_FILES):
        return PitloomConfig(), _PYPROJECT_TABLE
    _metadata, pitloom_config, config_path = read_project(
        project_dir,
        include_locked_dependencies=False,
        include_installed_metadata=False,
        include_license_files=False,
        quiet=True,
        version_used=False,
        require_name=False,
    )
    table = (
        _SETUP_CFG_TABLE
        if config_path is not None and config_path.name == "setup.cfg"
        else _PYPROJECT_TABLE
    )
    return pitloom_config, table


def _settings_after_failure(
    project_dir: Path, exc: ValueError | OSError
) -> PitloomConfig | None:
    """The settings of *project_dir*, a project whose read failed with *exc*,
    where they are known all the same: the defaults where no file has any, or,
    where all it lacks is a name, those of its ``pyproject.toml``. Else
    ``None``, also where only the ``setup.cfg`` of one with no name has some, as
    they need the name."""
    if not any(is_input_file(project_dir / n) for n in _TABLE_CONFIG_FILE.values()):
        return PitloomConfig()
    if code_of(exc) != PROJECT_NAME_MISSING.code:
        return None
    data = read_pyproject_toml(project_dir)
    if data is not None and pyproject_config_applies(data):
        return read_pitloom_config(project_dir / _TABLE_CONFIG_FILE[_PYPROJECT_TABLE])
    return None if setup_cfg_has_config(project_dir) else PitloomConfig()


def resolve_id_refuse(
    flag: bool | None, project_dir: Path, *, read_config: bool, best_effort: bool
) -> bool:
    """Whether `loom id` refuses a key or registry file entry that holds a
    credential: *flag* (``--refuse-url-credentials``), else, with
    *read_config* (no ``-o``, or an explicit ``--project-dir``), the
    project's own ``url-credentials`` (:func:`_read_project_config`, which
    it raises like unless *best_effort*), else the ``warn`` mode's
    ``False``. With ``-o`` and no ``--project-dir`` the working directory's
    config is not read, as for the registry's location; with ``-o`` and
    ``--project-dir`` (*best_effort*) a project whose config cannot be read
    does not fail the run, as :func:`_resolve_id_registry_target` reads its
    ``id-registry`` then: a ``WARNING:`` says the ``warn`` mode is used, but
    where :func:`_settings_after_failure` knows the settings."""
    if flag is True:
        return True
    if not read_config:
        return False
    try:
        return _read_project_config(project_dir)[0].credential_policy.refuse
    except (ValueError, OSError) as exc:
        reraise_internal(exc)
        if not best_effort:
            raise
        if (config := _settings_after_failure(project_dir, exc)) is not None:
            return config.credential_policy.refuse
        say_mode_unread(project_dir, exc)
        return False


def _project_configured_id_registry(project_dir: Path) -> tuple[str | None, str]:
    """The project's own configured ``id-registry`` and its table (see
    :func:`_read_project_config`, which it raises like)."""
    pitloom_config, table = _read_project_config(project_dir)
    return pitloom_config.id_registry, table


def resolve_dataset_hash_ceiling(
    flag: int | None, project_dir: Path, entity_types: Iterable[str]
) -> int:
    """The most bytes ``id generate -e`` reads to hash a dataset: *flag*
    (``--max-dataset-hash-bytes``), else the project's own
    ``max-dataset-hash-bytes``, else the default. The project is read only
    without a *flag* and when *entity_types* holds a dataset (an unreadable
    config then raises like :func:`_project_configured_id_registry`);
    otherwise nothing is hashed and the default stands in."""
    if flag is not None:
        return flag
    if DATASET_PACKAGE_TYPE not in entity_types:
        return PitloomConfig().max_dataset_hash_bytes
    return _read_project_config(project_dir)[0].max_dataset_hash_bytes


def _normalized_absolute(path: Path) -> Path:
    """*path* made absolute
    (:func:`~pitloom.core.current_dir.absolute_path`), then
    ``os.path.normpath()`` to collapse lexical ``..``/``.`` segments for
    display -- never ``.resolve()``,
    which would also follow a symlink (see the dangling-symlink note in
    :func:`_resolve_id_registry_target`)."""
    return Path(os.path.normpath(absolute_path(path)))


def _no_id_registry_declared_error(table: str) -> ValueError:
    """The ``ValueError`` `loom id generate`/`import` raise when
    neither a flag nor the project's own config declares a registry
    location -- no implicit default file is assumed (see docs/cli.md's
    "Pin ids across fragments"); ``option-missing``."""
    return CodedValueError(OPTION_MISSING, table=table)


def _configured_beside_flag(
    project_dir: Path, *, mode_read: bool
) -> tuple[str | None, str] | None:
    """:func:`_project_configured_id_registry` for a run whose flag names the
    registry, which a config that cannot be read must not fail: ``None`` for
    one, said in a ``WARNING:`` unless *mode_read*, but where
    :func:`_settings_after_failure` knows the settings."""
    try:
        return _project_configured_id_registry(project_dir)
    except (ValueError, OSError) as exc:
        reraise_internal(exc)
        if (config := _settings_after_failure(project_dir, exc)) is not None:
            return config.id_registry, _PYPROJECT_TABLE
        if not mode_read:
            emit(
                log,
                OPTION_NO_EFFECT,
                logging.WARNING,
                line=SETTINGS_UNREAD_LINE,
                dir=project_dir,
                failure=exc,
            )
        return None


def _resolve_id_registry_target(
    flag: Path | None, project_dir: Path, *, mode_read: bool
) -> tuple[Path, bool, _ConfigSlot | None]:
    """Resolve the registry path `loom id generate`/`import` writes to.

    Precedence: *flag* (``--id-registry``/``-o``; a relative *flag*
    resolves against the current directory, like every other command,
    whatever ``--project-dir`` is), else the project's own configured ``id-registry``
    (see :func:`_project_configured_id_registry`; relative to
    *project_dir*). Raises :func:`_no_id_registry_declared_error` when
    neither is declared -- there is no implicit default file.
    Returns ``(path, declared_by_config, slot)`` -- *declared_by_config* is
    ``True`` exactly when *path* is the project's own declared
    ``id-registry`` (whether that came from the config's own key or from a
    *flag* that happens to name the same file), i.e. exactly when a config
    hint (:func:`_log_config_hint`) is *not* worth printing afterwards;
    *slot* names the ``[tool.pitloom]``/``[tool:pitloom]`` table that hint
    should point at, and whether it already declares another registry; ``None``
    for one in a file that could not be read, which a ``WARNING:`` says, unless
    the run reads the credential mode from it too (*mode_read*) and says so
    (:func:`resolve_id_refuse`).
    """
    # .absolute() only, never .resolve(): resolving would follow a dangling
    # symlink at the final path component to its (nonexistent) target and
    # write through it there; the path stays the link's own, the one every
    # message names. normpath() after .absolute() collapses lexical ".."/"."
    # only (a `-o ../x`), never a symlink.
    if flag is not None:
        # The spelling typed rides along, for a message to name it.
        path = keep_spelling(_normalized_absolute(flag), flag)
        found = _configured_beside_flag(project_dir, mode_read=mode_read)
        if found is None:
            return path, False, None
        configured, table = found
        configured_path = (
            _normalized_absolute(project_dir / configured)
            if configured is not None
            else None
        )
        slot = _ConfigSlot(table, configured is not None)
        return path, path == configured_path, slot
    # No flag: the project's own config is read unconditionally, so a
    # broken/invalid config raises here and takes precedence over the
    # "nothing declared" error below.
    configured, table = _project_configured_id_registry(project_dir)
    if configured is not None:
        # Named as the configuration writes it.
        path = TypedPath(
            GivenPath(_normalized_absolute(project_dir / configured), configured)
        )
        # Declared by the config itself, so no hint is logged: the slot is unused.
        return path, True, _ConfigSlot(table, True)
    raise _no_id_registry_declared_error(table)


def _log_config_hint(
    registry_path: Path, project_dir: Path, slot: _ConfigSlot | None
) -> None:
    """Log the ``id-registry = ...`` config hint after a fresh save, when
    *registry_path* didn't already come from the project's own config; none
    without a *slot*, as the table may have the key or be in another file.

    When the table already declares another ``id-registry``, the hint says
    to change that key, never to add a second one (a duplicate TOML key
    fails to parse).

    ``pyproject.toml`` is TOML, where quotes are string syntax, so the
    value is formatted with :func:`json.dumps` (a valid TOML string
    literal). ``setup.cfg`` is INI: :func:`~pitloom.extract.project.
    setuptools_cfg._read_pitloom_config_from_cfg` reads a string
    ``[tool:pitloom]`` value with ``str.strip()`` only, never stripping
    quotes, so a quoted hint pasted verbatim would become part of the
    value itself -- the value is emitted unquoted here instead.
    """
    if slot is None:
        return
    try:
        rel = registry_path.relative_to(project_dir).as_posix()
    except ValueError as exc:
        reraise_internal(exc)
        rel = registry_path.as_posix()
    value = json.dumps(rel) if slot.table == _PYPROJECT_TABLE else rel
    if slot.has_key:
        say_summary(
            log,
            CONFIG_HINT_CHANGE,
            table=slot.table,
            file=_TABLE_CONFIG_FILE[slot.table],
            value=value,
        )
    else:
        say_summary(
            log,
            CONFIG_HINT_ADD,
            table=slot.table,
            file=_TABLE_CONFIG_FILE[slot.table],
            value=value,
        )
