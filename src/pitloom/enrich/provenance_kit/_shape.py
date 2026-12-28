# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Typed reads of a parsed Model Provenance Kit report: every value is
checked with ``isinstance`` before it is kept, ``null`` and an absent key
are the same (``None``), and a value of another type raises
``provenance-report-malformed`` naming its key path
(``matches[3].scores.eas``).

A JSON number is parsed as :class:`Number`, its text as the report spells
it (``0.8293``, ``1.0``), so a score is never re-rounded and a number never
passes for a string; ``NaN`` and ``Infinity``, which no JSON holds, are no
JSON, and a number read that no float holds (``1e999``) is of the wrong
type. Output nested deeper than :data:`REPORT_DEPTH_MAX` is no report
(the reader counts its brackets before it is parsed), so no walk of a
report read (:func:`text_safe`, :func:`json_text`) can run out of stack. A
list longer than :data:`REPORT_ENTRIES_CAP` keeps its
first entries, with one ``over-cap`` ``WARNING:``. A lone surrogate
(``"\\ud800"``, which JSON text can spell and no UTF-8 can hold) in a key or
a string of a report is written as text by :func:`text_safe`, the one rule
of a report's text, as every other reader of the code base writes one
(:func:`pitloom.core.untrusted_text.escape_lone_surrogates`).

See also: :mod:`pitloom.enrich.provenance_kit._report` (the reader).
"""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Mapping
from typing import Any, Final, NoReturn

from pitloom.core.untrusted_text import escape_lone_surrogates
from pitloom.messages.files import Cap, warn_over_cap

__all__ = [
    "REPORT_DEPTH_MAX",
    "REPORT_ENTRIES_CAP",
    "SCAN_MATCHES_CAP",
    "SCAN_MATCHES_MAX",
    "NotJsonNumber",
    "Number",
    "ReportShapeError",
    "Table",
    "json_text",
    "parse_json",
    "text_safe",
]

log = logging.getLogger(__name__)

#: The most entries of one list of a report read (its ``matches``, its
#: ``config_inconsistent``, a model's ``architectures``, an entry's
#: ``observed``). The kit lists three matches and a few fields; a hostile
#: report listing millions is cut, the first ones kept in report order.
REPORT_ENTRIES_MAX: Final = 1000
#: :data:`REPORT_ENTRIES_MAX` as an ``over-cap`` line names it.
REPORT_ENTRIES_CAP: Final = Cap(REPORT_ENTRIES_MAX, "entry", "provenance-report", "RUN")

#: The most matches of a ``scan`` report read, its first ones in report
#: order (the kit sorts them by descending score). Kit 1.2.0 lists at most
#: its ``scan_top_k``, 3 by default (``config/settings.py``; ``--top-k`` and
#: ``PROVENANCEKIT_SCAN_TOP_K`` set another, and Pitloom passes neither):
#: 10 leaves room for a later default, and a report listing more is cut.
SCAN_MATCHES_MAX: Final = 10
#: :data:`SCAN_MATCHES_MAX` as an ``over-cap`` line names it.
SCAN_MATCHES_CAP: Final = Cap(SCAN_MATCHES_MAX, "entry", "provenance-report", "RUN")

#: The most levels of objects and lists a report nests, its top-level
#: object the first. A report of kit 1.2.0 nests four (a match's
#: ``scores``, a ``config_inconsistent`` entry's ``observed``); deeper
#: output is no report of the kit.
REPORT_DEPTH_MAX: Final = 16


class ReportShapeError(ValueError):
    """A report that is not of the kit's shape: :attr:`report_key`, the
    path of the first key that is missing or of the wrong type."""

    def __init__(self, report_key: str) -> None:
        super().__init__(report_key)
        self.report_key: str = report_key


class NotJsonNumber(ValueError):
    """``NaN``, ``Infinity`` or ``-Infinity`` where a report holds a
    number: its text is the failure (the DETAIL) of the
    ``provenance-report-malformed`` line of output that is not JSON."""


class Number(str):
    """A JSON number, its text as the document spells it."""

    __slots__ = ()


def parse_json(raw: bytes) -> Any:
    """*raw* parsed as JSON, every number a :class:`Number`. Bytes, not
    text: a UTF-8 byte order mark is dropped, as the JSON readers of the
    format accept it.

    Raises:
        ValueError: *raw* is not JSON (a :class:`json.JSONDecodeError`, or a
            :class:`UnicodeDecodeError` for bytes that are no UTF-8), or
            holds ``NaN``, ``Infinity`` or ``-Infinity``, which Python's
            parser accepts and JSON does not (:class:`NotJsonNumber`).
        RecursionError: It nests too deeply to parse.
    """
    return json.loads(
        raw, parse_float=Number, parse_int=Number, parse_constant=_no_constant
    )


def _no_constant(name: str) -> NoReturn:
    """Refuse the constant *name* (``NaN``, ``Infinity``, ``-Infinity``).

    Raises:
        NotJsonNumber: Always.
    """
    raise NotJsonNumber(f"{name} is no JSON number")


def text_safe(value: Any) -> tuple[Any, bool]:
    """*value*, parsed JSON, with each lone surrogate of its keys and
    strings written as the six characters ``\\udXXX``
    (:func:`~pitloom.core.untrusted_text.escape_lone_surrogates`), and
    whether one was: a :class:`Number` is kept as it is (the shared walker
    of :mod:`pitloom.core.untrusted_text` would make it plain text, which a
    number check refuses). Lists and objects are copied only when changed."""
    if isinstance(value, str) and not isinstance(value, Number):
        shown = escape_lone_surrogates(value)
        return shown, shown != value
    if isinstance(value, list):
        return _text_safe_list(value)
    if isinstance(value, dict):
        return _text_safe_dict(value)
    return value, False


def _text_safe_list(value: list[Any]) -> tuple[Any, bool]:
    """:func:`text_safe` of a list: a new one when an item changed."""
    pairs = [text_safe(item) for item in value]
    if not any(changed for _, changed in pairs):
        return value, False
    return [item for item, _ in pairs], True


def _text_safe_dict(value: dict[Any, Any]) -> tuple[Any, bool]:
    """:func:`text_safe` of an object: a new one when a key or a value
    changed; of two keys that write to one text, the later stays, as a
    JSON parser keeps a repeated key."""
    entries = [(text_safe(k), text_safe(v)) for k, v in value.items()]
    if not any(k_changed or v_changed for (_, k_changed), (_, v_changed) in entries):
        return value, False
    return {k: v for (k, _), (v, _) in entries}, True


def json_text(value: object) -> str:
    """*value*, parsed by :func:`parse_json`, as JSON text: a number as the
    document spells it, a string quoted, an object's keys sorted."""
    if isinstance(value, Number):
        return str(value)
    if isinstance(value, list):
        return "[" + ",".join(json_text(item) for item in value) + "]"
    if isinstance(value, dict):
        items = sorted(value.items())
        return "{" + ",".join(f"{json.dumps(k)}:{json_text(v)}" for k, v in items) + "}"
    return json.dumps(value)


