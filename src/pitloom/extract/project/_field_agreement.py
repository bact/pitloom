# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""When two metadata sources agree on a field, and how a disagreement is
recorded -- the one rule for every producer of
:attr:`~pitloom.core.project.ProjectMetadata.field_conflicts`.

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
from pitloom.extract._license import classify_license, is_weak_licence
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

#: Fields only ever gap-filled from a second source -- equality semantics
#: are too fuzzy to flag as a conflict (e.g. ``Summary`` free text), or no
#: element holds the value, so no conflict is recorded for it
#: (``requires_python``; ruled 2026-12-08, Q8).
GAP_FILL_ONLY_FIELDS = frozenset({"description", "keywords", "urls", "requires_python"})


def _license_equal(a: str, b: str) -> bool:
    """Same licence once classified (``mit`` == ``MIT``, ``GPL-2.0+`` ==
    ``GPL-2.0-or-later``, ``MIT License`` == ``MIT``,
    ``GNU Free Documentation License v1.3`` == ``GFDL-1.3``: LicenseID reads
    each as its id), the rule the declared vs concluded check uses.
    ``NOASSERTION``/``UNKNOWN`` is weak: it agrees with anything, a blank
    value too. A value that states none compares as empty."""
    if is_weak_licence(a) or is_weak_licence(b):
        return True
    first, second = (classify_license(v, warn=False) for v in (a, b))
    if first is None or second is None:
        return first is None and second is None
    return first.value == second.value


_FIELD_COMPARATORS: dict[str, Callable[[str, str], bool]] = {
    "name": lambda a, b: canonicalize_name(a) == canonicalize_name(b),  # PEP 503
    "version": is_same_version,
    "license_name": _license_equal,
}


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
