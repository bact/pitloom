# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a fastText model file holds every byte its header declares.

fastText's native loader (``FastText::loadModel``) never checks its input
stream: on a truncated file it keeps the values of the reads that came up
short (uninitialised memory), and a dictionary word cut before its NUL makes
it read past the end for ever. :func:`check_fasttext_layout` walks the same
layout in Python first, so the loader only ever runs on a file that is whole.
It reads the fixed header, the dictionary in chunks and the few header
fields of each matrix; it seeks over the matrix data, never reading it.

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

See also: :mod:`pitloom.extract.ai_model.fasttext` (Pitloom's reader).
"""

from __future__ import annotations

import os
import struct
from typing import IO

from ._errors import Malformed, UnsupportedVersion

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
_ENTRY_TAIL = 9  # int64 count, int8 type
_PRUNE_PAIR = 8
_DENSE = struct.Struct("<qq")  # m, n
_QUANT = struct.Struct("<Bqqi")  # qnorm, m, n, codesize
_PQ = struct.Struct("<iiii")  # dim, nsubq, dsub, lastdsub
_PQ_CENTROIDS = 256  # ksub: 1 << nbits, nbits 8
_FLOAT = 4
_CHUNK = 1 << 16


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

    def skip_word(self) -> None:
        """Pass over a NUL-terminated word, one chunk in memory at most."""
        while True:
            nul = self._buffer.find(b"\x00", self._at)
            if nul >= 0:
                self.offset += nul + 1 - self._at
                self._at = nul + 1
                return
            self.offset += len(self._buffer) - self._at
            self._buffer, self._at = b"", 0
            self._fill()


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


def _check_args(values: tuple[int, ...]) -> None:
    """Refuse Args no fastText writes: a negative count or size, an unknown
    loss or model kind."""
    for name, value in zip(_ARGS_FIELDS, values, strict=True):
        kinds = _KINDS.get(name)
        if value < 0 or (kinds is not None and value not in kinds):
            raise Malformed(f"args.{name} is {value}")


def _check_dictionary(cursor: _Cursor, size: int) -> int:
    """The dictionary's pruned-index size, after checking its header against
    itself and against *size* (the file's), and walking its entries."""
    entries, nwords, nlabels, ntokens, pruned = _DICTIONARY.unpack(
        cursor.take(_DICTIONARY.size)
    )
    if min(nwords, nlabels, ntokens) < 0 or entries != nwords + nlabels:
        raise Malformed(
            f"dictionary of {entries} entries: {nwords} words, {nlabels} labels, "
            f"{ntokens} tokens"
        )
    if pruned < -1:
        raise Malformed(f"pruned index of {pruned} pairs")
    # The least the rest can hold: each entry, each pair, the two flags and
    # two empty dense matrices. Refuses a short file before walking it.
    least = (
        cursor.offset
        + entries * (1 + _ENTRY_TAIL)
        + max(pruned, 0) * _PRUNE_PAIR
        + 2 * (1 + _DENSE.size)
    )
    if least > size:
        raise Malformed(f"truncated: {least} bytes needed, the file holds {size}")
    labels = 0
    for _ in range(entries):
        cursor.skip_word()
        kind = cursor.take(_ENTRY_TAIL)[-1]
        if kind > 1:
            raise Malformed(f"dictionary entry of type {kind}")
        labels += kind
    if labels != nlabels:
        raise Malformed(f"dictionary holds {labels} labels, its header {nlabels}")
    return int(pruned)


def check_fasttext_layout(handle: IO[bytes]) -> int:
    """Check that the fastText model in *handle* is whole; its version.

    Args:
        handle: A binary file object, at its start, that can seek.

    Returns:
        The file's format version (11 or 12).

    Raises:
        pitloom.extract.ai_model.formats.Malformed: The file is not a
            fastText model, is shorter than its header declares, or holds
            a value fastText never writes there.
        pitloom.extract.ai_model.formats.UnsupportedVersion: Its version
            is not 11 or 12.
    """
    size = handle.seek(0, os.SEEK_END)
    handle.seek(0)
    cursor = _Cursor(handle, size)
    magic, version = _START.unpack(cursor.take(_START.size))
    if magic != MAGIC:
        raise Malformed("no fastText magic")
    if version not in _VERSIONS:
        raise UnsupportedVersion(f"fastText file version {version}")
    _check_args(_ARGS.unpack(cursor.take(_ARGS.size))[: len(_ARGS_FIELDS)])
    pruned = _check_dictionary(cursor, size)
    cursor.skip(max(pruned, 0) * _PRUNE_PAIR)
    quant_input = _flag(cursor, "quant_input")
    (_skip_quantised if quant_input else _skip_dense)(cursor)
    qout = _flag(cursor, "qout")
    (_skip_quantised if quant_input and qout else _skip_dense)(cursor)
    return int(version)
