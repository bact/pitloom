# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``[tool.*]`` tables a dynamic version is read from, checked to be tables.

See also: :mod:`pitloom.extract.project.pyproject_dynamic` (the caller),
:mod:`pitloom.extract.project._poetry_fields` (``[tool.poetry]``).
"""

from __future__ import annotations

from typing import Any, Final

from pitloom.extract.project._hatch_toml import HatchVersionPlace
from pitloom.extract.project._poetry_fields import warn_wrong_type

__all__ = ["drop_wrong_tables"]

#: Build backend -> its tables, each after the one it is in, with the keys of
#: each that hold text. Flit's reader reports its own, PDM's its ``path``.
_TABLES: Final[dict[str, tuple[tuple[tuple[str, ...], tuple[str, ...]], ...]]] = {
    "pdm": ((("pdm",), ()), (("pdm", "version"), ("source",))),
    "hatchling": ((("hatch",), ()), (("hatch", "version"), ("source", "path"))),
    "setuptools": (
        (("setuptools",), ()),
        (("setuptools", "dynamic"), ()),
        (("setuptools", "dynamic", "version"), ()),
    ),
}


def _first_wrong(
    tool: dict[str, Any], backend: str
) -> tuple[tuple[str, ...], str, object, str] | None:
    """The first of *backend*'s tables, or text keys of one, in *tool* that
    has another type: its keys, how it is written, its value and what it must
    be."""
    for keys, texts in _TABLES.get(backend, ()):
        holder = tool
        for key in keys[:-1]:
            holder = holder.get(key, {})
        if keys[-1] not in holder:
            continue
        table, where = holder[keys[-1]], f"[tool.{'.'.join(keys)}]"
        if not isinstance(table, dict):
            return keys, where, table, "table"
        for text in texts:
            if text in table and not isinstance(table[text], str):
                return (*keys, text), f"{where} '{text}'", table[text], "string"
    return None


def drop_wrong_tables(
    data: dict[str, Any], backend: str | None, place: HatchVersionPlace, *, quiet: bool
) -> tuple[dict[str, Any], bool]:
    """``(data, dropped)``: *data*, a parsed ``pyproject.toml``, without the
    first table or key of *backend* that has another type (``[tool.pdm]
    version = "file"``), with a ``WARNING:`` that names it, unless *quiet*. Of
    Hatchling, which refuses such a key, the version's whole table goes; *place*
    says where that is. A ``[tool]`` that is no table is left, for the
    ``[tool.poetry]`` reader to report."""
    tool = data.get("tool")
    wrong = None
    if isinstance(tool, dict):
        wrong = _first_wrong(tool, backend or "setuptools")
    if wrong is None or not isinstance(tool, dict):
        return data, False
    keys, where, got, expected = wrong
    if backend == "hatchling":
        keys = keys[:2]
        where = where.replace("tool.hatch.version", place.name)
    warn_wrong_type(place.file, where, got, expected, quiet=quiet)
    return {**data, "tool": _without(tool, keys)}, True


def _without(table: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    """A copy of *table* less the key at *keys*."""
    first, *rest = keys
    if rest:
        return {**table, first: _without(table[first], tuple(rest))}
    return {key: value for key, value in table.items() if key != first}
