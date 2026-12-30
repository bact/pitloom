# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What one match of LicenseID (:class:`licenseid.Detection`) says: its
numbers and ids, the id it declares, whether it ranks first and whether its
text is changed.

See also: :mod:`pitloom.extract._license_statement` (the statement made of
it) and :mod:`pitloom.extract._license_text_match` (the ids of its text).
"""

from __future__ import annotations

from collections.abc import Sequence

from licenseid import Detection

from pitloom.extract._license_text_match import _first_ranked, _fragment, _same_text
from pitloom.extract._license_variant import open_name, variant_twins

__all__ = [
    "declared_id",
    "has_measured_words",
    "ids_of",
    "is_changed",
    "number_of",
    "ranked_first",
]


def number_of(value: object) -> float | None:
    """*value* as a float when it is a number (a bool is none)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def ids_of(value: object) -> tuple[str, ...] | None:
    """*value* as a tuple of ids when it is a list; else ``None``."""
    return tuple(str(i) for i in value) if isinstance(value, list) else None


def declared_id(lead: Detection) -> str | None:
    """The id the match *lead* declares: its own, or, when LicenseID guessed
    its variant (``variant_stated`` false), the bare id (:func:`open_name`);
    ``None`` when the variant is a guess and no bare id names the licence
    (the GFDL families)."""
    own = str(lead["expression"])
    if lead.get("variant_stated") is not False:
        return own
    named = open_name(own)
    if named != own:
        return named
    return (
        None
        if variant_twins(own.split(" WITH ", 1)[0]) or len(_same_text(lead)) > 1
        else own
    )


def ranked_first(rows: Sequence[Detection], gate: float) -> list[Detection]:
    """The matches of *rows* ranked first (:func:`_first_ranked`), in an
    order of Pitloom's own, never LicenseID's: a match whose variant the
    text states before one it does not, then by id."""
    return sorted(
        _first_ranked(rows, gate),
        key=lambda row: (row.get("variant_stated") is not True, str(row["expression"])),
    )


def is_changed(match: Detection) -> bool:
    """Whether *match* is a text match, no fragment, whose text LicenseID does
    not find whole in the input (``texts``). One with no ``similarity`` is an
    offer of licences (:func:`~pitloom.extract._license_notice.is_long_offer`)."""
    if match.get("method") != "text" or match.get("similarity") is None:
        return False
    held = set(ids_of(match.get("texts")) or ())
    return held.isdisjoint(_same_text(match)) and not _fragment(match)


def has_measured_words(match: Detection) -> bool:
    """Whether the words of the text *match* is of may differ from its
    licence's: a text match that is measured, and not exact. One with no
    ``similarity`` is an offer of licences
    (:func:`~pitloom.extract._license_notice.is_long_offer`)."""
    is_text = match.get("method") == "text" and match.get("similarity") is not None
    return is_text and match.get("exact") is not True
