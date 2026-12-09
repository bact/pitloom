# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules a run record read from a fragment must meet before a merge
adopts it: the keys of ``run/1`` and no other (an old plural key, such as
``settings``, is malformed: the schema is unreleased, so no alias), each
setting a known name with a value of its shape, each default a known
field's claim that the default check passes with ``applies_to`` from the
closed list, a scope (always: a record without one is malformed, O-18) of
a namespace and a list of ids, and, when given, what was asked for and not
written (``asked``): an address, with the version or revision asked for.

See also: :mod:`pitloom.assemble.spdx3._run_record_merge` (the caller) and
:mod:`pitloom.assemble.spdx3._run_record` (the writer).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Final

from pitloom.core import claim as cm
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.run_settings import (
    APPLIES_TO_WORDS,
    MODEL_READERS_ALL,
    MODEL_READERS_SAFE_ONLY,
    RUN_RECORD_TEXT_MAX,
    SETTING_DATASET_HASH_SIZE,
    SETTING_FIXED,
    SETTING_HUB_FETCH_LIMIT,
    SETTING_HUB_TIMEOUT,
    SETTING_MODEL_EXTRACT_SIZE,
    SETTING_MODEL_READER,
    SETTING_SIZE_NUMBER_LIMIT,
)

__all__ = [
    "ASKED_KEY",
    "ASKED_KEYS",
    "RUN_RECORD_KEYS",
    "SCOPE_KEYS",
    "run_record_is_valid",
]

#: The key of what was asked for and not written.
ASKED_KEY: Final = "asked"
#: The keys of a run record, of its ``scope`` and of its ``asked``.
RUN_RECORD_KEYS: Final = frozenset(
    {"schema", "kind", "setting", "default", "scope", ASKED_KEY}
)
SCOPE_KEYS: Final = frozenset({"namespace", "element"})
ASKED_KEYS: Final = frozenset({"target", "version", "revision"})
_SIZE: Final = re.compile(r"[0-9]{1,20} B")
_FIXED: Final = re.compile(SETTING_FIXED)
#: The shape of each setting's value.
_SETTING_VALUES: Final[Mapping[str, re.Pattern[str]]] = {
    SETTING_DATASET_HASH_SIZE: _SIZE,
    SETTING_HUB_FETCH_LIMIT: _FIXED,
    SETTING_HUB_TIMEOUT: re.compile(r"[0-9]{1,6} s"),
    SETTING_MODEL_EXTRACT_SIZE: _SIZE,
    SETTING_MODEL_READER: re.compile(f"{MODEL_READERS_ALL}|{MODEL_READERS_SAFE_ONLY}"),
    SETTING_SIZE_NUMBER_LIMIT: _FIXED,
}
#: The fields a default may be written for.
_DEFAULT_FIELDS: Final = frozenset({VERIFIED_USING_FIELD})
#: The longest id or namespace a scope may name, in characters.
_MAX_ID_CHARS: Final = RUN_RECORD_TEXT_MAX


def _settings_valid(setting: object) -> bool:
    if not isinstance(setting, dict):
        return False
    return all(
        isinstance(value, str)
        and name in _SETTING_VALUES
        and _SETTING_VALUES[name].fullmatch(value) is not None
        for name, value in setting.items()
    )


def _default_valid(name: object, record: object) -> bool:
    if name not in _DEFAULT_FIELDS or not isinstance(record, dict):
        return False
    words = record.get("applies_to")
    if not (
        isinstance(words, list)
        and words
        and words == sorted(set(words))
        and all(isinstance(w, str) and w in APPLIES_TO_WORDS for w in words)
    ):
        return False
    rest = {k: v for k, v in record.items() if k != "applies_to"}
    parsed = cm.parse_claim_record(rest, field=str(name))
    return not parsed.problems and not cm.default_problems(parsed.claim)


def _one_id(value: object) -> bool:
    return (
        isinstance(value, str)
        and 0 < len(value) <= _MAX_ID_CHARS
        and value.isprintable()
        and value.isascii()
    )


def _scope_valid(scope: object) -> bool:
    if not isinstance(scope, dict) or set(scope) - SCOPE_KEYS:
        return False
    if "namespace" in scope and not _one_id(scope["namespace"]):
        return False
    listed = scope.get("element", [])
    return isinstance(listed, list) and all(_one_id(i) for i in listed)


def _asked_valid(asked: object) -> bool:
    """Whether *asked* names an address (``target``) and holds nothing but
    it and the version or revision asked for, each a printable text of a
    bounded length."""
    if not isinstance(asked, dict) or set(asked) - ASKED_KEYS:
        return False
    return "target" in asked and all(
        isinstance(value, str)
        and 0 < len(value) <= _MAX_ID_CHARS
        and value.isprintable()
        for value in asked.values()
    )


def run_record_is_valid(statement: Mapping[str, Any]) -> bool:
    """Whether *statement*, a ``run/1`` statement read from a fragment,
    meets the rules of the module."""
    if set(statement) - RUN_RECORD_KEYS or statement.get("kind") != cm.RUN_KIND:
        return False
    defaults = statement.get("default")
    if not _settings_valid(statement.get("setting")) or not isinstance(defaults, dict):
        return False
    if not all(_default_valid(name, record) for name, record in defaults.items()):
        return False
    if ASKED_KEY in statement and not _asked_valid(statement[ASKED_KEY]):
        return False
    return "scope" in statement and _scope_valid(statement["scope"])
