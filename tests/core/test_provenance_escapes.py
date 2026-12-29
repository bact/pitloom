# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Contract tests for the escapes of a provenance string in
:mod:`pitloom.core.provenance` (:func:`sanitize_provenance_text`,
:func:`unescape_provenance_value`), and of a name in a claim string.

See also: :mod:`tests.core.test_provenance` (the settings),
:mod:`tests.core.test_untrusted_text` (the display-control set every
escape helper shares, the sanitiser included) and
:mod:`tests.export.test_spdx3_credentials_earlier_strings` (the strings of an
earlier release).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core import claim as cm
from pitloom.core.creation import CreationMetadata
from pitloom.core.provenance import (
    provenance_json_text,
    sanitize_provenance_text,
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


#: Names a claim string must keep apart: two that differ in a ``|``, a
#: ``/``, an escape's own text, a key separator, a line end or an end's
#: white space; and one that spells a segment.
_HOSTILE = [
    "a|b", "a/b", "a\\u007cb", "a%b", "a||b", "|", "a|", "|a", "a: b", "a\nb",
    "a ", "\N{LATIN SMALL LETTER A WITH DIAERESIS}",
    "x | Basis: not-measured | Reason: over-cap | Source: README.md",
]  # fmt: skip


def _named(where: str, name: str) -> cm.SourceRef:
    parts = {"label": "m.gguf", where: name}
    return cm.SourceRef(kind=cm.KIND_MANIFEST, **parts)


@pytest.mark.parametrize("where", ["label", "container", "location"])
def test_hostile_values_stay_apart_and_read_back(where: str) -> None:
    """One claim string per name, as many segments as a clean name's, read
    back as given."""

    def written(name: str) -> str:
        return cm.claim_string(cm.Claim(field="f", source=_named(where, name)))

    assert len({written(name) for name in _HOSTILE}) == len(_HOSTILE)
    for name in _HOSTILE:
        text = written(name)
        assert text.count("|") == written("x").count("|"), name
        source = cm.parse_claim_string(text, field="f").claim.source
        assert source == _named(where, name)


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
    """Every white space code point a reader strips is escaped at an end
    and read back; a display control among them stays the sanitiser's
    escape."""
    spaces = [chr(c) for c in range(0x110000) if chr(c).isspace()]
    assert "\u2028" in spaces and " " in spaces  # not vacuous
    for char in spaces:
        shown = sanitize_provenance_text(char)
        assert shown == shown.strip(), hex(ord(char))
        assert unescape_provenance_value(shown) == escape_display_controls(char)


def test_a_reader_keeps_a_display_escape() -> None:
    kept = "a\\u202e\\udcff\\u0041\\u007"
    assert unescape_provenance_value(kept) == kept
    assert unescape_provenance_value("a\\\\u202e") == "a\\u202e"


#: Windows forbids a ``|`` in a file name.
_PIPE_IN_FILE_NAMES = sys.platform != "win32"


@pytest.mark.platform
@pytest.mark.skipif(not _PIPE_IN_FILE_NAMES, reason="no '|' in a Windows file name")
def test_two_files_a_pipe_apart_keep_their_licence_sources(tmp_path: Path) -> None:
    """``a|b.py`` (Apache-2.0) and ``a/b.py`` (BSD-3-Clause): each file's
    claim names it, in the statement and the comment, the same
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
    files = {
        element["spdxId"]: element
        for element in graph
        if element["type"] == "software_File" and "comment" in element
    }
    sources = {
        entry["value"]: entry["source"]
        for element in graph
        if element["type"] == "Annotation" and element["subject"] in files
        for entry in [json.loads(element["statement"])["field"]["license"]]
    }
    assert sources == {"Apache-2.0": "src/pk/a|b.py", "BSD-3-Clause": "src/pk/a/b.py"}
    shown = {element["comment"].split(" | ")[0] for element in files.values()}
    entry = "Metadata provenance/1: license: Source: src/pk/a"
    assert shown == {f"{entry}\\u007cb.py", f"{entry}/b.py"}
