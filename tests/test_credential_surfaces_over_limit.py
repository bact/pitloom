# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A credential in a JSON statement Pitloom writes or wrote that is over a
limit of the parser (its nesting, the digits of an integer) is told of,
refused and accepted as in one that can be read.

See also: tests/test_credential_surfaces_unreadable.py (what such a line
shows) and tests/export/test_spdx3_credentials_earlier.py.
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import pytest

from pitloom.core.claim import SCHEMA_BASE
from pitloom.export._spdx3_credentials import mask_graph_values
from tests._author_routes import isolate
from tests.cli.shared import FRAGMENT_FIXTURE
from tests.export.test_spdx3_credentials_conflicts import _conflict
from tests.export.test_spdx3_credentials_earlier import _run, _statement
from tests.test_credential_surfaces import _cli, given_sbom, offered, wheel_of
from tests.test_credential_surfaces_unreadable import _with_statement

pytestmark = pytest.mark.platform  # files written and read

_SCHEMAS = {
    "current": SCHEMA_BASE + "fields/1",
    "earlier": "https://pitloom.dev/provenance/artifact-metadata/2",
}
_OVER = {"deep": "[" * 30_000 + "]" * 30_000, "digits": "9" * 5000}
_S = "Zq7SECRETab12"
#: One URL, as a JSON string may spell it.
_SPELT = {
    "plain": f"https://u:{_S}@h.example/x",
    "escaped-at": f"https://u:{_S}\\u0040h.example/x",
    "escaped-slashes": f"https:\\/\\/u:{_S}@h.example\\/x",
}
_ROUTES = ["merge", "embed-wheel-sbom"]


def _text(schema: str, over: str, url: str) -> str:
    """*url* in a statement of *schema*, *over* a limit."""
    return f'{{"n":{_OVER[over]},"schema":"{_SCHEMAS[schema]}","u":"{url}"}}'


@pytest.mark.parametrize("spelling", sorted(_SPELT))
@pytest.mark.parametrize("over", sorted(_OVER))
@pytest.mark.parametrize("schema", sorted(_SCHEMAS))
def test_the_check_reads_a_statement_over_a_limit(
    schema: str, over: str, spelling: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = _text(schema, over, _SPELT[spelling])
    (line,) = _run([_statement(text)], caplog)
    assert "://***:***@h.example" in line and "/statement" in line
    with pytest.raises(ValueError):
        _run([_statement(text)], caplog, refuse=True)
    # The schema's address as such a string may spell it, too.
    escaped = text.replace("/", "\\/").replace("\\\\/", "\\/")
    assert len(_run([_statement(escaped)], caplog)) == 1


@pytest.mark.parametrize("over", sorted(_OVER))
@pytest.mark.parametrize("schema", sorted(_SCHEMAS))
def test_a_statement_over_a_limit_with_no_credential_is_not_said(
    schema: str, over: str, caplog: pytest.LogCaptureFixture
) -> None:
    text = _text(schema, over, "https://h.example/x?q=1")
    assert not _run([_statement(text)], caplog, refuse=True)


@pytest.mark.parametrize("over", sorted(_OVER))
@pytest.mark.parametrize("schema", sorted(_SCHEMAS))
def test_a_conflict_credential_is_masked_in_a_current_statement_only(
    schema: str, over: str
) -> None:
    """One of an earlier release is never rewritten."""
    text = _text(schema, over, _SPELT["plain"])
    graph = [_conflict(_SPELT["plain"], "x"), _statement(text)]
    mask_graph_values(graph)
    assert (graph[1]["statement"] == text) == (schema == "earlier")
    assert (_S in graph[1]["statement"]) == (schema == "earlier")


@pytest.fixture(
    name="statement",
    params=list(itertools.product(_SCHEMAS, _OVER, _SPELT)),
    ids="-".join,
)
def _statement_text(request: pytest.FixtureRequest) -> str:
    schema, over, spelling = request.param
    return _text(schema, over, _SPELT[spelling])


@pytest.mark.parametrize("route", _ROUTES)
def test_each_mode_judges_a_statement_over_a_limit(
    statement: str,
    route: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Warned of; refused, with the fingerprint that then accepts it."""
    isolate(tmp_path, monkeypatch)
    if route == "merge":
        (tmp_path / "fragments").mkdir()
        _with_statement(FRAGMENT_FIXTURE, tmp_path / "fragments/a.json", statement)
        argv = ["merge", "fragments", "-o", "o.json"]
    else:
        given = given_sbom(tmp_path, monkeypatch, "https://e.example/h")
        _with_statement(given, tmp_path / "s.spdx3.json", statement)
        wheel = wheel_of(tmp_path, "https://e.example/h")
        argv = ["embed-wheel", str(wheel), "--sbom", "s.spdx3.json"]
    capsys.readouterr()

    def said(*flags: str, status: int = 0) -> list[str]:
        assert _cli([*argv, *flags], monkeypatch) == status
        err = capsys.readouterr().err
        assert _S not in err
        return [line for line in err.splitlines() if "[credentials-unsafe" in line]

    refused = said("--refuse-url-credentials", status=1)
    assert refused and refused[0].startswith("ERROR: ")
    accept = [
        arg
        for one in offered("\n".join(refused))
        for arg in ("--accept-url-credential", one)
    ]
    warned = said()
    assert ["[credentials-unsafe/written]" in line for line in warned] == [True]
    accepted = said("--refuse-url-credentials", *accept)
    assert ["[credentials-unsafe/accepted]" in line for line in accepted] == [True]
    if route == "merge":
        held = json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))["@graph"]
        assert statement in [element.get("statement") for element in held]
