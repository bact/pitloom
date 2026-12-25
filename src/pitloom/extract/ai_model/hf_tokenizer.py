# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The tokenizer files of a Hugging Face model folder: their names
(:data:`TOKENIZER_FILE_NAMES`), the limit on the one that is read
(``tokenizer.json``) and the one fact counted from it, the size of its
vocabulary (:func:`count_vocabulary`).

The file is never parsed into a document: its bytes are walked once, the
strings skipped and the arrays and objects followed by depth, and the
entries of ``model.vocab`` are counted as they are written, their grammar
checked (:mod:`pitloom.extract.ai_model._vocab_entries`). So the count
costs no memory beyond the bytes read, whatever the file holds, and a
bounded number of tokens. What the walk does not do is in
:func:`count_vocabulary`.

A record states what the file stores: a missing table is ``None``, an empty
one ``0``. The entries are counted, never kept.

See also: :mod:`pitloom.extract.ai_model.hf_config` (the tokenizer's class,
from ``tokenizer_config.json``) and :mod:`pitloom.extract._model_sidecars`
(the reader).
"""

from __future__ import annotations

import re
from codecs import BOM_UTF8, getincrementaldecoder
from collections.abc import Iterator
from json import detect_encoding, loads
from typing import Final

from pitloom.extract.ai_model._vocab_entries import (
    TokenizerMalformed,
    TokenizerNotUtf8,
    VocabEntries,
)
from pitloom.extract.ai_model.hf_config import TOKENIZER_CONFIG_FILE, is_utf8_json
from pitloom.messages.files import Cap

__all__ = [
    "MAX_DEPTH",
    "TOKENIZER_FILE_NAMES",
    "TOKENIZER_JSON",
    "TOKENIZER_JSON_CAP",
    "TOKENIZER_JSON_MAX_BYTES",
    "TOKENIZER_JSON_MAX_TOKENS",
    "TOKENIZER_JSON_TOKENS_CAP",
    "VOCABULARY_POINTER",
    "NotAnObject",
    "TokensOverCap",
    "TokenizerMalformed",
    "TokenizerNotUtf8",
    "count_vocabulary",
]

#: The tokenizer itself, as the ``tokenizers`` library writes it.
TOKENIZER_JSON: Final = "tokenizer.json"
#: Most bytes of a ``tokenizer.json`` read for its count: it holds the whole
#: vocabulary and its merges. Real files reach about 33 MB (a vocabulary of
#: 256,000 entries); 64 MiB leaves room for twice that. The file is hashed
#: whatever its size. The file is walked, never parsed
#: (:func:`count_vocabulary`), so its memory is its bytes whatever it
#: holds, and its time grows with its tokens, bounded by
#: :data:`TOKENIZER_JSON_MAX_TOKENS`. Measured (CPython 3.13, Linux, a
#: loaded 4-core machine; process peak, the interpreter's 56 MiB and the
#: file's bytes included): 73 MiB and 1.0 s for a file of real shape
#: (15 MB: 256,000 entries, 500,000 merges as pairs); at most 124 MiB at
#: the limit; 5 s for 64 MiB of numbers in the vocabulary; 15 to 20 s for
#: a vocabulary of the most work per token (empty strings, empty objects,
#: short keys); at most about 30 s for any file (24 to 30 s over two runs:
#: ``model`` holding short keys in escapes, each decoded, up to the token
#: limit).
TOKENIZER_JSON_MAX_BYTES: Final = 64 * 1024 * 1024
#: The limit as an ``over-cap`` line names it.
TOKENIZER_JSON_CAP: Final = Cap(TOKENIZER_JSON_MAX_BYTES, "byte", "tokenizer-json")
#: Most tokens (a string, or one bracket) the walk of a ``tokenizer.json``
#: takes: it bounds the time, which grows with the tokens, not the bytes.
#: A file of real shape holds one for about 7 bytes (2.3 million in
#: 15 MB, so about 10 million at the byte limit); a file built of
#: brackets alone holds one per byte, 64 million at the byte limit.
TOKENIZER_JSON_MAX_TOKENS: Final = 16 * 1024 * 1024
#: The limit as an ``over-cap`` line names it.
TOKENIZER_JSON_TOKENS_CAP: Final = Cap(
    TOKENIZER_JSON_MAX_TOKENS, "item", "tokenizer-json-token"
)
#: Most arrays and objects a ``tokenizer.json`` may nest, as a parser
#: refuses one past its recursion limit; a real one nests under ten.
MAX_DEPTH: Final = 64
#: The tokenizer files looked for beside a local model, by name (sorted).
TOKENIZER_FILE_NAMES: Final = (
    "added_tokens.json",
    "merges.txt",
    "special_tokens_map.json",
    "spiece.model",
    TOKENIZER_JSON,
    TOKENIZER_CONFIG_FILE,
    "vocab.json",
)
#: Where ``tokenizer.json`` holds its vocabulary, a JSON Pointer.
VOCABULARY_POINTER: Final = "/model/vocab"

_QUOTE: Final = 0x22
_OPENING: Final = b"[{"
_CLOSING: Final = b"]}"
#: The level of the vocabulary's entries: the top-level object, ``model``
#: and ``vocab`` open.
_ENTRIES: Final = 3
#: An escape JSON has, as a string holds it.
_ESCAPE: Final = rb'\\(?:["\\/bfnrt]|u[0-9A-Fa-f]{4})'
#: The bytes of a string that need no escape.
_PLAIN: Final = rb'[^"\\\x00-\x1f]'
#: The most escapes one match takes in: it bounds what the match of a
#: repeated group keeps, so a string of any length costs no memory.
_ESCAPES_AT_ONCE: Final = 4096
#: The most characters of a string with an escape that one token takes
#: whole; a longer one is read by :func:`_string_end`.
_SHORT: Final = 64
#: One token of the walk: a string, whole (with no escape and no control
#: character, of any length; else of at most :data:`_SHORT` characters,
#: each escape one JSON has); else one byte: a quote (a string read by
#: :func:`_string_end`), a bracket, or a byte that no JSON text holds
#: outside a string. Whitespace, commas, colons and the bytes of a number
#: or a literal lie between the tokens.
_TOKEN: Final = re.compile(
    rb'"' + _PLAIN + rb'*"'
    rb'|"(?:'
    + _PLAIN
    + rb"|"
    + _ESCAPE
    + rb'){0,%d}"' % _SHORT
    + rb'|["\[\]{}]|[^ \t\n\r0-9Eaeflnrstu.+\-:,]'
)
#: What a string holds, up to :data:`_ESCAPES_AT_ONCE` escapes.
_CONTENT: Final = re.compile(
    _PLAIN + rb"*(?:" + _ESCAPE + _PLAIN + rb"*){0,%d}" % _ESCAPES_AT_ONCE
)
_NOT_SPACE: Final = re.compile(rb"[^ \t\n\r]")
#: Most bytes of a key that can spell ``model`` or ``vocab``: its two
#: quotes and each of five characters as a ``\uXXXX`` escape.
_KEY_BYTES: Final = 32
#: How many bytes are decoded at a time to tell that the file is UTF-8.
_DECODE_BYTES: Final = 1024 * 1024


class NotAnObject(ValueError):
    """The top level of ``tokenizer.json`` is no JSON object."""


class TokensOverCap(ValueError):
    """``tokenizer.json`` holds more than :data:`TOKENIZER_JSON_MAX_TOKENS`
    tokens: the walk stopped there."""


def _string_end(raw: bytes, head: int) -> int:
    """Where the string whose quote is at *head* in *raw* ends (after its
    closing quote), read as a parser reads it: each escape one JSON has,
    no control character."""
    at = head + 1
    while True:
        found = _CONTENT.match(raw, at)  # never None: it matches nothing too
        stop = at if found is None else found.end()
        if stop < len(raw) and raw[stop] == _QUOTE:
            return stop + 1
        if stop == at:
            if stop == len(raw):
                raise TokenizerMalformed("it ends inside a string")
            raise TokenizerMalformed(
                "an escape or a control character JSON does not have"
            )
        at = stop


class _Walk:
    """Where a walk of a ``tokenizer.json`` is: the arrays and objects
    open, the last string met in the top-level object and in the one under
    it (the key of the value that opens next), and the vocabulary's
    count."""

    def __init__(self, raw: bytes) -> None:
        self.raw = raw
        #: The opening byte of each array and object open, outermost first.
        self.stack = bytearray()
        #: The span of the last string met at depth 1 and at depth 2.
        self.strings: list[tuple[int, int] | None] = [None, None, None]
        #: Whether the value of the top level open now is ``model``'s, an
        #: object (set as each value of the top level opens).
        self.in_model = False
        #: The span of the last key found to name nothing looked for, at
        #: depth 1 and 2: a value opening after it is walked quietly.
        self.plain: list[tuple[int, int] | None] = [None, None, None]
        #: The entries of the vocabulary open now, else ``None``.
        self.entries: VocabEntries | None = None
        #: The keys and values of ``model``'s object open now (its own
        #: level only), else ``None``.
        self.model: VocabEntries | None = None
        self.count: int | None = None

    def _key(self, depth: int) -> str | None:
        """The key of the value that opens now in the object at *depth*:
        the last string there (in an object, a key comes right before its
        value), when it is short enough to spell a name looked for."""
        span = self.strings[depth]
        if span is None or span[1] - span[0] > _KEY_BYTES:
            return None
        text = self.raw[span[0] + 1 : span[1] - 1]
        if b"\\" not in text:
            return text.decode()  # UTF-8, checked before the walk
        key: str = loads(self.raw[span[0] : span[1]])  # checked as it was walked
        return key

    def quiet(self, depth: int) -> bool:
        """Whether nothing is looked for when an array or object opens at
        *depth*, or one opened there closes: below ``model.vocab``, in a
        value of the top level other than ``model``'s, or after a key at
        depth 1 or 2 already found to name nothing looked for."""
        if depth > 2 or (depth == 2 and not self.in_model):
            return True
        span = self.strings[depth]  # none at depth 0
        return span is not None and span is self.plain[depth]

    def open(self, kind: int) -> None:
        """An array or object (*kind*, its opening byte) opens."""
        depth = len(self.stack)
        if depth >= MAX_DEPTH:
            # The walk's own limit: said as the parser's.
            raise TokenizerMalformed("nested too deeply") from RecursionError()
        if depth == 1:
            model = self._key(1) == "model"
            self.in_model = model and kind == _OPENING[1]
            # The grammar of ``model``'s own level is followed.
            self.model = (
                VocabEntries(self.raw, True, "model") if self.in_model else None
            )
            if model:  # a second ``model`` key replaces the first
                self.count = None
            else:
                self.plain[1] = self.strings[1]
        elif depth == 2 and self.in_model:
            if self._key(2) == "vocab":
                self.entries = VocabEntries(
                    self.raw, kind == _OPENING[1], "model.vocab"
                )
            else:
                self.plain[2] = self.strings[2]
        self.stack.append(kind)

    def close(self, at: int, kind: int) -> bool:
        """An array or object closes at *at* (*kind*, its closing byte);
        whether it was the top-level one."""
        # ``]`` and ``}`` are two over ``[`` and ``{``.
        if not self.stack or self.stack.pop() != kind - 2:
            raise TokenizerMalformed("a ] or } that closes nothing open")
        depth = len(self.stack)
        if depth == 2 and self.entries is not None:
            self.count = self.entries.end()
            self.entries = None
        elif depth == 1 and self.model is not None:
            self.model.end()
            self.model = None
        elif depth == 0 and _NOT_SPACE.search(self.raw, at + 1) is not None:
            raise TokenizerMalformed("text after the end of its top level")
        return depth == 0

    def level(self, model: VocabEntries, byte: int, low: int, head: int) -> None:
        """A token (its first byte *byte*, at *head*) at the level of
        ``model``'s own keys and values (*model*), after what lies from
        *low*: its grammar followed; a value that opens there is one value
        (the vocabulary is :meth:`entry`'s, any other is not looked in).
        ``model``'s own end is :meth:`close`'s."""
        if low != head:
            model.gap(low, head)
        if byte == _QUOTE:
            model.string()
        elif byte in _OPENING:
            model.value()

    def entry(self, entries: VocabEntries, byte: int, low: int, head: int) -> None:
        """A token (its first byte *byte*, at *head*) inside the vocabulary
        open now (*entries*), after what lies from *low*: its grammar
        followed. The vocabulary's own end is :meth:`close`'s."""
        if low != head:
            entries.gap(low, head)
        if byte == _QUOTE:
            entries.string()
        elif byte in _OPENING:
            entries.open(byte == _OPENING[1])
        elif byte in _CLOSING and len(self.stack) > _ENTRIES:
            entries.close()

    def string(self, head: int, end: int) -> None:
        """A string is at *head* to *end*: kept when it is in the top-level
        object or the one under it."""
        depth = len(self.stack)
        if depth <= 2:
            self.strings[depth] = (head, end)


def _tokens(raw: bytes, at: int) -> Iterator[tuple[int, int]]:
    """Where each token of *raw* from *at* starts and ends (:data:`_TOKEN`;
    a string whose token is its quote alone, to its end:
    :func:`_string_end`)."""
    while True:
        for found in _TOKEN.finditer(raw, at):
            head, end = found.span()
            if end - head == 1 and raw[head] == _QUOTE:
                at = _string_end(raw, head)
                yield head, at
                break  # go on after the string
            yield head, end
        else:
            return


def _walked(raw: bytes, at: int) -> int | None:
    """Walk the array or object that opens at *at* in *raw* to its end:
    the count of :func:`count_vocabulary`. Inside the vocabulary, and at
    ``model``'s own level, what lies between the tokens is read too
    (:class:`~pitloom.extract.ai_model._vocab_entries.VocabEntries`)."""
    walk = _Walk(raw)
    stack = walk.stack
    last = at
    for walked, (head, end) in enumerate(_tokens(raw, at)):
        if walked == TOKENIZER_JSON_MAX_TOKENS:
            raise TokensOverCap
        byte = raw[head]
        if walk.entries is not None:
            walk.entry(walk.entries, byte, last, head)
        elif walk.model is not None and len(stack) == 2:
            walk.level(walk.model, byte, last, head)
        last = end
        if byte == _QUOTE:
            walk.string(head, end)
        elif byte in _OPENING:
            if walk.quiet(len(stack)) and len(stack) < MAX_DEPTH:
                stack.append(byte)
            else:
                walk.open(byte)
        elif byte not in _CLOSING:
            raise TokenizerMalformed("a byte outside a string JSON does not have")
        elif walk.quiet(len(stack) - 1) and stack[-1] == byte - 2:
            del stack[-1]  # closing what is open, where nothing is looked for
        elif walk.close(head, byte):
            return walk.count
    raise TokenizerMalformed("it ends inside an array or object")


def _check_utf8(raw: bytes) -> None:
    """Raise :class:`TokenizerNotUtf8` unless *raw* is UTF-8 throughout:
    decoded a slice at a time, the text dropped."""
    decoder = getincrementaldecoder("utf-8")()
    view = memoryview(raw)
    try:
        for start in range(0, len(raw), _DECODE_BYTES):
            decoder.decode(view[start : start + _DECODE_BYTES])
        decoder.decode(b"", final=True)
    except UnicodeDecodeError as exc:
        raise TokenizerNotUtf8(exc.reason) from None


def count_vocabulary(raw: bytes) -> int | None:
    """How many entries the vocabulary of the ``tokenizer.json`` whose
    bytes are *raw* holds: those of its ``model.vocab``, an object (BPE,
    WordPiece: token to id; its keys) or a list (Unigram: token and score;
    its elements), counted as written; an empty one is ``0``. ``None``
    when the file states none: no object under ``model``, no ``vocab``
    there, or one that is neither.

    The bytes are walked, never parsed: only ``model.vocab`` at that exact
    place is counted (a ``vocab`` key elsewhere, or the word in a string,
    is not). Checked as a parser checks them: the encoding (UTF-8, a byte
    order mark allowed), each string (closed; its escapes; no control
    character), the arrays and objects (balanced, no deeper than
    :data:`MAX_DEPTH`), every byte outside a string (one JSON text can
    hold there), nothing after the top level, and inside ``model.vocab``
    and at ``model``'s own level around it the grammar (each comma,
    colon, number and literal in its place). Where a parser differs:

    - a key written twice counts twice, and a second ``vocab`` or
      ``model`` replaces the first only when it is an array or an object
      (a parser keeps the last, of any type);
    - elsewhere (inside another value of ``model``, or outside
      ``model``) the grammar between the tokens is not checked: a number
      or a literal no parser reads (``tru``, ``01``), a missing or stray
      comma or colon, is not noticed there;
    - an integer of more digits than the interpreter converts (4,300) is
      read, where :func:`json.loads` refuses it.

    Raises:
        TokenizerNotUtf8: It is not UTF-8 (UTF-16 and UTF-32, which a
            parser also reads, are not walked).
        TokenizerMalformed: The walk cannot follow the file: empty, or
            broken as above.
        NotAnObject: Its top level is no JSON object.
        TokensOverCap: It holds more tokens than the walk takes.
    """
    if not is_utf8_json(raw):
        raise TokenizerNotUtf8(f"encoded as {detect_encoding(raw)}")
    _check_utf8(raw)
    first = _NOT_SPACE.search(raw, len(BOM_UTF8) if raw.startswith(BOM_UTF8) else 0)
    if first is None:
        raise TokenizerMalformed("no JSON value in it")
    if raw[first.start()] not in _OPENING:
        raise NotAnObject
    count = _walked(raw, first.start())
    if raw[first.start()] != _OPENING[1]:
        raise NotAnObject  # an array, walked to tell that it is well formed
    return count
