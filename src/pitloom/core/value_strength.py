# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The strength of a value a source states: a placeholder, an explicit
none or a real value; one classifier, one table of words by field type.

The fourth class, ``absent``, is Python's ``None``: :func:`classify` gives
``None`` for a value a source does not state (no value, or an empty or
blank text, which these field types give no meaning), so ``None`` means
absent only and a source's "none" is :attr:`Strength.NONE`, never ``None``.
The class names are those of the taxonomy's vocabulary
(:data:`pitloom.core.claim.VALUE_STRENGTHS`).

See also: :mod:`pitloom.core.placeholder_words` (a project's version and
name read through it), :mod:`pitloom.extract._license_classify` (the
licence classifier built on it), :mod:`pitloom.core.dataset_metadata`
(a dataset's text fields), :mod:`pitloom.core.base_model_words` (a stated
base model).
"""

from __future__ import annotations

import enum
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, Generic, Literal, TypeVar

__all__ = [
    "LICENCE_NOASSERTION",
    "LICENCE_NONE",
    "FieldType",
    "Stated",
    "Strength",
    "classify",
    "gives_way_to",
    "is_claim",
    "is_placeholder",
    "is_real",
    "overrides",
    "strength_of",
]


class Strength(enum.Enum):
    """What kind of statement a stated value is. No member for
    ``absent``: an absent value is ``None``."""

    #: Text that says "no information" and is no value: no claim, it gives
    #: way to any later real value or none.
    PLACEHOLDER = "placeholder"
    #: The source states that there is none: a claim, final.
    NONE = "none"
    #: Anything else.
    REAL = "real"


#: A value as its source states it.
_Value = TypeVar("_Value")


@dataclass(frozen=True)
class Stated(Generic[_Value]):
    """A value a source states, with its strength; *value* is as read,
    never rewritten (a placeholder keeps its spelling)."""

    strength: Strength
    value: _Value


#: The field types that have a row in the table.
FieldType = Literal[
    "licence",
    "name",
    "author",
    "email",
    "url",
    "description",
    "version",
    "pin",
    "dataset",
    "dataset-name",
    "base-model",
]

#: The SPDX licence words for "no assertion" and "none".
LICENCE_NOASSERTION: Final = "NOASSERTION"
LICENCE_NONE: Final = "NONE"
#: What setuptools writes for a field it has no value of, and reads back
#: as none (``setuptools._core_metadata``): exact, upper case.
_LEGACY_UNKNOWN: Final = "UNKNOWN"
#: What a card or a dataset file writes for "no information", in any case.
_NO_INFORMATION: Final = frozenset({"unknown", "noassertion", "n/a"})


def _as_written(text: str) -> str:
    """*text* in the letter case it is written in."""
    return text


@dataclass(frozen=True)
class _Words:
    """One field type's row: its placeholder and none words, compared
    after stripping the surrounding white space and folding with
    *fold*."""

    placeholder: frozenset[str]
    none: frozenset[str] = frozenset()
    fold: Callable[[str], str] = _as_written


#: Field type -> its words. A version's ``0.0.0`` (what setuptools writes
#: for a missing version) is a valid version, so no placeholder; nor is a
#: lower-case ``unknown`` (value-strength.md, "Placeholder words").
_WORDS: Final[dict[FieldType, _Words]] = {
    "licence": _Words(
        frozenset({LICENCE_NOASSERTION, _LEGACY_UNKNOWN}),
        frozenset({LICENCE_NONE}),
        str.upper,
    ),
    "name": _Words(frozenset({_LEGACY_UNKNOWN})),
    # One row of value-strength.md: the author, maintainer, e-mail and URL
    # fields of core metadata, which setuptools writes UNKNOWN for. A
    # maintainer's name is read with the author row.
    "author": _Words(frozenset({_LEGACY_UNKNOWN})),
    "email": _Words(frozenset({_LEGACY_UNKNOWN})),
    "url": _Words(frozenset({_LEGACY_UNKNOWN})),
    # A description, which setuptools writes UNKNOWN for too: read by the
    # ``setup.py``/``setup.cfg`` conflict check only.
    "description": _Words(frozenset({_LEGACY_UNKNOWN})),
    "version": _Words(frozenset({_LEGACY_UNKNOWN})),
    # The version of a dependency's ``===`` pin: the version's word, compared
    # as ``packaging`` compares arbitrary equality, ``str.lower`` (so
    # ``===unknown``, Hatchling's spelling of ``===UNKNOWN``, is the same pin).
    "pin": _Words(frozenset({_LEGACY_UNKNOWN.lower()}), fold=str.lower),
    # Any text field of a dataset card or a Croissant file; ``NONE`` is
    # none of its words (for its licence that is the licence row's).
    "dataset": _Words(_NO_INFORMATION, fold=str.casefold),
    # A dataset a model card's ``datasets`` names: ``none`` is no dataset.
    "dataset-name": _Words(_NO_INFORMATION, frozenset({"none"}), str.casefold),
    # A stated base model, and the word a card states its relation by: the
    # dataset row's words, and ``none``, there is no base model.
    "base-model": _Words(_NO_INFORMATION, frozenset({"none"}), str.casefold),
}


def classify(field_type: FieldType, raw: _Value | None) -> Stated[_Value] | None:
    """*raw*, a value a source states for a field of *field_type*, with its
    strength; ``None`` when it is absent: ``None``, or text that is empty
    or blank. Text is compared with the row's words after stripping;
    a value that is no text is real."""
    if raw is None:
        return None
    if not isinstance(raw, str):
        return Stated(Strength.REAL, raw)
    stripped = raw.strip()
    if not stripped:
        return None
    words = _WORDS[field_type]
    folded = words.fold(stripped)
    if folded in words.placeholder:
        return Stated(Strength.PLACEHOLDER, raw)
    if folded in words.none:
        return Stated(Strength.NONE, raw)
    return Stated(Strength.REAL, raw)


def strength_of(field_type: FieldType, raw: object) -> Strength | None:
    """The strength of *raw* (:func:`classify`); ``None`` when absent."""
    stated = classify(field_type, raw)
    return None if stated is None else stated.strength


def is_placeholder(field_type: FieldType, raw: object) -> bool:
    """Whether *raw* is one of *field_type*'s placeholder words."""
    return strength_of(field_type, raw) is Strength.PLACEHOLDER


