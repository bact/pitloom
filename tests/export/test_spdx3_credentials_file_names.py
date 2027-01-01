# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An SBOM with many files whose name holds a credential: the first are
named, the rest counted in one line, and no value of another field is
counted only.

See also: tests/export/test_spdx3_credentials_modes.py (each value's line)
and tests/messages/test_archive_members_counted.py (the same for the
problems of an archive's members).
"""

from __future__ import annotations

import contextlib
import io
import json
import logging
import tarfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.__main__ import main
from pitloom.core.claim import SCHEMA_BASE
from pitloom.core.credential_policy import CredentialPolicy, fingerprint
from pitloom.export._spdx3_credentials import (
    Limits,
    check_graph_credentials,
    mask_graph_values,
)
from pitloom.export._spdx3_credentials._fields import CLAIM_COMMENT_PREFIX
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import CodedValueError, trusted_message
from pitloom.messages.wheels import NAMED_MEMBERS

_VALUE = "https://u:S3CRET@h.example/last"


def _files(count: int) -> list[dict[str, Any]]:
    return [
        {
            "spdxId": f"urn:{i}",
            "type": "software_File",
            "name": f"x/https:/u:S3CRET@h/{i}",
        }
        for i in range(count)
    ]


def _said(
    caplog: pytest.LogCaptureFixture, graph: list[dict[str, Any]], **policy: Any
) -> list[str]:
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        try:
            check_graph_credentials(graph, CredentialPolicy(**policy))
        except CodedValueError as exc:
            assert policy["refuse"]
            assert str(exc).startswith(f"{len(graph)} URL value(s) ")
    assert "S3CRET" not in caplog.text
    lines = [
        f"{r.levelname}: {r.getMessage()} [{getattr(r, CODE_ATTR)}]"
        for r in caplog.records
    ]
    assert all(trusted_message(line) for line in lines)
    return lines


@pytest.mark.parametrize(
    ("refuse", "line"),
    [
        (
            False,
            "WARNING: file names that hold a credential: {} more; the SBOM states "
            "each as written [credentials-unsafe/written]",
        ),
        (
            True,
            "ERROR: file names that hold a credential: {} more; none accepted "
            "[credentials-unsafe/refused]",
        ),
    ],
    ids=["warn", "refuse"],
)
@pytest.mark.parametrize("past", [0, 1, 25])
def test_past_the_first_file_names_the_rest_are_counted(
    caplog: pytest.LogCaptureFixture, refuse: bool, line: str, past: int
) -> None:
    said = _said(caplog, _files(NAMED_MEMBERS + past), refuse=refuse)
    named, counted = said[:NAMED_MEMBERS], said[NAMED_MEMBERS:]
    assert [f"(urn:{i} /name, " in text for i, text in enumerate(named)] == (
        [True] * NAMED_MEMBERS
    )
    assert counted == [line.format(past)] * (past > 0)


def test_an_accepted_file_name_is_not_among_the_counted(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = _files(NAMED_MEMBERS + 1)
    accepted = frozenset({fingerprint(graph[0]["name"])})
    said = _said(caplog, graph, accepted=accepted)
    assert len(said) == NAMED_MEMBERS + 1
    assert "[credentials-unsafe/accepted]" in said[0]
    assert "[credentials-unsafe/written]" in said[-1] and "(urn:" in said[-1]


@pytest.mark.parametrize(
    "element",
    [
        {"type": "software_Package", "name": _VALUE},
        {"type": "software_File", "software_downloadLocation": _VALUE},
        {"type": "software_File", "x": {"name": _VALUE}},
        {"name": _VALUE},
    ],
    ids=["package-name", "other-field", "nested-name", "no-type"],
)
def test_a_value_of_another_field_is_always_named(
    caplog: pytest.LogCaptureFixture, element: dict[str, Any]
) -> None:
    graph = [*_files(NAMED_MEMBERS + 5), {"spdxId": "urn:last", **element}]
    said = _said(caplog, graph)
    assert len(said) == NAMED_MEMBERS + 2
    assert sum(fingerprint(_VALUE) in line for line in said) == 1


@pytest.mark.parametrize("name_first", [True, False])
@pytest.mark.parametrize(
    "value",
    [_VALUE, f"{_VALUE}?code=ABC"],
    ids=["strong", "strong-and-weak"],
)
def test_a_file_name_that_another_field_states_too_is_named(
    caplog: pytest.LogCaptureFixture, value: str, name_first: bool
) -> None:
    last = [
        {"spdxId": "urn:f", "type": "software_File", "name": value},
        {"spdxId": "urn:p", "type": "software_Package", "software_homePage": value},
    ]
    graph = [*_files(NAMED_MEMBERS), *(last if name_first else last[::-1])]
    said = _said(caplog, graph)
    place = "(urn:f /name, " if name_first else "(urn:p /software_homePage, "
    assert len(said) == NAMED_MEMBERS + 1  # one value, at its first place
    assert place in said[-1]


_TOKEN = "ghp_0123456789abcdefghijklmnopqrstuvwxyz"


@pytest.mark.parametrize("refuse", [False, True], ids=["warn", "refuse"])
@pytest.mark.parametrize(
    ("name", "weak"),
    [
        (f"https://h/x?code={_TOKEN}", "https://h/x?code=S3CRET"),
        ("ssh://S3CRET@h/x", "ssh://git@h/x"),
    ],
    ids=["code", "account"],
)
def test_a_counted_file_name_silences_no_weak_value(
    caplog: pytest.LogCaptureFixture, name: str, weak: str, refuse: bool
) -> None:
    """The two are shown alike: a line of the one would tell of the other."""
    file = {"spdxId": "urn:f", "type": "software_File", "name": name}
    package = {"spdxId": "urn:p", "software_homePage": weak}
    policy = CredentialPolicy(refuse=refuse)
    for named, codes in ((NAMED_MEMBERS - 1, 0), (NAMED_MEMBERS, 1)):
        caplog.clear()
        with contextlib.suppress(CodedValueError):
            check_graph_credentials(
                [*_files(named), file, package], policy, every_string=True
            )
        said = [getattr(r, CODE_ATTR) for r in caplog.records]
        assert said.count("credentials-unsafe") == codes
        assert "S3CRET" not in caplog.text and _TOKEN not in caplog.text


def test_a_counted_file_name_silences_no_masked_record(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The record alone is masked; the line of the name would tell of it."""
    statement = {
        "candidate": [{"source": "a", "value": _VALUE}, {"source": "b", "value": "M"}],
        "field": "license",
        "kind": "conflict",
        "schema": f"{SCHEMA_BASE}conflict/1",
    }
    record = {
        "type": "Annotation",
        "spdxId": "#own",
        "contentType": "application/json",
        "statement": json.dumps(statement, separators=(",", ":"), sort_keys=True),
    }
    file = {"spdxId": "urn:f", "type": "software_File", "name": _VALUE}
    for named, lines in ((NAMED_MEMBERS - 1, 0), (NAMED_MEMBERS, 1)):
        graph = [*_files(named), file, dict(record)]
        stated = mask_graph_values(graph, Limits(own={"#own"}))
        assert "S3CRET" not in graph[-1]["statement"]
        caplog.clear()
        check_graph_credentials(graph, CredentialPolicy(), stated=stated)
        said = [getattr(r, CODE_ATTR) for r in caplog.records]
        assert said.count("credentials-unsafe/conflict-masked") == lines
        assert "S3CRET" not in caplog.text


def test_a_file_name_that_a_comment_states_escaped_is_named(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Read back, the comment's value holds no credential: only as written."""
    value = r"foo @ https://us\u0020er:S3CRET@h.example/x"
    comment = f"{CLAIM_COMMENT_PREFIX}f: Source: a | Reason: b | Reason-Class: {value}"
    graph = [
        *_files(NAMED_MEMBERS),
        {"spdxId": "urn:f", "type": "software_File", "name": value},
        {"spdxId": "urn:p", "type": "software_Package", "comment": comment},
    ]
    said = _said(caplog, graph)
    assert len(said) == NAMED_MEMBERS + 1
    assert "(urn:f /name, " in said[-1]


@pytest.mark.platform
def test_an_sdist_of_many_such_names_says_a_few_lines(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    sdist = tmp_path / "x-1.tar.gz"
    count = NAMED_MEMBERS + 20
    with tarfile.open(sdist, "w:gz") as archive:
        data = b"Metadata-Version: 2.1\nName: x\nVersion: 1\n"
        info = tarfile.TarInfo("x-1/PKG-INFO")
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
        for i in range(count):
            archive.addfile(tarfile.TarInfo(f"x-1/https://u:S3CRET{i}@h/m.py"))
    out = tmp_path / "out.spdx3.json"
    argv = ["loom", "project", str(sdist), "--offline", "-o", str(out)]
    monkeypatch.setattr("sys.argv", argv)
    assert main() == 0
    err = capsys.readouterr().err
    assert "S3CRET" not in err
    # A file and its directory each hold it.
    more = 2 * count - NAMED_MEMBERS
    assert f"WARNING: file names that hold a credential: {more} more; " in err
    assert err.count("[credentials-unsafe/written]") == NAMED_MEMBERS + 1
    assert out.read_text(encoding="utf-8").count("S3CRET") >= count
