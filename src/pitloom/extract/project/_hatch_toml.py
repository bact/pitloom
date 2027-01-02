# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``version`` table that Hatchling takes: that of ``hatch.toml``, a file
beside ``pyproject.toml``, where it has one, whole, in place of
``[tool.hatch.version]``.

See also: :mod:`pitloom.extract.project._hatch_version` (the version the table
leads to) and :mod:`pitloom.extract.project._unresolved_version` (the line that
names the table).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, NamedTuple

from pitloom._toml_io import load_toml_bytes
from pitloom.core.internal_error import reraise_internal
from pitloom.extract.project._listed_file import read_listed_bytes

__all__ = ["HatchVersionPlace", "with_hatch_toml"]

_HATCH_TOML = "hatch.toml"


class HatchVersionPlace(NamedTuple):
    """Where the version's table is: its *file*, and its *name* there."""

    file: Path
    name: str = "tool.hatch.version"

    @property
    def setting(self) -> str:
        """The name of its keys' table, with the file when that is not
        ``pyproject.toml``."""
        return self.name if "." in self.name else f"{_HATCH_TOML} {self.name}"


def with_hatch_toml(
    pyproject_path: Path, data: dict[str, Any], backend: str | None
) -> tuple[dict[str, Any], HatchVersionPlace]:
    """*data*, the parsed *pyproject_path* of a project of the build *backend*,
    with the version's table Hatchling takes under ``[tool.hatch]``, and where
    that table is. From a ``hatch.toml`` that cannot be read, which fails a
    build, it is an empty one."""
    place = HatchVersionPlace(pyproject_path)
    tool = data.get("tool", {})
    hatch = tool.get("hatch", {}) if isinstance(tool, dict) else None
    if backend != "hatchling" or not isinstance(hatch, dict):
        return data, place
    path = pyproject_path.parent / _HATCH_TOML
    if not path.is_file():
        return data, place
    _, raw = read_listed_bytes(pyproject_path.parent, _HATCH_TOML, _HATCH_TOML)
    stated: dict[str, Any] = {"version": {}}
    if raw is not None:
        try:
            stated = load_toml_bytes(raw)
        except (ValueError, RecursionError) as exc:
            reraise_internal(exc)
    if "version" not in stated:
        return data, place
    hatch = {**hatch, "version": stated["version"]}
    data = {**data, "tool": {**tool, "hatch": hatch}}
    return data, HatchVersionPlace(path, "version")
