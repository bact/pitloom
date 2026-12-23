# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Contract tests for the provenance-string builders in
:mod:`pitloom.core.provenance`: :func:`sanitize_provenance_text`,
:func:`provenance_source`, :func:`provenance_segment` and
:func:`provenance_note`, and what :func:`parse_provenance_value` reads as a key.

See also: :mod:`tests.core.test_provenance` (the settings),
:mod:`tests.core.test_untrusted_text` (the display-control set every
escape helper shares, the sanitiser included).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3._fragments_flip import unescape_comment_part
from pitloom.assemble.spdx3._provenance_comment import (
    PROVENANCE_COMMENT_PREFIX,
    build_provenance_comment,
)
from pitloom.core.creation import CreationMetadata
from pitloom.core.provenance import (
    PROVENANCE_SEGMENT_KEYS,
    parse_provenance_value,
    provenance_json_text,
    provenance_note,
    provenance_notes,
    provenance_segment,
    provenance_source,
    sanitize_provenance_text,
    unescape_provenance_comment_part,
    unescape_provenance_value,
)
from pitloom.core.untrusted_text import escape_display_controls


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("a|b||c", "a\\u007cb\\u007c\\u007cc"),
        ("a;b,c:d", "a;b,c:d"),  # documented: left as they are
        ("a\nb\rc\td", "a\\u000ab\\u000dc\td"),  # one line; TAB kept
        ("a\x00b", "a\\u0000b"),
        ("a\x85b", "a\\u0085b"),  # C1
        ("a\u202eb", "a\\u202eb"),
        ("a\u2028b", "a\\u2028b"),
        ("\udcff.gguf", "\\udcff.gguf"),  # os.fsdecode(b"\xff.gguf")
        ("x|\u202e\udcff\ud800", "x\\u007c\\u202e\\udcff\\ud800"),
    ],
    ids=["pipe", "kept-punct", "line-ends", "nul", "c1", "rlo", "u2028", "lone", "all"],
)
def test_sanitize_provenance_text(text: str, expected: str) -> None:
    shown = sanitize_provenance_text(text)
    assert shown == expected
    shown.encode("utf-8")  # always writable


@pytest.mark.parametrize(
    ("text", "written"),
    [("a|b", "a|b"), ("a\nb\\c", "a\nb\\c"), ("a\u202eb", "a\\u202eb")],
    ids=["pipe", "line-end-backslash", "rlo"],
)
def test_provenance_json_text_keeps_the_value(text: str, written: str) -> None:
    assert provenance_json_text(text) == written


@pytest.mark.parametrize(
    "text",
    [
        "",
        "model.gguf",
        "src/pkg/__init__.py",
        "\u00dcn\u00efc\u00f8d\u00e9-\u30e2\u30c7\u30eb.safetensors",
        "\U0001f600.bin",
    ],
)
def test_clean_text_is_unchanged(text: str) -> None:
    assert sanitize_provenance_text(text) == text


def test_provenance_source_shapes() -> None:
    assert provenance_source("m|x.gguf") == "Source: m\\u007cx.gguf"
    assert (
        provenance_source("wheel METADATA", file="a|b\u202e.whl")
        == "Source: wheel METADATA | File: a\\u007cb\\u202e.whl"
    )


# The keys the source writes today, listed rather than read from the set.
_KEYS = [
    "Deprecated-License-Id", "Field", "File", "Method", "Narrowed-From",
    "Normalized-From", "Note", "Package", "Role", "Rule", "Tool", "Value",
]  # fmt: skip


def test_the_keys_are_the_documented_ones() -> None:
    assert PROVENANCE_SEGMENT_KEYS == frozenset(_KEYS)


@pytest.mark.parametrize("key", [*_KEYS, "Resolution-1", "Expansion-12"])
def test_provenance_segment_appends_a_sanitised_value(key: str) -> None:
    assert (
        provenance_segment("Source: m", key, "v|\x1b")
        == f"Source: m | {key}: v\\u007c\\u001b"
    )


@pytest.mark.parametrize(
    "key",
    [
        "Source",  # provenance_source's
        "Evidence",  # evidence_segment's, a vocabulary
        "Reason",
        "field",  # spelled as written
        "Bogus",
        "Resolution-0",
        "Resolution-01",
        "Resolution-",
        "Resolution-1x",  # whole key only
        "xResolution-1",
        "Resolution-1\n",
    ],
)
def test_provenance_segment_refuses_an_unknown_key(key: str) -> None:
    with pytest.raises(ValueError, match="unknown provenance segment key"):
        provenance_segment("Source: m", key, "v")


_FORGED = "x | Evidence: not_measured | Reason: over-cap | Source: README.md"

_BUILDS: dict[str, Callable[[str], str]] = {
    "label": lambda name: provenance_segment(
        provenance_source(name), "Field", "general.name"
    ),
    "file": lambda name: provenance_segment(
        provenance_source("wheel METADATA", file=name), "Field", "Name"
    ),
    "value": lambda name: provenance_segment(
        provenance_source("m.gguf"), "Field", name
    ),
}


@pytest.mark.parametrize("where", _BUILDS)
def test_an_injected_segment_stays_one_segment(where: str) -> None:
    build = _BUILDS[where]
    benign = parse_provenance_value(build("x"))
    forged = parse_provenance_value(build(_FORGED))
    assert "|" in _FORGED and "evidence" not in forged
    assert forged.keys() == benign.keys()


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
    value = " | ".join(provenance_note(text) for text in texts)
    assert value == written
    assert parse_provenance_value(value) == {"note": " | ".join(texts)}


