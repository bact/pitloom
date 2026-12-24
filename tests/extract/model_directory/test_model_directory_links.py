# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A symbolic link in a model folder is followed only where its file is
inside the folder, or in the ``blobs`` of the Hugging Face hub cache the
folder is a snapshot of. A link out of it is listed with no digest and why,
said once (``file-unreadable/outside-model``), on every route: a model
directory on disk, a project's own file list (a link to a directory out of
it is one record, not its files), a file beside a model file. A project's
own file element keeps what its build ships; the model claims no file
through a link out.

See also: test_model_directory_walk.py (the walk of a directory on disk).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import os
from pathlib import Path, PurePath

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.model_member import LINK_OUT_OF_FOLDER
from pitloom.core.project import ProjectFile
from pitloom.extract import _beside
from pitloom.extract._beside import hub_cache_blobs, link_leaves
from pitloom.extract._model_directory_walk import ListedFile, confined, link_out
from pitloom.extract.model_target import read_model_file
from pitloom.extract.scanner_project import scan_project_for_ai_models
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import (
    copy_directory_fixture,
    write_model_project,
)
from tests._symlink import CAN_SYMLINK

pytestmark = [
    pytest.mark.platform,
    pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege"),
]

_F = AiModelFormat
_OUT = "file-unreadable/outside-model"


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [getattr(r, CODE_ATTR, "") for r in caplog.records]


def _secret(tmp_path: Path) -> Path:
    secret = tmp_path / "elsewhere" / "secret"
    secret.parent.mkdir()
    secret.write_bytes(b"not the model's")
    (secret.parent / "a.txt").write_bytes(b"a file of a directory out of it")
    return secret


def test_a_link_out_of_a_named_directory_is_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    secret = _secret(tmp_path)
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, tmp_path / "m")
    (bundle / "outlink").symlink_to(secret)
    (bundle / "inlink").symlink_to(bundle / "Manifest.json")
    out = tmp_path / "out.json"
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        generate_model_sbom(bundle, output_path=out)
    assert _codes(caplog) == [_OUT]
    [said] = caplog.messages
    assert said.endswith(
        "tiny.mlpackage/outlink: a link out of the model's directory; not read"
    )
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    files = {e["name"]: e for e in graph if e.get("type") == "software_File"}
    outlink = files["tiny.mlpackage/outlink"]
    assert "verifiedUsing" not in outlink  # no digest of /etc/hostname
    assert outlink["comment"] == f"Not measured: {LINK_OUT_OF_FOLDER}"
    assert "verifiedUsing" in files["tiny.mlpackage/inlink"]


def test_a_project_drops_what_lies_through_a_link_out_of_a_model(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The project's file list holds the files under a link to a directory
    out of the model and the file a link out leads to; the model has one
    record of each link, neither hashed, said once each."""
    secret = _secret(tmp_path)
    project = write_model_project(tmp_path / "p", [])
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, project / "demo")
    (bundle / "outlink").symlink_to(secret)
    (bundle / "linkdir").symlink_to(secret.parent, target_is_directory=True)
    names = sorted(
        p.relative_to(project).as_posix() for p in bundle.rglob("*") if p.is_file()
    )
    names.append("demo/tiny.mlpackage/linkdir/a.txt")  # a build follows it
    files = [ProjectFile(n, n) for n in names]
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        [model] = scan_project_for_ai_models(
            project, files, scan_usage=False, usage_hint=lambda: False
        )
    assert _codes(caplog) == [_OUT, _OUT]
    members = {m.name: m for m in model.member_files}
    assert "tiny.mlpackage/linkdir/a.txt" not in members
    for link in ("tiny.mlpackage/linkdir", "tiny.mlpackage/outlink"):
        assert members[link].unmeasured == LINK_OUT_OF_FOLDER
        assert members[link].sha256 is None
    assert members["tiny.mlpackage/Manifest.json"].unmeasured is None


def test_a_projects_sbom_claims_no_file_through_a_link_out(tmp_path: Path) -> None:
    """The project's own element of the link stays (its build ships the
    content); the model does not contain it."""
    secret = _secret(tmp_path)
    project = write_model_project(tmp_path / "p", [])
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, project / "demo")
    (bundle / "outlink").symlink_to(secret)
    out = tmp_path / "out.json"
    generate_project_sbom(project, output_path=out, offline=True)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    [package] = [e for e in graph if e.get("type") == "ai_AIPackage"]
    names = {e["spdxId"]: e["name"] for e in graph if e.get("type") == "software_File"}
    contained = {
        names[i]
        for e in graph
        if e.get("type") == "Relationship" and e.get("from") == package["spdxId"]
        for i in e["to"]
        if i in names
    }
    assert "demo/tiny.mlpackage/outlink" in names.values()
    assert "demo/tiny.mlpackage/outlink" not in contained
    assert "demo/tiny.mlpackage/Manifest.json" in contained


def test_a_link_into_the_hub_caches_blobs_is_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A snapshot's files are links into the repository's ``blobs``: each
    read; a link out of the cache is not."""
    repo = tmp_path / "models--org--name"
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, repo / "snapshots" / "abc")
    (repo / "blobs").mkdir()
    specification = "Data/com.apple.CoreML/model.mlmodel"
    for name, digest in (("Manifest.json", "36a1"), (specification, "72b8")):
        (bundle / name).replace(repo / "blobs" / digest)
        (bundle / name).symlink_to(repo / "blobs" / digest)
    (bundle / "outlink").symlink_to(_secret(tmp_path))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        model = read_model_file(bundle, shown="tiny.mlpackage")
    assert model.format_info.model_format is _F.COREML_PACKAGE
    assert model.version == "1.0.0"  # its specification's
    members = {m.name: m for m in model.member_files}
    assert members["tiny.mlpackage/Manifest.json"].sha256 is not None
    assert members["tiny.mlpackage/outlink"].unmeasured == LINK_OUT_OF_FOLDER
    assert _codes(caplog) == [_OUT]


