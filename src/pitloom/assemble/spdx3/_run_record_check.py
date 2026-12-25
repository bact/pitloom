# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules a run record read from a fragment must meet before a merge
adopts it: the keys of ``run/1`` and no other (an old plural key, such as
``settings``, is malformed: the schema is unreleased, so no alias), each
setting of a known name with a value of its shape, each default a known
field's claim that the default check passes with ``applies_to`` from the
words that field's default may name, a scope (always: a record without one
is malformed, O-18) of a namespace and a list of ids, and, when given, what
was asked for and not written (``asked``): an address, with the version or
revision asked for.

A default of a field that no default is known for is taken for one a later
Pitloom added too: it does not make the record malformed when its name is
of the shape of a field's (:data:`DEFAULT_FIELD_PATTERN`) and it is a map,
whatever that map holds. :func:`known_defaults` leaves it out, so a merge
neither adopts nor checks it.

A word of a closed list that a later Pitloom added
(:mod:`pitloom.core.claim.later_words`) does not make a default malformed.

A setting of another name is taken for one a later Pitloom added: a new
setting keeps the schema's version (ruled 2026-12-09: step 9, Q5 C). It does
not make the record malformed when its name is a property name and its value
a text the record may hold; :func:`unknown_settings` lists such names.

See also: :mod:`pitloom.assemble.spdx3._run_record_merge` (the caller) and
:mod:`pitloom.assemble.spdx3._run_record` (the writer).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Final

from pitloom.assemble.spdx3._run_record import DEFAULTS
from pitloom.core import claim as cm
from pitloom.core.claim.class_problems import blocking
from pitloom.core.claim.later_words import (
    LaterWord,
    claim_record_words,
    is_later_word,
    made_in_claim,
    standing,
)
from pitloom.core.output_settings import OUTPUT_SETTING_SHAPES
from pitloom.core.run_settings import (
    MODEL_READERS_ALL,
    MODEL_READERS_SAFE_ONLY,
    SECONDS_PATTERN,
    SETTING_DATASET_HASH_SIZE,
    SETTING_FIXED,
    SETTING_HUB_FETCH_LIMIT,
    SETTING_HUB_TIMEOUT,
    SETTING_LICENSE_FILE_LIMIT,
    SETTING_MODEL_EXTRACT_SIZE,
    SETTING_MODEL_READER,
    SETTING_READER_FIELD_LIMIT,
    SETTING_READER_MODEL_LIMIT,
    SETTING_SIZE_NUMBER_LIMIT,
    SIZE_PATTERN,
    run_record_id,
    run_record_text,
)

__all__ = [
    "ASKED_KEY",
    "ASKED_KEYS",
    "DEFAULT_FIELDS",
    "DEFAULT_FIELD_MAX",
    "DEFAULT_FIELD_PATTERN",
    "DEFAULT_WORDS",
    "RUN_RECORD_KEYS",
    "SCOPE_KEYS",
    "SETTING_VALUE_SHAPES",
    "UNKNOWN_SETTING_MAX",
    "UNKNOWN_SETTING_PATTERN",
    "known_defaults",
    "run_record_is_valid",
    "unknown_settings",
]

#: The key of what was asked for and not written.
ASKED_KEY: Final = "asked"
#: The keys of a run record, of its ``scope`` and of its ``asked``.
RUN_RECORD_KEYS: Final = frozenset(
    {"schema", "kind", "setting", "default", "scope", ASKED_KEY}
)
SCOPE_KEYS: Final = frozenset({"namespace", "element"})
ASKED_KEYS: Final = frozenset({"target", "version", "revision"})
_SIZE: Final = re.compile(SIZE_PATTERN)
_FIXED: Final = re.compile(SETTING_FIXED)
#: The shape of each setting's value, matched whole.
SETTING_VALUE_SHAPES: Final[Mapping[str, re.Pattern[str]]] = {
    SETTING_DATASET_HASH_SIZE: _SIZE,
    SETTING_HUB_FETCH_LIMIT: _FIXED,
    SETTING_HUB_TIMEOUT: re.compile(SECONDS_PATTERN),
    SETTING_LICENSE_FILE_LIMIT: _FIXED,
    SETTING_MODEL_EXTRACT_SIZE: _SIZE,
    SETTING_MODEL_READER: re.compile(f"{MODEL_READERS_ALL}|{MODEL_READERS_SAFE_ONLY}"),
    SETTING_READER_FIELD_LIMIT: _FIXED,
    SETTING_READER_MODEL_LIMIT: _FIXED,
    SETTING_SIZE_NUMBER_LIMIT: _FIXED,
    **{name: re.compile(shape) for name, shape in OUTPUT_SETTING_SHAPES.items()},
}
#: The name of a setting: snake_case, of at most
#: :data:`UNKNOWN_SETTING_MAX` characters.
UNKNOWN_SETTING_PATTERN: Final = r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*"
UNKNOWN_SETTING_MAX: Final = 64
_UNKNOWN_SETTING: Final = re.compile(UNKNOWN_SETTING_PATTERN)
#: The fields a default may be written for.
DEFAULT_FIELDS: Final = frozenset(DEFAULTS)
#: The words of ``applies_to`` each field's default may name.
DEFAULT_WORDS: Final = {name: d.applies_to for name, d in DEFAULTS.items()}
#: The name of a field a later Pitloom may write a default for: snake_case,
#: with dots between the parts of a nested one (``extra_data.hf.url``), of at
#: most :data:`DEFAULT_FIELD_MAX` characters.
DEFAULT_FIELD_PATTERN: Final = r"[a-z][a-z0-9]*(?:[_.][a-z0-9]+)*"
DEFAULT_FIELD_MAX: Final = 64
_DEFAULT_FIELD: Final = re.compile(DEFAULT_FIELD_PATTERN)


