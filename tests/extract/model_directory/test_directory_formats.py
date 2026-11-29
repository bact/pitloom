# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The directory formats' recogniser, a pure function of a directory's name
and its marker's bytes: each format recognised, and each near miss not (a
bundle with no manifest, a manifest of the wrong shape or over the cap, a
container marker that is no file), and what a compiled Core ML model's
``metadata.json`` is safe to record.

See also: test_model_directory_surfaces.py (the surfaces) and
test_model_directory_walk.py (the files of a directory).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.provenance import parse_provenance_value
from pitloom.extract._model_directory_disk import recognise_on_disk
from pitloom.extract.ai_model.directory_formats import (
    MAX_MARKER_BYTES,
    Marker,
    MarkerOverCap,
    compiled_metadata_facts,
    directory_entry,
    recognise_directory,
)
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import DIRECTORY_FORMATS, directory_fixture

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
    assert recognise_directory(name, _reads(files)) == expected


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
    assert found == _F.COREML_PACKAGE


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
    assert recognise_on_disk(directory_fixture(fmt), "x") == fmt


def test_a_marker_that_is_a_directory_is_no_marker(tmp_path: Path) -> None:
    folder = tmp_path / "1"
    (folder / "saved_model.pb").mkdir(parents=True)
    assert recognise_on_disk(folder, "1") is None
    (folder / "saved_model.pb").rmdir()
    (folder / "saved_model.pb").write_bytes(b"\x08\x01\x12\x00")
    assert recognise_on_disk(folder, "1") == _F.TF_SAVEDMODEL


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


@pytest.mark.parametrize(
    ("metadata", "expected"),
    [
        (
            [
                {
                    "metadataOutputVersion": "3.0",
                    "specificationVersion": 7,
                    "userDefinedMetadata": {
                        "com.github.apple.coremltools.version": " 7.1 "
                    },
                    "author": "Please refer to the Model Card",
                    "license": "OpenRAIL",
                }
            ],
            {
                "format_version": "7",
                "writing_tool": "coremltools",
                "writing_tool_version": "7.1",
            },
        ),
        # A wrong type is no fact: a bool, a negative or a text version, a
        # blank tool version, user metadata that is no object.
        (
            [
                {
                    "metadataOutputVersion": "3.0",
                    "specificationVersion": True,
                    "userDefinedMetadata": {
                        "com.github.apple.coremltools.version": " "
                    },
                }
            ],
            {},
        ),
        (
            [
                {
                    "metadataOutputVersion": "3.0",
                    "specificationVersion": -1,
                    "userDefinedMetadata": ["7.1"],
                }
            ],
            {},
        ),
        ([{"metadataOutputVersion": "3.0", "specificationVersion": "7"}], {}),
        ({"specificationVersion": 7}, {}),  # no metadata.json shape
    ],
    ids=["stated", "bool-blank", "negative-list", "text-version", "not-metadata"],
)
def test_a_compiled_model_states_few_facts(
    metadata: object, expected: dict[str, str]
) -> None:
    facts = compiled_metadata_facts(_json(metadata))
    assert {field: value for field, value, _ in facts} == expected
    entry = directory_entry(_F.COREML_COMPILED, "m.mlmodelc", _json(metadata))
    info = entry.format_info
    stated = {
        name: getattr(info, name)
        for name in ("format_version", "writing_tool", "writing_tool_version")
        if getattr(info, name) is not None
    }
    assert stated == expected
    for name in expected:
        parsed = parse_provenance_value(entry.provenance[name])
        assert parsed["evidence"] == "declared"
        assert parsed["source"] == "m.mlmodelc/metadata.json"
    assert entry.description is None and entry.license is None


@pytest.mark.parametrize("fmt", DIRECTORY_FORMATS, ids=str)
def test_the_entry_says_what_was_not_read(fmt: AiModelFormat) -> None:
    entry = directory_entry(fmt, "m")
    for field in ("parameter_count", "quantization", "raw_metadata"):
        parsed = parse_provenance_value(entry.provenance[field])
        assert (parsed["evidence"], parsed["reason"]) == (
            "not_measured",
            "reader-missing",
        )
    declared = "Evidence: declared" in entry.provenance["format"]
    assert declared is (fmt == _F.TF_SAVEDMODEL)  # by name and three bytes
