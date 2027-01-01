# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""PDM's dynamic version, resolved once in a run. It is resolved in a process of
its own where pdm-backend matches the project's ``license-files`` patterns to
read its settings, which may take long
(:mod:`pitloom.extract.project._license_files_check` tells when), and where the
project's code may run, which may leave a thread or an exit handler that prints.

See also: :mod:`pitloom.extract.project.pdm` (the caller, and what runs there).
"""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Final, NamedTuple

from pitloom.core._models_wheel_guard import import_path_without
from pitloom.core._project_code import ProjectCode
from pitloom.core.discovery_limit import (
    STILL_RUNNING,
    DiscoveryTimeoutError,
    file_list_limit,
    kept_in_run,
    say_over_limit,
    spending,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.own_process import NotStartedError, TooLongError, call_in_own_process
from pitloom.core.timed_run import time_cap
from pitloom.core.vcs_ask import (
    RepositoryFilterError,
    RepositoryTimeoutError,
    RepositoryUnansweredError,
)
from pitloom.messages import failure_text
from pitloom.messages.files import OVER_CAP

__all__ = ["resolve_asked", "resolved_once"]

_FUNCTION: Final = "pitloom.extract.project._pdm_version_process:resolve_asked"
_FILTERED: Final = "filtered"
_UNANSWERED: Final = "unanswered"


class _FailedInProcessError(Exception):
    """The resolution failed there; its text is that failure's."""


class _Stopped(NamedTuple):
    """A resolution past the time limit: the limit, what the line says became
    of it, and whether it was said."""

    limit: float
    outcome: str
    said: bool = False


def resolve_asked(asked: Mapping[str, Any]) -> dict[str, Any]:
    """What :func:`pitloom.extract.project.pdm.resolved` gives for *asked*,
    or how it failed."""
    # pylint: disable-next=import-outside-toplevel,cyclic-import
    from pitloom.extract.project.pdm import resolved

    try:
        with file_list_limit(math.inf):
            version, options = resolved(
                Path(asked["project_dir"]),
                asked["source"],
                asked["settings"],
                ProjectCode(asked["code"]),
            )
    except RepositoryFilterError:
        return {_FILTERED: True}
    except RepositoryTimeoutError:
        return {_UNANSWERED: True}
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        return {"failed": failure_text(exc)}
    return {"version": version, "options": options}


def _asked(
    project_dir: Path,
    asked: Mapping[str, Any],
    code: ProjectCode,
    *,
    over_limit: str,
) -> dict[str, Any] | _Stopped | None:
    """The answer of :func:`resolve_asked`, run in a process of its own;
    ``None`` where none starts and the project's *code* runs."""
    with spending() as allowed:
        try:
            found: dict[str, Any] = call_in_own_process(
                _FUNCTION,
                asked,
                allowed.seconds,
                path=import_path_without(project_dir, code=code),
                stderr_as_is=code.runs,
                public_api=code.runs,
            )
        except NotStartedError:
            if not code.runs:
                raise
            return None
        except TooLongError as exc:
            outcome = over_limit if exc.stopped else over_limit + STILL_RUNNING
            return _Stopped(allowed.limit, outcome)
    return found


def _resolved(
    project_dir: Path,
    source: str,
    settings: dict[str, Any],
    code: ProjectCode,
    *,
    own_process: bool,
    over_limit: str,
) -> tuple[str, dict[str, Any]] | _Stopped:
    """One resolution, in a process of its own where *own_process* or the
    project's *code* runs, and here where no such process starts."""
    # pylint: disable-next=import-outside-toplevel,cyclic-import
    from pitloom.extract.project.pdm import resolved

    found: dict[str, Any] | _Stopped | None = None
    if own_process or code.runs:
        # A TOML date is no JSON value, nor a setting pdm-backend reads.
        asked = {
            "project_dir": str(project_dir),
            "source": source,
            "settings": json.loads(json.dumps(settings, default=str)),
            "code": code.value,
        }
        found = _asked(project_dir, asked, code, over_limit=over_limit)
    if found is None:
        return resolved(project_dir, source, settings, code)
    if isinstance(found, _Stopped):
        return found
    if _FILTERED in found:
        raise RepositoryFilterError
    if _UNANSWERED in found:
        note = time_cap("version-control-query").note
        raise RepositoryUnansweredError(note, pitloom_code=OVER_CAP.code)
    if "failed" in found:
        raise _FailedInProcessError(found["failed"])
    return found["version"], found["options"]


# pylint: disable-next=too-many-arguments
def resolved_once(
    log: logging.Logger,
    project_dir: Path,
    source: str,
    settings: dict[str, Any],
    code: ProjectCode,
    *,
    own_process: bool = True,
    over_limit: str,
    quiet: bool,
) -> tuple[str, dict[str, Any]]:
    """As :func:`pitloom.extract.project.pdm.resolved`, once in a run
    (:func:`~pitloom.core.discovery_limit.one_run`), a failure too: a later
    call is given what the first got. *own_process*: see :func:`_resolved`.

    Raises:
        pitloom.core.discovery_limit.DiscoveryTimeoutError: The limit on
            file discovery passed. One ``over-cap`` ``WARNING:`` says so; where
            a process was stopped, with the outcome *over_limit*, at the first
            call not *quiet*.
        Exception: As :func:`pitloom.extract.project.pdm.resolved` raises, or
            it failed in its process, or there was no such process.
    """
    given = json.dumps(settings, sort_keys=True, default=str)
    key = (_FUNCTION, str(project_dir), source, given, code.value, own_process)
    kept = kept_in_run()
    found = kept.get(key)
    if found is None:
        try:
            found = _resolved(
                project_dir,
                source,
                settings,
                code,
                own_process=own_process,
                over_limit=over_limit,
            )
        # pylint: disable-next=broad-exception-caught
        except Exception as exc:
            reraise_internal(exc)
            found = exc
        kept[key] = found
    if isinstance(found, Exception):
        # Without the frames of the first raise.
        found.__traceback__ = None
        raise found
    if isinstance(found, _Stopped):
        if not (quiet or found.said):
            say_over_limit(log, project_dir, found.limit, found.outcome)
            kept[key] = found._replace(said=True)
        raise DiscoveryTimeoutError(found.limit, pitloom_code=OVER_CAP.code)
    return found
