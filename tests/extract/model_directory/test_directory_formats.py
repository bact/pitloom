# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The directory formats' recogniser, a pure function of a directory's name
and its marker's bytes: each format recognised, and each near miss not (a
bundle with no manifest, a manifest of the wrong shape or over the cap, a
container marker that is no file), and the entry of a recognised
directory: the directory as the source of one outcome, and no fact of a
file in it.

See also: test_model_directory_surfaces.py (the surfaces) and
test_model_directory_walk.py (the files of a directory).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.model_format_recognition import BY_MARKER, FormatRecognition
from pitloom.extract._model_directory import read_directory_candidate
from pitloom.extract._model_directory_disk import (
    ROOT_DIRECTORY_NAME,
    child_directories,
    listed_names,
    local_directory_candidate,
    model_directory_name,
    recognise_on_disk,
)
from pitloom.extract.ai_model.directory_formats import (
    MAX_MARKER_BYTES,
    Marker,
    MarkerOverCap,
    container_part,
    recognise_directory,
)
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import (
    DIRECTORY_FORMATS,
    UNREAD_DIRECTORY_FORMATS,
    copy_directory_fixture,
    directory_fixture,
    found_format,
    marked,
)
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform

_F = AiModelFormat
_MANIFEST = {
    "fileFormatVersion": "1.0.0",
    "itemInfoEntries": {"a": {"path": "com.apple.CoreML/model.mlmodel"}},
    "rootModelIdentifier": "a",
}
_COMPILED = [{"metadataOutputVersion": "3.0", "specificationVersion": 7}]
_ORBAX = {"item_handlers": "x", "metrics": {}}


def _reads(files: dict[str, bytes]) -> Callable[[Marker], bytes | None]:
    """A marker reader over *files* (name: bytes), as a directory holds them."""

    def read(marker: Marker) -> bytes | None:
        data = files.get(marker.name)
        return None if data is None else data[: marker.limit]

    return read


def _json(value: object) -> bytes:
    return json.dumps(value).encode()


@pytest.mark.parametrize(
    ("name", "files", "expected"),
    [
        ("m.mlpackage", {"Manifest.json": _json(_MANIFEST)}, _F.COREML_PACKAGE),
        ("M.MLPACKAGE", {"Manifest.json": _json(_MANIFEST)}, _F.COREML_PACKAGE),
        ("m.mlmodelc", {"metadata.json": _json(_COMPILED)}, _F.COREML_COMPILED),
        ("1", {"saved_model.pb": b"\x08\x01\x12\x00"}, _F.TF_SAVEDMODEL),
        (
            "1",
            {"saved_model.pbtxt": b"# made\n  saved_model_schema_version: 1\n"},
            _F.TF_SAVEDMODEL,
        ),
        ("1", {"saved_model.pbtxt": b"meta_graphs {\n}\n"}, _F.TF_SAVEDMODEL),
        ("0", {"_CHECKPOINT_METADATA": _json(_ORBAX)}, _F.ORBAX),
        # A UTF-8 BOM is allowed: json.loads(bytes) strips it.
        (
            "m.mlpackage",
            {"Manifest.json": b"\xef\xbb\xbf" + _json(_MANIFEST)},
            _F.COREML_PACKAGE,
        ),
    ],
    ids=[
        "mlpackage",
        "suffix-case",
        "mlmodelc",
        "pb",
        "pbtxt",
        "pbtxt-graphs",
        "orbax",
        "bom",
    ],
)
def test_each_format_is_recognised(
    name: str, files: dict[str, bytes], expected: AiModelFormat
) -> None:
    (marker,) = files
    assert recognise_directory(name, _reads(files)) == FormatRecognition(
        expected, BY_MARKER, marker=marker
    )


