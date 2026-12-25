# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The SBOM of a wheel or sdist on disk has the file's own SHA-256, on every
surface, and no other element id for it; an SBOM Pitloom makes to embed has
none.

See also: tests/assemble/test_archive_hash.py (of a download),
tests/assemble/test_embed_given_sbom_wheel_hash.py (one given to embed).
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    generate,
    generate_merged_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.assemble.spdx3 import document
from pitloom.core.hash_comments import (
    ARCHIVE_HASH_COMMENT,
    PAYLOAD_ROOT_COMMENT,
)
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_fixtures import run_cli
from tests.assemble._pypi_dists import (
    CREATION,
    NAME,
    SDIST_NAME,
    WHEEL_NAME,
    graph,
    sdist_bytes,
    wheel_bytes,
)
from tests.provenance_helpers import statement_entries

pytestmark = pytest.mark.platform  # archives on disk

_DATE = "2026-11-10T00:00:00Z"
_FILES = {WHEEL_NAME: wheel_bytes(), SDIST_NAME: sdist_bytes()}


def _on_disk(folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(_FILES[name])
    return path


def _package(sbom: str) -> dict[str, Any]:
    (package,) = (
        one
        for one in graph(sbom)
        if one["type"] == "software_Package" and one["name"] == NAME
    )
    return package


def _claims(sbom: str) -> list[dict[str, Any]]:
    """The provenance entries of each Annotation."""
    return [
        statement_entries(json.loads(one["statement"]))
        for one in graph(sbom)
        if one["type"] == "Annotation"
    ]


def _relinked(wheel: bytes, old: bytes, new: bytes) -> bytes:
    """*wheel* with *old* replaced by *new* in its members."""
    buffer = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(wheel)) as source,
        zipfile.ZipFile(buffer, "w") as target,
    ):
        for member in source.infolist():
            info = zipfile.ZipInfo(member.filename, member.date_time)
            target.writestr(info, source.read(member).replace(old, new))
    assert buffer.getvalue() != wheel
    return buffer.getvalue()


def _comments(sbom: str) -> list[str]:
    return [one["comment"] for one in _package(sbom).get("verifiedUsing", [])]


def _library(function: Callable[..., str]) -> Callable[[Path], str]:
    return lambda path: function(path, creation_metadata=CREATION)


@pytest.mark.parametrize(
    ("name", "make"),
    [
        (WHEEL_NAME, _library(generate_wheel_sbom)),
        (WHEEL_NAME, _library(generate)),
        (SDIST_NAME, _library(generate_project_sbom)),
        (SDIST_NAME, _library(generate)),
    ],
    ids=["wheel", "wheel-generate", "sdist", "sdist-generate"],
)
def test_the_file_hash_is_after_the_root_with_its_claim(
    tmp_path: Path, name: str, make: Callable[[Path], str]
) -> None:
    path = _on_disk(tmp_path, name)
    sbom = make(path)
    digest = hashlib.sha256(_FILES[name]).hexdigest()
    package = _package(sbom)
    *root, archive = package["verifiedUsing"]
    assert archive == {
        "type": "Hash",
        "algorithm": "sha256",
        "hashValue": digest,
        "comment": ARCHIVE_HASH_COMMENT,
    }
    assert [one["comment"] for one in root] == (
        [PAYLOAD_ROOT_COMMENT] if name == WHEEL_NAME else []
    )
    claim = {
        "source": "wheel" if name == WHEEL_NAME else "sdist",
        "kind": "artifact-content",
        "asserter": "sbom-tool",
        "method": "derived",
        "technique": "content-hash",
        "basis": "measured",
        "note": ARCHIVE_HASH_COMMENT,
        "value": f"sha256:{digest}",
    }
    assert {"verified_using": claim} in _claims(sbom)
    out = tmp_path / "out.spdx3.json"
    out.write_bytes(sbom.encode("utf-8"))
    assert_spdx3_valid(out)


@pytest.mark.parametrize("command", ["wheel", "project", "generate"])
def test_the_command_line_states_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    path = _on_disk(tmp_path, SDIST_NAME if command == "project" else WHEEL_NAME)
    out = tmp_path / "out.json"
    ran = run_cli(monkeypatch, capsys, command, path, "-o", out)
    assert ran.status == 0
    assert _comments(out.read_text(encoding="utf-8"))[-1] == ARCHIVE_HASH_COMMENT


