# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A wheel or sdist of unknown name has one identity on every route: the
routes that only compute a project's document id give its SBOM's, the file
name that seeds it is spelt as its directory lists it, and a wheel's legacy
``Name: UNKNOWN`` is no name for ``embed-wheel``, ``verify-wheel`` and the
default SBOM file name alike.

See also: tests/test_sdist_unknown_identity_registry.py,
tests/test_wheel_unknown_identity_registry.py and
tests/test_embed_unknown_identity.py (the ID registry, the seed itself).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import json
import logging
import os
import shutil
import sys
import tarfile
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom import __main__, _sbom_format
from pitloom._embed_wheel import embed_sbom_in_wheel
from pitloom.assemble import (
    generate_project_sbom,
    generate_wheel_sbom,
    project_document_id,
)
from pitloom.core import file_identity
from pitloom.embed import embed_wheel_sbom
from pitloom.messages import wheel_sboms
from tests.assemble.enrich_identity_shared import enrich_base_namespace
from tests.cli.shared import SAFETENSORS_FIXTURE

pytestmark = pytest.mark.platform

_METADATA = {
    "no-name": "Metadata-Version: 2.1\nVersion: 1.0\n",
    "legacy": "Metadata-Version: 2.1\nName: UNKNOWN\nVersion: 1.0\n",
    "named": "Metadata-Version: 2.1\nName: named\nVersion: 1.0\n",
}
_PLACEHOLDER = (
    "SBOM name not cross-checked: the wheel's METADATA states the placeholder"
)
_GAP = wheel_sboms.CrossCheckGap


def _sdist(folder: Path, case: str, stem: str = "aaa") -> Path:
    folder.mkdir(exist_ok=True)
    path = folder / f"{stem}-1.0.tar.gz"
    with tarfile.open(path, "w:gz") as tf:
        for member, text in {
            "PKG-INFO": _METADATA[case],
            "aaa/__init__.py": "",
        }.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(f"aaa-1.0/{member}")
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return path


def _wheel(folder: Path, case: str, stem: str = "aaa") -> Path:
    folder.mkdir(exist_ok=True)
    path = folder / f"{stem}-1.0-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("aaa/__init__.py", "")
        zf.writestr("aaa-1.0.dist-info/METADATA", _METADATA[case])
        zf.writestr("aaa-1.0.dist-info/RECORD", "")
    return path


def _doc_id(sbom_json: str) -> str:
    graph = json.loads(sbom_json)["@graph"]
    (doc,) = [e for e in graph if e["type"] == "SpdxDocument"]
    return str(doc["spdxId"])


def _loom(*argv: str) -> int:
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(sys, "argv", ["loom", *argv])
        return __main__.main()


def _cli_doc_id(command: str, archive: Path) -> str:
    out = archive.parent / f"{command}.json"
    assert _loom(command, str(archive), "-o", str(out)) == 0
    return _doc_id(out.read_text(encoding="utf-8"))


def _cli_enrich_namespace(sdist: Path) -> str:
    """The document a ``loom enrich --project-dir`` fragment names."""
    folder = sdist.parent / "cli-model"
    folder.mkdir()
    model = shutil.copyfile(SAFETENSORS_FIXTURE, folder / "model.safetensors")
    (folder / "README.md").write_text(
        "---\ndatasets:\n  - tiny-imagenet\n---\n", encoding="utf-8"
    )
    out = folder / "fragment.json"
    assert _loom("enrich", str(model), "--project-dir", str(sdist), "-o", str(out)) == 0
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    (subject,) = [
        str(e["subject"])
        for e in graph
        if e.get("type") == "Annotation"
        and json.loads(e.get("statement", "{}")).get("kind") == "enrichment"
    ]
    return subject.partition("#")[0]


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")


