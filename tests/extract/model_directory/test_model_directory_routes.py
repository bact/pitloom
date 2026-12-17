# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What each route does with a model directory beyond listing it: a scan
lists only the outermost of nested ones, ``loom enrich`` (whose fragment
holds no file of the model) reads and hashes no file and says so, and a
wheel reads of a marker no more than the marker's own limit, none once its
marker budget is spent, and takes a marker it cannot read for none.

See also: tests/extract/model_directory/test_model_directory_surfaces.py
(every surface lists a directory as one model) and
tests/extract/scanner/test_scanner_project_listing.py (a project's list
against its wheel).
"""

from __future__ import annotations

import json
import logging
import shutil
import zipfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import enrich_model, generate_model_sbom
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.project import ProjectFile
from pitloom.extract import _model_directory_walk, _unread_entry
from pitloom.extract._scanner_wheel_directories import BesideBudget, wheel_directories
from pitloom.extract.ai_model.limits import ScanBudgetExceeded
from pitloom.extract.model_target import read_model_file
from pitloom.extract.scanner_project import scan_project_for_ai_models
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.id_registry import AI_PACKAGE_TYPE
from pitloom.logging_config import CODE_ATTR
from tests._loom_child import run_loom
from tests._model_fixtures import (
    copy_directory_fixture,
    directory_fixture,
    unread_files,
    write_model_project,
)
from tests._wheel_damage import bad_crc
from tests._wheel_models import write_model_wheel
from tests.registry_helpers import make_registry

pytestmark = pytest.mark.platform

_F = AiModelFormat


def _nested(folder: Path) -> Path:
    """An ``.mlpackage`` in *folder* that holds an ``.mlmodelc``: two
    directories a marker confirms, one under the other."""
    outer = copy_directory_fixture(_F.COREML_PACKAGE, folder)
    copy_directory_fixture(_F.COREML_COMPILED, outer / "Data")
    return outer


def _tree(root: Path) -> list[ProjectFile]:
    """A project file of each file under *root*, by its path from it."""
    rels = sorted(
        p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
    )
    return [ProjectFile(rel, rel) for rel in rels]


def _scan(surface: str, root: Path) -> list[AiModelMetadata]:
    """The models of the files under *root*, as a project or as its wheel."""
    files = _tree(root)
    if surface == "project":
        return scan_project_for_ai_models(
            root, files, scan_usage=False, usage_hint=lambda: False
        )
    members = {
        pf.distribution_path: (root / pf.physical_path).read_bytes() for pf in files
    }
    return scan_wheel_for_ai_models(
        write_model_wheel(root.parent / "dist", members),
        scan_usage=False,
        usage_hint=lambda: False,
        max_bytes=1 << 20,
    )


@pytest.mark.parametrize("surface", ["project", "wheel", "named"])
def test_only_the_outermost_of_nested_model_directories_is_a_model(
    tmp_path: Path, surface: str
) -> None:
    """An ``.mlmodelc`` inside an ``.mlpackage``: one model, the outer one,
    and the inner directory's files are files of it. Each alone is a model
    (the control), so only the outermost rule leaves the inner one out."""
    outer = _nested(tmp_path / "p" / "demo")
    inner = outer / "Data" / directory_fixture(_F.COREML_COMPILED).name
    if surface == "named":
        models = [read_model_file(outer, shown=outer.name)]
    else:
        models = _scan(surface, tmp_path / "p")
    assert [m.format_info.model_format for m in models] == [_F.COREML_PACKAGE]
    names = {f.name for f in models[0].member_files}
    assert f"{outer.name}/Data/{inner.name}/metadata.json" in names
    assert read_model_file(inner).format_info.model_format is _F.COREML_COMPILED


def _spy_hashing(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The names of the files a model's listing measures from here on."""
    measured: list[str] = []
    real = _model_directory_walk.measure_file

    def measure(path: Path, name: str, *args: Any, **kwargs: Any) -> Any:
        measured.append(name)
        return real(path, name, *args, **kwargs)

    monkeypatch.setattr(_model_directory_walk, "measure_file", measure)
    monkeypatch.setattr(_unread_entry, "measure_file", measure)
    return measured


def _reader_missing(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "reader-missing"
    ]


