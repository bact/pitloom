# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The grammar of the entries of a ``tokenizer.json`` vocabulary, checked
as the walk of :func:`~pitloom.extract.ai_model.hf_tokenizer.count_vocabulary`
meets them, and their count.

Inside the vocabulary the walk hands over what lies between its tokens
(whitespace, commas, colons, numbers and literals) and each token (a
string, the start or the end of an array or object). An object takes a
key, a colon and a value, then a comma or its end; a list takes a value,
then a comma or its end; no comma leads, doubles or trails; a value is a
scalar, a string or a whole array or object. So the vocabulary counted
is one a parser reads whole, and one broken anywhere in it has no
count. The same machine follows the keys and values of ``model``'s own
object around the vocabulary (each value there one, not looked in), so a
stray byte at the vocabulary's edge gives no count either.

See also: :mod:`pitloom.extract.ai_model.hf_tokenizer` (the walk).
"""

from __future__ import annotations

import re
from typing import Final

__all__ = ["TokenizerMalformed", "VocabEntries"]

#: An object's key, or its end, is next (after its ``{``).
_KEY_OR_END: Final = 0
#: An object's key is next (after a comma).
_KEY: Final = 1
#: The colon after a key is next.
_COLON: Final = 2
#: A value is next (after a colon, or a comma in a list).
_VALUE: Final = 3
#: A list's value, or its end, is next (after its ``[``).
_VALUE_OR_END: Final = 4
#: A value was read: a comma or the end is next.
_AFTER: Final = 5
_ENDS: Final = frozenset({_KEY_OR_END, _VALUE_OR_END, _AFTER})
_VALUES: Final = frozenset({_VALUE, _VALUE_OR_END})
_KEYS: Final = frozenset({_KEY_OR_END, _KEY})

_WS: Final = rb"[ \t\n\r]*"
#: A number or a literal, as JSON writes them.
_SCALAR: Final = (
    rb"(?:-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|true|false|null)"
)
#: One thing between two tokens: a comma, a colon or a scalar value.
_ITEM: Final = re.compile(_WS + rb"(?:(,)|(:)|(" + _SCALAR + rb"))")
#: The most entries one match of :data:`_RUN` takes in: it bounds what
#: the match of a repeated group keeps.
_AT_ONCE: Final = 4096
#: A run of a list's scalar values, each after its comma.
_RUN: Final = re.compile(rb"(?:" + _WS + rb"," + _WS + _SCALAR + rb"){1,%d}" % _AT_ONCE)
#: The rest of an object's entry after its key: a colon, then a scalar
#: value and maybe a comma, or nothing (a value token is next). No two
#: runs of whitespace touch (the second hangs on the comma), so a failed
#: match is linear in its text, never quadratic: every pattern here and
#: in :mod:`~pitloom.extract.ai_model.hf_tokenizer` keeps each repeat
#: apart from the next by a byte both cannot match.
_PAIR: Final = re.compile(
    _WS + rb":" + _WS + rb"(?:(" + _SCALAR + rb")" + _WS + rb"(?:(,)" + _WS + rb")?)?"
)
_SPACE: Final = re.compile(_WS)


class TokenizerMalformed(ValueError):
    """``tokenizer.json`` is not a JSON document the walk can follow; the
    text says why, in Pitloom's words."""


class TokenizerNotUtf8(TokenizerMalformed):
    """``tokenizer.json`` is not UTF-8; the text says how that shows."""


def _out_of_place(where: str) -> TokenizerMalformed:
    return TokenizerMalformed(f"a comma, colon or value out of place in {where}")


class VocabEntries:
    """The text of one ``model.vocab`` (an object or a list), or of
    ``model``'s own level, as it is met: where its grammar is in it and in
    each array or object open inside it, and how many of its own entries
    were read whole."""

    def __init__(self, raw: bytes, is_object: bool, where: str) -> None:
        self.raw = raw
        #: What is followed, as a message names it (``model.vocab``).
        self.where = where
        #: Per array or object open, the vocabulary's first: whether it
        #: is an object, and where its grammar is.
        self.objects = [is_object]
        self.states = [_KEY_OR_END if is_object else _VALUE_OR_END]
        self.count = 0

    def value(self) -> None:
        """A value whose text is followed elsewhere (an array or object of
        ``model``'s, the vocabulary among them)."""
        self._value()

    def _value(self) -> None:
        if self.states[-1] not in _VALUES:
            raise _out_of_place(self.where)
        if len(self.states) == 1:
            self.count += 1
        self.states[-1] = _AFTER

    def string(self) -> None:
        """A string token: a key, or a value."""
        if self.states[-1] in _KEYS:
            self.states[-1] = _COLON
        else:
            self._value()

    def open(self, is_object: bool) -> None:
        """An array or object starts: one value, whose grammar is then
        followed."""
        self._value()
        self.objects.append(is_object)
        self.states.append(_KEY_OR_END if is_object else _VALUE_OR_END)

    def close(self) -> None:
        """An array or object inside the vocabulary closes (its kind is the
        walk's to check)."""
        if self.states.pop() not in _ENDS:
            raise _out_of_place(self.where)
        self.objects.pop()

    def _fast(self, low: int, high: int) -> int:
        """Take what the common shapes of *low* to *high* hold; where the
        rest starts."""
        raw = self.raw
        state = self.states[-1]
        if state == _COLON:
            found = _PAIR.fullmatch(raw, low, high)
            if found is not None:
                if found.group(1) is None:
                    self.states[-1] = _VALUE
                else:
                    self.count += len(self.states) == 1
                    self.states[-1] = _KEY if found.group(2) else _AFTER
                return high
        elif state == _AFTER and not self.objects[-1]:
            while (found := _RUN.match(raw, low, high)) is not None:
                if len(self.states) == 1:
                    self.count += raw.count(b",", low, found.end())
                low = found.end()
        return low

    def gap(self, low: int, high: int) -> None:
        """Read what lies between two tokens, *low* to *high*: whitespace,
        commas, colons and scalar values."""
        at = low
        while (at := self._fast(at, high)) < high:
            found = _ITEM.match(self.raw, at, high)
            if found is None:
                if _SPACE.fullmatch(self.raw, at, high) is None:
                    raise _out_of_place(self.where)
                return
            at = found.end()
            if found.group(1):
                if self.states[-1] != _AFTER:
                    raise _out_of_place(self.where)
                self.states[-1] = _KEY if self.objects[-1] else _VALUE
            elif found.group(2):
                if self.states[-1] != _COLON:
                    raise _out_of_place(self.where)
                self.states[-1] = _VALUE
            else:
                self._value()

    def end(self) -> int:
        """The vocabulary closes: how many entries it holds."""
        if self.states[0] not in _ENDS:  # all inside it closed
            raise _out_of_place(self.where)
        return self.count
