# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the dispatch of a build backend's file discovery reads of its
``pyproject.toml``, and says of the fallback that follows a discoverer that
gave up.

See also: :mod:`pitloom.core._models_wheel_dispatch` (the caller).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Final

from pitloom.core._models_wheel_types import (
    has_resolvable_pyproject_config,
    has_uv_build_backend_overrides,
)
from pitloom.messages.file_discovery import (
    FAILED_HEURISTIC_LINE,
    FAILED_NO_PROJECT_LINE,
    INTROSPECTION_LINE,
    NO_STATIC_HEURISTIC_LINE,
    NO_STATIC_LINE,
    warn_discovery,
)

__all__ = [
    "DISCOVERER_NAMES",
    "declared_backend",
    "has_project_table",
    "skip_hatchling_fallback",
    "uv_overrides_unseen",
]

log = logging.getLogger(__name__)

#: The display name of each registered backend's discoverer, by backend key.
DISCOVERER_NAMES: Final = {
    "setuptools": "Setuptools",
    "poetry": "Poetry",
    "flit": "Flit",
    "pdm": "PDM",
}


def has_project_table(pyproject_data: dict[str, object] | None) -> bool:
    """Whether *pyproject_data* declares a ``[project]`` table.

    :func:`skip_hatchling_fallback` and the caller for a backend with no static module
    both use it to decide whether Hatchling's ``WheelBuilder``, which requires
    a ``[project]`` table, is worth attempting.
    """
    return pyproject_data is not None and "project" in pyproject_data


def skip_hatchling_fallback(
    backend: str,
    pyproject_data: dict[str, object] | None,
    project_dir: Path,
    *,
    failed: bool = False,
) -> bool:
    """Log the right ``WARNING:`` for a backend discoverer giving up
    (returning ``None``), and report whether the doomed Hatchling
    fallback attempt should be skipped entirely (``True``) or still
    tried (``False``).

    Hatchling's ``WheelBuilder`` requires a ``pyproject.toml``
    ``[project]`` table -- with none present at all, it is guaranteed to
    also fail, so the confusing "Hatchling"-branded error for a project
    that has nothing to do with Hatchling isn't worth it. Distinguishing
    *why* the backend's own discoverer already gave up -- a
    ``[tool.<backend>]`` table present (approximate but the best
    available signal -- every currently-registered backend names its
    config table after itself) means static config existed but
    introspection itself failed, not that nothing was declared at all --
    only changes the warning's wording, not this return value. With *failed*
    (the discoverer already logged ``file discovery failed``) the wording
    does not claim the config is absent.
    """
    name = DISCOVERER_NAMES[backend]
    if has_project_table(pyproject_data):
        if failed:
            warn_discovery(log, FAILED_HEURISTIC_LINE, dir=project_dir)
        else:
            warn_discovery(
                log, NO_STATIC_HEURISTIC_LINE, dir=project_dir, discoverer=name
            )
        return False

    if pyproject_data is not None and has_resolvable_pyproject_config(
        pyproject_data, backend
    ):
        warn_discovery(log, INTROSPECTION_LINE, dir=project_dir, discoverer=name)
    elif failed:
        warn_discovery(log, FAILED_NO_PROJECT_LINE, dir=project_dir)
    else:
        warn_discovery(log, NO_STATIC_LINE, dir=project_dir, discoverer=name)
    return True


def uv_overrides_unseen(
    backend: str, pyproject_data: dict[str, object] | None, *, hint: bool
) -> bool:
    """Whether the "not backend-aware" fallback ``WARNING:`` below is
    followed by the ``uv_build`` hint -- true only for the one known,
    confirmed divergence risk (see
    :func:`~pitloom.core._models_wheel_types.has_uv_build_backend_overrides`'s
    docstring), never a general "you might want --allow-build" nudge.

    Suppressed without *hint*: the caller has no such option, or this call
    site is reached after build-and-read was already tried and failed (see
    the caller for a backend with no static module), so suggesting the user pass
    a flag they already passed -- and that just failed -- would be
    self-contradictory, not a genuine hint.
    """
    return (
        hint
        and backend == "uv_build"
        and pyproject_data is not None
        and has_uv_build_backend_overrides(pyproject_data)
    )


def declared_backend(backend: str, pyproject_data: dict[str, object] | None) -> str:
    """The build backend as ``pyproject.toml`` spells it, for a line;
    *backend*, its identifier, when none is declared there."""
    # Deferred, as detect_build_backend() at its call: a circular import.
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.project.setuptools import declared_build_backend

    return declared_build_backend(pyproject_data or {}) or backend
