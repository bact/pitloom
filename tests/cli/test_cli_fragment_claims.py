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
from pitloom.messages._field_writers import file_text
from tests.warning_helpers import stderr_warnings

pytestmark = pytest.mark.platform

_CODE = "[fragment-invalid/claim-string]"
_GOOD = "Source: README.md | Kind: card | Asserter: ai-agent | Basis: inferred"
_OLD = "Source: AI agent | Role: inferred"
_FIXTURE = (
    Path(__file__).parent.parent
    / "fixtures"
    / "fragments"
    / "dataset-fragment.spdx3.json"
)


def _validate(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], path: Path
) -> tuple[int, list[str]]:
    monkeypatch.setattr("sys.argv", ["loom", "fragment", "validate", str(path)])
    status = __main__.main()
    return status, stderr_warnings(capsys.readouterr().err)


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize(
    ("comments", "expected"),
    [
        ([_GOOD, "Source: dataset website", "no claim | here"], None),
        ([_GOOD, _OLD], ("unknown-key at segment[2]", 1)),
        # A merge joins comments with "; " or a new line.
        ([f"{_GOOD} | Note: a; {_OLD}"], ("unknown-key at segment[2]", 1)),
        (
            [f"text\n{_GOOD} -- read it", _OLD],
            ("value-not-in-list at segment[4].basis", 2),
        ),
    ],
    ids=["readable", "old-marker", "joined", "several"],
)
def test_fragment_validate_claim_strings(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    comments: list[str],
    expected: tuple[str, int] | None,
) -> None:
    document = json.loads(_FIXTURE.read_bytes())
    graph: list[dict[str, Any]] = document["@graph"]
    elements = [e for e in graph if "spdxId" in e]
    for element, comment in zip(elements, comments, strict=False):
        element["comment"] = comment
    path = tmp_path / "doc.spdx3.json"
    path.write_text(json.dumps(document), encoding="utf-8")

    status, lines = _validate(monkeypatch, capsys, path)

    assert status == 0
    if expected is None:
        assert not lines
        return
    problem, number = expected
    bad = next(e for e, c in zip(elements, comments, strict=False) if c != _GOOD)
    assert lines == [
        f"WARNING: FILE={file_text(path)} ELEMENT={bad['spdxId']}: a claim string in a "
        f"comment cannot be read ({problem}), {number} such string(s) in the "
        f"file; correct the comment {_CODE}"
    ]


@pytest.mark.parametrize(
    "raw",
    [b"not json " + _OLD.encode(), None],
    ids=["not-json", "absent"],
)
def test_warn_unread_claims_says_nothing_for_what_cannot_be_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, raw: bytes | None
) -> None:
    path = tmp_path / "doc.spdx3.json"
    if raw is not None:
        path.write_bytes(raw)
    warn_unread_claims(path)
    assert not caplog.records


def test_warn_unread_claims_names_the_holder_of_a_nested_comment(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A nested object with no id of its own counts as the one above it."""
    path = tmp_path / "doc.spdx3.json"
    path.write_text(
        json.dumps({"@graph": [{"@id": "_:ci", "nested": [{"comment": _OLD}]}]}),
        encoding="utf-8",
    )
    warn_unread_claims(path)
    assert "ELEMENT=_:ci:" in caplog.text