@pytest.mark.parametrize("name", [WHEEL_NAME, SDIST_NAME], ids=["wheel", "sdist"])
def test_no_other_id_changes_for_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """Without the hash: each id is of the same element, but for the annotation
    of its claim, the last of its kind, after a model's of no reader."""
    path = _on_disk(tmp_path, name)
    if name == WHEEL_NAME:
        with zipfile.ZipFile(path, "a") as wheel:
            info = zipfile.ZipInfo("demo/m/flax_model.msgpack", (2020, 1, 1, 0, 0, 0))
            wheel.writestr(info, b"\x81\xa1a\x01")
    with_it = graph(generate(path, creation_metadata=CREATION))
    monkeypatch.setattr(document, "add_archive_hash", lambda *_: None)
    monkeypatch.setattr(document, "archive_file_provenance", lambda _: {})
    without = graph(generate(path, creation_metadata=CREATION))
    held, before = (
        {str(one.get("spdxId") or one.get("@id")): one for one in elements}
        for elements in (with_it, without)
    )
    (added,) = held.keys() - before.keys()
    changed = [key for key, one in before.items() if held[key] != one]
    # The package, and the document and SBOM that list the annotation.
    assert {held[key]["type"] for key in changed} <= {
        "software_Package",
        "SpdxDocument",
        "software_Sbom",
    }
    start, _, number = added.rpartition("-")
    assert start.endswith("#Annotation-fields")
    numbers = [int(key.rpartition("-")[2]) for key in before if key.startswith(start)]
    assert int(number) == max(numbers) + 1


@pytest.mark.parametrize(
    "command", [("wheel", "--embed"), ("embed-wheel",)], ids=["wheel", "embed-wheel"]
)
def test_an_sbom_made_to_embed_has_none(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: tuple[str, ...],
) -> None:
    """Nor has the copy ``-o`` writes, and no line says a word of it."""
    path = _on_disk(tmp_path, WHEEL_NAME)
    monkeypatch.chdir(tmp_path)  # no pyproject.toml, of which a line speaks
    copy = tmp_path / "copy.json"
    name, *flags = command
    ran = run_cli(monkeypatch, capsys, name, path, *flags, "-o", copy)
    assert (ran.status, ran.err) == (0, [])
    assert path.read_bytes() != _FILES[WHEEL_NAME]
    assert _comments(copy.read_text(encoding="utf-8")) == [PAYLOAD_ROOT_COMMENT]


def test_a_project_directory_has_none(tmp_path: Path) -> None:
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "__init__.py").write_bytes(b"")
    (tmp_path / "pyproject.toml").write_bytes(
        b'[project]\nname = "demo"\nversion = "1"\n'
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
    )
    sbom = generate_project_sbom(tmp_path, creation_metadata=CREATION)
    assert _comments(sbom) == [PAYLOAD_ROOT_COMMENT]


@pytest.mark.parametrize("reverse", [False, True], ids=["wheel-first", "sdist-first"])
def test_a_wheel_whose_project_links_an_archive_is_no_sdist(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], reverse: bool
) -> None:
    """A local archive's download location is what its project states, so an
    sdist's URL there does not make the wheel's hash an sdist's: the wheel and
    the sdist of the release stay two packages, with no conflict line."""
    metadata = b"License-Expression: MIT\n"
    link = b"Project-URL: Source, https://e.org/demo-1.0.0.tar.gz\n"
    wheel = _relinked(wheel_bytes(), metadata, metadata + link)
    folder = tmp_path / "fragments"
    folder.mkdir()
    for number, (name, data) in enumerate(
        sorted({WHEEL_NAME: wheel, SDIST_NAME: _FILES[SDIST_NAME]}.items())[
            :: -1 if reverse else 1
        ]
    ):
        path = tmp_path / name
        path.write_bytes(data)
        sbom = generate(path, creation_metadata=CREATION)
        (folder / f"{number}.json").write_bytes(sbom.encode("utf-8"))
    capsys.readouterr()
    merged = generate_merged_sbom(folder)
    packages = [
        one
        for one in graph(merged)
        if one["type"] == "software_Package" and one["name"] == NAME
    ]
    assert sorted(len(one["verifiedUsing"]) for one in packages) == [1, 2]
    assert "fragment-hash-conflict" not in capsys.readouterr().err