def _setting_valid(name: str, value: object) -> bool:
    shape = SETTING_VALUE_SHAPES.get(name)
    if shape is None:
        return (
            len(name) <= UNKNOWN_SETTING_MAX
            and _UNKNOWN_SETTING.fullmatch(name) is not None
            and run_record_text(value)
        )
    return isinstance(value, str) and shape.fullmatch(value) is not None


def _settings_valid(setting: object) -> bool:
    return isinstance(setting, dict) and all(
        _setting_valid(name, value) for name, value in setting.items()
    )


def unknown_settings(statement: Mapping[str, Any]) -> tuple[str, ...]:
    """The names of the settings of *statement*, a valid run record
    (:func:`run_record_is_valid`), that this version does not know,
    sorted."""
    return tuple(sorted(set(statement["setting"]) - set(SETTING_VALUE_SHAPES)))


def known_defaults(
    statement: Mapping[str, Any],
) -> tuple[dict[str, Any], tuple[str, ...]]:
    """*statement*, a valid run record (:func:`run_record_is_valid`), less
    the defaults of fields this version does not know, and the names of
    those, sorted."""
    defaults = statement["default"]
    kept = {name: defaults[name] for name in defaults if name in DEFAULT_FIELDS}
    return {**statement, "default": kept}, tuple(sorted(set(defaults) - set(kept)))


def _default_valid(name: str, record: object) -> bool:
    if not isinstance(record, dict):
        return False
    if name not in DEFAULT_FIELDS:
        return (
            len(name) <= DEFAULT_FIELD_MAX
            and _DEFAULT_FIELD.fullmatch(name) is not None
        )
    words = record.get("applies_to")
    if not (
        isinstance(words, list)
        and words
        and all(isinstance(w, str) for w in words)
        and words == sorted(set(words))
        and all(w in DEFAULT_WORDS[name] or is_later_word(w) for w in words)
    ):
        return False
    rest = _claim_part(record)
    parsed = cm.parse_claim_record(rest, field=name)
    words = claim_record_words(rest)
    found = made_in_claim(cm.default_problems(parsed.claim), rest, words)
    return not blocking(standing((*parsed.problems, *found), words))


def _claim_part(record: Mapping[str, Any]) -> dict[str, Any]:
    """The claim record of a default *record*: less its ``applies_to``."""
    return {k: v for k, v in record.items() if k != "applies_to"}


def default_words(statement: Mapping[str, Any]) -> tuple[LaterWord, ...]:
    """The words a later Pitloom added that the claims of the defaults of a
    run record *statement* hold (``applies_to`` not among them)."""
    defaults = statement.get("default")
    found: list[LaterWord] = []
    for record in defaults.values() if isinstance(defaults, dict) else ():
        if isinstance(record, dict):
            found += claim_record_words(_claim_part(record))
    return tuple(found)


def _scope_valid(scope: object) -> bool:
    if not isinstance(scope, dict) or set(scope) - SCOPE_KEYS:
        return False
    if "namespace" in scope and not run_record_id(scope["namespace"]):
        return False
    listed = scope.get("element", [])
    return isinstance(listed, list) and all(run_record_id(i) for i in listed)


def _asked_valid(asked: object) -> bool:
    """Whether *asked* names an address (``target``) and holds nothing but
    it and the version or revision asked for, each a printable text of a
    bounded length."""
    if not isinstance(asked, dict) or set(asked) - ASKED_KEYS:
        return False
    return "target" in asked and all(run_record_text(v) for v in asked.values())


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
