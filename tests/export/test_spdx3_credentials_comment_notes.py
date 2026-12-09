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

from pitloom.core.credential_policy import CredentialPolicy, fingerprint
from pitloom.core.provenance import parse_provenance_value, unescape_provenance_value
from pitloom.export._spdx3_credentials import (
    PROVENANCE_COMMENT_PREFIX,
    _find,
    check_graph_credentials,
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


def test_a_note_holding_a_separator_is_read_note_by_note() -> None:
    """A note whose read-back text holds ``" | "`` (an escaped ``|``) reads
    back as two: each note as written is read alone too, never joined."""
    escaped = "a " + _BS + "u007c b"
    assert not find_graph_credentials(_graph(escaped, "c" + _BS))
    found = find_graph_credentials(_graph(_URL_DEP, escaped))
    assert [f.value for f in found] == [_URL_DEP]


#: Letters that make URL-like text, a backslash and the text of an escape.
_ALPHABET = "ab :/@." + _BS + "u0027hpst"


def _holds(text: str) -> bool:
    # pylint: disable-next=protected-access
    return _find._read_hit(text, NOTE_READING) is not None


def _split(text: str) -> list[str]:
    # pylint: disable-next=protected-access
    return _find._split_notes(text)


def _alone(notes: list[str]) -> list[str]:
    """The specification: the findings of each note read back alone (the
    reference), in order, once; plus one for each distinct note as written
    that holds a credential while none of the notes it reads back as
    does."""
    line = " | ".join(notes)
    found = [r for r in _split(parse_provenance_value(line)["note"]) if _holds(r)]
    found = list(dict.fromkeys(found))
    for written in dict.fromkeys(
        _split(parse_provenance_value(line, unescape=False)["note"])
    ):
        parts = _split(unescape_provenance_value(written))
        if parts == [written] or any(_holds(part) for part in parts):
            continue
        if _holds(written) and written not in found:
            found.append(written)
    return found


@pytest.mark.parametrize("seed", range(5))
def test_random_lines_find_what_each_note_alone_finds(seed: int) -> None:
    """Of 100 seeded random lines of two to five notes (500 over the
    seeds), the check finds what a check of each note alone finds: no URL
    across notes, no repeat."""
    rng = random.Random(seed)
    for _ in range(100):
        notes = [
            "".join(rng.choice(_ALPHABET) for _ in range(rng.randint(1, 24)))
            for _ in range(rng.randint(2, 5))
        ]
        found = [f.value for f in find_graph_credentials(_graph(*notes))]
        assert found == _alone(notes), notes


_US = "https://us" + _BS + "u0020er"  # as written; read back "us er"


@pytest.mark.parametrize(
    ("notes", "values"),
    [
        (
            [f"foo @ {_US}:PW1@h/x", f"bar @ https://vs{_BS}u0020er:PW2@g/y", "a", "b"],
            [f"foo @ {_US}:PW1@h/x", f"bar @ https://vs{_BS}u0020er:PW2@g/y"],
        ),
        (
            [_URL_DEP, f"foo @ {_US}:PW@h/x", "a", "b"],
            [_URL_DEP, f"foo @ {_US}:PW@h/x"],
        ),
        (["https:// :u", "t", "foo @ "], []),
        # A note holding " | " of its own: the notes joined read as a URL
        # from the first to the last; no note alone holds one.
        (["https://", f"@h {_BS}u007c @h", "foo @", "at@h"], []),
        (["x", "", "", f"foo @ {_US}:PW@h/x"], [f"foo @ {_US}:PW@h/x"]),
    ],
    ids=[
        "two-as-written",
        "plain-and-as-written",
        "across-notes",
        "across-a-split-note",
        "empty-notes",
    ],
)
def test_each_credential_is_found_in_its_own_note(
    notes: list[str], values: list[str]
) -> None:
    """Each credential one finding, of the text it is in (its fingerprint),
    at the note pointer; none across notes."""
    found = find_graph_credentials(_graph(*notes))
    assert [(f.pointer, f.value, f.fingerprint) for f in found] == [
        ("/comment/f/note", v, fingerprint(v)) for v in values
    ]


def test_accepting_one_finding_leaves_the_other_refused() -> None:
    """An acceptance names one credential's text: another on the line is
    still refused."""
    first = f"foo @ {_US}:PW1@h/x"
    graph = _graph(first, f"bar @ https://vs{_BS}u0020er:PW2@g/y", "a", "b")
    policy = CredentialPolicy(refuse=True, accepted=frozenset({fingerprint(first)}))
    with pytest.raises(ValueError, match="^1 URL value"):
        check_graph_credentials(graph, policy)


_PIPE = " " + _BS + "u007c "  # an escaped "|" with spaces round it


def _plant(rng: random.Random, n: int) -> tuple[list[str], str]:
    """A credential planted in one of four ways: its notes and the text it
    is found in."""
    plain = f"p{n} @ https://u:S{n}@h/x"
    written = f"p{n} @ {_US}:S{n}@h/x"
    spaced = f"p{n} @ https://us er:S{n}@h/x"
    shapes = [
        ([plain], plain),
        ([written], written),
        ([plain + _PIPE + "z"], plain),  # a note with an escaped pipe after
        ([spaced, written], written),  # two notes read back alike
    ]
    return shapes[rng.randrange(len(shapes))]


@pytest.mark.parametrize("seed", range(5))
def test_planted_credentials_are_each_found(seed: int) -> None:
    """Seeded lines of one to six notes, some holding an escaped ``|`` or
    a backslash, with none to three credentials planted: each found once,
    in the text it is in (its fingerprint); none else; as specified."""
    rng = random.Random(seed)
    for _ in range(100):
        notes = [
            rng.choice(["a b", "c" + _PIPE + "d", "e" + _BS + "f", "g:h"])
            for _ in range(rng.randint(1, 6))
        ]
        expected = []
        for n in range(rng.randint(0, 3)):
            planted, text = _plant(rng, n)
            at = rng.randint(0, len(notes))
            notes[at:at] = planted
            expected.append(text)
        found = find_graph_credentials(_graph(*notes))
        assert sorted((f.value, f.fingerprint) for f in found) == sorted(
            (e, fingerprint(e)) for e in expected
        ), notes
        assert [f.value for f in found] == _alone(notes), notes


_FREE = ["a b", "c" + _PIPE + "d", "e" + _BS + "f", "us er", _BS + "u0020", "@h", ":u"]


@pytest.mark.parametrize("seed", range(5))
def test_credential_free_lines_find_only_what_is_specified(seed: int) -> None:
    """Seeded lines of pieces with escaped pipes, backslashes and the text
    of escapes: the findings are the specification's, none else."""
    rng = random.Random(seed)
    for _ in range(200):
        notes = [
            "".join(rng.choice(_FREE) for _ in range(rng.randint(1, 4)))
            for _ in range(rng.randint(1, 6))
        ]
        found = [f.value for f in find_graph_credentials(_graph(*notes))]
        assert found == _alone(notes), notes


_SPACED = "foo @ https://us er:PW@h/x"


@pytest.mark.parametrize(
    "notes",
    [
        [_SPACED, f"foo @ {_US}:PW@h/x"],
        [f"foo @ {_US}:PW@h/x", _SPACED],
        [_SPACED, f"foo @ {_US}:PX@h/x"],
    ],
    ids=["space-first", "escape-first", "other-password"],
)
def test_two_notes_read_back_alike_keep_the_written_one(notes: list[str]) -> None:
    """Two notes that read back as one text, written differently: the one
    written with the escape is found, in either order."""
    written = next(n for n in notes if _BS in n)
    found = find_graph_credentials(_graph(*notes))
    assert [(f.value, f.fingerprint) for f in found] == [
        (written, fingerprint(written))
    ]


def test_an_escaped_pipe_after_a_credential_is_one_finding() -> None:
    """A note today's Pitloom writes, ``|`` escaped after a credential:
    one finding, the read-back part's; accepting it accepts the line."""
    part = "foo @ https://u:PW@h/x"
    graph = _graph(part + _PIPE + "z")
    found = find_graph_credentials(graph)
    assert [(f.value, f.fingerprint) for f in found] == [(part, fingerprint(part))]
    accepting = CredentialPolicy(refuse=True, accepted=frozenset({fingerprint(part)}))
    check_graph_credentials(graph, accepting)  # no error


#: Each long line: its notes of about *n* characters, and the short size
#: (a run of 5 ms or more there; a note of one value is read faster than
#: many short ones, so its short size is larger).
_LONG: dict[str, tuple[Callable[[int], str], int]] = {
    "paired": (lambda n: ("a" + _BS + _BS + "b | ") * max(1, n // 7), 64 * 1024),
    "unpaired": (lambda n: ("a " + _BS + "u007c b | ") * max(1, n // 12), 64 * 1024),
    "one-note": (lambda n: "a" + _BS + "b" * n, 512 * 1024),
}
# "one-note" guards one long note read back and as written in linear time
# (the display escape not read twice); the many-note faults are the other
# two shapes'.


@pytest.mark.parametrize("shape", sorted(_LONG))
def test_many_notes_are_checked_in_linear_time(shape: str) -> None:
    """Sixteen times as many notes take about sixteen times as long (each
    note read against its own text as written, never all of them)."""
    make, short = _LONG[shape]
    assert_linear_time(lambda notes: find_graph_credentials(_graph(notes)), make, short)
