# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fastText layout check on whole files the native loader cannot load
safely: a dictionary count that breaks its Huffman tree, ``bucket`` 0 where
it hashes n-grams, a pruned index past ``bucket``, and n-grams over the
subword bound.

See also: test_fasttext_layout.py (truncation and the header values) and
:mod:`pitloom.extract.ai_model.formats.fasttext_layout`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import random
import struct

import pytest

from pitloom.extract.ai_model.formats import (
    FormatError,
    LimitExceeded,
    Limits,
    Malformed,
)
from pitloom.extract.ai_model.formats.fasttext_layout import (
    check_fasttext_layout,
    subword_units,
)
from tests.extract.ai_model.fasttext_builders import DICTIONARY_OFFSET, fasttext_file

_HS = {"loss": 1}  # hierarchical softmax: the loader builds its tree
_LABELS = (b"__label__a", b"__label__b", b"__label__c", b"__label__d")


def _check(data: bytes, limits: Limits | None = None) -> int:
    return check_fasttext_layout(io.BytesIO(data), limits)


def _reason(data: bytes, limits: Limits | None = None) -> str:
    with pytest.raises(FormatError) as caught:
        _check(data, limits)
    return caught.value.reason


@pytest.mark.parametrize(
    "counts",
    [(1, 2**61), (2**61, 1), (5, 1, 2**61, 3), (1, 10**15), (1, -1)],
    ids=["last", "first", "middle", "sentinel", "negative"],
)
def test_a_count_the_loader_cannot_build_a_tree_from_is_refused(
    counts: tuple[int, ...],
) -> None:
    """``buildTree`` marks an unbuilt node 1e15: a label count that large
    crashes it or loops (the review's hs_a, hs_b, hs_c); a negative count
    has no square root for negative sampling."""
    labels = _LABELS[: len(counts)]
    data = fasttext_file(args=_HS, labels=labels, counts=(1, *counts))
    bad = next(c for c in counts if not 0 <= c < 10**15)
    assert _reason(data) == f"dictionary entry of count {bad}"


@pytest.mark.parametrize("count", [0, 10**15 - 1])
def test_a_count_at_either_end_of_the_range_is_accepted(count: int) -> None:
    data = fasttext_file(args=_HS, labels=_LABELS[:2], counts=(1, count, 1))
    assert _check(data) == 12


@pytest.mark.parametrize(
    ("version", "args", "refused"),
    [
        (12, {"minn": 3, "maxn": 6}, True),
        (12, {"minn": 6, "maxn": 6}, True),
        (12, {"minn": 0, "maxn": 1}, True),
        (11, {"minn": 3, "maxn": 6, "model": 1}, True),  # cbow keeps maxn
        (11, {"minn": 3, "maxn": 6, "model": 2}, True),  # skipgram too
        (11, {"minn": 3, "maxn": 6}, False),  # supervised: maxn reset to 0
        (12, {"minn": 7, "maxn": 6}, False),  # no n-gram length
        (12, {"minn": 0, "maxn": 0}, False),  # no n-grams
    ],
    ids=["v12", "minn-maxn", "minn-0", "v11-cbow", "v11-skipgram",
         "v11-supervised", "minn-over-maxn", "maxn-0"],
)  # fmt: skip
def test_bucket_0_is_refused_where_the_loader_hashes_ngrams(
    version: int, args: dict[str, int], refused: bool
) -> None:
    """``hash % bucket`` divides by zero (the review's bucket0.bin, and
    lid-84.bin, a cbow model): refused only where an n-gram is hashed."""
    data = fasttext_file(version=version, args={"bucket": 0, **args})
    if refused:
        minn, maxn = args["minn"], args["maxn"]
        assert _reason(data) == (
            f"args.bucket is 0, with character n-grams of {minn} to {maxn}"
        )
    else:
        assert _check(data) == version
    assert _check(fasttext_file(version=version, args={"bucket": 1, **args}))


