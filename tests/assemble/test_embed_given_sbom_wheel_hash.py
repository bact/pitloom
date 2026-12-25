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
_C = "c" * 64
_ROOT = {"algorithm": "sha256", "comment": PAYLOAD_ROOT_COMMENT, "hashValue": _A}
_ARCHIVE = {
    "algorithm": "sha256",
    "comment": ARCHIVE_HASH_COMMENT,
    "hashValue": _B,
}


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
        for _ in range(2):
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
        "spdxId": "urn:p",
        "name": "demo",
        "verifiedUsing": list(hashes),
        **changed,
    }


def _about(root: str, *elements: Any) -> bytes:
    """An SPDX 3 document of *elements* that is about *root*."""
    context = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
    document = {"type": "SpdxDocument", "rootElement": [root]}
    return json.dumps({"@context": context, "@graph": [document, *elements]}).encode()


@pytest.mark.parametrize(
    ("element", "stated"),
    [
        (_package(_ROOT, _ARCHIVE), _B),
        (_package(_ROOT, "odd", _ARCHIVE), _B),
        # An sdist's package has no root; a hash with no comment says nothing.
        (_package(_ARCHIVE), None),
        (_package(_ROOT, {**_ARCHIVE, "comment": None}), None),
        (_package(_ROOT), None),
        # Of another package than the SBOM is about: a dependency, or another
        # build in a fragment.
        (_package(_ROOT, _ARCHIVE, spdxId="urn:other"), None),
        (_package(_ROOT, _ARCHIVE, type="software_File"), None),
        (_package(verifiedUsing="odd"), None),
        # No SHA-256.
        (_package(_ROOT, {**_ARCHIVE, "hashValue": None}), None),
        (_package(_ROOT, {**_ARCHIVE, "hashValue": "x" * 64}), None),
        (_package(_ROOT, {**_ARCHIVE, "algorithm": "sha512"}), None),
        ("odd", None),
    ],
    ids=[f"case{n}" for n in range(12)],
)
def test_which_hash_is_the_wheels(element: Any, stated: str | None) -> None:
    given = _about("urn:p", element)
    assert wheel_hash_before_embed(given, "c" * 64) == stated
    # The file's own hash is found wherever it is, first.
    assert wheel_hash_before_embed(given + _C.encode(), _C) == _C


def test_an_sbom_of_another_format_states_no_package_hash() -> None:
    assert wheel_hash_before_embed(b'{"x": 1}', _A) is None


def test_the_sbom_of_an_earlier_build_as_a_fragment_is_not_the_wheels(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The SBOM Pitloom makes is about this wheel, which it states no hash of."""
    project = tmp_path / "p"
    project.mkdir()
    old = make_wheel(tmp_path / "old", extra={"demo/old.py": b""})
    run_cli(monkeypatch, capsys, "wheel", old, "--offline", "-o", project / "w.json")
    (project / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        '[tool.pitloom.fragment]\nfiles = ["w.json"]\n',
        encoding="utf-8",
    )
    wheel, out = make_wheel(tmp_path / "new"), tmp_path / "out.json"
    flags = ("--project-dir", project, "--offline", "-o", out)
    ran = run_cli(monkeypatch, capsys, "embed-wheel", wheel, *flags)
    assert ran.status == 0
    assert _sha256(old) in out.read_text(encoding="utf-8")
    assert not [line for line in ran.err if "SHA-256 of the wheel" in line]