def is_real(field_type: FieldType, raw: object) -> bool:
    """Whether *raw* states a real value of *field_type*: not absent, not
    a placeholder word and not a none word."""
    return strength_of(field_type, raw) is Strength.REAL


def is_claim(field_type: FieldType, raw: object) -> bool:
    """Whether *raw* is a claim of *field_type*: real or none, not absent
    and not a placeholder word."""
    return strength_of(field_type, raw) in (Strength.REAL, Strength.NONE)


def gives_way_to(field_type: FieldType, held: object, other: object) -> bool:
    """Whether *held*, one source's value of *field_type*, is a placeholder
    that gives way to *other*, another source's value for the same slot
    that is real or none (value-strength.md, rule 2: a placeholder is no
    claim, so it never wins over one, whichever source comes first). Two
    placeholders, or an absent side: ``False``, the order of the sources
    settles it."""
    return is_placeholder(field_type, held) and is_claim(field_type, other)


def overrides(field_type: FieldType, new: object, held: object) -> bool:
    """Whether *new*, a later source's value of *field_type* for a slot,
    takes the place of *held*, an earlier source's, where the later source
    wins (``project_urls`` over ``url``, a ``Project-URL`` over
    ``Home-page``): unless *new* is absent (rule 1: an empty value states
    nothing) while *held* is stated, or *new* is a placeholder that gives
    way to *held* (:func:`gives_way_to`)."""
    if strength_of(field_type, new) is None:
        return strength_of(field_type, held) is None
    return not gives_way_to(field_type, new, held)
