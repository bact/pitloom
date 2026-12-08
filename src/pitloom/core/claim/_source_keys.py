# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The keys of a source as the string of a claim and of a source outcome
write them, and the text of a ``Location``.

See also: :mod:`pitloom.core.claim._string` (the claim string) and
:mod:`pitloom.core.claim._outcome` (the outcome string), which take a
source's keys from :func:`source_values` alone.
"""

from __future__ import annotations

from typing import Final

from pitloom.core.claim._records import SourceRef

__all__ = ["location_text", "optional_values", "source_values"]

#: How the keys of a tuple ``Location`` are joined in one text.
_KEY_SEPARATOR: Final = ", "


def optional_values(value: str | None) -> tuple[str, ...]:
    """*value* as the values of its key: none for ``None``."""
    if value is None:
        return ()
    return (value,)


def _location_values(location: str | tuple[str, ...] | None) -> tuple[str, ...]:
    """The keys of *location*: a tuple's own, one string's, none for
    ``None``."""
    if isinstance(location, tuple):
        return location
    return optional_values(location)


def source_values(source: SourceRef | None) -> dict[str, tuple[str, ...]]:
    """The keys of *source* as a string writes them, ``Source``, ``Kind``,
    ``Location`` (a tuple's keys) and ``Container``, each with its values
    (none when not written; every one with no source): the one place a
    claim and a source outcome
    (:func:`pitloom.core.claim._outcome.outcome_string`) take them from."""
    if source is None:
        return {"Source": (), "Kind": (), "Location": (), "Container": ()}
    return {
        "Source": (source.label,),
        "Kind": optional_values(source.kind),
        "Location": _location_values(source.location),
        "Container": optional_values(source.container),
    }


def location_text(location: str | tuple[str, ...] | None) -> str | None:
    """*location* as one text: a tuple's keys joined by ``", "`` (as the
    string writes them), a string as it is, ``None`` for none."""
    if isinstance(location, tuple):
        return _KEY_SEPARATOR.join(location)
    return location
