# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The credential check of a comment value of today's form read both as
read back and as written: each note paired with its own text as written,
never with the notes joined; one finding per credential; linear time.

See also: tests/export/test_spdx3_credentials_comment.py (the comment
form) and tests/_linear_time.py (the measurement).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import random
from collections.abc import Callable

import pytest

from pitloom.core.credential_policy import fingerprint
from pitloom.core.provenance import parse_provenance_value
from pitloom.export._spdx3_credentials import (
    PROVENANCE_COMMENT_PREFIX,
    _find,
    find_graph_credentials,
)
from pitloom.export._spdx3_credentials._fields import NOTE_READING
from tests._linear_time import assert_linear_time

#: The time a run takes depends on the operating system's clock and
#: scheduler (tests/_linear_time.py): run on every OS.
pytestmark = pytest.mark.platform

_BS = chr(0x5C)
_URL_DEP = "foo @ https://u:S3CRET@h.example/x"


def _graph(*notes: str) -> list[dict[str, str]]:
    line = PROVENANCE_COMMENT_PREFIX + "f: Note: " + " | ".join(notes)
    return [{"spdxId": "urn:a", "comment": line}]


@pytest.mark.parametrize("tail", ["bar", "b" + _BS + "ar"], ids=["plain", "escape"])
def test_two_notes_give_one_finding_of_the_first(tail: str) -> None:
    found = find_graph_credentials(_graph(_URL_DEP, tail))
    assert [f.fingerprint for f in found] == [fingerprint(_URL_DEP)]


@pytest.mark.parametrize(
    "notes",
    [
        ("foo @ https://u", "pw@h.example/x" + _BS),
        ("foo @ https://u" + _BS, "pw@h.example/x"),
        # A seeded random line: its notes joined read as a URL from
        # "hh://at:" in the first note to "@" in the second.
        (
            "/70" + _BS + "727st0hh://at:",
            ".t:u@7 ba:2s0:p2us" + _BS + "@ t@",
            "@",
            "h.p7ua/7@pb7 70" + _BS + "t",
        ),
    ],
    ids=["escape-after", "escape-before", "seeded"],
)
def test_no_url_across_a_note_boundary(notes: tuple[str, ...]) -> None:
    assert not find_graph_credentials(_graph(*notes))


def test_ten_thousand_notes_give_each_finding_once() -> None:
    notes = [
        f"p{i} @ https://u:p{i}@h.example/x" if i % 100 == 0 else f"n{i}{_BS}x"
        for i in range(10_000)
    ]
    found = find_graph_credentials(_graph(*notes))
    assert sorted(f.value for f in found) == sorted(notes[::100])


def test_a_note_holding_a_separator_is_read_whole_once() -> None:
    """A note whose read-back text holds ``" | "`` (an escaped ``|``) does
    not pair: the notes as written are read once, whole, and only when no
    note read back was found."""
    escaped = "a " + _BS + "u007c b"
    assert not find_graph_credentials(_graph(escaped, "c" + _BS))
    found = find_graph_credentials(_graph(_URL_DEP, escaped))
    assert [f.value for f in found] == [_URL_DEP]


#: Letters that make URL-like text, a backslash and the text of an escape.
_ALPHABET = "ab :/@." + _BS + "u0027hpst"


def _alone(notes: list[str]) -> list[str]:
    """What a check of each note read back, alone, finds, in order, once."""
    line = " | ".join(notes)
    found: list[str] = []
    # The finder's own split and per-value check, as the reference.
    # pylint: disable-next=protected-access
    notes = _find._split_notes(parse_provenance_value(line)["note"])
    for note in notes:
        # pylint: disable-next=protected-access
        hit = _find._read_hit(note, NOTE_READING)
        if note not in found and hit is not None:
            found.append(note)
    return found


@pytest.mark.parametrize("seed", range(5))
def test_random_lines_find_what_each_note_alone_finds(seed: int) -> None:
    """Of 100 seeded random lines of two to five notes (500 over the
    seeds), the check finds what a check of each note read back, alone,
    finds: reading as written adds no finding (a URL across notes, a
    repeat)."""
    rng = random.Random(seed)
    for _ in range(100):
        notes = [
            "".join(rng.choice(_ALPHABET) for _ in range(rng.randint(1, 24)))
            for _ in range(rng.randint(2, 5))
        ]
        found = [f.value for f in find_graph_credentials(_graph(*notes))]
        assert found == _alone(notes), notes


#: Each long line: its notes of about *n* characters, and the short size
#: (a run of 5 ms or more there; a note of one value is read faster than
#: many short ones, so its short size is larger).
_LONG: dict[str, tuple[Callable[[int], str], int]] = {
    "paired": (lambda n: ("a" + _BS + _BS + "b | ") * max(1, n // 7), 64 * 1024),
    "unpaired": (lambda n: ("a " + _BS + "u007c b | ") * max(1, n // 12), 64 * 1024),
    "one-note": (lambda n: "a" + _BS + "b" * n, 512 * 1024),
}


@pytest.mark.parametrize("shape", sorted(_LONG))
def test_many_notes_are_checked_in_linear_time(shape: str) -> None:
    """Sixteen times as many notes take about sixteen times as long (each
    note read against its own text as written, never all of them)."""
    make, short = _LONG[shape]
    assert_linear_time(lambda notes: find_graph_credentials(_graph(notes)), make, short)
