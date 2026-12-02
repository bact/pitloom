# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Byte builder for fastText tests: a whole model file laid out by hand, as
``FastText::saveModel`` writes it (the real fixtures are both quantised and
pruned; this one is dense unless asked).

See also: :mod:`pitloom.extract.ai_model.formats.fasttext_layout` (the
layout) and :mod:`tests.extract.ai_model.formats.test_fasttext_layout`.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping, Sequence

MAGIC = 793712314
#: Where the Args block and the dictionary header start.
ARGS_OFFSET = 8
DICTIONARY_OFFSET = 64
#: The Args ``int32`` fields in file order, with this builder's values.
ARGS = {
    "dim": 2,
    "ws": 5,
    "epoch": 5,
    "minCount": 1,
    "neg": 5,
    "wordNgrams": 1,
    "loss": 3,  # softmax
    "model": 3,  # supervised
    "bucket": 1000,
    "minn": 0,
    "maxn": 0,
    "lrUpdateRate": 100,
}
_T = 1e-4


def _entry(word: bytes, count: int, kind: int) -> bytes:
    return word + b"\x00" + struct.pack("<qb", count, kind)


def _dense(rows: int, cols: int) -> bytes:
    return struct.pack("<qq", rows, cols) + bytes(4 * max(rows * cols, 0))


def _quantised(rows: int, qnorm: int, pq_dim: int) -> bytes:
    pq = struct.pack("<iiii", pq_dim, 1, pq_dim, pq_dim) + bytes(4 * 256 * pq_dim)
    data = struct.pack("<Bqqi", qnorm, rows, pq_dim, rows) + bytes(rows) + pq
    return data + (bytes(rows) + pq if qnorm else b"")


# pylint: disable-next=too-many-arguments
def fasttext_file(
    *,
    version: int = 12,
    args: Mapping[str, int] | None = None,
    words: Sequence[bytes] = (b"hello",),
    labels: Sequence[bytes] = (b"__label__pos",),
    counts: Sequence[int] = (),
    pruned: int = -1,
    flags: tuple[int, int] = (0, 0),
    qnorm: int = 0,
    rows: int = 2,
) -> bytes:
    """A whole fastText model: *counts* the entries' counts, words then
    labels (1 for each not given), *flags* the ``quant_input`` and ``qout``
    bytes, *rows* each matrix's row count (``dim`` columns), *pruned* the
    pruned-index size (that many pairs follow the entries when positive)."""
    values = {**ARGS, **(args or {})}
    dim = values["dim"]
    data = struct.pack("<ii", MAGIC, version)
    data += struct.pack("<12id", *values.values(), _T)
    entries = len(words) + len(labels)
    data += struct.pack("<iiiqq", entries, len(words), len(labels), 9, pruned)
    kinds = [0] * len(words) + [1] * len(labels)
    full = [*counts, *[1] * (entries - len(counts))]
    data += b"".join(map(_entry, [*words, *labels], full, kinds))
    data += bytes(8 * max(pruned, 0))
    quant_input, qout = flags
    data += bytes([quant_input])
    data += _quantised(rows, qnorm, dim) if quant_input else _dense(rows, dim)
    data += bytes([qout])
    data += _quantised(rows, qnorm, dim) if quant_input and qout else _dense(rows, dim)
    return data
