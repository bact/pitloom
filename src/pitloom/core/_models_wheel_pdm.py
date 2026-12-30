# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""PDM-backend-backed wheel file discovery.

See also: :mod:`pitloom.core._models_wheel_dispatch` (dispatch facade --
this backend is registered with ``needs_write_lock=True``, see
:class:`~pitloom.core._models_wheel_dispatch._RegisteredBackend`),
:mod:`pitloom.core._models_wheel_types`,
:mod:`pitloom.core._models_wheel_setuptools` (the other "writer"
backend, same ``discovery_chdir`` contract); :mod:`pitloom.extract.project.pdm` (the
sibling metadata-side module, sharing this ``Builder``/``Context``
construction pattern and its custom-build-hook caveat, documented there),
:mod:`pitloom.core._models_wheel_clone` (what is left out).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from importlib.metadata import entry_points
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pitloom.core._models_wheel_clone import warn_build_code_ignored
from pitloom.core._models_wheel_guard import (
    discovery_chdir,
    discovery_deadline,
    off_import_path,
)
from pitloom.core._models_wheel_types import (
    IncludedFile,
    to_posix_distribution_path,
    warn_discovery_failed,
)
from pitloom.core._project_code import ProjectCode
from pitloom.core.internal_error import reraise_internal
from pitloom.core.temp_dirs import temp_dir
from pitloom.messages import PDM_FRAME
from pitloom.messages.file_discovery import PLUGIN_NOT_RUN_LINE, warn_discovery

if TYPE_CHECKING:
    from pdm.backend.hooks import BuildHookInterface
    from pdm.backend.wheel import WheelBuilder

log = logging.getLogger(__name__)


def _local_hook(build: Any) -> str:
    """What names the project's own build hook: the ``custom-hook`` of its
    *build* settings, or the file pdm-backend looks for without it."""
    named = "custom-hook" in build
    return "tool.pdm.build.custom-hook" if named else "pdm_build.py"


def wheel_builder(
    project_dir: Path, *, code: ProjectCode = ProjectCode.LEFT_OUT
) -> WheelBuilder:
    """pdm-backend's ``WheelBuilder`` for *project_dir*; unless the
    project's *code* runs, one that loads none of the project's own build hooks: the
    local hook (``pdm_build.py`` or ``custom-hook``), imported when the
    builder is made, and ``run-setuptools``, which runs ``setup.py`` when
    the files are listed. Nor has it those of installed plugins, which are
    given the project's settings and may run what these name."""
    # pylint: disable-next=import-outside-toplevel
    from pdm.backend.hooks.setuptools import SetuptoolsBuildHook

    # pylint: disable-next=import-outside-toplevel
    from pdm.backend.wheel import WheelBuilder

    if code.runs:
        return WheelBuilder(project_dir)

    class _ConfinedWheelBuilder(WheelBuilder):
        """Loads the hooks :func:`wheel_builder` keeps."""

        def get_hooks(self) -> Iterable[BuildHookInterface]:
            build = self.config.build_config
            ignored = [
                setting
                for setting, named in (
                    (_local_hook(build), build.custom_hook is not None),
                    ("tool.pdm.build.run-setuptools", build.run_setuptools),
                )
                if named
            ]
            warn_build_code_ignored(project_dir, "pyproject.toml", ignored, code)
            yield from (h for h in self.hooks if not isinstance(h, SetuptoolsBuildHook))

    return _ConfinedWheelBuilder(project_dir)


