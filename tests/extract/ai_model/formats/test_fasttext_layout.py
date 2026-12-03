# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fastText layout check: the fixtures and built files are whole, every
cut of them is refused, and one case per header value the native loader
cannot load safely.

See also: :mod:`pitloom.extract.ai_model.formats.fasttext_layout`,
:mod:`tests.extract.ai_model.fasttext_builders` and
test_fasttext_layout_adversarial.py (the values that crash or hang the
loader on a whole file, and the subword bound).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import struct
from pathlib import Path
from typing import Any

import pytest

from pitloom.extract.ai_model.formats import FormatError, Malformed, UnsupportedVersion
from pitloom.extract.ai_model.formats.fasttext_layout import check_fasttext_layout
from tests.extract.ai_model.fasttext_builders import (
    ARGS,
    ARGS_OFFSET,
    DICTIONARY_OFFSET,
    fasttext_file,
)

_FT = Path(__file__).parents[3] / "fixtures" / "aimodels" / "fasttext"
_SENTIMENT = (_FT / "sentimentdemo.bin").read_bytes()
_LID = (_FT / "lid.176.ftz").read_bytes()

#: Built files covering each matrix kind and the pruned index.
_BUILT = {
    "dense": fasttext_file(),
    "dense-v11": fasttext_file(version=11),
    "quant-input": fasttext_file(flags=(1, 0)),
    # qout without quant_input: the loader reads a dense output matrix
    "dense-qout": fasttext_file(flags=(0, 1)),
    "quant-both-qnorm": fasttext_file(flags=(1, 1), qnorm=1, pruned=2),
    "ngrams": fasttext_file(args={"minn": 3, "maxn": 6}, words=(b"hello", b"")),
    "unsupervised": fasttext_file(args={"model": 2, "loss": 2}, labels=()),
}


def _check(data: bytes) -> int:
    return check_fasttext_layout(io.BytesIO(data))


def _reason(data: bytes) -> str:
    with pytest.raises(FormatError) as caught:
        _check(data)
    return caught.value.reason


@pytest.mark.parametrize("data", [_SENTIMENT, _LID], ids=["sentimentdemo", "lid176"])
def test_the_fixtures_are_whole_to_their_last_byte(data: bytes) -> None:
    assert _check(data) == 12
    assert _check(data + b"tail") == 12  # the loader ignores what follows
    assert _reason(data[:-1]) == (
        f"truncated: {len(data)} bytes needed, the file holds {len(data) - 1}"
    )


@pytest.mark.parametrize(
    "length", [0, 7, 8, 63, 64, 91, 92, 93, 100, 400, 4096, 50_000]
)
@pytest.mark.parametrize("data", [_SENTIMENT, _LID], ids=["sentimentdemo", "lid176"])
def test_a_cut_fixture_is_refused_the_same_way_each_time(
    data: bytes, length: int
) -> None:
    first = _reason(data[:length])
    assert first.startswith("truncated: ")
    assert _reason(data[:length]) == first


@pytest.mark.parametrize("name", list(_BUILT))
def test_a_built_file_is_whole_and_every_cut_of_it_refused(name: str) -> None:
    data = _BUILT[name]
    assert _check(data) == (11 if name == "dense-v11" else 12)
    for length in range(len(data)):
        with pytest.raises(Malformed, match="^truncated: "):
            _check(data[:length])


def test_the_smallest_whole_file_is_126_bytes() -> None:
    data = fasttext_file(words=(), labels=(), rows=0)
    assert len(data) == 126 and _check(data) == 12


def test_a_word_longer_than_a_chunk_is_walked_and_its_cut_refused() -> None:
    data = fasttext_file(words=(b"w" * 200_000, b"x"))
    assert _check(data) == 12
    cut = 92 + 100_000  # inside the long word, past the least-size check
    assert _reason(data[:cut]).startswith("truncated: ")


def _patched(offset: int, fmt: str, *values: Any, data: bytes | None = None) -> bytes:
    buffer = bytearray(fasttext_file() if data is None else data)
    struct.pack_into(fmt, buffer, offset, *values)
    return bytes(buffer)


_FIELDS = list(ARGS)


@pytest.mark.parametrize(
    ("name", "value"),
    [(n, -1) for n in _FIELDS[:11]]
    + [("loss", 0), ("loss", 5), ("model", 0), ("model", 4)],
)
def test_an_args_value_the_loader_cannot_load_is_refused(name: str, value: int) -> None:
    data = _patched(ARGS_OFFSET + 4 * _FIELDS.index(name), "<i", value)
    assert _reason(data) == f"args.{name} is {value}"


