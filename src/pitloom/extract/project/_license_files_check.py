# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``license-files`` patterns of ``[project]``, which
``pyproject-metadata`` matches against the project's files to refuse one that
matches none (PEP 639). Pitloom has no other use for the files.

A pattern whose match may take long is matched in a process of its own
(:mod:`pitloom.core.own_process`), within the time limit on file discovery;
what it refuses there is refused here. Past the limit the patterns are not
checked, which one ``over-cap`` ``WARNING:`` says, and the rest of the table is
read as usual.

A backend's own reader matches them too: Flit's then reads the table without
them, PDM's reads it in a process of its own. Where they are refused, each reader
of the table here is given one pattern that it refuses at once, at its own place
among its checks (:func:`refusing`), and its error is said in their words.

See also: :mod:`pitloom.extract.project.pyproject` (the caller),
:mod:`pitloom.extract.project._pdm_version_process`.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
from typing import Any, Final, NamedTuple

from pyproject_metadata import ConfigurationError, StandardMetadata

from pitloom.core._models_wheel_guard import import_path_without
from pitloom.core.discovery_limit import (
    STILL_RUNNING,
    kept_in_run,
    say_no_limit,
    say_over_limit,
    spending,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.own_process import (
    NotStartedError,
    ProcessEndedError,
    TooLongError,
    call_in_own_process,
)
from pitloom.extract.project.setuptools import detect_build_backend
from pitloom.messages.file_discovery import LICENSE_FILES_LINE, warn_discovery

__all__ = ["REFUSED_KEY", "Refusal", "check_costly_patterns", "refusal", "refusing"]

log = logging.getLogger(__name__)

_KEY: Final = "license-files"
_FUNCTION: Final = "pitloom.extract.project._license_files_check:refusal"
#: The key as ``pyproject-metadata`` and ``flit-core`` name it in an error.
REFUSED_KEY: Final = f"project.{_KEY}"
_NOT_MATCHED: Final = f"{_KEY} patterns not matched"

#: The most patterns, and the longest one, that are matched in this process.
_MOST_PATTERNS: Final = 64
_LONGEST: Final = 256


def _is_costly(pattern: str) -> bool:
    """Whether *pattern* may take long to match: one directory's names against
    at most two ``*`` do not."""
    segments = pattern.replace("\\", "/").split("/")
    wild = sum(any(char in segment for char in "*?[") for segment in segments)
    return (
        wild > 1 or "**" in pattern or pattern.count("*") > 2 or len(pattern) > _LONGEST
    )


class Refusal(NamedTuple):
    """The error that ``pyproject-metadata`` refuses ``license-files`` patterns
    with, and the text of Flit's own, for a project of Flit's: either may
    accept what the other refuses."""

    error: Exception | None
    flit: str | None = None


def refusing(data: dict[str, Any]) -> dict[str, Any]:
    """*data*, a ``pyproject.toml``, with a ``license-files`` pattern that is
    refused unmatched: no pattern may start at the root."""
    return {**data, "project": {**data["project"], _KEY: ["/"]}}


def _error_text(read: Callable[[], object]) -> str | None:
    """The text of the error *read* raises, ``pathlib``'s own too, for a
    pattern that is no path; ``None`` for none."""
    try:
        read()
    except MemoryError:
        raise  # not about the patterns: they are not matched
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        return str(exc)
    return None


def _flit_refusal(patterns: list[str], project_dir: str) -> str | None:
    """What ``flit-core`` refuses *patterns* with."""
    # pylint: disable-next=import-outside-toplevel
    from flit_core.config import prep_toml_config

    table = {"name": "x", "version": "0", "description": "x", _KEY: patterns}
    path = Path(project_dir) / "pyproject.toml"
    return _error_text(partial(prep_toml_config, {"project": table}, path))


def refusal(asked: Mapping[str, Any]) -> list[str | None]:
    """What ``pyproject-metadata`` refuses *asked*'s ``patterns`` with, for the
    project in ``project_dir``: the text of its error, and that of Flit's for a
    project of its (``flit``); ``None`` for each that accepts them."""
    patterns, project_dir = asked["patterns"], asked["project_dir"]
    table = {"project": {"name": "x", "version": "0", _KEY: patterns}}
    text = _error_text(
        partial(StandardMetadata.from_pyproject, table, project_dir=project_dir)
    )
    return [text, _flit_refusal(patterns, project_dir) if asked["flit"] else None]


class _Checked(NamedTuple):
    """What became of the patterns: the error they are refused with, whether
    they were *left* to be matched in this process, and the line on it."""

    refused: Refusal | None = None
    left: bool = False
    say: Callable[[], None] | None = None


def check_costly_patterns(
    data: dict[str, Any], project_dir: Path, *, quiet: bool
) -> tuple[dict[str, Any], Refusal | None]:
    """*data*, a ``pyproject.toml``, for this process to read, and the error
    its ``license-files`` patterns are refused with. When one may take long to
    match, they are matched here, once in a run
    (:func:`~pitloom.core.discovery_limit.one_run`), and the *data* returned
    lists none. *quiet* suppresses the ``WARNING:`` that they were not, which
    the first read that is not quiet says."""
    project = data["project"]
    patterns = project.get(_KEY)
    if (
        not isinstance(patterns, list)
        or not all(isinstance(one, str) for one in patterns)
        or (len(patterns) <= _MOST_PATTERNS and not any(map(_is_costly, patterns)))
    ):
        return data, None
    kept, key = kept_in_run(), (_KEY, str(project_dir), *patterns)
    checked: _Checked | None = kept.get(key)
    if checked is None:
        flit = detect_build_backend(project_dir, pyproject_data=data) == "flit"
        checked = _checked(patterns, project_dir, flit)
    if checked.say is not None and not quiet:
        checked.say()
        checked = checked._replace(say=None)
    kept[key] = checked
    if checked.left:
        return data, None
    return {**data, "project": {**project, _KEY: []}}, checked.refused


def _checked(patterns: list[str], project_dir: Path, flit: bool) -> _Checked:
    """*patterns*, matched in a process of its own."""
    with spending() as allowed:
        try:
            found = call_in_own_process(
                _FUNCTION,
                {"project_dir": str(project_dir), "patterns": patterns, "flit": flit},
                allowed.seconds,
                path=import_path_without(project_dir),
            )
        except NotStartedError as exc:
            return _Checked(left=True, say=partial(say_no_limit, project_dir, exc))
        except TooLongError as exc:
            outcome = _NOT_MATCHED if exc.stopped else _NOT_MATCHED + STILL_RUNNING
            return _Checked(
                say=partial(say_over_limit, log, project_dir, allowed.limit, outcome)
            )
        except ProcessEndedError as exc:
            return _Checked(
                say=partial(
                    warn_discovery,
                    log,
                    LICENSE_FILES_LINE,
                    dir=project_dir,
                    error=str(exc),
                )
            )
    text, of_flit = found
    if text is None and of_flit is None:
        return _Checked()
    error = None if text is None else ConfigurationError(text, key=REFUSED_KEY)
    return _Checked(refused=Refusal(error, of_flit))