@pytest.mark.parametrize("case", sorted(_METADATA))
def test_every_route_gives_an_sdists_document_id(tmp_path: Path, case: str) -> None:
    """``project_document_id()`` and an enrichment fragment's base document
    are the SBOM's own, for an sdist that states no name too."""
    sdist = _sdist(tmp_path, case)
    expected = _doc_id(generate_project_sbom(sdist))
    assert {
        "project": _cli_doc_id("project", sdist),
        "generate": _cli_doc_id("generate", sdist),
        "document-id": project_document_id(sdist),
        "enrich": enrich_base_namespace(sdist, tmp_path / "model"),
        "cli-enrich": _cli_enrich_namespace(sdist),
    } == dict.fromkeys(
        ("project", "generate", "document-id", "enrich", "cli-enrich"), expected
    )
    # Not vacuous: the file name seeds the id of a nameless sdist only.
    renamed = _sdist(tmp_path / "other", case, stem="bbb")
    assert (project_document_id(renamed) == expected) is (case == "named")
    assert project_document_id(renamed) == _doc_id(generate_project_sbom(renamed))


@pytest.mark.parametrize("case", sorted(_METADATA))
def test_every_route_gives_a_wheels_document_id(tmp_path: Path, case: str) -> None:
    wheel = _wheel(tmp_path, case)
    expected = _doc_id(generate_wheel_sbom(wheel))
    assert _cli_doc_id("wheel", wheel) == expected
    assert _cli_doc_id("generate", wheel) == expected
    assert _doc_id(embed_wheel_sbom(_wheel(tmp_path / "e", case))[2]) == expected
    renamed = _doc_id(generate_wheel_sbom(_wheel(tmp_path / "o", case, stem="bbb")))
    assert (renamed == expected) is (case == "named")


def _hide_listing(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    """A directory lists no *name*, as a case-insensitive file system lists
    a file under one spelling only."""
    real = os.listdir
    monkeypatch.setattr(
        file_identity, "_listdir", lambda d: [n for n in real(d) if n != name]
    )


@pytest.mark.parametrize(
    ("build", "document_id"),
    [
        (_sdist, lambda path: _doc_id(generate_project_sbom(path))),
        (_sdist, project_document_id),
        (_wheel, lambda path: _doc_id(generate_wheel_sbom(path))),
    ],
    ids=["sdist", "sdist-document-id", "wheel"],
)
def test_seed_is_the_name_as_the_directory_lists_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    build: Callable[[Path, str], Path],
    document_id: Callable[[Path], str],
) -> None:
    """A nameless archive typed ``AAA-...`` for the listed ``aaa-...`` seeds
    the id of ``aaa-...``: by the file system on a case-insensitive one; on a
    case-sensitive one, through a hard link the listing hides. Listed as
    spelt (a link, a copy), it seeds its own."""
    listed = build(tmp_path, "no-name")
    typed = listed.with_name("AAA" + listed.name[3:])
    try:
        os.link(listed, typed)
        linked = True
    except FileExistsError:  # case-insensitive: already the same name
        linked = False
    except OSError:
        pytest.skip("hard links unavailable on this file system")
    expected = document_id(listed)
    if linked:
        assert document_id(typed) != expected
    _hide_listing(monkeypatch, typed.name)
    assert document_id(typed) == expected
    assert document_id(Path(typed.name)) == expected  # relative, from here


