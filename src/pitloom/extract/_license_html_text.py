# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The words of an HTML licence file as plain text.

LicenseID tells where each difference of a text stands, but not of one in HTML: a
closing tag anywhere makes it one. Without its tags it is compared as any other text.

See also: :mod:`pitloom.extract._license_changed_words` (the comparison).
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Final

__all__ = ["parseable", "plain_text"]

#: The elements that stand in a line of text, and part no words.
_IN_LINE: Final = frozenset(
    "a abbr b bdi bdo big cite code del dfn em font i ins kbd mark q s samp small "
    "span strike strong sub sup tt u var wbr".split()
)
#: Those whose content is not read.
_NOT_SHOWN: Final = frozenset({"script", "style"})
#: A ``<`` that no ``>`` ends before the next one: a parser may drop what follows it.
_NO_TAG: Final = re.compile(r"<(?![a-z/!?][^<>]*>)", re.IGNORECASE)
#: The number of a character, of more digits than any has: of over 4,300 of them Python
#: makes no number, and a parser raises.
_NO_CHARACTER: Final = re.compile(r"&(?=#\d{20})")
_NAME: Final = re.compile(r"[a-z][a-z0-9]*(?:[:-][a-z0-9]+)*")


class _Words(HTMLParser):
    """Keeps the words of a page, those of a comment and of a ``<...>`` that is no
    tag (``<for students only>``, ``<https://acme.example>``) too."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._hidden = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """A tag parts two paragraphs, or nothing when it stands in a line."""
        words = [name for name, value in attrs if value is None]
        if not _NAME.fullmatch(tag):
            self.parts.append(f" {(self.get_starttag_text() or '')[1:-1]} ")
        elif words:  # not the value of another: a link, the name of a script
            self.parts.append(f" {tag} {' '.join(words)} ")
        elif tag == "br":
            self.parts.append("\n")
        elif tag not in _IN_LINE:
            self.parts.append("\n\n")
        if tag in _NOT_SHOWN:
            self._hidden = tag

    def handle_endtag(self, tag: str) -> None:
        """As :meth:`handle_starttag`."""
        if tag == self._hidden:
            self._hidden = ""
        if tag not in _IN_LINE:
            self.parts.append("\n\n")

    def handle_data(self, data: str) -> None:
        """The text between two tags."""
        if not self._hidden:
            self.parts.append(data)

    def handle_comment(self, data: str) -> None:
        """What no reader of the page sees, but a reader of the file does."""
        self.parts.append(f"\n\n{data}\n\n")

    def handle_pi(self, data: str) -> None:
        """As :meth:`handle_comment`."""
        self.handle_comment(data)

    def unknown_decl(self, data: str) -> None:
        """As :meth:`handle_comment`, for a ``<![CDATA[...]]>``."""
        self.handle_comment(data)


def parseable(text: str) -> str:
    """*text*, as long as it was, with no ``&#`` that makes a parser of HTML raise."""
    return _NO_CHARACTER.sub(" ", text)


def plain_text(page: str) -> str:
    """The words of *page* with no tag, and an empty line between two paragraphs."""
    words = _Words()
    words.feed(_NO_TAG.sub("&lt;", parseable(page)))
    words.close()
    return "".join(words.parts)
