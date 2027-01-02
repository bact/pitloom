# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a text that LicenseID reads as a licence by its name or its notice alone has
further terms (``Licensed under the MIT License. Not for commercial use.``): it is then
in words of its own, and no licence is read from it.

See also: :mod:`pitloom.extract._license_reading` (what a source states, read alone) and
:mod:`pitloom.extract._license_words_beside` (the same beside a licence stated).
"""

from __future__ import annotations

from pitloom.extract._license_statement import (
    MATCHED,
    NO_MATCH,
    NOTICE,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_texts_held import matches_of
from pitloom.extract._license_words_beside import limits_beside, tells_licence_beside

__all__ = ["read_with_terms"]


def _has_further_terms(found: LicenseStatement, text: str) -> bool:
    licence = found.expression or next(iter(found.candidates), None)
    if found.method != MATCHED or found.texts or licence is None:
        return False
    rows = ask_detector(lambda detector: matches_of(detector, text), declared=True)
    if rows and rows[0].get("method") == "name":
        return not tells_licence_beside(text, [licence], ())
    return found.outcome == NOTICE and limits_beside(text, [licence])


def read_with_terms(
    text: str | None, source: StatementSource, *, beside_stated: bool = False
) -> LicenseStatement | None:
    """:func:`~pitloom.extract._license_statement.read_statement`, but that *text*
    matches none where it holds no whole text and was read by its notice, and has words
    that restrict; or by the name alone, and
    :func:`~pitloom.extract._license_words_beside.tells_licence_beside` takes it as
    open."""
    found = read_statement(text, source, beside_stated=beside_stated)
    if text is None or found is None or not _has_further_terms(found, text):
        return found
    written = text.strip() if source.path is None else None
    return LicenseStatement(
        source.label, MATCHED, NO_MATCH, path=source.path, written=written
    )