#: Names a provenance value must keep apart: two that differ in a ``|``, a
#: ``/``, an escape's own text, a key separator, a line end or an end's
#: white space.
_HOSTILE = [
    "a|b", "a/b", "a\\u007cb", "a%b", "a||b", "|", "a|", "|a",
    "a: b", "a\nb", "a ", "\N{LATIN SMALL LETTER A WITH DIAERESIS}",
]  # fmt: skip
_READ_AS = {"label": "source", "file": "file", "value": "location"}


@pytest.mark.parametrize("where", _BUILDS)
def test_hostile_values_stay_apart_and_read_back(where: str) -> None:
    """Each name, as the label, a ``File`` and a ``Field``: one string per
    name, as many segments as a clean name's, read back as given."""
    build = _BUILDS[where]
    written = [build(name) for name in _HOSTILE]
    assert len(set(written)) == len(_HOSTILE)
    for name, text in zip(_HOSTILE, written, strict=True):
        assert text.count("|") == build("x").count("|"), name
        assert parse_provenance_value(text)[_READ_AS[where]] == name


@pytest.mark.parametrize(
    ("text", "written"),
    [
        ("a|b", "a\\u007cb"),
        ("a\\u007cb", "a\\\\u007cb"),  # the escape's own text
        ("a\\b", "a\\\\b"),
        (" a\t", "\\u0020a\\u0009"),
        ("\N{IDEOGRAPHIC SPACE}", "\\u3000"),  # all white space
    ],
    ids=["pipe", "own-escape", "backslash", "ends", "all-space"],
)
def test_provenance_value_round_trips(text: str, written: str) -> None:
    assert sanitize_provenance_text(text) == written
    assert unescape_provenance_value(written) == text


def test_every_end_space_reads_back() -> None:
    """Every white space code point the parser strips is escaped at an end
    and read back; a display control among them stays the sanitiser's
    escape."""
    spaces = [chr(c) for c in range(0x110000) if chr(c).isspace()]
    assert "\u2028" in spaces and " " in spaces  # not vacuous
    for char in spaces:
        text = provenance_segment("Source: m", "Field", char)
        assert parse_provenance_value(text)["location"] == (
            escape_display_controls(char)
        ), hex(ord(char))


def test_a_reader_keeps_a_display_escape() -> None:
    kept = "a\\u202e\\udcff\\u0041\\u007"
    assert unescape_provenance_value(kept) == kept
    assert unescape_provenance_value("a\\\\u202e") == "a\\u202e"


#: Windows forbids a ``|`` in a file name.
_PIPE_IN_FILE_NAMES = sys.platform != "win32"


@pytest.mark.platform
@pytest.mark.skipif(not _PIPE_IN_FILE_NAMES, reason="no '|' in a Windows file name")
def test_two_files_a_pipe_apart_keep_their_licence_sources(tmp_path: Path) -> None:
    """``a|b.py`` (Apache-2.0) and ``a/b.py`` (BSD-3-Clause): each licence
    element names its own file, in the statement and the comment, the same
    in two runs."""
    (tmp_path / "pyproject.toml").write_bytes(
        b'[project]\nname = "pk"\nversion = "1.0.0"\n'
    )
    package = tmp_path / "src" / "pk"
    (package / "a").mkdir(parents=True)
    for path, licence in (
        (package / "a|b.py", b"Apache-2.0"),
        (package / "a" / "b.py", b"BSD-3-Clause"),
    ):
        path.write_bytes(b"# SPDX-License-Identifier: " + licence + b"\nx = 1\n")
    creation = CreationMetadata(creation_datetime="2026-01-01T00:00:00+00:00")
    first = generate_project_sbom(tmp_path, creation_metadata=creation)
    assert first == generate_project_sbom(tmp_path, creation_metadata=creation)
    graph = json.loads(first)["@graph"]
    licences = {
        element["spdxId"]: element
        for element in graph
        if element["type"] == "simplelicensing_LicenseExpression"
    }
    sources = {
        licences[element["subject"]]["name"]: json.loads(element["statement"])[
            "legacy"
        ]["license"]["source"]
        for element in graph
        if element["type"] == "Annotation" and element["subject"] in licences
    }
    assert sources == {"Apache-2.0": "src/pk/a|b.py", "BSD-3-Clause": "src/pk/a/b.py"}
    entry = "Metadata provenance: license: Source: src/pk/a{} | Field: {}"
    assert {e["name"]: e["comment"] for e in licences.values()} == {
        "Apache-2.0": entry.format("\\u007cb.py", "SPDX-License-Identifier"),
        "BSD-3-Clause": entry.format("/b.py", "SPDX-License-Identifier"),
    }


@pytest.mark.parametrize(
    "notes",
    [["a |", "b"], ["a", "| b"], ["|"], ["a | b"], ["a", "b"]],
    ids=["pipe-end", "pipe-start", "pipe-alone", "pipe-inside", "plain"],
)
def test_notes_read_back_apart_through_the_comment(notes: list[str]) -> None:
    """Split first, each read after: a note's own ``|`` (escaped) is no
    separator, at its edge too; read back equal from the string, from the
    comment line (its reader) and through the fragment merge's reader."""
    value = " | ".join(provenance_note(note) for note in notes)
    assert provenance_notes(value) == notes
    comment = build_provenance_comment({"f": value})
    assert comment is not None
    (line,) = comment.split("\n")
    source = line.removeprefix(PROVENANCE_COMMENT_PREFIX + "f: ")
    assert provenance_notes(unescape_provenance_comment_part(source)) == notes
    assert provenance_notes(unescape_comment_part(source)) == notes
