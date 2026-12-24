# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a name is spelt (owner, 2026-12-09): a key in snake_case and
singular; a word of a closed list in kebab-case; a word that names a
field, a slot or a setting as that key is spelt, also where it is a value.

See also: :mod:`scripts.name_ledger.kinds` (the style of each kind).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Final

from scripts.name_ledger import kinds
from scripts.name_ledger.kinds import Style, kind_of
from scripts.name_ledger.names import Name
from scripts.name_ledger.words import RUN_TIME

__all__ = ["keys_named", "spelling_problem"]

_KEY: Final = re.compile(r"[a-z][a-z0-9]*(_[a-z0-9]+)*")
_LINE_KEY: Final = re.compile(r"[A-Z][a-z]*(-[A-Z][a-z]*)*")
_WORD: Final = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
_ADDRESS: Final = re.compile(
    r"https://bact\.github\.io/pitloom/provenance/[a-z]+(-[a-z]+)*/[1-9][0-9]*"
)
#: The end of a word that is a plural, as far as a spelling can tell:
#: not ``class``, ``status`` or ``basis``.
_PLURAL: Final = re.compile(r"[a-z]*[^siu]s")
#: Words that end so and are none: a verb, a singular.
_NO_PLURAL: Final = frozenset({"agrees", "bias"})


def keys_named(names: Iterable[Name]) -> frozenset[str]:
    """The keys among *names* that a value can name: the fields, the slots
    and the settings."""
    held = (kinds.FIELD, kinds.SLOT, kinds.SETTING)
    return frozenset(name.name for name in names if name.kind in held)


def _key_problem(part: str, shape: re.Pattern[str], spelt: str) -> str | None:
    if shape.fullmatch(part) is None:
        return f"{part} is not {spelt}"
    last = re.split("[-_]", part)[-1].lower()
    if last in _NO_PLURAL or _PLURAL.fullmatch(last) is None:
        return None
    return f"{last} is a plural"


def _word_problem(word: str, keys: frozenset[str]) -> str | None:
    if word in keys:
        return None
    key = word.replace("-", "_")
    if key in keys:
        return f"it names the key {key}, so it is spelt as the key"
    return None if _WORD.fullmatch(word) else f"{word} is not kebab-case"


def spelling_problem(name: Name, keys: frozenset[str]) -> str | None:
    """What of the ruled spelling *name* breaks, or ``None``; *keys* are
    those a value can name (:func:`keys_named`)."""
    style = kind_of(name.kind).style
    if style is Style.WORD:
        return _word_problem(name.name, keys)
    if style is Style.ADDRESS:
        whole = _ADDRESS.fullmatch(name.name)
        return None if whole else "it is no address of a schema"
    if style is Style.LINE_KEY:
        key = name.name.removesuffix("-<n>")
        return _key_problem(key, _LINE_KEY, "in words with a capital")
    if style is Style.FREE:
        return None
    for part in name.name.split("."):
        problem = _key_problem(part, _KEY, "snake_case")
        if part != RUN_TIME and problem:
            return problem
    return None
