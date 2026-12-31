# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One ``[tool.poetry.dependencies]`` table as the PEP 508 requirement
poetry-core writes for it in a wheel's ``Requires-Dist``.

poetry-core's own code converts the version constraint (``^1.0`` is
``>=1.0,<2.0``), the per-dependency ``extras`` (``name[a,b]``, canonical
and sorted), a ``git`` or ``url`` source (``name @ git+https://...@rev``)
and the ``python`` and ``platform`` keys (``python_version``/
``python_full_version`` and ``sys_platform`` markers). The ``markers``,
``python`` and ``platform`` markers are joined with ``and`` in that order,
as poetry-core joins them, through
:func:`~pitloom.core.requirements.add_marker`; poetry-core also simplifies
the joined marker (``python_version >= "3.8"`` and ``python = ">=3.9"``
become ``python_version >= "3.9"``), Pitloom keeps both terms.

The names used are poetry-core internals, not a public API: verified on
poetry-core 2.4.1, the declared floor, with no upper bound. A release that
moves one fails a drift-guard test
(``tests/extract/project/test_poetry_requirements.py``); at run time it
gets one ``WARNING:`` and Poetry dependency tables are skipped
(:func:`_poetry_core`).

See also: :mod:`pitloom.extract.project.poetry` (the caller) and
:mod:`pitloom.extract.project._poetry_extras`.
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable, Iterable
from typing import Any, NamedTuple

from pitloom.core.internal_error import reraise_internal
from pitloom.core.pep508 import parse_requirement
from pitloom.core.requirements import (
    add_marker,
    normalize_dependency_specifier,
    warn_skipped_dependency,
)
from pitloom.logging_config import one_line
from pitloom.messages import emit
from pitloom.messages.libraries import LIBRARY_API_LINE, LIBRARY_UNUSABLE

log = logging.getLogger(__name__)

#: Characters of a conversion error a ``WARNING:`` shows.
_SHOWN_CHARS = 200
#: Keys naming a local source, which poetry-core writes as a ``file://``
#: URL of the build machine.
_LOCAL_SOURCES = ("path", "file")
#: Keys of a dependency table that are not part of its base requirement.
_NOT_BASE = ("markers", "python", "platform", "optional")
#: The keys of a dependency table naming its source: poetry-core reads the
#: first one stated and ignores the others.
_SOURCE_KEYS = ("git", "url", "version")


class _MarkersTypeError(TypeError):
    """A table's ``markers`` is not a string: the reason a conversion is
    skipped, said by its text."""


class SkippedTable(NamedTuple):
    """Why a dependency table is not converted: a local source of the kind
    *local*, else the *failure* of its conversion."""

    local: str | None = None
    failure: Exception | None = None


class _PoetryCore(NamedTuple):
    """The poetry-core functions the conversion calls."""

    create_dependency: Callable[[str, Any], Any]
    parse_constraint: Callable[[str], Any]
    parse_generic: Callable[[str], Any]
    create_nested_marker: Callable[[str, Any], str]
    parse_marker: Callable[[str], Any]


@functools.cache
def _poetry_core() -> _PoetryCore | None:
    """poetry-core's functions, or ``None`` with one ``WARNING:`` per
    process when a release moved one (an import or attribute error)."""
    try:
        # pylint: disable-next=import-outside-toplevel
        from poetry.core.constraints.generic import parse_constraint as generic

        # pylint: disable-next=import-outside-toplevel
        from poetry.core.constraints.version import parse_constraint

        # pylint: disable-next=import-outside-toplevel
        from poetry.core.factory import Factory

        # pylint: disable-next=import-outside-toplevel
        from poetry.core.packages.dependency import Dependency

        # pylint: disable-next=import-outside-toplevel
        from poetry.core.packages.utils.utils import create_nested_marker

        # pylint: disable-next=import-outside-toplevel
        from poetry.core.version.markers import parse_marker

        if not hasattr(Dependency, "base_pep_508_name"):
            raise AttributeError("Dependency.base_pep_508_name")
        create = Factory.create_dependency
    except (ImportError, AttributeError) as exc:
        emit(
            log,
            LIBRARY_UNUSABLE,
            logging.WARNING,
            line=LIBRARY_API_LINE,
            error=one_line(exc, _SHOWN_CHARS),
        )
        return None
    return _PoetryCore(
        create, parse_constraint, generic, create_nested_marker, parse_marker
    )


def poetry_requirement(
    name: str,
    constraint: Any,
    *,
    quiet: bool = False,
    skipped: list[SkippedTable] | None = None,
) -> str | None:
    """*constraint*, one Poetry dependency table (or version string) of
    *name*, as a PEP 508 requirement, its name canonicalised.

    Returns ``None``, with a ``WARNING:`` naming *name*, for a ``path``
    (or ``file``) source, which is not portable, and for a table
    poetry-core cannot read or that is not valid PEP 508; and ``None``
    when poetry-core's functions are not found (:func:`_poetry_core`).

    With *skipped*, the reason is added there and nothing is said: the
    caller says it once it has every table (:func:`say_skipped_tables`).
    """
    reasons: list[SkippedTable] = []
    found = _converted(name, constraint, reasons)
    if skipped is None:
        say_skipped_tables(name, reasons, listed=False, quiet=quiet)
    else:
        skipped += reasons
    return found


def say_skipped_tables(
    name: str, skipped: Iterable[SkippedTable], *, listed: bool, quiet: bool
) -> None:
    """One ``WARNING:`` per distinct reason of the tables *skipped* of the
    Poetry dependency *name*: that only the table is skipped when another
    is *listed*, else that the dependency is."""
    for local, failure in {(s.local, str(s.failure)): s for s in skipped}.values():
        if local is not None:
            warn_skipped_dependency(
                "Poetry",
                name,
                "table-local-source" if listed else "local-source",
                source_kind=local,
                quiet=quiet,
            )
        else:
            warn_skipped_dependency(
                "Poetry",
                name,
                "table-not-convertible" if listed else "not-convertible",
                failure=failure,
                quiet=quiet,
            )


def _converted(name: str, constraint: Any, reasons: list[SkippedTable]) -> str | None:
    """:func:`poetry_requirement`, its reason to skip added to *reasons*."""
    if isinstance(constraint, dict):
        local = next((key for key in _LOCAL_SOURCES if key in constraint), None)
        if local is not None:
            reasons.append(SkippedTable(local=local))
            return None
    core = _poetry_core()
    if core is None:
        return None
    try:
        # The skip line carries the refusal's reason: no second WARNING.
        req = parse_requirement(_base_requirement(core, name, constraint), quiet=True)
        for marker in _markers(core, constraint):
            add_marker(req, marker)
    except (ValueError, TypeError, AttributeError) as exc:
        reraise_internal(exc)
        reasons.append(SkippedTable(failure=_plain_cause(constraint, exc)))
        return None
    return normalize_dependency_specifier(str(req))


def _plain_cause(constraint: Any, exc: Exception) -> Exception:
    """*exc*, or for Python's own text of a value of a wrong type
    (``'int' object has no attribute 'strip'``), which key of *constraint*
    holds it."""
    if isinstance(exc, _MarkersTypeError) or not isinstance(
        exc, (TypeError, AttributeError)
    ):
        return exc
    if not isinstance(constraint, (str, dict)):
        return ValueError(
            f"it is {type(constraint).__name__}, expected a string or a table"
        )
    table = constraint if isinstance(constraint, dict) else {}
    source = next((key for key in _SOURCE_KEYS if key in table), "version")
    # A falsy python or platform is no constraint, whatever its type.
    markers = [key for key in ("python", "platform") if table.get(key)]
    for key in (source, *markers):
        value = table.get(key, "")
        if not isinstance(value, str):
            return ValueError(f"'{key}' is {type(value).__name__}, expected a string")
    extras = table.get("extras", [])
    if not isinstance(extras, list) or not all(isinstance(e, str) for e in extras):
        return ValueError("'extras' is not a list of strings")
    return ValueError("one of its values has a type Poetry does not accept")


def _base_requirement(core: _PoetryCore, name: str, constraint: Any) -> str:
    """poetry-core's requirement for *constraint* without its marker.

    Raises:
        ValueError: poetry-core cannot parse a constraint or source.
        TypeError, AttributeError: a key has a type poetry-core rejects.
    """
    if isinstance(constraint, dict):
        constraint = {k: v for k, v in constraint.items() if k not in _NOT_BASE}
    return str(core.create_dependency(name, constraint).base_pep_508_name)


def _markers(core: _PoetryCore, constraint: Any) -> list[str]:
    """The ``markers``, ``python`` and ``platform`` markers of
    *constraint*, in poetry-core's order; an empty key adds none.

    Raises:
        ValueError: poetry-core cannot parse the ``python`` or
            ``platform`` constraint.
        TypeError: ``markers`` is not a string.
        AttributeError: ``python`` or ``platform`` is not a string.
    """
    if not isinstance(constraint, dict):
        return []
    markers = constraint.get("markers")
    if markers is not None and not isinstance(markers, str):
        raise _MarkersTypeError(
            f"'markers' is {type(markers).__name__}, expected a string"
        )
    found = [markers] if markers else []
    if python := constraint.get("python"):
        found.append(_simplified(core, "python_version", core.parse_constraint(python)))
    if platform := constraint.get("platform"):
        found.append(_simplified(core, "sys_platform", core.parse_generic(platform)))
    return [marker for marker in found if marker]


def _simplified(core: _PoetryCore, name: str, constraint: Any) -> str:
    """The marker of *constraint* on *name* as poetry-core writes it:
    its own text (``create_nested_marker``) re-read by its marker parser,
    which simplifies it (``python_version >= "3.9" and python_version <
    "3.10"`` is ``python_version == "3.9"``); ``""`` for any version. The
    text is poetry-core's, never the project's, so its nesting is
    bounded."""
    text = core.create_nested_marker(name, constraint)
    return str(core.parse_marker(text)) if text else ""