@pytest.mark.parametrize(
    ("name", "files"),
    [
        ("m.mlpackage", {}),  # no manifest
        ("m.mlpackage", {"Manifest.json": _json([_MANIFEST])}),  # a list
        ("m.mlpackage", {"Manifest.json": b"{not json"}),
        ("m.mlpackage", {"Manifest.json": b"\xff\xfe"}),  # not UTF-8
        (
            "m.mlpackage",
            {"Manifest.json": _json({**_MANIFEST, "itemInfoEntries": []})},
        ),
        (
            "m.mlpackage",
            {"Manifest.json": _json({**_MANIFEST, "fileFormatVersion": 1})},
        ),
        (
            "m.mlpackage",
            {"Manifest.json": _json({**_MANIFEST, "rootModelIdentifier": None})},
        ),
        # A bundle is asked its own marker only.
        ("m.mlpackage", {"saved_model.pb": b"\x08\x01\x12\x00"}),
        ("m.mlmodelc", {"metadata.json": _json(_COMPILED[0])}),  # not a list
        ("m.mlmodelc", {"metadata.json": b"[]"}),
        ("m.mlmodelc", {"metadata.json": _json([{"metadataOutputVersion": 3}])}),
        ("m.mlmodelc", {"Manifest.json": _json(_MANIFEST)}),
        ("1", {"saved_model.pb": b"\x08\x02\x12\x00"}),  # schema version 2
        ("1", {"saved_model.pb": b"\x08\x01"}),
        ("1", {"saved_model.pbtxt": b"version: 1\n"}),
        ("0", {"_CHECKPOINT_METADATA": _json({"metrics": {}})}),
        ("0", {"_CHECKPOINT_METADATA": _json(["item_handlers"])}),
        ("0", {"Manifest.json": _json(_MANIFEST)}),  # not a bundle name
    ],
    ids=[
        "no-manifest",
        "manifest-list",
        "manifest-not-json",
        "manifest-not-utf8",
        "entries-list",
        "version-int",
        "root-none",
        "bundle-container-marker",
        "metadata-dict",
        "metadata-empty",
        "metadata-version-int",
        "mlmodelc-manifest",
        "pb-version-2",
        "pb-short",
        "pbtxt-other",
        "orbax-no-handlers",
        "orbax-list",
        "plain-manifest",
    ],
)
def test_a_near_miss_is_no_model(name: str, files: dict[str, bytes]) -> None:
    assert recognise_directory(name, _reads(files)) is None


def test_a_marker_over_the_cap_is_refused_not_read_on() -> None:
    big = _json({**_MANIFEST, "pad": "x" * MAX_MARKER_BYTES})
    with pytest.raises(MarkerOverCap) as caught:
        recognise_directory("m.mlpackage", _reads({"Manifest.json": big}))
    assert caught.value.marker.name == "Manifest.json"
    # At the cap it is read: the bound is on bytes, not on the JSON.
    exact = _json(_MANIFEST).ljust(MAX_MARKER_BYTES)
    assert len(exact) == MAX_MARKER_BYTES
    found = recognise_directory("m.mlpackage", _reads({"Manifest.json": exact}))
    assert found_format(found) == _F.COREML_PACKAGE


def test_on_disk_an_over_cap_manifest_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    bundle = tmp_path / "m.mlpackage"
    bundle.mkdir()
    (bundle / "Manifest.json").write_bytes(b" " * (MAX_MARKER_BYTES + 1))
    for _ in range(2):
        assert recognise_on_disk(bundle, "m.mlpackage") is None
    warned = [r for r in caplog.records if getattr(r, CODE_ATTR, None) == "over-cap"]
    assert len(warned) == 1
    assert "m.mlpackage/Manifest.json" in warned[0].getMessage()


@pytest.mark.parametrize("fmt", DIRECTORY_FORMATS, ids=str)
def test_each_fixture_is_recognised_on_disk(fmt: AiModelFormat) -> None:
    assert found_format(recognise_on_disk(directory_fixture(fmt), "x")) == fmt


def test_a_marker_that_is_a_directory_is_no_marker(tmp_path: Path) -> None:
    folder = tmp_path / "1"
    (folder / "saved_model.pb").mkdir(parents=True)
    assert recognise_on_disk(folder, "1") is None
    (folder / "saved_model.pb").rmdir()
    (folder / "saved_model.pb").write_bytes(b"\x08\x01\x12\x00")
    assert found_format(recognise_on_disk(folder, "1")) == _F.TF_SAVEDMODEL


def test_a_marker_must_be_spelt_exactly(tmp_path: Path) -> None:
    """``manifest.json`` on a file system that ignores case is no
    ``Manifest.json``: every system answers alike."""
    bundle = tmp_path / "m.mlpackage"
    bundle.mkdir()
    (bundle / "manifest.json").write_bytes(_json(_MANIFEST))
    assert recognise_on_disk(bundle, "m.mlpackage") is None