@pytest.mark.parametrize(
    ("bucket", "pruned", "refused"),
    [(10, 11, True), (10, 10, False), (0, 1, True), (2**31 - 1, 2**31, True)],
    ids=["over", "equal", "bucket-0", "int32"],
)
def test_a_pruned_index_past_bucket_is_refused(
    bucket: int, pruned: int, refused: bool
) -> None:
    """A pruned index maps n-gram buckets, so it holds at most ``bucket``
    pairs; ``bucket`` is an ``int32``, so the loader's ``int32`` loop over
    the pairs ends. Refused before the file is asked to hold the pairs."""
    data = fasttext_file(args={"bucket": bucket}, pruned=min(pruned, 16))
    buffer = bytearray(data)
    struct.pack_into("<q", buffer, DICTIONARY_OFFSET + 20, pruned)
    if refused:
        assert _reason(bytes(buffer)) == (
            f"pruned index of {pruned} pairs, more than args.bucket {bucket}"
        )
    else:
        assert _check(bytes(buffer)) == 12


def _native_units(word: bytes, minn: int, maxn: int) -> int:
    """The work ``Dictionary::computeSubwords`` does on *word*, in the units
    :func:`subword_units` bounds: each n-gram built, each byte appended and
    each byte hashed. Mirrors ``src/dictionary.cc``."""
    text = b"<" + word + b">"
    units = 0
    for start, byte in enumerate(text):
        if byte & 0xC0 == 0x80:
            continue
        end, length = start, 1
        while end < len(text) and length <= maxn:
            before = end
            end += 1
            while end < len(text) and text[end] & 0xC0 == 0x80:
                end += 1
            units += 1 + end - before  # built, and its bytes appended
            edge = length == 1 and (start == 0 or end == len(text))
            if length >= minn and not edge:
                units += end - start  # hashed
            length += 1
    return units


def _random_word(rng: random.Random) -> bytes:
    alphabet = [b"a", b"z", b"\xc3\xa9", b"\xe0\xb8\x81", b"\x80", b"\x80\x80\x80"]
    return b"".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 40)))


def test_subword_units_bound_what_the_loader_does() -> None:
    """Drift guard: the bound is never below the loader's own count, for
    words of ASCII, UTF-8 and stray continuation bytes."""
    rng = random.Random(20261203)
    for _ in range(2000):
        word = _random_word(rng)
        minn, maxn = rng.randrange(0, 8), rng.randrange(0, 12)
        continuation = sum(1 for byte in word if byte & 0xC0 == 0x80)
        bound = subword_units(len(word), continuation, minn, maxn)
        assert _native_units(word, minn, maxn) <= bound, (word, minn, maxn)
    assert subword_units(5, 2, 3, 0) == 0  # no n-grams, no units
    assert subword_units(5, 0, 3, 6) == 7 * (12 + 4 * 6)  # "<hello>"


def _units(words: tuple[bytes, ...], minn: int, maxn: int) -> int:
    return sum(
        subword_units(len(w), sum(0x80 <= b < 0xC0 for b in w), minn, maxn)
        for w in (*words, b"__label__pos")
    )


def test_the_subword_bound_is_inclusive_and_named() -> None:
    """Exact at the bound, continuation bytes counted (0x80 to 0xBF, also
    across a chunk boundary of the walk)."""
    words = (
        b"w" * 50,
        "\u00e9\u0e01".encode() * 5 + b"\x7f\xbf\xc0",
        b"a" + b"\x80" * 70_000,
    )
    data = fasttext_file(args={"minn": 1, "maxn": 2**31 - 1}, words=words)
    total = _units(words, 1, 2**31 - 1)
    assert _check(data, Limits(max_fasttext_subword_units=total)) == 12
    with pytest.raises(LimitExceeded) as caught:
        _check(data, Limits(max_fasttext_subword_units=total - 1))
    assert caught.value.bound == "max_fasttext_subword_units"
    assert caught.value.reason == (
        f"dictionary subwords of more than {total - 1} units"
    )


