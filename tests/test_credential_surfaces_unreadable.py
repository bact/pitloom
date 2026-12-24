# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A line about an earlier release's statement read as text shows nothing of
it but the credential it names, masked: a neighbour may be a secret too.

See also: tests/export/test_spdx3_credentials_earlier.py (what is told of)
and tests/test_credential_surfaces.py (every other value).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests._author_routes import isolate
from tests.cli.shared import FRAGMENT_FIXTURE
from tests.test_credential_surfaces import _cli, given_sbom, wheel_of

pytestmark = pytest.mark.platform  # files written and read

_HEAD = '{"schema": "https://pitloom.dev/provenance/artifact-metadata/2", '
#: Secrets beside the credential, which no detector reads in text.
_BESIDE = '"password": "Kw9HIDDENcd34", "pin": "tok5ecretVALUE99", '
#: Each statement, and whether ``merge`` reads it as text too (a readable one
#: it reads by its strings alone).
_STATEMENTS = {
    "space-in-password": (
        _HEAD + _BESIDE + '"u": "https://u:Zq7 two@h.example/x"',
        True,
    ),
    "unquoted": (
        _HEAD + "password:Kw9HIDDENcd34,u:https://u:Zq7@h.example/x,"
        "pin:tok5ecretVALUE99",
        True,
    ),
    "padded": (
        _HEAD + _BESIDE + '"u": "https://u:Zq7 two@h.example/x' + "p" * 5000,
        True,
    ),
    "cut-password-and-code": (
        _HEAD + _BESIDE + '"u": "https://u:Kw9HIDDEN?code=1 two@h.example/x"',
        True,
    ),
    "readable-relative-code": (
        _HEAD + _BESIDE.replace(" ", "") + '"u":"org/m?code=Zq7"}',
        False,
    ),
}


def _with_statement(source: Path, target: Path, statement: str) -> None:
    """*source*, an SBOM, with an annotation of *statement*, at *target*."""
    data: dict[str, Any] = json.loads(source.read_text(encoding="utf-8"))
    subject = next(e for e in data["@graph"] if "software_downloadLocation" in e)
    data["@graph"].append(
        {
            "type": "Annotation",
            "spdxId": subject["spdxId"] + "-old",
            "creationInfo": subject["creationInfo"],
            "annotationType": "other",
            "contentType": "application/json",
            "subject": subject["spdxId"],
            "statement": statement,
        }
    )
    target.write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize("refusing", [False, True], ids=["warn", "refuse"])
@pytest.mark.parametrize("route", ["merge", "embed-wheel-sbom"])
@pytest.mark.parametrize("case", sorted(_STATEMENTS))
def test_no_line_shows_the_text_around_a_credential(
    case: str,
    route: str,
    refusing: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    statement, as_text = _STATEMENTS[case]
    isolate(tmp_path, monkeypatch)
    if route == "merge":
        (tmp_path / "fragments").mkdir()
        _with_statement(FRAGMENT_FIXTURE, tmp_path / "fragments/a.json", statement)
        argv = ["merge", "fragments", "-o", "o.json"]
    else:
        given = given_sbom(tmp_path, monkeypatch, "https://e.example/h")
        _with_statement(given, tmp_path / "old.spdx3.json", statement)
        wheel = wheel_of(tmp_path, "https://e.example/h")
        argv = ["embed-wheel", str(wheel), "--sbom", "old.spdx3.json"]
    capsys.readouterr()
    _cli(argv + ["--refuse-url-credentials"] * refusing, monkeypatch)
    err = capsys.readouterr().err
    said = [line for line in err.splitlines() if "[credentials-unsafe" in line]
    assert said or not (as_text or route == "embed-wheel-sbom")
    assert not [s for s in ("Kw9", "tok5", "pin", "password", "Zq7") if s in err]
    assert all(len(line) < 1000 for line in said)