def test_on_disk_name_never_raises(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_bytes(b"")
    assert file_identity.on_disk_name(str(tmp_path), "a.txt") == "a.txt"
    assert file_identity.on_disk_name(str(tmp_path), "missing") == "missing"
    assert file_identity.on_disk_name(str(tmp_path / "none"), "a.txt") == "a.txt"
    assert file_identity.on_disk_name("nul\0dir", "a.txt") == "a.txt"


def _given_sbom(wheel: Path, name: str) -> Path:
    """An SBOM of *wheel* whose subject is named *name*, as a user gives one."""
    sbom = json.loads(generate_wheel_sbom(wheel))
    (package,) = [e for e in sbom["@graph"] if e["type"] == "software_Package"]
    package["name"] = name
    given = wheel.parent / f"{name}.spdx3.json"
    given.write_text(json.dumps(sbom), encoding="utf-8")
    return given


def _embed_cli(wheel: Path, sbom: Path) -> bool:
    return _loom("embed-wheel", str(wheel), "--sbom", str(sbom), "--verify") == 0


def _embed_library(wheel: Path, sbom: Path) -> bool:
    embed_wheel_sbom(wheel, sbom_path=sbom)
    return True


@pytest.mark.parametrize("embed", [_embed_cli, _embed_library], ids=["cli", "library"])
def test_legacy_unknown_is_no_name_to_embed_and_verify_alike(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    embed: Callable[[Path, Path], bool],
) -> None:
    """One wheel that states ``Name: UNKNOWN``, one SBOM of another name:
    ``embed-wheel`` (before the write, and its ``--verify``) and
    ``verify-wheel`` each skip the name check, saying the placeholder, and
    none calls it a mismatch or says METADATA states none."""
    wheel = _wheel(tmp_path, "legacy")
    sbom = _given_sbom(wheel, "foo")
    caplog.set_level(logging.WARNING, logger="pitloom")
    assert embed(wheel, sbom)
    embed_lines = [r.getMessage() for r in caplog.records]
    caplog.clear()
    assert _loom("verify-wheel", str(wheel), "--fail-on-mismatch") == 0
    verify_lines = [r.getMessage() for r in caplog.records]
    said = f"ARCHIVE='{wheel.name}': {_PLACEHOLDER} UNKNOWN"
    for lines in (embed_lines, verify_lines):
        assert {line for line in lines if "cross-checked" in line} == {said}
        assert not [
            line for line in lines if "differs" in line or "states none" in line
        ]
    # Once per check made: before the write, and --verify after it.
    assert embed_lines.count(said) == (2 if embed is _embed_cli else 1)
    with zipfile.ZipFile(wheel) as zf:  # named by the .dist-info, not UNKNOWN
        assert "aaa-1.0.dist-info/sboms/aaa-1.0.spdx3.json" in zf.namelist()


@pytest.mark.parametrize("identity", [None, ("UNKNOWN", "1.0"), (None, "1.0")])
def test_legacy_unknown_names_no_default_sbom_file(
    tmp_path: Path, identity: tuple[str | None, str | None] | None
) -> None:
    """The default file name is the ``.dist-info``'s, whether the embed reads
    ``METADATA`` itself or is handed what a caller read from it."""
    wheel = _wheel(tmp_path, "legacy")
    _, arcname, _, _ = embed_sbom_in_wheel(
        wheel, generate_wheel_sbom(wheel), identity=identity
    )
    assert arcname == "aaa-1.0.dist-info/sboms/aaa-1.0.spdx3.json"


@pytest.mark.parametrize(
    ("wheel", "sbom", "mismatches", "gaps"),
    [
        (("UNKNOWN", "1.0"), ("foo", "1.0"), 0, [_GAP("wheel-name-placeholder")]),
        ((" UNKNOWN ", "1.0"), ("unknown", "2.0"), 1, [_GAP("wheel-name-placeholder")]),
        (
            ("UNKNOWN", None),
            (None, "1.0"),
            0,
            [
                _GAP("wheel-name-placeholder"),
                _GAP("wheel-part-missing", part="version"),
            ],
        ),
        ((None, None), ("foo", "1.0"), 0, [_GAP("no-wheel-identity")]),
        (("  ", "1.0"), ("foo", "1.0"), 0, [_GAP("wheel-part-missing", part="name")]),
        (("unknown", "1.0"), ("foo", "1.0"), 1, []),  # a real name, lower case
        ((" foo ", "1.0"), ("Foo", "1.0"), 0, []),
    ],
    ids=["legacy", "version-differs", "no-version", "neither", "blank", "real", "same"],
)
def test_name_rule_of_the_cross_check(
    wheel: tuple[str | None, str | None],
    sbom: tuple[str | None, str | None],
    mismatches: int,
    gaps: list[wheel_sboms.CrossCheckGap],
) -> None:
    found, skipped = _sbom_format.compare_name_version(*wheel, *sbom)
    assert (len(found), skipped) == (mismatches, gaps)
    assert all(gap.line_values() for gap in skipped)  # each has its line
