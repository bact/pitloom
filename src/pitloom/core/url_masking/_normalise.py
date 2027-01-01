# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A value as a reader reads it: without the characters a client or
``urllib`` drops, the white space around it and one enclosing pair.

See also: :mod:`pitloom.core.url_masking._hits` (the detector's reading,
which re-exports these). Standard library only.
"""

from __future__ import annotations

import unicodedata

from pitloom.core.url_masking._spaces import without_separator_spaces

__all__ = ["as_written", "normalised", "split_enclosed", "without_format"]

#: The closing character of each pair that may enclose a whole value.
_ENCLOSING = {"<": ">", '"': '"', "'": "'"}
#: What ``urllib.parse.urlsplit`` deletes anywhere in a URL (tab, CR, LF),
#: and strips from its start (a C0 control or a space: WHATWG's "C0 control
#: or space"); the same on Python 3.10 and 3.14.
_URLLIB_DELETES = str.maketrans("", "", "\t\r\n")
_URLLIB_LEADING = "".join(map(chr, range(0x21)))


def without_format(text: str) -> str:
    """*text* without its format characters (Unicode category ``Cf``: a byte
    order mark, a zero-width space), which a client or a copy drops, so one
    inside a scheme (``https\\u200b://``) hides nothing."""
    if text.isascii():
        return text
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


def as_written(text: str) -> str:
    """*text* as :func:`normalised`, with the white space of a separator."""
    plain = without_format(text).translate(_URLLIB_DELETES)
    return split_enclosed(plain.lstrip(_URLLIB_LEADING))[1]


def normalised(text: str) -> str:
    """*text* as a reader reads it: without its format characters (Unicode
    category ``Cf``: a byte order mark, a zero-width space, which a client
    or a copy drops), without a tab, CR or LF anywhere and a C0 control or
    a space at its start (which ``urllib`` drops: ``htt\tps://u:p@h`` is
    ``https://u:p@h``), the white space around it and one pair of enclosing
    ``<>`` or quotes (``<https://...>``), and without the white space of a
    separator (``https:/ /u:p@h``:
    :func:`~pitloom.core.url_masking._spaces.without_separator_spaces`)."""
    return without_separator_spaces(as_written(text))


def split_enclosed(text: str) -> tuple[str, str, str]:
    """*text*, a value with no format character, as (what is before it,
    the value as :func:`normalised` reads it, what is after it): the white
    space around it and one pair of enclosing ``<>`` or quotes."""
    start, end = len(text) - len(text.lstrip()), len(text.rstrip())
    if end - start > 1 and _ENCLOSING.get(text[start]) == text[end - 1]:
        inner = text[start + 1 : end - 1]
        start += 1 + len(inner) - len(inner.lstrip())
        end = max(start, end - 1 - (len(inner) - len(inner.rstrip())))
    return text[:start], text[start:end], text[end:]
