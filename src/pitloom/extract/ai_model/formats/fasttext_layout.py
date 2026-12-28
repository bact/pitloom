# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a fastText model file is one the native loader can load safely.

fastText's native loader (``FastText::loadModel``) never checks its input
stream: on a truncated file it keeps the values of the reads that came up
short (uninitialised memory), and a dictionary word cut before its NUL makes
it read past the end for ever. Some values it reads crash or hang it on a
whole file too. :func:`check_fasttext_layout` walks the same layout in
Python first, so the loader only ever runs on a file that is whole and
holds none of those values. It reads the fixed header, the dictionary in
chunks and the few header fields of each matrix; it seeks over the matrix
data, never reading it.

The layout, little-endian, as fastText 0.9 (``fasttext-community`` 0.11)
writes it (``src/fasttext.cc`` ``saveModel``, ``src/args.cc`` ``Args::save``,
``src/dictionary.cc`` ``Dictionary::save``, ``src/densematrix.cc``,
``src/quantmatrix.cc``, ``src/productquantizer.cc``):

- magic ``int32`` 793712314, version ``int32`` (11 or 12);
- Args: twelve ``int32`` (dim, ws, epoch, minCount, neg, wordNgrams, loss,
  model, bucket, minn, maxn, lrUpdateRate) and ``double`` t: 56 bytes;
- Dictionary header: ``int32`` size, nwords, nlabels, ``int64`` ntokens,
  pruneidx_size: 28 bytes (92 bytes from the start of the file);
- *size* entries: the word, NUL-terminated, ``int64`` count, ``int8`` type
  (0 word, 1 label), so at least 10 bytes each; then *pruneidx_size* pairs
  of ``int32`` (none when it is -1, not pruned);
- ``bool`` quant_input, the input matrix, ``bool`` qout, the output matrix:
  a quantised matrix when quant_input (for the output, quant_input and
  qout), else a dense one;
- dense matrix: ``int64`` m, n, then m * n ``float32``;
- quantised matrix: ``bool`` qnorm, ``int64`` m, n, ``int32`` codesize,
  codesize code bytes, a product quantiser, and with qnorm m norm codes
  and a second product quantiser;
- product quantiser: ``int32`` dim, nsubq, dsub, lastdsub, then
  dim * 256 ``float32`` centroids.

So no file shorter than 126 bytes is whole (an empty dictionary, two empty
dense matrices). A file longer than its layout is accepted: the loader
ignores what follows.

Values the native loader cannot load safely, refused as
:class:`~pitloom.extract.ai_model.formats.Malformed`:

- a negative Args count or size, an unknown loss or model kind;
- ``bucket`` 0 when the loader computes character n-grams (``maxn`` over
  0, ``minn`` at most ``maxn``): ``Dictionary::computeSubwords`` takes each
  n-gram's hash modulo ``bucket``, a division by zero (SIGFPE). A version
  11 supervised model computes none: the loader resets its ``maxn`` to 0;
- a dictionary count outside 0 to 10**15 - 1: a negative one has no
  square root for ``NegativeSamplingLoss``'s table, and
  ``HierarchicalSoftmaxLoss::buildTree`` (``src/loss.cc``) marks a node not
  yet built with the count 1e15, so a count that large builds a tree that
  indexes out of bounds (SIGSEGV) or follows its own parents in a loop
  (memory without end);
- a dictionary header that disagrees with itself or its entries, an entry
  type other than word or label;
