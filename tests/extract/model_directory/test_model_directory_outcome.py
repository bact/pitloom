# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcome of a model directory: the directory is the source,
as its own content, ``failed`` with the reason ``no-reader`` (one of a
format with a reader in a wheel only), named by its
own name on disk and by its path inside what holds it (a wheel, a Git
URL's repository); its member files are listed and give it no claim.

See also: test_model_directory_surfaces.py (what each surface lists) and
tests/extract/ai_model/test_unread_formats.py (the pairing of the outcome
and the reason).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
import shutil
import sys
import unicodedata
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    generate_git_sbom,
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract._model_directory import read_directory_candidate
from pitloom.extract._model_directory_disk import local_directory_candidate
from pitloom.extract.remote import git_url
from tests._git_http_server import git
from tests._model_fixtures import (
    DIRECTORY_FORMATS,
    UNREAD_DIRECTORY_FORMATS,
    copy_directory_fixture,
    directory_fixture,
    marked,
    write_model_project,
)
from tests._path_leak import assert_no_path
from tests._wheel_models import write_model_wheel

pytestmark = pytest.mark.platform

_F = AiModelFormat
_TAIL = " | Outcome: failed | Reason: no-reader | Reason-Class: unable"


def _model(text: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """The one model of the SBOM *text* and its structured provenance."""
    graph = json.loads(text)["@graph"]
    [package] = [e for e in graph if e.get("type") == "ai_AIPackage"]
    [statement] = [
        e["statement"]
        for e in graph
        if e.get("type") == "Annotation"
        and e.get("subject") == package["spdxId"]
        and '"kind":"fields"' in e["statement"]
    ]
    loaded: dict[str, Any] = json.loads(statement)
    return package, loaded


def _wheel(tmp_path: Path, fmt: AiModelFormat) -> Path:
    staged = copy_directory_fixture(fmt, tmp_path / "staged")
    members = {
        f"demo/sub/{p.relative_to(staged.parent).as_posix()}": p.read_bytes()
        for p in sorted(staged.rglob("*"))
        if p.is_file()
    }
    return write_model_wheel(tmp_path / "dist", members)


#: The marker file each directory format's fixture is told by.
_MARKERS = {
    AiModelFormat.COREML_COMPILED: "metadata.json",
    AiModelFormat.COREML_PACKAGE: "Manifest.json",
    AiModelFormat.ORBAX: "_CHECKPOINT_METADATA",
    AiModelFormat.TF_SAVEDMODEL: "saved_model.pb",
}


@pytest.mark.parametrize(
    ("surface", "fmt"),
    [("cli-dir", fmt) for fmt in UNREAD_DIRECTORY_FORMATS]
    + [("project", fmt) for fmt in UNREAD_DIRECTORY_FORMATS]
    + [("wheel", fmt) for fmt in DIRECTORY_FORMATS],
)
def test_the_directory_is_the_source_of_its_one_outcome(
    tmp_path: Path, surface: str, fmt: AiModelFormat
) -> None:
    name = directory_fixture(fmt).name
    if surface == "wheel":
        text = generate_wheel_sbom(_wheel(tmp_path, fmt))
        source = f"Source: demo/sub/{name} | Kind: artifact-content | Container: wheel"
    elif surface == "project":
        project = write_model_project(tmp_path / "proj", [])
        copy_directory_fixture(fmt, project / "demo" / "sub")
        text = generate_project_sbom(project, offline=True)
        source = f"Source: {name} | Kind: artifact-content"
    else:
        text = generate_model_sbom(copy_directory_fixture(fmt, tmp_path / "d"))
        source = f"Source: {name} | Kind: artifact-content"
    package, provenance = _model(text)
    assert provenance["source_outcome"] == [source + _TAIL]
    assert f"Source outcome/1: {source}{_TAIL}" in package["comment"]
    # its files are a listing: no fact from one of them; its format is told
    # by its marker, the one location named
    assert set(provenance["field"]) == {"model_format", "name"}
    assert provenance["field"]["model_format"]["location"] == _MARKERS[fmt]
    assert package["comment"].count("Location:") == 1
    assert_no_path(tmp_path, text)


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
@pytest.mark.skipif(sys.platform == "win32", reason="file:// URLs of POSIX paths")
def test_a_git_urls_root_is_named_by_its_repository_in_its_repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(git_url, "ALLOWED_SCHEMES", frozenset({"file"}))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)
    root = tmp_path / "gitrepo"
    shutil.copytree(directory_fixture(_F.TF_SAVEDMODEL), root)
    git(root, "init", "-q")
    git(root, "checkout", "-q", "-b", "main")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "one")
    url = f"file://{root}"
    package, provenance = _model(generate_git_sbom(url, sbom_kind="model"))
    assert package["name"] == "gitrepo"
    assert provenance["source_outcome"] == [
        f"Source: gitrepo | Kind: artifact-content | Container: {url}{_TAIL}"
    ]


def test_a_directory_on_disk_is_named_in_nfc_with_its_listed_name(
    tmp_path: Path,
) -> None:
    """A name the file system lists decomposed: the label is NFC, and
    ``Listed`` says how the directory is spelt on disk."""
    listed = unicodedata.normalize("NFD", "mod\u00e8le.mlmodelc")
    path = tmp_path / listed
    shutil.copytree(directory_fixture(_F.COREML_COMPILED), path)
    if listed not in os.listdir(tmp_path):
        pytest.skip("the file system does not keep a decomposed name")
    entry = read_directory_candidate(
        local_directory_candidate(path, listed, marked(_F.COREML_COMPILED))
    )
    [outcome] = entry.source_outcome
    assert outcome.source.label == unicodedata.normalize("NFC", listed)
    assert outcome.source.listed == listed
    assert (outcome.outcome, outcome.reason) == ("failed", "no-reader")