def test_a_file_is_no_model_directory(tmp_path: Path) -> None:
    path = tmp_path / "m.mlpackage"
    path.write_bytes(_json(_MANIFEST))
    assert recognise_on_disk(path, "m.mlpackage") is None


@pytest.mark.parametrize("fmt", UNREAD_DIRECTORY_FORMATS, ids=str)
def test_the_entry_names_the_directory_as_the_source_and_takes_no_fact(
    fmt: AiModelFormat,
) -> None:
    """A format with no reader: one outcome, the directory as the source of
    its own content; what a file in it states (a compiled Core ML model's
    ``metadata.json`` names a specification version and a tool) is not the
    entry's, and nothing has a claim."""
    path = directory_fixture(fmt)
    entry = read_directory_candidate(
        local_directory_candidate(path, path.name, marked(fmt))
    )
    info = entry.format_info
    assert (info.model_format, info.file_name) == (fmt, path.name)
    assert [
        (o.source.label, o.source.kind, o.source.location, o.outcome, o.reason)
        for o in entry.source_outcome
    ] == [(path.name, "artifact-content", None, "failed", "no-reader")]
    stated = (info.format_version, info.writing_tool, info.writing_tool_version)
    assert stated == (None, None, None)
    assert not entry.provenance
    assert entry.parameter_count is None and not entry.raw_metadata
    assert entry.member_files  # its files are listed: not vacuous
    assert {f.role for f in entry.member_files} == {"directory"}


def test_an_unlistable_folder_lists_no_names(tmp_path: Path) -> None:
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "Manifest.json").write_bytes(b"")
    assert listed_names(tmp_path / "d") == frozenset({"Manifest.json"})
    assert listed_names(tmp_path / "missing") == frozenset()
    assert listed_names(tmp_path / "d" / "Manifest.json") == frozenset()  # a file


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
def test_a_linked_directory_is_recognised_except_in_a_git_urls_clone(
    tmp_path: Path,
) -> None:
    """The link's target is inside the clone, so only the rule for a link
    refuses it: the directory it leads to is recognised there by its own
    name."""
    real = copy_directory_fixture(_F.COREML_PACKAGE, tmp_path)
    link = tmp_path / "link.mlpackage"
    link.symlink_to(real, target_is_directory=True)
    assert found_format(recognise_on_disk(link, "link.mlpackage")) == _F.COREML_PACKAGE
    with reading_remote_clone(str(tmp_path)):
        assert found_format(recognise_on_disk(real, real.name)) == _F.COREML_PACKAGE
        assert recognise_on_disk(link, "link.mlpackage") is None


_URL = "https://git.example/org/"


@pytest.mark.parametrize(
    ("root_is_path", "url", "expected"),
    [
        (True, f"{_URL}repo.git", "repo"),
        (True, f"{_URL}repo/", "repo"),
        (False, f"{_URL}repo.git", "d"),
        (True, None, ROOT_DIRECTORY_NAME),
        (True, f"{_URL}.git", ROOT_DIRECTORY_NAME),
        (True, f"{_URL}repo/.git", ROOT_DIRECTORY_NAME),
        (True, f"{_URL}..", ROOT_DIRECTORY_NAME),
        (True, f"{_URL}...git", ROOT_DIRECTORY_NAME),
        (True, f"{_URL}.", ROOT_DIRECTORY_NAME),
        (True, f"{_URL}.git.git", ROOT_DIRECTORY_NAME),
        (True, "https://git.example/", ROOT_DIRECTORY_NAME),
        (True, "https://git.example", ROOT_DIRECTORY_NAME),
    ],
    ids=[
        "clone-root",
        "slash-at-end",
        "root-unknown",
        "no-url",
        "dot-git",
        "repo-dot-git",
        "parent",
        "parent-git",
        "dot",
        "git-git",
        "no-path",
        "host-only",
    ],
)
def test_a_known_clone_root_takes_the_repositorys_name_or_one_fixed_name(
    tmp_path: Path, root_is_path: bool, url: str | None, expected: str
) -> None:
    """Never the clone's own name, which is temporary: a URL that names no
    repository gives the fixed name, in the name and the outcome's source."""
    path = tmp_path / "pitloom-git-abc"
    shutil.copytree(directory_fixture(_F.TF_SAVEDMODEL), path)
    if not root_is_path:
        expected = path.name  # the directory is not known to be the root
    with reading_remote_clone(str(path) if root_is_path else None, url=url):
        assert model_directory_name(path) == expected
        candidate = local_directory_candidate(path, "x", marked(_F.TF_SAVEDMODEL))
    assert candidate.distribution_path == expected
    if root_is_path:
        assert candidate.source_label == expected