@pytest.mark.parametrize(
    ("folder", "blobs"),
    [
        ("c/models--o--m/snapshots/r", "c/models--o--m/blobs"),
        ("c/datasets--o--d/snapshots/r/sub", "c/datasets--o--d/blobs"),
        ("c/spaces--o--s/snapshots", "c/spaces--o--s/blobs"),
        ("c/models--o--m/blobs", None),
        ("c/o--m/snapshots/r", None),  # not a repository the cache names
        ("snapshots", None),
    ],
)
def test_hub_cache_blobs(tmp_path: Path, folder: str, blobs: str | None) -> None:
    found = hub_cache_blobs(tmp_path / folder)
    real = None if blobs is None else PurePath(os.path.realpath(tmp_path / blobs))
    assert found == real


@pytest.mark.parametrize("error", [OSError, ValueError])
def test_a_link_that_cannot_be_resolved_leaves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: type[Exception]
) -> None:
    (tmp_path / "f").write_bytes(b"")
    (tmp_path / "link").symlink_to(tmp_path / "f")
    assert not link_leaves(tmp_path / "link", tmp_path)
    assert not link_leaves(tmp_path / "f", tmp_path)  # no link: never

    def unresolvable(path: str) -> PurePath:
        raise error(path)

    monkeypatch.setattr(_beside, "PurePath", unresolvable)
    assert link_leaves(tmp_path / "link", tmp_path)


def test_confined_keeps_a_link_into_the_hub_caches_blobs(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A project's list of a snapshot's directory: a link into ``blobs``
    is kept as listed; the files under a link to a directory out of it are
    one record of the link, said once."""
    repo = tmp_path / "models--o--m"
    (repo / "blobs").mkdir(parents=True)
    (repo / "blobs" / "36a1").write_bytes(b"w")
    directory = repo / "snapshots" / "r" / "d"
    directory.mkdir(parents=True)
    (directory / "w").symlink_to(repo / "blobs" / "36a1")
    secret = _secret(tmp_path)
    (directory / "out").symlink_to(secret.parent, target_is_directory=True)
    listed = [
        ListedFile("out/a.txt", "1" * 64, "2" * 128),
        ListedFile("out/secret", "3" * 64, "4" * 128),
        ListedFile("w", "5" * 64, "6" * 128),
    ]
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        kept = confined(directory, "d", listed)
    assert kept == [ListedFile("out", unmeasured=LINK_OUT_OF_FOLDER), listed[2]]
    assert caplog.messages == [
        "FILE=d/out: a link out of the model's directory; not read"
    ]


def test_a_quiet_link_out_is_listed_and_not_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "m").mkdir()
    (tmp_path / "m" / "x").symlink_to(_secret(tmp_path))
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        out = link_out(tmp_path / "m" / "x", "x", "m/x", quiet=True)
    assert out == ListedFile("x", unmeasured=LINK_OUT_OF_FOLDER)
    assert not caplog.records
