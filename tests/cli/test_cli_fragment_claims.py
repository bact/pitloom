# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom fragment validate`` warns of a claim string it cannot read.

See also: test_cli_fragment.py (the command's other behaviour).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.cli.commands._fragment_claims import warn_unread_claims
from pitloom.core.claim.line import is_claim_line
from pitloom.messages._field_writers import file_text
from tests.warning_helpers import stderr_warnings

pytestmark = pytest.mark.platform

_CODE = "[fragment-invalid/claim-string]"
_GOOD = "Source: README.md | Kind: card | Asserter: ai-agent | Basis: inferred"
_OLD = "Source: AI agent | Role: inferred"
_BAD = "Source: AI agent | Role: inferred | Kind: card"
_FIXTURE = (
    Path(__file__).parent.parent
    / "fixtures"
    / "fragments"
    / "dataset-fragment.spdx3.json"
)


def _validate(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *paths: Path,
) -> tuple[int, list[str]]:
    argv = ["loom", "fragment", "validate", *map(str, paths)]
    monkeypatch.setattr("sys.argv", argv)
    status = __main__.main()
    return status, stderr_warnings(capsys.readouterr().err)


def _document(path: Path, comments: list[str]) -> list[str]:
    """The fixture at *path* with *comments* on its first elements, whose
    ids are returned."""
    document = json.loads(_FIXTURE.read_bytes())
    graph: list[dict[str, Any]] = document["@graph"]
    elements = [e for e in graph if "spdxId" in e]
    for element, comment in zip(elements, comments, strict=False):
        element["comment"] = comment
    path.write_text(json.dumps(document), encoding="utf-8")
    return [e["spdxId"] for e in elements[: len(comments)]]


def _line(path: Path, element: str, problem: str, number: int) -> str:
    return (
        f"WARNING: FILE={file_text(path)} ELEMENT={element}: a claim string in a "
        f"comment cannot be read ({problem}), {number} such string(s) in the "
        f"file; correct the comment {_CODE}"
    )


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize(
    ("comments", "expected"),
    [
        ([_GOOD, "Source: dataset website", "no claim | here"], None),
        # A third party's text: no second key of a claim.
        (["Source: https://x.org | mirror", f"see {_OLD}"], None),
        ([f"{_GOOD} | Note: a; b; Source: c"], None),
        # A marker line of the 0.25.2 skill: text.
        ([_OLD, f"{_OLD} | Overrides: a | Reason: b", f"{_GOOD}; {_OLD}"], None),
        ([_GOOD, _BAD], ("unknown-key at segment[2]", 1, 1)),
        # A merge joins comments with "; " or a new line.
        ([f"{_GOOD} | Note: a; {_BAD}"], ("unknown-key at segment[2]", 1, 0)),
        (
            [f"text\n  {_GOOD} -- read it", _BAD],
            ("value-not-in-list at segment[4].basis", 2, 0),
        ),
        # CRLF: the CR is no part of the last value.
        ([f"{_GOOD}\r\n{_BAD}\r\n"], ("unknown-key at segment[2]", 1, 0)),
        # The first problem of the first string.
        (
            ["Source: a | Other: x | Kind: y\nSource: b | Basis: z"],
            ("unknown-key at segment[2]", 2, 0),
        ),
    ],
    ids=[
        "readable",
        "third-party",
        "semicolons-in-note",
        "role-marker",
        "unknown-key",
        "joined",
        "several",
        "crlf",
        "two-in-one",
    ],
)
def test_fragment_validate_claim_strings(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    comments: list[str],
    expected: tuple[str, int, int] | None,
) -> None:
    path = tmp_path / "doc.spdx3.json"
    ids = _document(path, comments)

    status, lines = _validate(monkeypatch, capsys, path)

    assert status == 0
    if expected is None:
        assert not lines
        return
    problem, number, bad = expected
    assert lines == [_line(path, ids[bad], problem, number)]


@pytest.mark.handed_in_bad_data
@pytest.mark.usefixtures("offline_spdx3_validate")
def test_fragment_validate_names_a_bad_reason_class(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    """A claim of an earlier release, a reason with no class, is read."""
    path = tmp_path / "doc.spdx3.json"
    _document(path, [f"{_GOOD} | Reason: near-miss"])

    status, lines = _validate(monkeypatch, capsys, path)

    assert status == 0
    assert lines == [
        f"WARNING: FILE={file_text(path)}: a reason class breaks a rule "
        "(reason-class-missing); the class is ignored [claim-invalid/reason-class]"
    ]


@pytest.mark.usefixtures("offline_spdx3_validate")
def test_fragment_validate_says_each_file_once(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    """Two files, one given twice: one line each. An invalid document is
    said of too."""
    first, second = tmp_path / "a.spdx3.json", tmp_path / "b.spdx3.json"
    ids = _document(first, [_BAD])
    second.write_text(
        json.dumps({"@graph": [{"@id": "_:x", "comment": _BAD}]}), encoding="utf-8"
    )

    status, lines = _validate(monkeypatch, capsys, first, second, first)

    assert status == 1
    assert [line for line in lines if _CODE in line] == [
        _line(first, ids[0], "unknown-key at segment[2]", 1),
        _line(second, "_:x", "unknown-key at segment[2]", 1),
    ]


@pytest.mark.parametrize(
    "raw",
    [b"not json " + _BAD.encode(), b"[" * 100_000, None],
    ids=["not-json", "too-deep", "absent"],
)
def test_warn_unread_claims_says_nothing_for_what_cannot_be_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, raw: bytes | None
) -> None:
    path = tmp_path / "doc.spdx3.json"
    if raw is not None:
        path.write_bytes(raw)
    warn_unread_claims(path)
    assert not caplog.records


@pytest.mark.parametrize(
    ("node", "element"),
    [
        # A nested object with no id of its own counts as the one above it.
        ({"@id": "_:ci", "nested": [{"comment": _BAD}]}, "_:ci"),
        ({"spdxId": 7, "comment": _BAD}, "-"),
        ({"@id": "_:ci", "comment": [_BAD], "n": {"comment": _BAD}}, "_:ci"),
    ],
    ids=["nested", "id-not-text", "comment-not-text"],
)
def test_warn_unread_claims_names_the_holder_of_a_comment(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    node: dict[str, Any],
    element: str,
) -> None:
    """With a byte order mark, which ``json.loads`` of bytes reads."""
    path = tmp_path / "doc.spdx3.json"
    text = json.dumps({"@graph": [node]})
    path.write_bytes(b"\xef\xbb\xbf" + text.encode())
    warn_unread_claims(path)
    assert f"ELEMENT={element}:" in caplog.text
    assert "1 such string(s)" in caplog.text


@pytest.mark.parametrize(
    ("segment", "claim"),
    [
        ("Kind: card", True),
        ("Asserter: ai-agent", True),
        ("Basis: inferred", True),
        ("Role: inferred", False),
    ],
)
def test_the_second_key_that_makes_a_claim_line(segment: str, claim: bool) -> None:
    assert is_claim_line(f"Source: AI agent | {segment}") is claim