@pytest.mark.parametrize("kind", ["directory", "pair"])
def test_enrich_measures_no_file_of_the_model_and_says_what_it_did(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    kind: str,
) -> None:
    """``loom enrich`` on a model directory, or on an OpenVINO IR with its
    weights: the fragment holds no file of the model, so none is walked or
    hashed, and the line does not say files were listed. ``loom model`` on
    the same target measures them (the control)."""
    if kind == "directory":
        target = copy_directory_fixture(_F.COREML_PACKAGE, tmp_path)
        tail = ", a directory; no fact taken from its content, the files in it not read"
    else:
        for name, path in unread_files(_F.OPENVINO).items():
            shutil.copyfile(path, tmp_path / name)
        target = tmp_path / "openvino_model.xml"
        tail = "; no fact taken from its content"
    measured = _spy_hashing(monkeypatch)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        fragment = enrich_model(target, enrich=False)
    assert not measured
    [line] = _reader_missing(caplog)
    assert line.endswith(f"no reader for this format{tail}")
    assert "listed" not in line
    assert "software_File" not in fragment
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        generate_model_sbom(target, enrich=False)
    assert measured  # the route that writes the files measures them
    [line] = _reader_missing(caplog)
    assert "listed by" in line


def test_loom_enrich_on_a_model_directory_says_no_file_was_read(
    tmp_path: Path,
) -> None:
    directory = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path)
    done = run_loom(["enrich", directory.name, "-o", "f.json"], tmp_path)
    assert done.returncode == 0, done.stderr
    said = done.stderr.decode("utf-8").splitlines()
    lines = [line for line in said if "[reader-missing]" in line]
    assert lines == [
        f"INFO: FORMAT=tf_savedmodel FILE={directory.name}: no reader for this "
        "format, a directory; no fact taken from its content, the files in it "
        "not read [reader-missing]"
    ]


def test_a_wheel_reads_of_a_marker_no_more_than_its_own_limit(
    tmp_path: Path,
) -> None:
    """A ``saved_model.pb`` is recognised by its opening: a large one costs
    the wheel's marker budget its opening only, never the whole-read limit
    of a marker that is parsed."""
    opening = (
        directory_fixture(_F.TF_SAVEDMODEL).joinpath("saved_model.pb").read_bytes()
    )
    large = opening + b"\0" * (200 * 1024)
    wheel = write_model_wheel(tmp_path, {"demo/sm/saved_model.pb": large})
    budget = BesideBudget(1 << 30, wheel.name)
    with zipfile.ZipFile(wheel) as zf:
        members = [(info.filename, info) for info in zf.infolist()]
        found = wheel_directories(zf, members, budget)
    assert [d.model_format for d in found] == [_F.TF_SAVEDMODEL]
    assert 0 < budget.spent <= 4096


def test_enrich_names_a_registered_model_directory_by_its_registry_id(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A model directory has no digest to gate the registry lookup with:
    its id is the registry's all the same, and nothing is said unreadable."""
    project = write_model_project(tmp_path / "proj", [])
    directory = copy_directory_fixture(_F.COREML_PACKAGE, project / "demo")
    (project / "demo" / "README.md").write_bytes(b"---\nlicense: mit\n---\n")
    registry = make_registry(project_root=project)
    registry.generate([project / "demo"], project)
    held = registry.get(AI_PACKAGE_TYPE, f"demo/{directory.name}")
    assert held is not None
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = json.loads(enrich_model(directory, id_registry=registry))["@graph"]
    subjects = {e["subject"] for e in graph if e["type"] == "Annotation"}
    assert subjects == {held.spdx_id}
    assert not caplog.records


def _saved_models(folder: Path, *names: str) -> Path:
    """A wheel holding a SavedModel directory ``demo/<name>`` per name."""
    marker = directory_fixture(_F.TF_SAVEDMODEL).joinpath("saved_model.pb").read_bytes()
    return write_model_wheel(
        folder, {f"demo/{name}/saved_model.pb": marker for name in names}
    )


def _directories(wheel: Path, budget: BesideBudget | None = None) -> list[str]:
    with zipfile.ZipFile(wheel) as zf:
        members = [(info.filename, info) for info in zf.infolist()]
        return [d.distribution_path for d in wheel_directories(zf, members, budget)]


def test_a_spent_marker_budget_reads_no_further_marker_and_says_so_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The read that spends the budget is still used; the directories after
    it are read no marker of, so are no models, and one line says so."""
    wheel = _saved_models(tmp_path, "a", "b", "c")
    assert _directories(wheel) == ["demo/a", "demo/b", "demo/c"]  # no budget: all
    budget = BesideBudget(1, wheel.name)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert _directories(wheel, budget) == ["demo/a"]
        with pytest.raises(ScanBudgetExceeded):
            budget.spend(1)  # spent already: refused, not said again
    [said] = caplog.records
    assert getattr(said, CODE_ATTR, None) == "over-cap"
    assert said.getMessage().startswith(
        f"FILE={wheel.name}: larger than the 1-byte per-wheel model-marker budget cap;"
    )


def test_a_marker_a_wheel_cannot_read_makes_its_directory_no_model(
    tmp_path: Path,
) -> None:
    wheel = _saved_models(tmp_path, "a", "b")
    bad_crc(wheel, "demo/a/saved_model.pb")
    assert _directories(wheel) == ["demo/b"]