- a pruned index of more pairs than ``bucket`` (an ``int32``, so never over
  2**31 - 1, past which the loader's ``int32`` loop counter never ends);
- a matrix or product quantiser of a negative size, a flag not 0 or 1.

The loader also computes every entry's character n-grams, in time and
memory growing with the word's length times ``maxn``: the walk sums an
upper bound of that work (:func:`subword_units`) and stops at
``Limits.max_fasttext_subword_units``
(:class:`~pitloom.extract.ai_model.formats.LimitExceeded`). It stops at
``Limits.max_fasttext_entries`` entries too: an empty one is 10 bytes, which
a sparse file holds for nothing.

See also: :mod:`pitloom.extract.ai_model.fasttext` (Pitloom's reader).
"""

from __future__ import annotations

import os
import struct
from typing import IO, NamedTuple

from ._errors import LimitExceeded, Malformed, UnsupportedVersion
from ._limits import Limits

MAGIC = 793712314
_VERSIONS = (11, 12)
_START = struct.Struct("<ii")  # magic, version
# The Args fields Pitloom reads, in file order; lrUpdateRate (int32) and t
# (double) follow, unchecked.
_ARGS_FIELDS = (
    "dim",
    "ws",
    "epoch",
    "minCount",
    "neg",
    "wordNgrams",
    "loss",
    "model",
    "bucket",
    "minn",
    "maxn",
)
_ARGS = struct.Struct("<12id")
_DICTIONARY = struct.Struct("<iiiqq")  # size, nwords, nlabels, ntokens, pruned
# The enumerated Args fields and their values; every other field is a count
# or a size, never negative.
_KINDS = {
    "loss": range(1, 5),  # hs, ns, softmax, ova
    "model": range(1, 4),  # cbow, skipgram, supervised
}
_SUPERVISED = 3
#: The loader resets ``maxn`` to 0 for a supervised model of this file
#: version (``src/fasttext.cc`` ``loadModel``: old supervised models used no
#: character n-grams), so the value is a default there; cbow and skipgram
#: keep theirs.
MAXN_RESET_VERSION = 11
_ENTRY_TAIL = struct.Struct("<qb")  # count, type
# The dictionary counts the loader takes: not negative, and below 1e15,
# HierarchicalSoftmaxLoss::buildTree's count of a node not yet built.
_COUNTS = range(0, 10**15)
# The UTF-8 continuation bytes, which computeSubwords joins to the character
# before them.
_CONTINUATION = bytes(range(0x80, 0xC0))
_PRUNE_PAIR = 8
_DENSE = struct.Struct("<qq")  # m, n
_QUANT = struct.Struct("<Bqqi")  # qnorm, m, n, codesize
_PQ = struct.Struct("<iiii")  # dim, nsubq, dsub, lastdsub
_PQ_CENTROIDS = 256  # ksub: 1 << nbits, nbits 8
_FLOAT = 4
_CHUNK = 1 << 16


class _Args(NamedTuple):
    """The Args the dictionary check needs, as the loader uses them."""

    bucket: int
    minn: int
    maxn: int  # 0 where the loader resets it


class _Header(NamedTuple):
    """The dictionary header."""

    entries: int
    nwords: int
    nlabels: int
    ntokens: int
    pruned: int


class _Cursor:
    """A forward-only reader over *handle* that knows the file's *size*."""

    def __init__(self, handle: IO[bytes], size: int) -> None:
        self._handle = handle
        self._size = size
        self._buffer = b""
        self._at = 0  # position in the buffer
        self.offset = 0  # position in the file

    def _fill(self) -> None:
        chunk = self._handle.read(_CHUNK)
        if not chunk:
            raise Malformed(f"truncated: the file ends at byte {self._size}")
        self._buffer = self._buffer[self._at :] + chunk
        self._at = 0

    def _need(self, count: int) -> None:
        if self.offset + count > self._size:
            raise Malformed(
                f"truncated: {self.offset + count} bytes needed, "
                f"the file holds {self._size}"
            )

    def take(self, count: int) -> bytes:
        """The next *count* bytes."""
        self._need(count)
        while len(self._buffer) - self._at < count:
            self._fill()
        data = self._buffer[self._at : self._at + count]
        self._at += count
        self.offset += count
        return data

    def skip(self, count: int) -> None:
        """Pass over the next *count* bytes, seeking when they are not
        buffered."""
        self._need(count)
        self.offset += count
        if count <= len(self._buffer) - self._at:
            self._at += count
        else:
            self._handle.seek(self.offset)
            self._buffer, self._at = b"", 0

    def skip_word(self) -> tuple[int, int]:
        """Pass over a NUL-terminated word, one chunk in memory at most; its
        length in bytes and how many of them are UTF-8 continuation bytes."""
        length = continuation = 0
        while True:
            nul = self._buffer.find(b"\x00", self._at)
            end = len(self._buffer) if nul < 0 else nul
            part = self._buffer[self._at : end]
            length += len(part)
            continuation += len(part) - len(part.translate(None, _CONTINUATION))
            self.offset += len(part)
            if nul >= 0:
                self.offset += 1
                self._at = nul + 1
                return length, continuation
            self._buffer, self._at = b"", 0
            self._fill()


def subword_units(length: int, continuation: int, minn: int, maxn: int) -> int:
    """An upper bound of the work the loader's ``Dictionary::computeSubwords``
    does on one entry, in units: each n-gram built, each byte appended to
    one and each byte hashed counts one.

    The loader adds ``<`` and ``>`` to the entry's *length* bytes, then from
    each character (a byte that is not a UTF-8 continuation byte, with the
    *continuation* bytes after it) builds the n-grams of 1 to *maxn*
    characters, hashing those of at least *minn*: at most ``2 * longest +
    continuation`` units to build them, ``longest + continuation`` to hash
    each, ``longest`` the most characters an n-gram holds.
    """
    chars = length + 2 - continuation
    longest = min(maxn, chars)
    if longest <= 0:
        return 0
    hashed = max(0, longest - max(minn, 1) + 1)
    return chars * (2 * longest + continuation + hashed * (longest + continuation))


def _flag(cursor: _Cursor, name: str) -> bool:
    """A one-byte ``bool``: 0 or 1."""
    value = cursor.take(1)[0]
    if value > 1:
        raise Malformed(f"{name} is {value}, not a bool")
    return value == 1


def _skip_dense(cursor: _Cursor) -> None:
    rows, cols = _DENSE.unpack(cursor.take(_DENSE.size))
    if rows < 0 or cols < 0:
        raise Malformed(f"matrix of {rows} x {cols}")
    cursor.skip(rows * cols * _FLOAT)


def _skip_product_quantiser(cursor: _Cursor) -> None:
    dim = _PQ.unpack(cursor.take(_PQ.size))[0]
    if dim < 0:
        raise Malformed(f"product quantiser of dimension {dim}")
    cursor.skip(dim * _PQ_CENTROIDS * _FLOAT)


def _skip_quantised(cursor: _Cursor) -> None:
    qnorm, rows, cols, codesize = _QUANT.unpack(cursor.take(_QUANT.size))
    if qnorm > 1:
        raise Malformed(f"qnorm is {qnorm}, not a bool")
    if rows < 0 or cols < 0 or codesize < 0:
        raise Malformed(f"quantised matrix of {rows} x {cols}, {codesize} codes")
    cursor.skip(codesize)
    _skip_product_quantiser(cursor)
    if qnorm:
        cursor.skip(rows)
        _skip_product_quantiser(cursor)


def _check_args(values: tuple[int, ...], version: int) -> _Args:
    """The Args of *values*, after refusing those the native loader cannot
    load safely: a negative count or size, an unknown loss or model kind,
    and ``bucket`` 0 where the loader hashes character n-grams."""
    args = dict(zip(_ARGS_FIELDS, values, strict=True))
    for name, value in args.items():
        kinds = _KINDS.get(name)
        if value < 0 or (kinds is not None and value not in kinds):
            raise Malformed(f"args.{name} is {value}")
    maxn = args["maxn"]
    if version == MAXN_RESET_VERSION and args["model"] == _SUPERVISED:
        maxn = 0
    if args["bucket"] == 0 and 0 < maxn and args["minn"] <= maxn:
        raise Malformed(
            f"args.bucket is 0, with character n-grams of {args['minn']} to {maxn}"
        )
    return _Args(args["bucket"], args["minn"], maxn)


def _check_dictionary_header(cursor: _Cursor, size: int, args: _Args) -> _Header:
    """The dictionary header, after checking it against itself, *args* and
    *size* (the file's)."""
    header = _Header(*_DICTIONARY.unpack(cursor.take(_DICTIONARY.size)))
    entries, nwords, nlabels, ntokens, pruned = header
    if min(nwords, nlabels, ntokens) < 0 or entries != nwords + nlabels:
        raise Malformed(
            f"dictionary of {entries} entries: {nwords} words, {nlabels} labels, "
            f"{ntokens} tokens"
        )
    if pruned < -1:
        raise Malformed(f"pruned index of {pruned} pairs")
    # bucket is an int32, so this also keeps the loader's int32 loop over
    # the pairs from passing 2**31 - 1.
    if pruned > args.bucket:
        raise Malformed(
            f"pruned index of {pruned} pairs, more than args.bucket {args.bucket}"
        )
    # The least the rest can hold: each entry, each pair, the two flags and
    # two empty dense matrices. Refuses a short file before walking it.
    least = (
        cursor.offset
        + entries * (1 + _ENTRY_TAIL.size)
        + max(pruned, 0) * _PRUNE_PAIR
        + 2 * (1 + _DENSE.size)
    )
    if least > size:
        raise Malformed(
            f"truncated: at least {least} bytes needed, the file holds {size}"
        )
    return header


def _check_dictionary(cursor: _Cursor, size: int, args: _Args, limits: Limits) -> int:
    """The dictionary's pruned-index size, after checking its header
    (:func:`_check_dictionary_header`) and walking its entries."""
    header = _check_dictionary_header(cursor, size, args)
    labels = units = 0
    for walked in range(header.entries):
        if walked == limits.max_fasttext_entries:
            raise LimitExceeded(
                f"dictionary of more than {walked} entries", "max_fasttext_entries"
            )
        length, continuation = cursor.skip_word()
        count, kind = _ENTRY_TAIL.unpack(cursor.take(_ENTRY_TAIL.size))
        if count not in _COUNTS:
            raise Malformed(f"dictionary entry of count {count}")
        if kind not in (0, 1):
            raise Malformed(f"dictionary entry of type {kind}")
        labels += kind
        units += subword_units(length, continuation, args.minn, args.maxn)
        if units > limits.max_fasttext_subword_units:
            raise LimitExceeded(
                f"dictionary subwords of more than "
                f"{limits.max_fasttext_subword_units} units",
                "max_fasttext_subword_units",
            )
    if labels != header.nlabels:
        raise Malformed(
            f"dictionary holds {labels} labels, its header {header.nlabels}"
        )
    return header.pruned


def check_fasttext_layout(handle: IO[bytes], limits: Limits | None = None) -> int:
    """Check that the fastText model in *handle* is one the native loader
    can load safely; its version.

    Args:
        handle: A binary file object, at its start, that can seek.
        limits: The bounds of the walk (``max_fasttext_subword_units``,
            ``max_fasttext_entries``); the defaults when ``None``.

    Returns:
        The file's format version (11 or 12).

    Raises:
        pitloom.extract.ai_model.formats.Malformed: The file is not a
            fastText model, is shorter than its header declares, or holds
            a value the native loader cannot load safely.
        pitloom.extract.ai_model.formats.UnsupportedVersion: Its version
            is not 11 or 12.
        pitloom.extract.ai_model.formats.LimitExceeded: Its dictionary's
            subwords are over ``limits.max_fasttext_subword_units``, or its
            entries over ``limits.max_fasttext_entries``.
    """
    size = handle.seek(0, os.SEEK_END)
    handle.seek(0)
    cursor = _Cursor(handle, size)
    magic, version = _START.unpack(cursor.take(_START.size))
    if magic != MAGIC:
        raise Malformed("no fastText magic")
    if version not in _VERSIONS:
        raise UnsupportedVersion(f"fastText file version {version}")
    args = _check_args(
        _ARGS.unpack(cursor.take(_ARGS.size))[: len(_ARGS_FIELDS)], version
    )
    pruned = _check_dictionary(cursor, size, args, limits or Limits())
    cursor.skip(max(pruned, 0) * _PRUNE_PAIR)
    quant_input = _flag(cursor, "quant_input")
    (_skip_quantised if quant_input else _skip_dense)(cursor)
    qout = _flag(cursor, "qout")
    (_skip_quantised if quant_input and qout else _skip_dense)(cursor)
    return int(version)
