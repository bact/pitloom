# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A credential in a URL that a tab, CR or LF splits, which a URL parser
deletes, is told of, refused and accepted, and no line shows it.

See also: tests/core/url_masking/test_url_masking_spaces.py (the maskers) and
tests/test_credential_surfaces_unreadable.py (a statement read as text).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from pitloom.core.claim import SCHEMA_BASE
from tests._author_routes import isolate
from tests.cli.shared import FRAGMENT_FIXTURE
from tests.core.url_masking.test_url_masking_spaces import _S, PLACES, SPACES
from tests.export.test_spdx3_credentials_earlier import _run, _statement
from tests.test_credential_surfaces import _cli, given_sbom, offered, wheel_of
from tests.test_credential_surfaces_unreadable import _with_statement

pytestmark = pytest.mark.platform  # files written and read

_EARLIER = '"schema":"https://pitloom.dev/provenance/artifact-metadata/2","u":"{}"}}'
#: A statement of a release before and of this one, and one that cannot be read
#: (over the parser's digit limit), so read as text.
_STATEMENTS = {
    "earlier": "{{" + _EARLIER,
    "current": f'{{{{"schema":"{SCHEMA_BASE}fields/1","u":"{{}}"}}}}',
    "unread": '{{"n":' + "9" * 5000 + "," + _EARLIER,
}
#: What a line shows in place of the credential.
_MASKED_RE = re.compile(r"\*\*\*@h|token=\*\*\*|\(not shown, in a state")
_HOLDERS = ["location", *_STATEMENTS]


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("raw", [False, True], ids=["json", "raw"])
def test_a_statement_read_as_text_holds_one_finding(
    place: str, raw: bool, caplog: pytest.LogCaptureFixture
) -> None:
    for name, space in SPACES.items():
        url = PLACES[place].format(space)
        text = _STATEMENTS["unread"].format(url if raw else json.dumps(url)[1:-1])
        lines = _run([_statement(text)], caplog)
        assert len(lines) == 1 and _S not in lines[0], name
        assert _MASKED_RE.search(lines[0]), name


def _fragment(target: Path, holder: str, url: str) -> None:
    """The fixture fragment with *url* in a download location or a
    statement."""
    if holder != "location":
        statement = _STATEMENTS[holder].format(json.dumps(url)[1:-1])
        _with_statement(FRAGMENT_FIXTURE, target, statement)
        return
    data = json.loads(FRAGMENT_FIXTURE.read_text(encoding="utf-8"))
    for element in data["@graph"]:
        if "software_downloadLocation" in element:
            element["software_downloadLocation"] = url
    target.write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize("holder", _HOLDERS)
@pytest.mark.parametrize(
    "place", ["scheme", "after-colon", "separator", "password", "query-name", "leading"]
)
def test_each_mode_shows_no_secret(
    place: str,
    holder: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    isolate(tmp_path, monkeypatch)
    (tmp_path / "fragments").mkdir()

    def said(code: str, *flags: str, status: int = 0) -> list[str]:
        argv = ["merge", "fragments", "-o", "o.json", *flags]
        assert _cli(argv, monkeypatch) == status
        out, err = capfd.readouterr()
        assert _S not in out + err
        lines = [line for line in err.splitlines() if f"[{code}]" in line]
        assert _MASKED_RE.search(lines[0])
        return lines

    for space in ("\t", "\n", "\r"):
        url = PLACES[place].format(space)
        _fragment(tmp_path / "fragments/a.json", holder, url)
        said("credentials-unsafe/written")
        refused = said(
            "credentials-unsafe/refused", "--refuse-url-credentials", status=1
        )
        accept = [
            arg
            for one in offered("\n".join(refused))
            for arg in ("--accept-url-credential", one)
        ]
        flags = ["--refuse-url-credentials", *accept]
        said("credentials-unsafe/accepted", *flags)


def test_a_given_sbom_shows_no_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    isolate(tmp_path, monkeypatch)
    given = given_sbom(tmp_path, monkeypatch, "https://e.example/h")
    url = json.dumps(PLACES["separator"].format("\t"))[1:-1]
    text = _STATEMENTS["earlier"].format(url)
    _with_statement(given, tmp_path / "s.spdx3.json", text)
    wheel = wheel_of(tmp_path, "https://e.example/h")
    assert _cli(["embed-wheel", str(wheel), "--sbom", "s.spdx3.json"], monkeypatch) == 0
    err = capfd.readouterr().err
    assert "URL=https://***:***@h.example/x: " in err and _S not in err


@pytest.mark.parametrize(
    "command",
    [
        ["generate", "-o", "x.json"],
        ["wheel"],
        ["model", "-v"],
        ["embed-wheel"],
        ["project"],
        ["merge"],
        ["fragment", "validate"],
    ],
    ids=" ".join,
)
def test_a_target_shows_no_secret(
    command: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Refused before any request: ``ftp`` is no scheme Pitloom fetches."""
    isolate(tmp_path, monkeypatch)
    for place in ("after-colon", "separator", "query-name", "query-value"):
        for space in ("\t", "\n", r"\t"):
            url = PLACES[place].format(space).replace("https", "ftp")
            try:
                status = _cli([command[0], *command[1:], url], monkeypatch)
            except SystemExit as exc:
                status = int(exc.code or 0)
            out, err = capfd.readouterr()
            assert status and err and _S not in out + err, (place, space)