def test_a_clone_root_that_is_a_bundle_is_asked_by_its_repositorys_name(
    tmp_path: Path,
) -> None:
    """``.../x.mlpackage.git``: the suffix is the repository's, since the
    clone's temporary name has none."""
    path = tmp_path / "pitloom-git-abc"
    shutil.copytree(directory_fixture(_F.COREML_PACKAGE), path)
    assert recognise_on_disk(path, "x") is None
    with reading_remote_clone(str(path), url=f"{_URL}x.mlpackage.git"):
        assert found_format(recognise_on_disk(path, "x")) == _F.COREML_PACKAGE
    with reading_remote_clone(str(path), url=f"{_URL}plain.git"):
        assert recognise_on_disk(path, "x") is None


def _bundles(folder: Path, names: list[str]) -> Path:
    for name in names:
        (folder / name).mkdir(parents=True)
    return folder


def test_a_bundle_with_no_marker_is_no_candidate(tmp_path: Path) -> None:
    folder = _bundles(tmp_path / "f", ["empty.mlpackage", "plain"])
    good = folder / "good.mlpackage"
    good.mkdir()
    (good / "Manifest.json").write_bytes(json.dumps(_MANIFEST).encode())
    found = child_directories(folder, lambda name: f"f/{name}", 5, "f")
    assert [c.physical_path for c in found] == ["f/good.mlpackage"]
    assert [c.model_format for c in found] == [_F.COREML_PACKAGE]


@pytest.mark.parametrize("where", [None, "f"], ids=["quiet", "said"])
def test_over_the_limit_no_subdirectory_is_looked_into(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, where: str | None
) -> None:
    folder = _bundles(tmp_path / "f", ["a.mlpackage", "b.mlpackage", "c.mlpackage"])
    for bundle in folder.iterdir():
        (bundle / "Manifest.json").write_bytes(json.dumps(_MANIFEST).encode())
    assert len(child_directories(folder, str, 3, where)) == 3  # at the limit
    caplog.clear()
    assert not child_directories(folder, str, 2, where)
    codes = [getattr(r, CODE_ATTR, None) for r in caplog.records]
    assert codes == ([] if where is None else ["over-cap"])
    if where is not None:
        assert "DIR=f:" in caplog.records[0].getMessage()


@pytest.mark.parametrize(
    ("fmt", "rel", "item", "expected"),
    [
        (_F.TF_SAVEDMODEL, "saved_model.pb", False, True),
        (_F.TF_SAVEDMODEL, "variables/v.index", False, True),
        (_F.TF_SAVEDMODEL, "README.md", False, False),
        (_F.TF_SAVEDMODEL, "other/v.index", False, False),
        (_F.ORBAX, "_CHECKPOINT_METADATA", False, True),
        (_F.ORBAX, "manifest.ocdbt", False, True),
        (_F.ORBAX, "d/0a1b", False, True),
        (_F.ORBAX, "ocdbt.process_3/x", False, True),
        (_F.ORBAX, "ocdbt.process_x/x", False, False),
        (_F.ORBAX, "state/array", True, True),
        (_F.ORBAX, "state/array", False, False),
        (_F.ORBAX, "README.md", False, False),
        (_F.ORBAX, "saved_model.pb", False, False),
        (_F.COREML_PACKAGE, "Manifest.json", True, False),
    ],
    ids=[
        "saved-marker",
        "saved-variables",
        "saved-readme",
        "saved-other-dir",
        "orbax-checkpoint",
        "orbax-manifest",
        "orbax-d",
        "orbax-process",
        "orbax-process-not-digits",
        "orbax-item",
        "orbax-not-item",
        "orbax-readme",
        "orbax-other-marker",
        "not-a-container",
    ],
)
def test_a_file_is_part_of_a_container_by_a_fixed_list_of_names(
    fmt: AiModelFormat, rel: str, item: bool, expected: bool
) -> None:
    asked: list[str] = []

    def listed(path: str) -> bool:
        asked.append(path)
        return item

    assert container_part(fmt, rel, listed) is expected
    if rel == "state/array":
        assert asked == ["state/_METADATA"]  # an item directory holds a _METADATA
