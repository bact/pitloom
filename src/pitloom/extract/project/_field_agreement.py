# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""When two metadata sources agree on a field, and how a disagreement is
recorded in :attr:`~pitloom.core.project.ProjectMetadata.field_conflicts`:
the rule for the name, version and licence (the description, authors and URLs
of ``setup.py`` and ``setup.cfg`` have their own,
:mod:`pitloom.extract.project._setuptools_conflicts`).

See also: :mod:`pitloom.extract.project._installed_reconcile` (static vs
in-tree installed metadata),
:mod:`pitloom.extract.project._setuptools_conflicts` (``setup.py`` vs
``setup.cfg``) and :mod:`pitloom.core.field_conflict` (what is held for a
conflict).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from packaging.utils import canonicalize_name

from pitloom.core.field_conflict import FieldConflict, with_conflict
from pitloom.core.internal_error import reraise_internal
from pitloom.core.project import ProjectMetadata
from pitloom.core.value_strength import (
    FieldType,
    Stated,
    Strength,
    classify,
    gives_way_to,
)
from pitloom.extract._license_classify import same_licence
from pitloom.extract.lock.common import is_same_version
from pitloom.logging_config import one_line

#: The longest value a ``WARNING:`` quotes.
_SHOWN_CHARS = 200


def shown_value(raw: Any) -> str:
    """*raw*'s repr for a ``WARNING:``, on one line, cut to
    :data:`_SHOWN_CHARS`."""
    try:
        text = repr(raw)
    except ValueError as exc:  # an int over sys.get_int_max_str_digits()
        reraise_internal(exc)
        text = f"<{type(raw).__name__}>"
    return one_line(text, limit=_SHOWN_CHARS)


def conflict_text(value: object) -> str:
    """One side of a conflict, for the line that says it: a string as it
    is, ``None`` as the empty string it compares as (:func:`values_agree`),
    anything else as :func:`shown_value` writes it."""
    if value is None:
        return ""
    return value if isinstance(value, str) else shown_value(value)


#: Fields checked for a genuine disagreement between two sources: a real
#: conflict is recorded (never silently substituted).
CONFLICT_CHECKED_FIELDS = frozenset({"version", "license_name"})

#: Fields only ever gap-filled from installed metadata -- equality semantics
#: are too fuzzy to flag as a conflict (e.g. ``Summary`` free text), or no
#: element holds the value, so no conflict is recorded for it
#: (``requires_python``; ruled 2026-12-08, Q8).
GAP_FILL_ONLY_FIELDS = frozenset({"description", "keywords", "urls", "requires_python"})


_FIELD_COMPARATORS: dict[str, Callable[[str, str], bool]] = {
    "name": lambda a, b: canonicalize_name(a) == canonicalize_name(b),  # PEP 503
    "version": is_same_version,
    # Same licence once classified, the rule the declared vs concluded check
    # uses; that a placeholder never conflicts is disagree()'s rule.
    "license_name": same_licence,
}


#: The field type (:mod:`pitloom.core.value_strength`) of each field
#: :func:`values_agree` compares.
_FIELD_TYPES: dict[str, FieldType] = {
    "name": "name",
    "version": "version",
    "license_name": "licence",
}


def stated(field_name: str, value: str | None) -> Stated[str] | None:
    """*value* of *field_name* (``name`` or one of
    :data:`CONFLICT_CHECKED_FIELDS`) as a source states it, with its
    strength; ``None`` when it is absent: no value, or an empty or blank
    one, which no format read for these fields gives a meaning
    (value-strength.md, rule 1). A reader may hold a value a source states
    as empty as ``None`` with its provenance recorded; it is absent all the
    same."""
    return classify(_FIELD_TYPES[field_name], value)


def gives_way(field_name: str, held: str | None, other: str | None) -> bool:
    """Whether *held*, one source's value of *field_name*, is a placeholder
    that gives way to *other*, another source's value that is real or
    none (value-strength.md, rule 2: a placeholder is not a claim, so it
    never wins over one). Two placeholders: ``False``, the order of the
    sources settles it."""
    return gives_way_to(_FIELD_TYPES[field_name], held, other)


def disagree(field_name: str, a: str | None, b: str | None) -> bool:
    """Whether *a* and *b*, two sources' values of *field_name*, are a
    conflict: each is stated (:func:`stated`; an absent source is never a
    candidate, conflict.md, "What is recorded", item 4), neither is a
    placeholder (value-strength.md, rule 2: a placeholder never conflicts
    with a real value, and two placeholders say nothing to disagree on;
    conflict.md, item 2: a placeholder that gave way is never a conflict;
    ruled 2026-12-22, "UNKNOWN never conflicts") and they do not agree
    (:func:`values_agree`). A licence that names only a family of the other
    is settled before
    (:func:`~pitloom.extract.project._licence_family.settle_family`). Which
    value stands where one is a placeholder is
    :func:`gives_way`."""
    first, second = stated(field_name, a), stated(field_name, b)
    if first is None or second is None:
        return False
    if Strength.PLACEHOLDER in (first.strength, second.strength):
        return False
    return not values_agree(field_name, a, b)


def values_agree(field_name: str, a: str | None, b: str | None) -> bool:
    """Whether *a* and *b* are the same value of *field_name* (``name`` or
    one of :data:`CONFLICT_CHECKED_FIELDS`) as the ecosystem compares it,
    ``None`` compared as ``""``."""
    return _FIELD_COMPARATORS[field_name](a or "", b or "")


def add_conflict(metadata: ProjectMetadata, key: str, conflict: FieldConflict) -> None:
    """Record *conflict* under *key* in *metadata*'s ``field_conflicts``,
    after any already recorded there
    (:func:`~pitloom.core.field_conflict.with_conflict`). The tuple held is
    replaced, never changed in place: a shallow copy of the metadata may
    share it."""
    held = metadata.field_conflicts.get(key, ())
    metadata.field_conflicts[key] = with_conflict(held, conflict)
