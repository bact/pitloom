# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a text that LicenseID reads as a licence has further terms, beside its name
or its notice (``Licensed under the MIT License. Not for commercial use.``) or outside
its whole text: it is then in words of its own, and no licence is read from it.

See also: :mod:`pitloom.extract._license_reading` (what a source states, read alone) and
:mod:`pitloom.extract._license_words_beside` (the same beside a licence stated).
"""

from __future__ import annotations

from collections.abc import Sequence

from pitloom.extract._license_own_name import ids_of
from pitloom.extract._license_statement import (
    MATCHED,
    NO_MATCH,
    NOTICE,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_texts_held import is_limited_outside, matches_of
from pitloom.extract._license_words_beside import limits_beside, tells_licence_beside

__all__ = ["has_terms_outside", "read_with_terms"]


def has_terms_outside(text: str, licences: Sequence[str]) -> bool:
    """Whether *text*, which holds the whole texts of *licences*, has words that
    restrict outside them."""
    return bool(
        ask_detector(
            lambda detector: is_limited_outside(
                detector,
                text,
                ids_of(licences),
                lambda rest, texts: limits_beside(rest, licences, texts),
            ),
            declared=True,
        )
    )


def _has_further_terms(found: LicenseStatement, text: str, licence: str | None) -> bool:
    if found.method != MATCHED or licence is None:
        return False
    if not found.texts:
        rows = ask_detector(lambda detector: matches_of(detector, text), declared=True)
        if rows and rows[0].get("method") == "name":
            return not tells_licence_beside(text, [licence], ())
        if found.outcome == NOTICE:
            return limits_beside(text, [licence])
    return found.expression is not None and has_terms_outside(text, [licence])


def read_with_terms(
    text: str | None, source: StatementSource, *, beside_stated: bool = False
) -> LicenseStatement | None:
    """:func:`~pitloom.extract._license_statement.read_statement`, but that *text*
    matches none where it has words that restrict, beside its notice or outside the
    whole texts it holds; or was read by the name alone, and
    :func:`~pitloom.extract._license_words_beside.tells_licence_beside` takes it as
    open."""
    found = read_statement(text, source, beside_stated=beside_stated)
    if text is None or found is None:
        return found
    licence = found.expression or next(iter(found.candidates), None)
    if not _has_further_terms(found, text, licence):
        return found
    written = text.strip() if source.path is None else None
    return LicenseStatement(
        source.label,
        MATCHED,
        NO_MATCH,
        path=source.path,
        written=written,
        beside_terms=licence,
    )