def test_lr_update_rate_is_not_checked() -> None:
    assert _check(_patched(ARGS_OFFSET + 4 * _FIELDS.index("lrUpdateRate"), "<i", -1))


@pytest.mark.parametrize(
    ("counts", "reason"),
    [
        ((3, 1, 1, 9, -1), "dictionary of 3 entries: 1 words, 1 labels, 9 tokens"),
        ((0, -1, 1, 9, -1), "dictionary of 0 entries: -1 words, 1 labels, 9 tokens"),
        ((2, 1, 1, -9, -1), "dictionary of 2 entries: 1 words, 1 labels, -9 tokens"),
        ((2, 1, 1, 9, -2), "pruned index of -2 pairs"),
        ((2, 2, 0, 9, -1), "dictionary holds 1 labels, its header 0"),
        ((2, 0, 2, 9, -1), "dictionary holds 1 labels, its header 2"),
        (
            (2, 1, 1, 9, 10**6),
            "truncated: at least 8000146 bytes needed, the file holds 195",
        ),
    ],
    ids=["sum", "negative", "tokens", "pruned", "labels", "labels-few", "least-size"],
)
def test_a_dictionary_header_the_loader_cannot_load_is_refused(
    counts: tuple[int, ...], reason: str
) -> None:
    data = fasttext_file(args={"bucket": 10**6})
    assert _reason(_patched(DICTIONARY_OFFSET, "<iiiqq", *counts, data=data)) == reason


def test_an_entry_of_an_unknown_type_is_refused() -> None:
    offset = 92 + len(b"hello\x00") + 8  # the first entry's type
    assert _reason(_patched(offset, "<B", 2)) == "dictionary entry of type 2"


def _after_dictionary() -> int:
    return 92 + len(b"hello\x00") + 9 + len(b"__label__pos\x00") + 9


@pytest.mark.parametrize(
    ("data", "offset", "fmt", "value", "reason"),
    [
        (None, 0, "<B", 2, "quant_input is 2, not a bool"),
        (None, 1 + 16 + 16, "<B", 2, "qout is 2, not a bool"),
        (None, 1, "<q", -1, "matrix of -1 x 2"),
        (None, 1, "<qq", (0, -1), "matrix of 0 x -1"),
        (fasttext_file(flags=(1, 0)), 1, "<B", 2, "qnorm is 2, not a bool"),
        (
            fasttext_file(flags=(1, 0)),
            1 + 17,
            "<i",
            -1,
            "quantised matrix of 2 x 2, -1 codes",
        ),
        (
            fasttext_file(flags=(1, 0)),
            1 + 1,
            "<qq",
            (0, -1),
            "quantised matrix of 0 x -1, 2 codes",
        ),
        (
            fasttext_file(flags=(1, 0)),
            1 + 21 + 2,
            "<i",
            -1,
            "product quantiser of dimension -1",
        ),
    ],
    ids=[
        "quant-input",
        "qout",
        "dense-rows",
        "dense-cols",
        "qnorm",
        "codesize",
        "quant-cols",
        "pq-dim",
    ],
)
def test_a_matrix_header_the_loader_cannot_load_is_refused(
    data: bytes | None,
    offset: int,
    fmt: str,
    value: int | tuple[int, int],
    reason: str,
) -> None:
    values = value if isinstance(value, tuple) else (value,)
    patched = _patched(_after_dictionary() + offset, fmt, *values, data=data)
    assert _reason(patched) == reason


@pytest.mark.parametrize(
    ("data", "exc", "reason"),
    [
        (struct.pack("<ii", 1234, 12) + bytes(200), Malformed, "no fastText magic"),
        (fasttext_file(version=10), UnsupportedVersion, "fastText file version 10"),
        (fasttext_file(version=13), UnsupportedVersion, "fastText file version 13"),
    ],
    ids=["magic", "v10", "v13"],
)
def test_no_magic_or_an_unknown_version_is_refused(
    data: bytes, exc: type[FormatError], reason: str
) -> None:
    with pytest.raises(exc) as caught:
        _check(data)
    assert caught.value.reason == reason


class _CountingReader(io.BytesIO):
    """Records the size of each read."""

    def __init__(self, data: bytes) -> None:
        super().__init__(data)
        self.reads: list[int] = []

    def read(self, size: int | None = -1, /) -> bytes:
        data = super().read(size)
        self.reads.append(len(data))
        return data


def test_matrix_data_is_passed_over_never_read() -> None:
    data = fasttext_file(rows=100_000)  # two 800,000-byte matrices
    handle = _CountingReader(data)
    assert check_fasttext_layout(handle) == 12
    assert sum(handle.reads) < 200_000 < len(data)