@pytest.mark.parametrize("empty", [False, True], ids=["words", "empty-words"])
def test_the_entry_bound_is_inclusive_and_counts_what_is_walked(empty: bool) -> None:
    """Three words and a label: four entries read, whatever they hold; an
    empty word costs no subword unit, so only this bound ends a walk of them."""
    words = (b"", b"", b"") if empty else (b"a", b"b", b"c")
    data = fasttext_file(words=words)
    assert _check(data, Limits(max_fasttext_entries=4)) == 12
    with pytest.raises(LimitExceeded) as caught:
        _check(data, Limits(max_fasttext_entries=3))
    assert caught.value.bound == "max_fasttext_entries"
    assert caught.value.reason == "dictionary of more than 3 entries"


def test_a_count_only_declared_reaches_no_entry_bound() -> None:
    """The header says more entries than the bound, the file ends before it:
    the file is cut, which is what is said."""
    data = bytearray(fasttext_file(words=(b"a",)))
    struct.pack_into("<iii", data, DICTIONARY_OFFSET, 50, 49, 1)
    reason = _reason(bytes(data), Limits(max_fasttext_entries=40))
    assert "entries" not in reason


@pytest.mark.parametrize(
    ("minn", "length"),
    [(0, 3000), (2**31 - 1, 80_000)],
    ids=["hashed", "built-only"],
)
def test_a_long_word_with_a_huge_maxn_is_over_the_default_bound(
    minn: int, length: int
) -> None:
    """The review's maxn.bin: cubic hashing; and n-grams built but never
    hashed (``minn`` past every word), quadratic."""
    args = {"minn": minn, "maxn": 2**31 - 1}
    data = fasttext_file(args=args, words=(b"w" * length,))
    with pytest.raises(LimitExceeded):
        _check(data)
    assert _check(data, Limits(max_fasttext_subword_units=10**12)) == 12


def test_the_default_bound_keeps_large_vocabularies() -> None:
    """Two million 30-byte words (longer than a real vocabulary's average)
    of n-grams of 3 to 6 characters, as large public models use, fit the
    default bound four times over."""
    per_word = subword_units(30, 0, 3, 6)
    assert 4 * 2_000_000 * per_word < Limits().max_fasttext_subword_units


@pytest.mark.parametrize(
    ("maxn", "per_entry", "file_at_cap", "share_of_40_mb"),
    [(1, 1002 * 3, 3.36e9, 0.012), (3, 1002 * 15, 672e6, 0.060)],
    ids=["maxn-1", "maxn-3"],
)
def test_the_documented_shapes_fit_the_cap_in_a_large_file(
    maxn: int, per_entry: int, file_at_cap: float, share_of_40_mb: float
) -> None:
    """The docs' shapes for the loader's memory: 1000-byte words, n-grams of
    1 to *maxn* characters, 1010 file bytes per entry. ``maxn`` 1 costs the
    most per unit (about 1.7 bytes, measured): the cap holds a 3.4 GB file
    of them (about 17 GB loaded), so it does not bound that memory."""
    assert subword_units(1000, 0, 1, maxn) == per_entry
    cap = Limits().max_fasttext_subword_units
    assert cap // per_entry * 1010 == pytest.approx(file_at_cap, rel=0.01)
    assert 40_000 * per_entry / cap == pytest.approx(share_of_40_mb, rel=0.05)


def test_an_entry_count_is_read_in_full() -> None:
    """The count is an ``int64``: a value in its high bytes is refused."""
    data = bytearray(fasttext_file())
    offset = 92 + len(b"hello\x00") + 7  # the count's top byte
    data[offset] = 0x01
    with pytest.raises(Malformed, match="^dictionary entry of count "):
        _check(bytes(data))
