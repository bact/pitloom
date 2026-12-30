# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The version of ``[tool.hatch.version]``, read without running code or a
regular expression of the project.

Hatchling's ``regex`` source (the default) finds the version in the file
``path`` with a ``pattern``: its own is applied here, one the project states is
not, and no version is then read or guessed. Its ``code`` source runs the file
and evaluates an ``expression``: one that is a name is read where the file
binds it once, to a version
(:func:`pitloom.extract.project._static_module.sole_version`).

See also: :mod:`pitloom.extract.project.pyproject_dynamic` (the caller) and
:mod:`pitloom.extract.project._unresolved_version` (what is said of a version
not read).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Final

from pitloom.core.pep440 import parse_version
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

__all__ = ["hatch_version", "states_hatch_path"]

_WHAT = "tool.hatch.version.path"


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
    if hatch_own_pattern(data):
        return None, None
    _, text = read_listed_file(project_dir, table["path"], _WHAT)
    found = _DEFAULT.search(text or "")
    if found is None or parse_version(found["version"]) is None:
        return None, None
    source = directive_source(
        table["path"], "dynamic_extraction", found[1], project_dir
    )
    return found["version"], source


_DEFAULT: Final = re.compile(HATCH_DEFAULT_PATTERN, re.MULTILINE)
