# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``embed-wheel --sbom`` warns of an SBOM that states the SHA-256 the wheel
file had before the embed, which changes it.

See also: tests/assemble/test_embed_given_sbom_checks.py (the hashes of the
wheel's files).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from pitloom._embed_wheel import embed_sbom_in_wheel
from pitloom._sbom_file_hashes import wheel_hash_before_embed
from pitloom.assemble import generate_wheel_sbom
from pitloom.core.hash_comments import (
    ARCHIVE_HASH_COMMENT,
    PAYLOAD_ROOT_COMMENT,
)
from pitloom.embed import embed_wheel_sbom
from tests._wheel_fixtures import make_wheel, run_cli

pytestmark = pytest.mark.platform

_A = "a" * 64
_B = "b" * 64
_ROOT = {"comment": PAYLOAD_ROOT_COMMENT, "hashValue": _A}
_ARCHIVE = {"comment": ARCHIVE_HASH_COMMENT, "hashValue": _B}


def _line(wheel: Path, digest: str) -> str:
    return (
        f"WARNING: ARCHIVE='{wheel.name}': the SBOM states a SHA-256 of the wheel "
        f"file ('{digest}'), which is not that of the file with the SBOM in it "
        "[wheel-sbom-conflict]"
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_hash_from_before_the_embed_is_said_each_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Also of a second embed of the SBOM, whose hash is then of no file."""
    wheel = make_wheel(tmp_path / "w")
    before = _sha256(wheel)
    sbom = tmp_path / "s.spdx3.json"
    run_cli(monkeypatch, capsys, "wheel", wheel, "--offline", "-o", sbom)
    for _ in range(2):
        ran = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--sbom", sbom)
        assert (ran.status, ran.err) == (0, [_line(wheel, before)])
        assert _sha256(wheel) != before


def test_a_foreign_sbom_that_states_it_is_said_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Of another format, in capitals; through the library."""
    wheel = make_wheel(tmp_path / "w")
    before = _sha256(wheel)
    sbom = tmp_path / "bom.json"
    hashes = [{"alg": "SHA-256", "content": before.upper()}]
    component = {"name": "demo", "version": "1.0", "hashes": hashes}
    document = {"bomFormat": "CycloneDX", "specVersion": "1.6"}
    sbom.write_text(
        json.dumps({**document, "metadata": {"component": component}}), "utf-8"
    )
    embed_wheel_sbom(wheel, sbom_path=sbom)
    assert capsys.readouterr().err.splitlines()[-1] == _line(wheel, before)


def test_the_library_says_it_of_an_sbom_made_and_embedded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """In the two public steps, whichever type the SBOM is given as."""
    for name, encode in (("a", str), ("b", lambda text: text.encode("utf-8"))):
        wheel = make_wheel(tmp_path / name)
        before = _sha256(wheel)
        sbom = generate_wheel_sbom(wheel, offline=True)
        capsys.readouterr()
        embed_sbom_in_wheel(wheel, encode(sbom))
        assert capsys.readouterr().err.splitlines() == [_line(wheel, before)]


def test_a_failed_embed_says_nothing_of_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The file did not change."""
    wheel = make_wheel(tmp_path / "w")
    sbom = tmp_path / "s.spdx3.json"
    run_cli(monkeypatch, capsys, "wheel", wheel, "--offline", "-o", sbom)

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise ValueError("no room")

    monkeypatch.setattr("pitloom._embed_wheel.os.replace", refuse)
    with pytest.raises(ValueError, match="no room"):
        embed_wheel_sbom(wheel, sbom_path=sbom)
    assert "wheel-sbom-conflict" not in capsys.readouterr().err


def _package(*hashes: Any, **changed: Any) -> dict[str, Any]:
    return {
        "type": "software_Package",
        "name": "Demo_Pkg",
        "software_packageVersion": "1.0",
        "verifiedUsing": list(hashes),
        **changed,
    }


@pytest.mark.parametrize(
    ("element", "stated"),
    [
        (_package(_ROOT, _ARCHIVE), _B),
        (_package(_ROOT, "odd", _ARCHIVE), _B),
        (_package(_ROOT, _ARCHIVE, software_packageVersion="1.0.0"), _B),
        # An sdist's package has no root; a hash with no comment says nothing.
        (_package(_ARCHIVE), None),
        (_package(_ROOT, {"hashValue": _B}), None),
        (_package(_ROOT), None),
        # A dependency's or another release's.
        (_package(_ROOT, _ARCHIVE, name="other"), None),
        (_package(_ROOT, _ARCHIVE, software_packageVersion="2.0"), None),
        (_package(_ROOT, _ARCHIVE, type="software_File"), None),
        (_package(verifiedUsing="odd"), None),
        ("odd", None),
    ],
    ids=[f"case{n}" for n in range(11)],
)
def test_which_hash_is_the_wheels(element: Any, stated: str | None) -> None:
    context = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
    sbom = json.dumps({"@context": context, "@graph": [element]})
    given = sbom.encode("utf-8")
    assert wheel_hash_before_embed(given, "c" * 64, "demo-pkg", "1.0") == stated
    assert wheel_hash_before_embed(given, "c" * 64, None, None) is None
    # The file's own hash is found wherever it is, first.
    assert wheel_hash_before_embed(given + _A.encode(), _A, None, None) == _A


def test_an_sbom_of_another_format_states_no_package_hash() -> None:
    assert wheel_hash_before_embed(b'{"x": 1}', _A, "demo", "1.0") is None
