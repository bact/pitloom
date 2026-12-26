# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A tab, CR or LF where it hides a URL's credential from the masker.

A URL parser deletes these three wherever they stand
(:func:`~pitloom.core.url_masking._normalise.normalised`, the detector's
reading of a value), so ``https:/\\t/u:p@h`` and ``?tok\\nen=T`` hold a
credential. The masker reads whole messages too, where a line break is the
text's own: only one in a separator, or in the name of a parameter named
like a secret or right after its ``=``, is dropped, so a drop hides no
credential the text shows (``?a\\ntoken=T``).

See also: :mod:`pitloom.core.url_masking._mask` (its caller). Standard
library only.
"""

from __future__ import annotations

import re
from typing import Final

from pitloom.core.url_masking._params import is_secret_name

__all__ = ["without_spaces", "without_url_spaces", "without_value_spaces"]

#: What follows the backslash of a tab, CR or LF written as an escape
#: (JSON or ``ascii()``).
_LETTER = r"(?:[tnr]|u000[9aAdD]|x0[9aAdD])"
#: A tab, CR or LF, raw or escaped once or more. No run of backslashes is
#: tried again from its middle, so a search is linear.
_SPACE = rf"(?:[\t\r\n]|(?<!\\)\\+{_LETTER})"
_SPACE_RE: Final = re.compile(_SPACE)
#: A parameter's name, one in it or not.
_NAME = r"[?&;#](?P<name>[\w.%+\[\]\\\t\r\n-]*)="
#: Where one hides a credential: in a scheme's separator, or in a parameter's
#: name, up to its value; or before the last letter of a scheme. A run of them before anything else is matched too,
#: and kept, so none is searched twice.
_PLACE_RE: Final = re.compile(
    rf"(?P<before>{_SPACE}+(?:(?P<letter>[A-Za-z]){_SPACE}*)?)?"
    rf"(?P<separator>:(?:[\t\r\n/\\]|(?<=\\){_LETTER})+)"
    rf"|{_SPACE}+"
    rf"|{_NAME}(?:{_SPACE})*"
)
_VALUE_RE: Final = re.compile(rf"{_NAME}[\t\r\n]+(?=\S)")


def _without_name_spaces(found: re.Match[str]) -> str:
    """The parameter *found*, up to its value, without its white space when
    it is named like a secret."""
    plain = _SPACE_RE.sub("", found[0])
    return plain if is_secret_name(plain[1:-1]) else found[0]


def _without_spaces(found: re.Match[str]) -> str:
    """The place *found* without its white space; a separator left with no
    slash (``error:\\n``), and a name that is no secret's, as written. So is
    white space before the last letter of what is no scheme, but a drive
    (``line\\nC:\\x``); before two letters or more, those are a scheme."""
    if found["separator"] is not None:
        plain = _SPACE_RE.sub("", found["separator"])
        if plain == ":":
            return found[0]
        letter = found["letter"] or ""
        drive = letter and not plain.startswith("://")
        return (found["before"] if drive else letter) + plain
    return found[0] if found["name"] is None else _without_name_spaces(found)


def without_spaces(value: str) -> str:
    """*value*, a text that is one URL or name, without any tab, CR or LF,
    raw or as an escape, as a URL parser reads it. The time is linear in
    *value*."""
    return _SPACE_RE.sub("", value)


def without_url_spaces(text: str) -> str:
    """*text* without each tab, CR or LF, raw or as an escape, that stands
    in a URL's separator, or in the name of a parameter named like a secret
    or before its value. The time is linear in *text*."""
    if "\\" not in text and _SPACE_RE.search(text) is None:
        return text
    return _PLACE_RE.sub(_without_spaces, text)


def without_value_spaces(text: str) -> str:
    """*text* without each raw tab, CR or LF between the ``=`` of a parameter
    named like a secret and its value, which would else end the value there."""
    return _VALUE_RE.sub(_without_name_spaces, text)
