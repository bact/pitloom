# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry of a Core ML ``.mlpackage`` read on disk: its facts beside its
listed files, what a read that fails leaves, and the line for its
specification named on its own.

See also: tests/extract/ai_model/test_coreml_package.py (the reader) and
test_model_directory_surfaces.py (every surface).
"""

from __future__ import annotations

import errno
import json
import logging
import os
import shutil
import unicodedata
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import enrich_model, generate_model_sbom, generate_project_sbom
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.extract import _model_directory_walk
from pitloom.extract._model_directory import read_directory_candidate
from pitloom.extract._model_directory_disk import local_directory_candidate
from pitloom.extract._model_directory_walk import ListedFile
from pitloom.extract._model_named import read_model_file
from pitloom.extract.ai_model import coreml, coreml_package, read_ai_model
from pitloom.extract.ai_model.directory_formats import package_manifest
from pitloom.extract.ai_model.formats import Limits
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import (
    copy_directory_fixture,
    fixture_path,
    marked,
    write_model_project,
)
from tests.fixtures.coreml_build import description, lfield, metadata, model

pytestmark = pytest.mark.platform

_F = AiModelFormat.COREML_PACKAGE
_SPEC = "Data/com.apple.CoreML/model.mlmodel"
_IN_DIRECTORY = "serialization-ambiguous/in-directory"
_CONFIG = b'{"model_type": "bert", "architectures": ["BertModel"]}'
_POINTER = (
    b"version https://git-lfs.github.com/spec/v1\noid sha256:"
    + b"a" * 64
    + b"\nsize 1000\n"
)


@pytest.fixture(name="bundle")
def _bundle(tmp_path: Path) -> Path:
    return copy_directory_fixture(_F, tmp_path / "models")


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    """The code and text of each line said."""
    return [
        (getattr(r, CODE_ATTR, ""), r.getMessage())
        for r in caplog.records
        if r.levelno >= logging.INFO
    ]


def _read(bundle: Path, files: list[ListedFile] | None = None) -> AiModelMetadata:
    """The entry of *bundle*, its files *files* instead of its walk's when
    given."""
    candidate = local_directory_candidate(bundle, bundle.name, marked(_F))
    if files is not None:
        candidate = replace(candidate, files=lambda: files)
    return read_directory_candidate(candidate)


def test_a_read_package_has_facts_files_and_no_outcome(
    bundle: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        entry = _read(bundle)
    assert not _said(caplog)
    assert entry.parameter_count == 10
    assert not entry.source_outcome
    assert {f.name for f in entry.member_files} == {
        f"tiny.mlpackage/{name}"
        for name in (
            _SPEC,
            "Data/com.apple.CoreML/weights/weight.bin",
            "Manifest.json",
        )
    }
    recognition = entry.format_info.recognition
    assert recognition is not None and recognition.marker == "marker"


def _malformed(bundle: Path) -> None:
    (bundle / _SPEC).write_bytes((bundle / _SPEC).read_bytes()[:40])


def _pointer(bundle: Path) -> None:
    (bundle / _SPEC).write_bytes(_POINTER)


def _no_file(bundle: Path) -> None:
    (bundle / _SPEC).unlink()


@pytest.mark.parametrize(
    ("broken", "reason", "text"),
    [
        (_malformed, "source-malformed", "failed to extract metadata"),
        (_no_file, "source-malformed", "its manifest names no model file"),
    ],
)
def test_a_failed_read_leaves_the_listed_files_and_says_why(
    bundle: Path,
    caplog: pytest.LogCaptureFixture,
    broken: Callable[[Path], None],
    reason: str,
    text: str,
) -> None:
    """As for a model file: nothing beside a broken one is taken as its."""
    broken(bundle)
    (bundle.parent / "config.json").write_bytes(_CONFIG)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        entry = _read(bundle)
    [(code, line)] = _said(caplog)
    assert code == "model-unreadable"
    assert "FILE=tiny.mlpackage" in line and text in line
    assert str(bundle.parent) not in line
    [outcome] = entry.source_outcome
    assert (outcome.outcome, outcome.reason) == ("failed", reason)
    assert outcome.source.label == "tiny.mlpackage"
    assert entry.parameter_count is None
    assert entry.member_files
    assert entry.type_of_model is None


def test_a_package_whose_model_is_a_pointer_takes_the_folders_facts(
    bundle: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """As in a clone of a Hugging Face repository: a file not fetched is no
    fault of the package. Its fragment (enrich) still takes none."""
    _pointer(bundle)
    (bundle.parent / "config.json").write_bytes(_CONFIG)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        entry = _read(bundle)
    [line] = [text for code, text in _said(caplog) if code == "model-unreadable"]
    assert "its model file is a Git LFS pointer" in line
    [outcome] = entry.source_outcome
    assert (outcome.outcome, outcome.reason) == ("failed", "lfs-pointer")
    assert (entry.type_of_model, entry.parameter_count) == ("bert", None)
    assert read_model_file(bundle, group=False).type_of_model is None


def test_the_folders_text_a_pointer_takes_is_settled(bundle: Path) -> None:
    _pointer(bundle)
    (bundle.parent / "config.json").write_bytes(b'{"model_type": "a\\ud800"}')
    kept = _read(bundle).type_of_model
    assert kept is not None and kept.startswith("a") and "\ud800" not in kept


def test_the_claims_of_a_package_in_a_container_name_it(bundle: Path) -> None:
    """As a Git URL's: its path in the repository, and the repository."""
    candidate = replace(
        local_directory_candidate(bundle, bundle.name, marked(_F)),
        source_label="models/tiny.mlpackage",
        container="https://example.org/r",
        container_note="at x",
    )
    held = "Source: models/tiny.mlpackage"
    claims = read_directory_candidate(candidate).provenance
    for key in ("version", "parameter_count", "property.package_format_version"):
        assert held in claims[key] and "https://example.org/r" in claims[key]
    (bundle / _SPEC).unlink()
    [outcome] = read_directory_candidate(candidate).source_outcome
    assert (outcome.source.label, outcome.source.container, outcome.note) == (
        "models/tiny.mlpackage",
        "https://example.org/r",
        "at x",
    )


