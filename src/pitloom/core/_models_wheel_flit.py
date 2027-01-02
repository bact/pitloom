# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Flit-core-backed wheel file discovery.

See also: :mod:`pitloom.core._models_wheel_dispatch` (dispatch facade),
:mod:`pitloom.core._models_wheel_types`,
:mod:`pitloom.core._models_wheel_poetry` (same delegate-to-the-real-
library pattern this module follows); :mod:`pitloom.extract.project.flit`
(the sibling metadata-side module, sharing the same
``flit_core.config.read_flit_config`` + ``flit_core.common.Module``
lookup).
"""

from __future__ import annotations

import logging
import os
from functools import partial
from pathlib import Path
from typing import cast

from pitloom.core._models_wheel_guard import discovery_deadline
from pitloom.core._models_wheel_types import (
    IncludedFile,
    to_posix_distribution_path,
    warn_discovery_failed,
)
from pitloom.core._project_code import ProjectCode
from pitloom.core.internal_error import reraise_internal
from pitloom.messages.file_discovery import FLIT_EXTERNAL_DATA_LINE, warn_discovery

log = logging.getLogger(__name__)


def _flit_files(project_dir: Path) -> list[IncludedFile]:
    """The files flit-core lists for *project_dir* (see :func:`discover`)."""
    # pylint: disable-next=import-outside-toplevel,cyclic-import
    from flit_core.common import (
        Module,
        get_docstring_and_version_via_ast,
        normalize_dist_name,
        walk_data_dir,
    )

    # pylint: disable-next=import-outside-toplevel
    from flit_core.config import read_flit_config

    # Imported here: pitloom.extract imports this package's modules.
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.project._listed_file import version_files_inside

    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.python_parse import with_room_to_parse_files

    loaded_cfg = read_flit_config(project_dir / "pyproject.toml")
    # flit-core's LoadedConfig starts with module = None; read_flit_config
    # always sets it.
    module_name = cast("str", loaded_cfg.module)
    module = Module(module_name, project_dir)

    files = [
        IncludedFile(
            path=full_path,
            distribution_path=to_posix_distribution_path(
                os.path.relpath(full_path, str(module.source_dir))
            ),
        )
        for full_path in module.iter_files()
    ]

    if loaded_cfg.data_directory is not None:
        name = loaded_cfg.metadata.get("name") or module_name
        version = loaded_cfg.metadata.get("version")
        if version is None and version_files_inside(module.version_files, project_dir):
            # Dynamic version: AST-only resolution, same as
            # pitloom.extract.project.flit's own approach -- never falls
            # back to importing the module the way flit-core's own
            # get_info_from_module()/make_metadata() would.
            _, version = with_room_to_parse_files(
                partial(get_docstring_and_version_via_ast, module),
                module.version_files,
            )

        if version is None:
            warn_discovery(log, FLIT_EXTERNAL_DATA_LINE, dir=project_dir)
        else:
            dist_name = normalize_dist_name(name, version)
            for full_path in walk_data_dir(loaded_cfg.data_directory):
                rel_path = os.path.relpath(full_path, loaded_cfg.data_directory)
                files.append(
                    IncludedFile(
                        path=full_path,
                        distribution_path=to_posix_distribution_path(
                            f"{dist_name}.data/data/{rel_path}"
                        ),
                    )
                )

    return files


def discover(
    project_dir: Path,
    *,
    # pylint: disable-next=unused-argument
    pyproject_data: dict[str, object] | None = None,
    # pylint: disable-next=unused-argument
    build_dir: Path | None = None,
    # pylint: disable-next=unused-argument
    code: ProjectCode = ProjectCode.LEFT_OUT,
) -> list[IncludedFile] | None:
    """Discover a wheel's file set using flit-core's own module resolution.

    Mirrors ``flit_core.wheel.WheelBuilder.copy_module()``/
    ``add_data_directory()`` exactly: the target module's files (via
    ``Module.iter_files()``, relative to ``module.source_dir`` -- so a
    ``src/``-layout project's distribution paths already have the
    ``src/`` prefix stripped, matching a real Flit wheel) plus any
    ``[tool.flit.external-data]`` directory contents (mapped to
    ``<dist>.data/data/...``, the same scheme path a real wheel uses).
    Purely declarative -- flit-core has no build script/hook system to
    execute, unlike setuptools' ``setup.py``.

    Computing the ``<dist>.data/`` prefix needs the project's
    name/version, but never via flit-core's ``make_metadata()``: for a
    project with ``dynamic = ["version"]`` whose ``__version__`` isn't a
    literal assignment (e.g. computed by a function call), flit-core's
    own ``get_info_from_module()`` falls back to *importing* (executing)
    the target module -- exactly the code-execution risk this static
    rescan must never take (see :mod:`pitloom.extract.project.setuptools`'s
    same stance on ``setup.py``). Reads ``loaded_cfg.metadata`` (the
    statically-declared ``[project]`` fields) first; if ``version`` is
    dynamic, tries an AST-only scan
    (``flit_core.common.get_docstring_and_version_via_ast``, no import)
    before giving up and excluding the external-data files with a
    ``WARNING:`` rather than risk executing project code.

    Returns ``None`` on any discovery failure (e.g. not a Flit project,
    malformed config, module not found) -- the caller falls back
    accordingly.

    *pyproject_data* is accepted, not used, for the same reason
    :mod:`pitloom.core._models_wheel_poetry` ignores it: flit-core's own
    ``read_flit_config()`` is the only public entry point and always
    re-reads ``pyproject.toml`` itself.
    """
    try:
        with discovery_deadline(project_dir):
            return _flit_files(project_dir)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        warn_discovery_failed(log, "Flit", project_dir, exc)
        return None
