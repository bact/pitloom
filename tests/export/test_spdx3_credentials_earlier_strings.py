# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance strings of 0.25.2, read for the credential check only
(:mod:`pitloom.export._spdx3_credentials._earlier`): which segment is a key,
and its notes apart.

See also: tests/export/test_spdx3_credentials_earlier.py (the check of a whole
document) and tests/core/test_provenance_escapes.py (the escapes).
"""

from __future__ import annotations

import pytest

from pitloom.core.provenance import unescape_provenance_comment_part
from pitloom.export._spdx3_credentials._earlier import (
    PROVENANCE_COMMENT_PREFIX,
    parse_provenance_value,
    provenance_notes,
)
from tests.provenance_helpers import old_comment, old_note


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("pkg @ https://x/p.whl", {"note": "pkg @ https://x/p.whl"}),
        ('foo; os_name == "a:b"', {"note": 'foo; os_name == "a:b"'}),
        ("Version resolved: lock", {"note": "Version resolved: lock"}),
        ("Source: s | Note: n | m", {"source": "s", "note": "n | m"}),
        ("a>=1 | b<2", {"note": "a>=1 | b<2"}),
        ("source: s | FIELD: f", {"source": "s", "location": "f"}),
        ("Source: s | Resolution-2: r | Expansion-1: e", {
            "source": "s", "resolution-2": "r", "expansion-1": "e",
        }),
        ("Source: s | Resolution-0: r", {"source": "s", "note": "Resolution-0: r"}),
    ],
    ids=[
        "url", "marker-colon", "version-note", "note-and-plain", "plain",
        "any-case", "numbered", "not-numbered",
    ],
)  # fmt: skip
def test_only_a_known_key_is_read_as_one(value: str, expected: dict[str, str]) -> None:
    assert parse_provenance_value(value) == expected


def test_each_key_of_0_25_2_is_read_as_one() -> None:
    """The closed set: a key left out would hide its value in a note."""
    keys = (
        "Deprecated-License-Id Evidence Field File Method Normalized-From Package"
        " Reason Role Rule Source Tool Value"
    ).split()
    read = parse_provenance_value(" | ".join(f"{key}: v" for key in keys))
    want = {"location" if k == "Field" else k.lower(): "v" for k in keys}
    assert read == want


@pytest.mark.parametrize(
    ("texts", "written"),
    [
        (["a>=1", "b<2"], "a>=1 | b<2"),
        (["pkg @ https://x/p.whl"], "Note: pkg @ https://x/p.whl"),
        (
            ['foo; os_name == "a: b | Evidence: not_measured"'],
            'Note: foo; os_name == "a: b \\u007c Evidence: not_measured"',
        ),
        (["Source: forged", "c"], "Note: Source: forged | c"),
    ],
    ids=["plain", "url", "hostile", "key-shaped"],
)
def test_a_note_is_read_back_as_one_note(texts: list[str], written: str) -> None:
    """Free text, a known key's spelling included, never reaches the key
    position; text without a ``:`` is written as it is."""
    value = " | ".join(old_note(text) for text in texts)
    assert value == written
    assert parse_provenance_value(value) == {"note": " | ".join(texts)}


@pytest.mark.parametrize(
    "notes",
    [["a |", "b"], ["a", "| b"], ["|"], ["a | b"], ["a", "b"]],
    ids=["pipe-end", "pipe-start", "pipe-alone", "pipe-inside", "plain"],
)
def test_notes_read_back_apart_through_the_comment(notes: list[str]) -> None:
    """Split first, each read after: a note's own ``|`` (escaped) is no
    separator, at its edge too; read back equal from the string, and from the
    comment line."""
    value = " | ".join(old_note(note) for note in notes)
    assert provenance_notes(value) == notes
    line = old_comment({"f": value})
    source = line.removeprefix(PROVENANCE_COMMENT_PREFIX + "f: ")
    assert provenance_notes(unescape_provenance_comment_part(source)) == notes
