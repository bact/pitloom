# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The values the licence lines name: a licence value as read, the
``License ::`` classifiers, the expression LicenseID reads, the steps it
took and why a value is not read as an expression.

A value read from a file is written by
:func:`~pitloom.logging_config.excerpt`
(:func:`~pitloom.messages._fields_lock.excerpt_text`): on one line, a URL's
credentials masked, cut, escaped.

See also: :mod:`pitloom.messages._fields` (every field, these included) and
:mod:`pitloom.messages._license_expression` (the lines).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from pitloom.core.internal_error import InternalError
from pitloom.core.quote_source import quote_source
from pitloom.log_masking import masked_text
from pitloom.messages._field_type import QUOTED, Field
from pitloom.messages._field_writers import (
    cut_masked,
    free_text,
    masked,
    number_text,
    path_text,
    plain_text,
)
from pitloom.messages._fields_lock import EXCERPT_MEANING, excerpt_text, excerpts_text


def masked_free_text(value: object) -> str:
    """A text LicenseID reports (a reason names the operand it could not
    resolve, which may be a URL), written as
    :func:`~pitloom.messages._field_writers.free_text` writes it, the
    credentials of a URL in it masked."""
    return free_text(masked_text(plain_text(value)))


#: The most characters of a side of a difference in words a line shows.
WORDS_SHOWN: Final = 60


def _quoted_words(words: str) -> str:
    """*words* of a licence text in quotes: masked, then cut, then escaped."""
    return quote_source(cut_masked(masked(words), WORDS_SHOWN))


def word_change_text(value: object) -> str:
    """A difference in words, from its two sides: the licence's words and the
    text's. ``None``: none on that side; an empty text: some, whose place in
    the file is not known, so they are not shown.

    Raises:
        pitloom.core.internal_error.InternalError: *value* is no such pair, or
            has no words on either side.
    """
    if not isinstance(value, tuple) or len(value) != 2 or value == (None, None):
        raise InternalError(f"not a change of words: {value!r}")
    licence, text = (None if side is None else plain_text(side) for side in value)
    if text is None:
        return f"it lacks {_quoted_words(licence or '')}"
    if licence is None:
        return f"it adds {_quoted_words(text)}" if text else "it adds words"
    if not text:
        return f"it has other words for {_quoted_words(licence)}"
    return f"it reads {_quoted_words(text)} for {_quoted_words(licence)}"


def dependencies_text(value: object) -> str:
    """How many dependencies, and how many of them are in conflict.

    Raises:
        pitloom.core.internal_error.InternalError: *value* is no such pair.
    """
    if not isinstance(value, tuple) or len(value) != 2 or not 0 <= value[1] <= value[0]:
        raise InternalError(f"not a count of dependencies: {value!r}")
    number, conflicts = (number_text(one) for one in value)
    if number == "1":
        return "1 dependency" + (", in conflict" if conflicts == "1" else "")
    some = "" if conflicts == "0" else f", {conflicts} of them in conflict"
    return f"{number} dependencies{some}"


#: The licence lines' fields.
LICENCE_FIELDS: Final[Mapping[str, Field]] = MappingProxyType(
    {
        "dependencies_open": Field(
            r"1 dependency(?:, in conflict)?"
            r"|[1-9][0-9]* dependencies(?:, [1-9][0-9]* of them in conflict)?",
            dependencies_text,
            "<number-of-dependencies>",
            "how many dependencies, and how many of them have sources that differ",
        ),
        "claimed_license": Field(
            r".+",
            excerpt_text,
            "<claimed-license>",
            f"the licence a library caller's claim states, {EXCERPT_MEANING}",
            free=True,
        ),
        "classifiers": Field(
            r".+",
            excerpts_text,
            "<classifiers>",
            "the `License ::` classifiers, sorted, comma-separated, each "
            f"{EXCERPT_MEANING}",
            free=True,
        ),
        "expression": Field(
            r".+",
            masked_free_text,
            "<expression>",
            "the SPDX license expression recorded (`Apache-2.0 AND MIT`); "
            "escaped when it holds a control character",
            free=True,
        ),
        "file_license": Field(
            r".+",
            excerpt_text,
            "<file-license>",
            f"the licence a file of the package states, {EXCERPT_MEANING}",
            free=True,
        ),
        "licences": Field(
            r".+",
            masked_free_text,
            "<licences>",
            "the SPDX ids of the licences a file holds, sorted, "
            "comma-separated (`Apache-2.0, BSD-3-Clause`); escaped when one "
            "holds a control character",
            free=True,
        ),
        "license": Field(
            r".+",
            excerpt_text,
            "<license>",
            f"a licence value as read, {EXCERPT_MEANING}",
            free=True,
        ),
        "license_reason": Field(
            r".+",
            masked_free_text,
            "<license-reason>",
            "why the value is no SPDX license expression: LicenseID's reason "
            "(`parse failed: Unexpected 'OR'`, `not found: Acme-Terms`) or "
            "Pitloom's (`more than one line`); escaped when it holds a control "
            "character",
            free=True,
        ),
        "nearest": Field(
            r".+",
            masked_free_text,
            "<nearest>",
            "the SPDX id of the licence a file's text is closest to (`MIT`); "
            "escaped when it holds a control character",
            free=True,
        ),
        "word_change": Field(
            rf"it lacks (?:{QUOTED})|it adds (?:words|{QUOTED})"
            rf"|it has other words for (?:{QUOTED})"
            rf"|it reads (?:{QUOTED}) for (?:{QUOTED})",
            word_change_text,
            "<word-change>",
            "the first difference in words between a text and the licence it is "
            "closest to: `it reads 'for a small fee' for 'free of charge'`, `it "
            "adds '...'`, `it lacks '...'`; each side on one line, a URL's "
            f"credentials masked, cut to {WORDS_SHOWN} characters. Of an HTML "
            "file, or one that holds a credential: `it has other words for '...'` "
            "or `it adds words`",
        ),
        "other_path": Field(
            QUOTED,
            path_text,
            "'<other-path>'",
            "the path of a second licence file, in quotes",
        ),
        "steps": Field(
            r".+",
            masked_free_text,
            "<steps>",
            "LicenseID's steps (`separator, version_spelling`), or its category "
            "when it took none (`listed_name`); escaped when it holds a "
            "control character",
            free=True,
        ),
    }
)
