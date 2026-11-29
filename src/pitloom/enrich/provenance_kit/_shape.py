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
passes for a string. A list longer than :data:`REPORT_ENTRIES_CAP` keeps its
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
import re
from collections.abc import Mapping
from typing import Any, Final

from pitloom.core.untrusted_text import escape_lone_surrogates
from pitloom.messages.files import Cap, warn_over_cap
from pitloom.messages.provenance_kit import not_a_report_error

__all__ = [
    "REPORT_ENTRIES_CAP",
    "Number",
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
REPORT_ENTRIES_CAP: Final = Cap(REPORT_ENTRIES_MAX, "entry", "provenance-report")

#: The text of a whole number: no sign but ``-``, no fraction, at most 19
#: digits (an ``int64``; a count past it is no count the kit writes).
_WHOLE: Final = re.compile(r"-?[0-9]{1,19}")


class Number(str):
    """A JSON number, its text as the document spells it."""

    __slots__ = ()


def parse_json(raw: bytes) -> Any:
    """*raw* parsed as JSON, every number a :class:`Number`. Bytes, not
    text: a UTF-8 byte order mark is dropped, as the JSON readers of the
    format accept it.

    Raises:
        ValueError: *raw* is not JSON (a :class:`json.JSONDecodeError`, or a
            :class:`UnicodeDecodeError` for bytes that are no UTF-8).
        RecursionError: It nests too deeply to parse.
    """
    return json.loads(raw, parse_float=Number, parse_int=Number, parse_constant=Number)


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
        pitloom.messages.CodedValueError: *data* is no JSON object
            (``provenance-report-malformed``).
    """

    def __init__(self, data: object, path: str, shown: str) -> None:
        self.path: str = path
        self.shown: str = shown
        if not isinstance(data, dict):
            raise not_a_report_error(self.shown, self.place(None))
        self._data: Mapping[str, Any] = data

    def place(self, key: str | None) -> str:
        """The key path of *key* in this table, or the table's own
        (``None``)."""
        return self.path if key is None else self.key(key)

    def key(self, key: str) -> str:
        """*key*'s path below this table."""
        return key if self.path == "top level" else f"{self.path}.{key}"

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
            raise not_a_report_error(self.shown, self.place(key))
        if required and not value.strip():
            raise not_a_report_error(self.shown, self.place(key))
        return value

    def number(self, key: str) -> str | None:
        """The number at *key*, as spelt."""
        value = self._data.get(key)
        if value is None:
            return None
        if not isinstance(value, Number):
            raise not_a_report_error(self.shown, self.place(key))
        return str(value)

    def whole(self, key: str) -> int | None:
        """The whole number at *key*."""
        text = self.number(key)
        if text is None:
            return None
        if _WHOLE.fullmatch(text) is None:
            raise not_a_report_error(self.shown, self.place(key))
        return int(text)

    def flag(self, key: str) -> bool | None:
        """The boolean at *key*."""
        value = self._data.get(key)
        if value is None:
            return None
        if not isinstance(value, bool):
            raise not_a_report_error(self.shown, self.place(key))
        return value

    def items(self, key: str, *, required: bool = False) -> list[Any]:
        """The list at *key*, its first :data:`REPORT_ENTRIES_MAX` entries
        (more: one ``over-cap`` ``WARNING:`` naming the report);
        ``[]`` for ``null`` or absent, unless *required*."""
        value = self._data.get(key)
        if value is None and not required:
            return []
        if not isinstance(value, list):
            raise not_a_report_error(self.shown, self.place(key))
        if len(value) > REPORT_ENTRIES_MAX:
            outcome = f"the first {REPORT_ENTRIES_MAX} of {self.key(key)} kept"
            warn_over_cap(log, REPORT_ENTRIES_CAP, self.shown, outcome)
            return value[:REPORT_ENTRIES_MAX]
        return value

    def texts(self, key: str) -> tuple[str, ...] | None:
        """The list of strings at *key*; ``None`` for ``null`` or absent."""
        if self._data.get(key) is None:
            return None
        found = self.items(key)
        if not all(isinstance(v, str) and not isinstance(v, Number) for v in found):
            raise not_a_report_error(self.shown, self.place(key))
        return tuple(found)

    def raw(self, key: str) -> object:
        """The value at *key* as parsed, unchecked (``None`` when absent)."""
        return self._data.get(key)