def test_a_field_limit_leaves_a_partial_outcome(
    bundle: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (bundle / _SPEC).write_bytes(
        model(description(metadata(lfield(1, "d" * 2_000_000))), lfield(500, b""))
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        entry = _read(bundle)
    outcome = entry.source_outcome[-1]
    assert (outcome.outcome, outcome.reason) == ("partial", "over-reader-field-limit")
    assert outcome.source.label == "tiny.mlpackage"


def test_a_read_package_is_filled_from_beside_it(bundle: Path) -> None:
    (bundle.parent / "config.json").write_bytes(_CONFIG)
    assert _read(bundle).type_of_model == "bert"
    assert read_model_file(bundle, group=False).type_of_model is None  # enrich


def test_a_read_over_a_limit_names_the_package(
    bundle: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(coreml, "COREML_LIMITS", Limits(max_coreml_work=3))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        entry = _read(bundle)
    [(code, line)] = _said(caplog)
    assert code.startswith("over-cap")
    assert line.startswith("FORMAT=coreml_package FILE=tiny.mlpackage: larger than")
    assert [(o.outcome, o.reason) for o in entry.source_outcome] == [
        ("refused", "over-reader-model-limit")
    ]
    assert entry.member_files


def test_a_specification_the_listing_leaves_out_is_not_read(bundle: Path) -> None:
    """A file on disk that the distribution does not hold is no file of the
    model described."""
    whole = local_directory_candidate(bundle, bundle.name, marked(_F)).files()
    assert _read(bundle, whole).parameter_count == 10
    entry = _read(bundle, [file for file in whole if file.name != _SPEC])
    assert entry.parameter_count is None
    # The limit ends with the read.
    assert read_ai_model(bundle, model_format=_F).parameter_count == 10
    assert [o.reason for o in entry.source_outcome] == ["file-unreadable"]


def test_a_manifest_changed_during_the_read_opens_no_unlisted_file(
    bundle: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The path checked against the listing is the one the read uses."""
    other = (bundle / _SPEC).with_name("other.mlmodel")
    shutil.copy(bundle / _SPEC, other)
    whole = local_directory_candidate(bundle, bundle.name, marked(_F)).files()
    listed = [file for file in whole if "other" not in file.name]
    real = package_manifest

    def renamed(data: bytes) -> dict[str, Any] | None:
        manifest = real(data)
        assert manifest is not None
        [item] = [
            entry
            for entry in manifest["itemInfoEntries"].values()
            if entry["path"].endswith("model.mlmodel")
        ]
        item["path"] = "com.apple.CoreML/other.mlmodel"
        return manifest

    monkeypatch.setattr(coreml_package, "package_manifest", renamed)
    assert _read(bundle, whole).parameter_count == 10
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert _read(bundle, listed).parameter_count is None
    assert "not among its listed files" in caplog.text


def test_a_directory_denied_is_not_the_manifests_fault(
    bundle: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The walk could not list it either, so the file is not listed."""

    def refused(_path: Path) -> Any:
        raise PermissionError(errno.EACCES, os.strerror(errno.EACCES))

    monkeypatch.setattr(coreml_package, "scandir", refused)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        entry = _read(bundle, [])
    assert [o.reason for o in entry.source_outcome] == ["file-unreadable"]
    assert "names no model file" not in caplog.text


def test_a_package_a_build_puts_together_says_why_it_is_not_read(
    bundle: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Its files come from several directories: there is none to read."""
    candidate = local_directory_candidate(bundle, bundle.name, marked(_F))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        entry = read_directory_candidate(replace(candidate, read_path=None))
    [(code, line)] = _said(caplog)
    assert code == "no-reader"
    assert "is read only as one directory on disk" in line
    assert entry.member_files and entry.version is None


def test_a_project_that_excludes_the_specification(tmp_path: Path) -> None:
    project = write_model_project(tmp_path / "proj", [])
    copy_directory_fixture(_F, project / "demo")
    assert '"value":"10"' in generate_project_sbom(project, offline=True)
    config = project / "pyproject.toml"
    config.write_bytes(config.read_bytes() + b'exclude = ["*.mlmodel"]\n')
    text = generate_project_sbom(project, offline=True)
    assert '"value":"10"' not in text
    assert "Outcome: failed | Reason: file-unreadable" in text
    assert _SPEC not in text


def test_a_name_listed_decomposed_is_claimed_in_nfc(tmp_path: Path) -> None:
    listed = unicodedata.normalize("NFD", "mod\u00e8le.mlpackage")
    path = tmp_path / listed
    copy_directory_fixture(_F, tmp_path).rename(path)
    if listed not in {entry.name for entry in tmp_path.iterdir()}:
        pytest.skip("the file system does not keep a decomposed name")
    claim = _read(path).provenance["version"]
    assert f"Source: {unicodedata.normalize('NFC', listed)} |" in claim


def test_adding_a_package_moves_no_other_models_id(tmp_path: Path) -> None:
    """``a.mlpackage`` sorts before ``rich.mlmodel``, and is numbered
    after it all the same."""
    ids = []
    for name in ("without", "with"):
        project = write_model_project(
            tmp_path / name / "proj", [fixture_path(AiModelFormat.COREML)]
        )
        if name == "with":
            copy_directory_fixture(_F, project / "demo").rename(
                project / "demo" / "a.mlpackage"
            )
        graph = json.loads(generate_project_sbom(project, offline=True))["@graph"]
        ids.append(
            {
                e["name"]: e["spdxId"].rsplit("#", 1)[1]
                for e in graph
                if e.get("type") == "ai_AIPackage"
            }
        )
    assert len(ids[1]) == 2
    assert ids[0].items() <= ids[1].items()


def test_enrich_reads_the_package_and_walks_nothing(
    bundle: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Its fragment lists no file of the model: the specification is found
    by the names its directories list."""

    def refused(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("walked")

    monkeypatch.setattr(_model_directory_walk, "measure_file", refused)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        fragment = enrich_model(bundle, enrich=False)
        meta = read_model_file(bundle, group=False)
    assert "software_File" not in fragment
    assert (meta.parameter_count, meta.member_files) == (10, [])
    assert "no-reader" not in [code for code, _ in _said(caplog)]


def test_the_specification_named_on_its_own(
    bundle: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Its own model, as named; the line names the package."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        text = generate_model_sbom(bundle / _SPEC)
    [line] = [text for code, text in _said(caplog) if code == _IN_DIRECTORY]
    assert "a file of the coreml_package model directory tiny.mlpackage" in line
    assert "weight.bin" not in text and "Model file format: coreml\\n" in text


def _quiet_unrecognised(bundle: Path) -> tuple[Path, bool]:
    (bundle / "Manifest.json").unlink()
    return bundle / _SPEC, True


def _quiet_enrich(bundle: Path) -> tuple[Path, bool]:
    return bundle / _SPEC, False


def _quiet_other_format(bundle: Path) -> tuple[Path, bool]:
    path = bundle / "Data" / "tiny.tflite"
    path.write_bytes(fixture_path(AiModelFormat.TFLITE).read_bytes())
    return path, True


def _quiet_elsewhere(bundle: Path) -> tuple[Path, bool]:
    path = bundle.parent / "x.mlmodel"
    path.write_bytes((bundle / _SPEC).read_bytes())
    return path, True


@pytest.mark.parametrize(
    "case", [_quiet_unrecognised, _quiet_enrich, _quiet_other_format, _quiet_elsewhere]
)
def test_no_line_for_a_file_that_is_not_a_packages_specification(
    bundle: Path,
    caplog: pytest.LogCaptureFixture,
    case: Callable[[Path], tuple[Path, bool]],
) -> None:
    path, group = case(bundle)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        read_model_file(path, group=group)
    assert _IN_DIRECTORY not in [code for code, _ in _said(caplog)]


def test_a_package_above_a_git_urls_clone_is_not_looked_at(
    bundle: Path, caplog: pytest.LogCaptureFixture
) -> None:
    clone = bundle / "Data"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with reading_remote_clone(str(clone)):
            read_model_file(bundle / _SPEC)
        assert _IN_DIRECTORY not in [code for code, _ in _said(caplog)]
        with reading_remote_clone(str(bundle.parent)):
            read_model_file(bundle / _SPEC)
    assert [code for code, _ in _said(caplog)].count(_IN_DIRECTORY) == 1
