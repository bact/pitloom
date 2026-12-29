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
from pitloom.core.provenance import unescape_provenance_value
from pitloom.core.url_masking import find_url_credentials
from pitloom.export._spdx3_credentials import (
    check_graph_credentials,
    find_graph_credentials,
)
from pitloom.export._spdx3_credentials._earlier import PROVENANCE_COMMENT_PREFIX
from tests._linear_time import assert_linear_time
from tests.provenance_helpers import old_note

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
    """Whether *text*, read alone as a note is, holds a credential."""
    whole = find_url_credentials(text, scp=True, account=True)
    return bool(whole) or any(
        hit.kind == "secret"
        for word in text.split()
        for hit in find_url_credentials(word, account=True, embedded=True)
    )


def _alone(notes: list[str]) -> list[str]:
    """The specification, by public helpers only: the line split on its
    separator first; each note read back (escapes undone) holds a
    credential, else the same note as written does; the text it is in,
    in order, once."""
    found: list[str] = []
    for written in " | ".join(notes).split(" | "):
        written = written.strip()
        written = written.removeprefix("Note: ")
        if not written:
            continue
        read = unescape_provenance_value(written)
        for text in (read, written):
            if _holds(text):
                if text not in found:
                    found.append(text)
                break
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
#: Notes free of credentials, with an escaped pipe, a backslash and the
#: text of an escape inside and at either edge.
_FREE = [
    "a b", "c" + _PIPE + "d", "e" + _BS + "f", "us er", _BS + "u0020", "@h",
    ":u", _BS + "u007c", _BS + "u007c a", "a " + _BS + "u007c", _BS,
    _BS + "u007c" + _BS + "u007c", "g:h",
]  # fmt: skip


def _plant(rng: random.Random, n: int) -> tuple[list[str], str]:
    """A credential planted in one of six ways: its notes and the text it
    is found in (the note read back, else as written)."""
    plain = f"p{n} @ https://u:S{n}@h/x"
    written = f"p{n} @ {_US}:S{n}@h/x"
    spaced = f"p{n} @ https://us er:S{n}@h/x"
    pipe = _BS + "u007c"
    shapes = [
        ([plain], plain),
        ([written], written),
        ([plain + _PIPE + "z"], plain + " | z"),  # an escaped pipe after
        ([spaced, written], written),  # two notes read back alike
        (["a " + pipe, plain], plain),  # the note before ends in a pipe
        ([plain + " " + pipe], plain + " |"),  # the note ends in a pipe
    ]
    return shapes[rng.randrange(len(shapes))]


@pytest.mark.parametrize("seed", range(5))
def test_planted_credentials_are_each_found(seed: int) -> None:
    """Seeded lines of one to six notes, some holding an escaped ``|`` or
    a backslash, with none to three credentials planted: each found once,
    in the text it is in (its fingerprint); none else; as specified."""
    rng = random.Random(seed)
    for _ in range(100):
        notes = [rng.choice(_FREE) for _ in range(rng.randint(1, 6))]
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


@pytest.mark.parametrize("seed", range(5))
def test_credential_free_lines_find_only_what_is_specified(seed: int) -> None:
    """Seeded lines of pieces with escaped pipes, backslashes and the text
    of escapes: the findings are the specification's, none else."""
    rng = random.Random(seed)
    for _ in range(200):
        notes = [
            "".join(rng.choice(_FREE) for _ in range(rng.randint(1, 4))).strip() or "x"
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
    one finding, of the note read back; accepting it accepts the line."""
    note = "foo @ https://u:PW@h/x | z"
    written = old_note(note).removeprefix("Note: ")
    assert _BS + "u007c" in written  # as today's builder writes it
    graph = _graph(written)
    found = find_graph_credentials(graph)
    assert [(f.value, f.fingerprint) for f in found] == [(note, fingerprint(note))]
    accepting = CredentialPolicy(refuse=True, accepted=frozenset({fingerprint(note)}))
    check_graph_credentials(graph, accepting)  # no error


_P = _BS + "u007c"
_CRED = "foo @ https://u:PW@h/x"


@pytest.mark.parametrize(
    ("notes", "value"),
    [
        (["a " + _P, _CRED], _CRED),
        ([_CRED + " " + _P, "next"], _CRED + " |"),
        ([_P + " " + _CRED], "| " + _CRED),
        ([_CRED + " " + _P], _CRED + " |"),
        ([_P, _CRED], _CRED),
        ([_P + _P, _CRED, _P], _CRED),
    ],
    ids=["pipe-before", "pipe-after", "at-start", "at-end", "alone", "doubled"],
)
def test_an_escaped_pipe_at_a_note_edge_is_no_separator(
    notes: list[str], value: str
) -> None:
    """An escaped ``|`` at the edge of a note stays in that note: the next
    note is read whole; one finding, of the note it is in."""
    found = find_graph_credentials(_graph(*notes))
    assert [(f.value, f.fingerprint) for f in found] == [(value, fingerprint(value))]
    assert [f.value for f in found] == _alone(notes)


#: Each long line: its notes of about *n* characters, and the short size
#: (a run of 5 ms or more there; a note of one value is read faster than
#: many short ones, so its short size is larger).
def _distinct(note: str, n: int) -> str:
    """About *n* characters of distinct notes, each *note* and a number (a
    note given twice is read once, so a repeat would time nothing)."""
    width = len(note) + 10
    return " | ".join(f"{note}{i}" for i in range(max(1, n // width)))


_LONG: dict[str, tuple[Callable[[int], str], int]] = {
    "backslash": (lambda n: _distinct("a" + _BS + _BS + "b", n), 64 * 1024),
    "escaped-pipe": (lambda n: _distinct("a " + _BS + "u007c b", n), 64 * 1024),
    "one-note": (lambda n: "a" + _BS + "b" * n, 512 * 1024),
}
# "one-note" guards one long note read back and as written in linear time
# (the display escape not read twice); the other two, many notes each read
# on its own, never joined.


@pytest.mark.parametrize("shape", sorted(_LONG))
def test_many_notes_are_checked_in_linear_time(shape: str) -> None:
    """Sixteen times as many notes take about sixteen times as long (each
    note read against its own text as written, never all of them)."""
    make, short = _LONG[shape]
    assert_linear_time(lambda notes: find_graph_credentials(_graph(notes)), make, short)