def discover(
    project_dir: Path,
    *,
    # pylint: disable-next=unused-argument
    pyproject_data: dict[str, object] | None = None,
    build_dir: Path | None = None,
    code: ProjectCode = ProjectCode.LEFT_OUT,
) -> list[IncludedFile] | None:
    """Discover a wheel's file set using pdm-backend's own ``WheelBuilder``.

    Uses :class:`~pdm.backend.wheel.WheelBuilder` (not the plain
    ``Builder`` base) so a ``src/``-layout project's ``package-dir``
    config is normalised away the same way a real PDM wheel would --
    ``WheelBuilder._collect_files()`` overrides the base class
    specifically to strip that prefix, which the base class alone does
    not do (see the ``physical_path``/``distribution_path`` split every
    backend's discovery module must get right).

    Deliberately calls the base ``Builder.get_files()`` (via an unbound
    call, so ``self._collect_files()`` still resolves to
    ``WheelBuilder``'s override) plus ``_get_wheel_data()`` directly,
    **not** ``WheelBuilder.get_files()`` itself: the latter also calls
    ``_get_metadata_files()``, which unconditionally *writes*
    ``METADATA``/``WHEEL``/``RECORD``/license files to
    ``context.build_dir`` on disk (via ``context.ensure_build_dir()``) --
    a real build-time side effect this static rescan must never trigger.
    Metadata files are excluded from every other backend's discoverer
    too, so skipping that call changes nothing about the returned file
    set, only avoids writing to disk to get it.

    Never calls ``Builder.build()``/``build_context()`` either (the
    latter also ``mkdir()``s a destination directory) -- constructs a
    :class:`~pdm.backend.hooks.base.Context` directly, pointed at
    *project_dir* itself (already on disk, never written to by anything
    called here) instead of a build output directory.

    Never calls ``builder.initialize(context)`` either: that runs
    ``DynamicVersionBuildHook.pdm_build_initialize()``, which -- for a
    project declaring ``[tool.pdm.version] source = "scm"`` together
    with a ``write_to`` option -- writes the resolved version string to
    a real file under ``context.build_dir`` (``.pdm-build/<write_to>``)
    as a side effect of resolving the version, the same kind of
    build-time write ``_get_metadata_files()`` was already excluded
    for above. File discovery never needs the resolved version at all
    (``_collect_files()``/``_get_wheel_data()`` don't read
    ``metadata["version"]``), so skipping ``initialize()`` changes
    nothing about the returned file set either -- only avoids the write.

    ``context.build_dir`` is *build_dir*, an empty directory Pitloom made
    (the dispatch's, removed once the SBOM is written), never *project_dir*
    / ``.pdm-build``: the base ``Builder``'s ``get_files()`` globs
    ``build_dir`` for extra files via ``_collect_build_files()``, so the
    project's own ``.pdm-build/`` would leak *stale* content of a real
    ``pdm build`` the user ran earlier into the returned file list. A build
    hook that writes there (``run-setuptools``, a custom hook, a plugin)
    adds files the returned list names inside *build_dir*. Without
    *build_dir* (a direct call), a directory of this call's own is used
    and removed before it returns, so such files are listed but gone.

    Returns ``None`` on any discovery failure (e.g. not a PDM project,
    malformed config) -- the caller falls back accordingly.

    The builder loads the project's own build hook (``pdm_build.py``),
    whose ``pdm_build_update_files`` runs here, and with ``run-setuptools``
    runs ``setup.py``: if its *code* runs (:func:`wheel_builder`). Else a
    ``WARNING:`` says that an installed plugin is not run.

    *pyproject_data* is accepted, not used, for the same reason
    :mod:`pitloom.core._models_wheel_poetry` ignores it: pdm-backend's
    own ``Config.from_pyproject()`` always re-reads ``pyproject.toml``
    itself, with no variant accepting a pre-parsed mapping.
    """
    # pylint: disable-next=import-outside-toplevel,cyclic-import
    from pdm.backend.base import Builder as PDMBuilder

    # pylint: disable-next=import-outside-toplevel
    from pdm.backend.hooks.base import Context

    try:
        if not code.runs:
            with off_import_path(project_dir):
                # None is loaded: importing or making one is running it.
                plugins = entry_points(group="pdm.build.hook")
            if plugins:
                warn_discovery(log, PLUGIN_NOT_RUN_LINE, dir=project_dir, backend="PDM")
        with (
            discovery_chdir(project_dir, code=code),
            discovery_deadline(project_dir),
        ):
            builder = wheel_builder(project_dir, code=code)
            with _build_dir_for(build_dir) as context_build_dir:
                context = Context(
                    build_dir=context_build_dir,
                    dist_dir=project_dir,
                    kwargs={},
                    builder=builder,
                )
                files = list(PDMBuilder.get_files(builder, context))
                # pylint: disable-next=protected-access
                files.extend(builder._get_wheel_data(context))
        return [
            IncludedFile(
                path=str(full_path),
                distribution_path=to_posix_distribution_path(rel_path),
            )
            for rel_path, full_path in files
        ]
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        warn_discovery_failed(log, "PDM", project_dir, exc)
        return None


@contextmanager
def _build_dir_for(build_dir: Path | None) -> Iterator[Path]:
    """*build_dir*, else a temporary directory of the call's own, removed
    on exit."""
    if build_dir is not None:
        yield build_dir
        return
    with temp_dir("pitloom-pdm-build-", frame=PDM_FRAME) as own:
        yield own
