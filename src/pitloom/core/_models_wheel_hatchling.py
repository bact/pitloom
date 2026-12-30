# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Hatchling-backed wheel file discovery.

See also: :mod:`pitloom.core._models_wheel_dispatch` (dispatch facade),
:mod:`pitloom.core._models_wheel_types`, :mod:`pitloom.core._models_wheel_clone`
(what is left out).
"""

from __future__ import annotations

import logging
import os
from contextlib import nullcontext
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pitloom.core._models_wheel_clone import (
    clone_root,
    left_out,
    warn_build_code_ignored,
    warn_entries_left_out,
)
from pitloom.core._models_wheel_guard import (
    discovery_deadline,
    exits_fail,
    off_import_path,
    relative_import_path,
)
from pitloom.core._models_wheel_lock import _DISCOVERY_LOCK
from pitloom.core._models_wheel_types import (
    IncludedFile,
    failures_unsaid,
    to_posix_distribution_path,
    warn_discovery_failed,
)
from pitloom.core._models_wheel_unlistable import note_refused
from pitloom.core._project_code import ProjectCode
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.internal_error import reraise_internal
from pitloom.core.unseen_payload import collected_payload

if TYPE_CHECKING:
    from hatchling.builders.config import BuilderConfig
    from hatchling.builders.wheel import WheelBuilder

log = logging.getLogger(__name__)


def _setting(
    hatch: dict[str, Any], pyproject_hatch: object, table: str, name: str
) -> tuple[str, str]:
    """The file that declares *name*, a setting of *table* of the merged
    *hatch* settings, and its name there."""
    if isinstance(pyproject_hatch, dict) and pyproject_hatch.get(table) is hatch[table]:
        return "pyproject.toml", f"tool.hatch.{name}"
    return "hatch.toml", name


def _without_hooks(
    hatch: dict[str, Any],
    pyproject_hatch: object,
    project_dir: Path,
    code: ProjectCode,
) -> dict[str, Any]:
    """*hatch* (the merged ``[tool.hatch]`` and ``hatch.toml`` settings)
    without the metadata hooks, which choose no file of the wheel: the
    ``custom`` one is the project's own code (``hatch_build.py``, a ``path``),
    an installed plugin's may run what the project's settings name (a template,
    a command that gives the version), and with any, Hatchling reads the
    version first, which the ``code`` source does by running a file of the
    project. One ``WARNING:`` (*code*) names the file that declares them: all
    in a clone, else the ``custom`` one."""
    metadata = hatch.get("metadata")
    hooks = metadata.get("hooks") if isinstance(metadata, dict) else None
    if not (isinstance(metadata, dict) and isinstance(hooks, dict) and hooks):
        return hatch
    named = "metadata.hooks" if in_remote_clone() else "metadata.hooks.custom"
    if in_remote_clone() or "custom" in hooks:
        file, name = _setting(hatch, pyproject_hatch, "metadata", named)
        warn_build_code_ignored(project_dir, file, [name], code)
    return {**hatch, "metadata": {**metadata, "hooks": {}}}


def _force_include_kept(
    table: dict[str, Any], project_dir: Path, left: list[str]
) -> dict[str, Any]:
    """*table*'s ``force-include`` without the sources out of the clone
    (expanded as Hatchling expands them), each added to *left* as written,
    so no directory of the host is walked."""
    entries = table.get("force-include")
    if not isinstance(entries, dict):
        return table
    root = clone_root(project_dir)
    kept: dict[str, object] = {}
    for source, target in entries.items():
        expanded = os.path.expanduser(os.path.normpath(str(source)))
        if left_out(os.path.join(project_dir, expanded), root):
            left.append(str(source))
        else:
            kept[source] = target
    return {**table, "force-include": kept}


def _confine(builder: WheelBuilder, project_dir: Path, code: ProjectCode) -> None:
    """Have *builder* run none of the project's code and, in a clone, walk
    none of the host's directories: its metadata hooks and the
    ``force-include`` sources out of the clone are left out of its
    settings before anything reads them."""
    metadata = builder.metadata
    tool = metadata.config.get("tool")
    hatch_table = tool.get("hatch") if isinstance(tool, dict) else None
    hatch = _without_hooks(dict(metadata.hatch.config), hatch_table, project_dir, code)
    declared = hatch.get("build")
    left: list[str] = []
    ignored: list[str] = []
    if in_remote_clone() and isinstance(declared, dict):
        build = _force_include_kept(declared, project_dir, left)
        targets = build.get("targets")
        if isinstance(targets, dict) and isinstance(targets.get("wheel"), dict):
            if "force-include" in targets["wheel"]:  # Hatchling reads this one only
                left, ignored = [], left
            wheel = _force_include_kept(targets["wheel"], project_dir, left)
            build = {**build, "targets": {**targets, "wheel": wheel}}
        hatch["build"] = build
    warn_entries_left_out(project_dir, [*left, *ignored], left)
    metadata.hatch.config = hatch


def _excludes(config: BuilderConfig, directory: str) -> bool:
    """Whether *config* is known to leave out every file under *directory*
    (relative to the project): an exclusion covers it, and nothing can put a
    file of it back (a ``!`` pattern, ``artifacts``, ``force-include``).
    Settings that do not read, or that ship no package, tell nothing."""
    try:
        spec = config.exclude_spec
        added = (
            config.force_include or config.artifact_spec or config.build_artifact_spec
        )
    except (TypeError, ValueError) as exc:
        reraise_internal(exc)
        return False
    if spec is None or added:
        return False
    if any(pattern.include is False for pattern in spec.patterns):
        return False
    return bool(spec.match_file(f"{directory}/any/file"))


def _default_paths(builder: WheelBuilder) -> list[str]:
    """The files of the project's name Hatchling looks for when no setting
    names a package to ship, absolute; none for a project with no usable
    name, which the listing that comes next says."""
    try:
        core = builder.metadata.core
        given = (core.raw_name, core.name)
    except (TypeError, ValueError) as exc:
        reraise_internal(exc)
        return []
    names = dict.fromkeys(map(builder.normalize_file_name_component, given))
    return [
        os.path.join(builder.root, *above, name, "__init__.py")
        for name in names
        for above in ((), ("src",))
    ]


def _note_refused_paths(builder: WheelBuilder, project_dir: Path) -> None:
    """Have the directory said that hides a path *builder* looks for, which
    Hatchling skips, or says it does not find
    (:func:`~pitloom.core._models_wheel_unlistable.note_refused`).

    Raises:
        OSError: The system refuses a ``force-include`` source, or, when
            Hatchling finds no package to ship, a place it looks for one:
            that is why, not what Hatchling says.
    """
    try:
        listed = (*builder.config.only_include,)
        forced = (*builder.config.force_include,)
    except (TypeError, ValueError) as exc:
        reraise_internal(exc)
        listed, forced = (), (*_default_paths(builder),)
    note_refused(listed, project_dir)
    refused = note_refused(forced, project_dir)
    if refused is not None:
        raise refused
    # Else the listing that comes next raises what the settings did.


def discover(
    project_dir: Path,
    *,
    # pylint: disable-next=unused-argument
    pyproject_data: dict[str, object] | None = None,
    code: ProjectCode = ProjectCode.LEFT_OUT,
) -> list[IncludedFile] | None:
    """Discover a wheel's file set using Hatchling's own ``WheelBuilder``.

    Uses :class:`~hatchling.builders.wheel.WheelBuilder` to walk
    ``recurse_included_files()`` -- respecting every include/exclude
    rule, ``force-include`` entry, and ``packages`` configuration from
    ``[tool.hatch.build...]`` in ``pyproject.toml``. This is a distinct
    method from ``WheelBuilder.build()`` and never runs custom Hatchling
    build hooks (``[tool.hatch.build.hooks.*]``'s ``initialize``/
    ``finalize``), so this stays a static-config read, not a build. A
    metadata hook does run (the project's name is read through it) if the
    project's *code* runs; else each is left out, as is a ``force-include``
    source out of a Git URL's clone (:func:`_confine`). Then no hook is
    looked for in the working directory either.

    Returns ``None`` on any discovery failure (e.g. not a Hatchling
    project, malformed config) -- the caller falls back accordingly.

    *pyproject_data* is accepted, not used, purely so this matches
    :class:`~pitloom.core._models_wheel_types.BackendDiscoverer`'s shared
    call signature -- ``WheelBuilder`` reads ``pyproject.toml`` itself.
    """
    # pylint: disable-next=import-outside-toplevel,cyclic-import
    from hatchling.builders.wheel import WheelBuilder

    try:
        on_path = code.runs or not relative_import_path()
        with (
            nullcontext() if on_path else off_import_path(project_dir),
            nullcontext() if code is ProjectCode.RUN_IN_BUILD else exits_fail(),
            discovery_deadline(project_dir),
        ):
            builder = WheelBuilder(str(project_dir))
            if not code.runs:
                _confine(builder, project_dir, code)
            unseen = collected_payload()
            if unseen is not None:
                unseen.excludes = partial(_excludes, builder.config)
            _note_refused_paths(builder, project_dir)
            return [
                IncludedFile(
                    path=included_file.path,
                    distribution_path=to_posix_distribution_path(
                        included_file.distribution_path
                    ),
                )
                for included_file in builder.recurse_included_files()
            ]
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        warn_discovery_failed(log, "Hatchling", project_dir, exc)
        return None


def discover_in_turn(project_dir: Path, code: ProjectCode) -> list[IncludedFile]:
    """The files Hatchling lists; without the project's *code* when it
    failed, but in a build. Hatchling's ``discover()`` never touches the
    working directory (*project_dir* is absolute: see ``get_wheel_files``),
    so concurrent calls are only kept out of a writer's chdir window, unless
    it must take entries off the import path (looked for under the lock: a
    writer does)."""
    files: list[IncludedFile] | None = None
    with _DISCOVERY_LOCK.read():
        shared = code.runs or not relative_import_path()
        if shared:
            files = discover(project_dir, code=code)
    if not shared:
        with _DISCOVERY_LOCK.write():
            files = discover(project_dir, code=code)
    if files is None and code is ProjectCode.RUN:
        with failures_unsaid():
            return discover_in_turn(project_dir, ProjectCode.FAILED)
    return files or []