class Table:
    """A JSON object of a report at the key path *path*, read by type; a
    refusal names the report *shown*.

    Raises:
        ReportShapeError: *data* is no JSON object; every typed read raises
            it for a value of another type.
    """

    def __init__(self, data: object, path: str, shown: str) -> None:
        self.where: str = path
        self.shown: str = shown
        if not isinstance(data, dict):
            self.refuse(None)
        self._data: Mapping[str, Any] = data

    def refuse(self, key: str | None) -> NoReturn:
        """Refuse the value at *key* of this table, or the table itself
        (``None``): the one place a report's shape is refused.

        Raises:
            ReportShapeError: Always, naming the key's path.
        """
        raise ReportShapeError(self.where if key is None else self.key(key))

    def key(self, key: str) -> str:
        """*key*'s path below this table."""
        return key if self.where == "top level" else f"{self.where}.{key}"

    def has(self, key: str) -> bool:
        """Whether the table holds *key*, whatever its value."""
        return key in self._data

    def table(self, key: str) -> Table | None:
        """The object at *key*; ``None`` for ``null`` or absent."""
        if self._data.get(key) is None:
            return None
        return self.required_table(key)

    def required_table(self, key: str) -> Table:
        """The object at *key*, which the report must hold."""
        return Table(self._data.get(key), self.key(key), self.shown)

    def text(self, key: str, *, required: bool = False) -> str | None:
        """The string at *key* (a required one not empty)."""
        value = self._data.get(key)
        if value is None and not required:
            return None
        if not isinstance(value, str) or isinstance(value, Number):
            self.refuse(key)
        if required and not value.strip():
            self.refuse(key)
        return value

    def flag(self, key: str) -> bool | None:
        """The ``true`` or ``false`` at *key*; ``None`` for ``null`` or
        absent."""
        value = self._data.get(key)
        if value is None:
            return None
        if not isinstance(value, bool):
            self.refuse(key)
        return value

    def number(self, key: str, *, most: int) -> str | None:
        """The number at *key*, as spelt; ``None`` for one spelt with over
        *most* characters. One no float holds (``1e999``) is refused: the
        kit writes a float."""
        value = self._data.get(key)
        if value is None:
            return None
        if not isinstance(value, Number):
            self.refuse(key)
        if len(value) > most:
            return None
        if not math.isfinite(float(value)):
            self.refuse(key)
        return str(value)

    def items(
        self, key: str, *, required: bool = False, matches: bool = False
    ) -> list[Any]:
        """The list at *key*, its first :data:`REPORT_ENTRIES_MAX` entries,
        or with *matches* (a scan's matches) its first
        :data:`SCAN_MATCHES_MAX` (more: one ``over-cap`` ``WARNING:`` naming
        the report); ``[]`` for ``null`` or absent, unless *required*."""
        cap = SCAN_MATCHES_CAP if matches else REPORT_ENTRIES_CAP
        value = self._data.get(key)
        if value is None and not required:
            return []
        if not isinstance(value, list):
            self.refuse(key)
        if len(value) > cap.limit:
            outcome = f"the first {cap.limit} of {self.key(key)} kept"
            warn_over_cap(log, cap, self.shown, outcome)
            return value[: cap.limit]
        return value

    def raw(self, key: str) -> object:
        """The value at *key* as parsed, unchecked (``None`` when absent)."""
        return self._data.get(key)
