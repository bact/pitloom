# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the shared deterministic SHA-256 tie-break
(:mod:`pitloom.extract.lock._hash_selection`), used by both
:mod:`pitloom.assemble.spdx3.deps_pypi` and every per-format lock-hash
extractor.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import pytest

from pitloom.core.locked_hash import HashCandidate
from pitloom.extract.lock._hash_selection import select_sha256_hash


def _digest(candidates: Iterable[tuple[Any, Any]]) -> str | None:
    """The digest chosen among (file, digest) pairs."""
    chosen = select_sha256_hash(
        HashCandidate(file, digest, ("files", place))
        for place, (file, digest) in enumerate(candidates)
    )
    return None if chosen is None else chosen.digest


@pytest.mark.parametrize("name", ["pkg-1.0-py3-none-any.whl", "pkg-1.0.zip", None])
def test_equal_entries_give_the_first_place(name: str | None) -> None:
    """One file listed twice: the claim's location does not depend on the
    order the candidates come in, and 10 comes after 9."""
    places = [HashCandidate(name, "a" * 64, ("files", n)) for n in (10, 9, 11)]
    for given in (places, places[::-1]):
        chosen = select_sha256_hash(given)
        assert chosen is not None and chosen.where == ("files", 9)


def test_no_candidates_returns_none() -> None:
    assert _digest([]) is None


def test_single_candidate() -> None:
    digest = "a" * 64
    assert _digest([("pkg-1.0.tar.gz", digest)]) == digest


def test_wheel_preferred_over_sdist() -> None:
    sdist_digest = "a" * 64
    wheel_digest = "b" * 64
    candidates = [
        ("pkg-1.0.tar.gz", sdist_digest),
        ("pkg-1.0-py3-none-any.whl", wheel_digest),
    ]
    assert _digest(candidates) == wheel_digest


def test_multiple_wheels_deterministic_by_filename() -> None:
    """Regardless of input order, the same filename always wins."""
    macos = ("pkg-1.0-cp310-cp310-macosx_10_9_x86_64.whl", "a" * 64)
    linux = ("pkg-1.0-cp310-cp310-manylinux_2_17_x86_64.whl", "b" * 64)
    windows = ("pkg-1.0-cp310-cp310-win_amd64.whl", "c" * 64)

    forward = _digest([macos, linux, windows])
    reversed_order = _digest([windows, linux, macos])

    assert forward == reversed_order == macos[1]


def test_multiple_wheels_identical_filename_deterministic_by_digest() -> None:
    """When multiple wheel entries share the exact same filename (e.g. pytz
    in pipenv pylock.toml), the tie-break stably sorts by digest."""
    candidate_1 = ("pkg-1.0-py3-none-any.whl", "2" * 64)
    candidate_2 = ("pkg-1.0-py3-none-any.whl", "1" * 64)

    forward = _digest([candidate_1, candidate_2])
    reversed_order = _digest([candidate_2, candidate_1])

    assert forward == reversed_order == "1" * 64


def test_no_filename_falls_back_to_sorting_digests() -> None:
    """Pipfile.lock's shape: no filenames at all, just a flat hash list."""
    digest_a = "a" * 64
    digest_b = "b" * 64
    candidates = [(None, digest_b), (None, digest_a)]
    assert _digest(candidates) == digest_a


def test_named_candidates_preferred_over_nameless() -> None:
    named_digest = "a" * 64
    nameless_digest = "b" * 64
    candidates = [(None, nameless_digest), ("pkg-1.0.tar.gz", named_digest)]
    assert _digest(candidates) == named_digest


def test_malformed_digest_is_skipped_not_an_error() -> None:
    valid_digest = "a" * 64
    candidates = [
        ("pkg-1.0.tar.gz", "not-a-valid-digest"),
        ("pkg-1.0-py3-none-any.whl", "too-short"),
        ("pkg-1.0.zip", valid_digest),
    ]
    assert _digest(candidates) == valid_digest


def test_all_malformed_returns_none() -> None:
    assert _digest([("pkg-1.0.tar.gz", "not-a-digest")]) is None


def test_digest_is_lowercased() -> None:
    digest = "A" * 64
    assert _digest([("pkg-1.0.tar.gz", digest)]) == "a" * 64


def test_empty_filename_does_not_beat_named_artifact() -> None:
    named_digest = "b" * 64
    empty_digest = "a" * 64
    candidates = [
        ("", empty_digest),
        ("pkg-1.0.tar.gz", named_digest),
    ]
    # Named artifact should beat empty-string filename, despite "a" < "b"
    assert _digest(candidates) == named_digest


def test_uppercase_whl_extension_is_recognized_as_wheel() -> None:
    sdist_digest = "a" * 64
    wheel_digest = "b" * 64
    candidates = [
        ("pkg-1.0.tar.gz", sdist_digest),
        ("pkg-1.0-py3-none-any.WHL", wheel_digest),
    ]
    assert _digest(candidates) == wheel_digest


def test_non_string_types_handled_gracefully() -> None:
    valid_digest = "a" * 64
    candidates: list[tuple[Any, Any]] = [
        (123, valid_digest),
        ("pkg-1.0.tar.gz", None),
        ("pkg-1.0.tar.gz", 12345),
    ]
    assert _digest(candidates) == valid_digest
