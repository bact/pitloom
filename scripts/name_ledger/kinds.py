# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The kinds of name the ledger lists: how a name of each is spelt, and
the page that lists it.

See also: :mod:`scripts.name_ledger.names` and
:mod:`scripts.name_ledger.spelling`.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Final

__all__ = ["KINDS", "PAGES", "Kind", "Style", "kind_of", "of_vocabulary"]


class Style(Enum):
    """How a name is spelt."""

    KEY = "snake_case, singular"
    LINE_KEY = "the JSON key, each word with a capital, joined by hyphens; singular"
    FIELD = "snake_case, singular, each part between dots"
    WORD = "kebab-case"
    ADDRESS = "the address of a schema, with its version"
    FREE = "free text"


#: The pages, by file name, with their titles.
PAGES: Final = {
    "keys.md": "Keys and markers",
    "words.md": "Words of the closed lists",
    "settings.md": "Settings of a run record",
    "fields.md": "Field names",
}


@dataclass(frozen=True)
class Kind:
    """One kind: its *title*, the *page* that lists it, its *style*, and
    whether a name of it is a value (not a key)."""

    title: str
    page: str
    style: Style
    value: bool = False


CLAIM_KEY: Final = "claim-key"
RECORD_KEY: Final = "record-key"
SLOT: Final = "slot"
MARKER: Final = "marker"
PREFIX: Final = "comment-prefix"
RECORD_KIND: Final = "record-kind"
CRITERION: Final = "criterion"
VALUE_TYPE: Final = "value-type"
ROLE: Final = "role"
SETTING: Final = "setting"
SETTING_VALUE: Final = "setting-value"
DEFAULT: Final = "default"
APPLIES_TO: Final = "applies-to"
FIELD: Final = "field"
_VOCABULARY: Final = "word-"

KINDS: Final[dict[str, Kind]] = {
    CLAIM_KEY: Kind("Key of a claim string", "keys.md", Style.LINE_KEY),
    RECORD_KEY: Kind("Key of a JSON record", "keys.md", Style.KEY),
    SLOT: Kind("Slot of a conflict record", "keys.md", Style.KEY),
    MARKER: Kind("Schema marker", "keys.md", Style.ADDRESS),
    PREFIX: Kind("Prefix of a comment line", "keys.md", Style.FREE),
    RECORD_KIND: Kind("Kind of a record", "keys.md", Style.WORD, value=True),
    CRITERION: Kind("Criterion of a unification", "keys.md", Style.WORD, value=True),
    VALUE_TYPE: Kind("Word of `value_type`", "keys.md", Style.WORD, value=True),
    ROLE: Kind("Word of `role` in `conflict/1`", "keys.md", Style.WORD, value=True),
    SETTING: Kind("Setting", "settings.md", Style.KEY),
    SETTING_VALUE: Kind(
        "Word of a setting's value", "settings.md", Style.WORD, value=True
    ),
    DEFAULT: Kind("Field of a default", "settings.md", Style.FIELD),
    APPLIES_TO: Kind("Word of `applies_to`", "settings.md", Style.WORD, value=True),
    FIELD: Kind("Field name", "fields.md", Style.FIELD),
}


def of_vocabulary(name: str) -> str:
    """The kind of the words of the vocabulary *name*."""
    return f"{_VOCABULARY}{name}"


def kind_of(name: str) -> Kind:
    """The kind *name*: one of :data:`KINDS`, or that of the words of a
    vocabulary.

    Raises:
        ValueError: There is no such kind.
    """
    if name.startswith(_VOCABULARY):
        words = name.removeprefix(_VOCABULARY)
        return Kind(f"Word of `{words}`", "words.md", Style.WORD, value=True)
    if name not in KINDS:
        raise ValueError(f"no kind {name!r}")
    return KINDS[name]
