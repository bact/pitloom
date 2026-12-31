# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The version of ``[tool.hatch.version]``, read without running code of the
project.

Hatchling's ``regex`` source (the default) finds the version in the file
``path`` with a ``pattern``: its own is applied here, one the project states
only where the project's code may run
(:func:`pitloom.core._project_code.project_code`); else no version is read or
guessed. Its ``code`` source runs the file
and evaluates an ``expression``: one that is a name is read where the file
binds it once, to a version
(:func:`pitloom.extract.project._static_module.sole_version`).

See also: :mod:`pitloom.extract.project.pyproject_dynamic` (the caller) and
:mod:`pitloom.extract.project._unresolved_version` (what is said of a version
not read).
"""

from __future__ import annotations

import logging
import posixpath
import re
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from pitloom._toml_io import load_toml_bytes
from pitloom.core._project_code import ProjectCode, project_code
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.internal_error import reraise_internal
from pitloom.core.pep440 import parse_version
from pitloom.core.warning_capture import WARNINGS_LOCK
from pitloom.extract.project._setup_cfg_directives import (
    directive_source,
    read_listed_file,
    read_static_version,
)
from pitloom.extract.project._static_module import sole_version
from pitloom.extract.project._unresolved_version import (
    HATCH_DEFAULT_PATTERN,
    hatch_own_pattern,
    table_at,
)
from pitloom.messages import emit
from pitloom.messages.dynamic_fields import (
    DYNAMIC_FIELD_UNUSABLE,
    HATCH_FAILED_LINE,
    HATCH_PATTERN_BUILD_LINES,
)

if TYPE_CHECKING:
    from pitloom.extract.project.pdm import UnreadVersions

__all__ = ["hatch_version", "own_pattern_version", "states_hatch_path"]

log = logging.getLogger(__name__)

_WHAT = "tool.hatch.version.path"
#: What the line calls the source that is left to a build.
_PATTERNED = "regex with a pattern of the project's own"
_DEFAULT: Final = re.compile(HATCH_DEFAULT_PATTERN, re.MULTILINE)


def states_hatch_path(data: dict[str, Any]) -> bool:
    """Whether *data*, a parsed ``pyproject.toml``, names the file its version
    is in to Hatchling's ``regex`` or ``code`` source."""
    table = table_at(data, "tool", "hatch", "version")
    path = table.get("path")
    named = isinstance(path, str) and bool(path)
    return named and table.get("source", "regex") in ("regex", "code")


def hatch_version(
    project_dir: Path, data: dict[str, Any]
) -> tuple[str | None, str | None]:
    """``(version, provenance)`` of the file that *data* names
    (:func:`states_hatch_path`), read inside *project_dir* only
    (:func:`~pitloom.extract.project._setup_cfg_directives.read_listed_file`);
    ``(None, None)`` where a build would not find a version there, or this
    module cannot tell it."""
    if not states_hatch_path(data):
        return None, None
    table = table_at(data, "tool", "hatch", "version")
    if table.get("source") == "code":
        name = table.get("expression") or "__version__"
        if not isinstance(name, str) or not name.isidentifier():
            return None, None
        return read_static_version(
            project_dir, table["path"], name, _WHAT, sole_version
        )
    if hatch_own_pattern(data):  # :func:`own_pattern_version`
        return None, None
    _, text = read_listed_file(project_dir, table["path"], _WHAT)
    found = _DEFAULT.search(text or "")
    if found is None or parse_version(found["version"]) is None:
        return None, None
    source = directive_source(
        table["path"], "dynamic_extraction", found[1], project_dir
    )
    return found["version"], source


def _set_elsewhere(project_dir: Path) -> bool:
    """Whether ``hatch.toml``, whose tables Hatchling takes in place of those
    of ``pyproject.toml``, states a ``version`` table, or cannot be read."""
    found, text = read_listed_file(project_dir, "hatch.toml", "hatch.toml")
    try:
        return found and (text is None or "version" in load_toml_bytes(text.encode()))
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return True


# pylint: disable-next=too-many-return-statements
def _found_by(pattern: object, text: str | None, name: str) -> str | Exception:
    """The version that Hatchling finds with *pattern* in *text*, that of the
    file *name* (``None``: there is none), else why it, or its check of
    the version, would refuse it. What Python warns of the pattern is
    dropped, as Python would print it untagged."""
    if not isinstance(pattern, str):
        return TypeError("option `pattern` must be a string")
    if text is None:
        return FileNotFoundError(f"no such file: {name}")
    try:
        with WARNINGS_LOCK, warnings.catch_warnings():
            warnings.simplefilter("ignore")
            match = re.search(pattern, text, re.MULTILINE)
    except (re.error, OverflowError, RecursionError) as exc:
        return exc
    if match is None:
        return LookupError(f"the pattern matches nothing in {name}")
    if "version" not in match.groupdict():
        return LookupError("the pattern has no group named `version`")
    version = match["version"]
    if parse_version(version or "") is None:
        return LookupError(f"the pattern finds no version, but {version!r}")
    return str(version)


# pylint: disable-next=too-many-arguments
def own_pattern_version(
    project_dir: Path,
    data: dict[str, Any],
    *,
    allow_build: bool | None = None,
    version_used: bool = True,
    quiet: bool = False,
    said: set[str] | None = None,
    later: UnreadVersions | None = None,
) -> tuple[str | None, str | None]:
    """``(version, provenance)`` of the file that *data* names
    (:func:`states_hatch_path`), found with the ``pattern`` it states
    (:func:`hatch_own_pattern`), as Hatchling applies it, where *allow_build*
    lets the project's code run; ``(None, None)`` else, and where a build would
    find none, or ``hatch.toml`` states the version's table.

    Nothing is read or said where the version is not used (*version_used*).
    *later* gets the line for a caller that has an option to allow it. *said*
    gets ``"version"`` when a line tells that a build would find none, but for
    *quiet*, which leaves the line out."""
    code = project_code(allowed=allow_build)
    offered = code is ProjectCode.LEFT_OUT and not in_remote_clone()
    if not (version_used and (code.runs or offered)) or _set_elsewhere(project_dir):
        return None, None
    if not code.runs:
        if later is not None:
            later.append((_PATTERNED, HATCH_PATTERN_BUILD_LINES))
        return None, None
    table = table_at(data, "tool", "hatch", "version")
    if said is not None:
        said.add("version")
    path = posixpath.normpath(table["path"])  # as Hatchling does
    found, text = read_listed_file(project_dir, path, _WHAT)
    if found and text is None:  # warned of
        return None, None
    version = _found_by(table["pattern"], text, table["path"])
    if isinstance(version, Exception):
        if not quiet:
            emit(
                log,
                DYNAMIC_FIELD_UNUSABLE,
                logging.WARNING,
                line=HATCH_FAILED_LINE,
                file=project_dir / "pyproject.toml",
                failure=version,
            )
        return None, None
    return version, directive_source(
        table["path"], "dynamic_extraction", None, project_dir
    )
