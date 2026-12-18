# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A kit of a version Pitloom was not tested with runs, said once per
command: a project of two models, an ``embed-wheel`` batch of two wheels and
the library; a tested one says nothing. The kit is a fake
(:mod:`tests._fake_kit`) stating its version as a real installation does;
every test pins ``PATH``.

See also: :mod:`tests.enrich.provenance_kit.test_kit_version` (the check)
and :mod:`tests.enrich.provenance_kit.test_kit_required` (no kit).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit._enricher import UNSUPPORTED_NOTE
from tests._author_routes import CREATED, isolate
from tests._fake_kit import kit_record, write_fake_kit
from tests._provenance_kit import kit_project as project
from tests._provenance_kit import kit_wheel

pytestmark = pytest.mark.platform  # processes, paths, argv, PATH

_UNSUPPORTED = "[provenance-kit-unsupported]"


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    (tmp_path / "empty").mkdir()
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))


def _unsupported(err: str) -> list[str]:
    return [ln for ln in err.splitlines() if ln.endswith(_UNSUPPORTED)]


@pytest.mark.parametrize(
    ("version", "said"),
    [
        ("1.2.0", None),
        ("1.3.0", "provenancekit 1.3.0 is not a version Pitloom was tested with"),
        (None, "provenancekit version could not be read"),
    ],
    ids=["tested", "untested", "unknown"],
)
def test_once_for_a_project_of_two_models_and_the_scan_runs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    version: str | None,
    said: str | None,
) -> None:
    kit = write_fake_kit(tmp_path / "kit", version=version)
    monkeypatch.setenv("PATH", str(kit.parent))
    out = tmp_path / "out.json"
    argv = ["loom", "project", str(project(tmp_path, models=2)), "--offline"]
    monkeypatch.setattr(sys, "argv", [*argv, "--provenance-scan", "-o", str(out)])
    assert __main__.main() == 0 and out.is_file()
    lines = _unsupported(capsys.readouterr().err)
    assert [r["argv"][0] for r in kit_record(tmp_path / "kit")] == ["scan", "scan"]
    if said is None:
        assert lines == []
    else:
        assert len(lines) == 1 and lines[0].startswith("WARNING: ")
        assert said in lines[0]


def test_once_for_an_embed_batch_of_two_wheels(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    kit = write_fake_kit(tmp_path / "kit", version="2.0")
    root = project(tmp_path)
    built = [kit_wheel(tmp_path / name) for name in ("a", "b")]
    argv = ["loom", "embed-wheel", *map(str, built), "--project-dir", str(root)]
    argv += ["--offline", "--provenance-scan", "--provenance-kit-command", str(kit)]
    monkeypatch.setattr(sys, "argv", argv)
    assert __main__.main() == 0
    (line,) = _unsupported(capsys.readouterr().err)
    assert "provenancekit 2.0 is not a version" in line
    # One runner for the batch: the model's one run is shared by both wheels.
    assert [r["argv"][0] for r in kit_record(tmp_path / "kit")] == ["scan"]


def test_the_library_says_it_once_and_records_the_findings(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    kit = write_fake_kit(tmp_path / "kit", version="1.3.0")
    sbom = generate_project_sbom(
        project(tmp_path, models=2),
        offline=True,
        provenance_scan=ProvenanceScanOptions(command=kit),
        creation_metadata=CREATED,
    )
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count("provenance-kit-unsupported") == 1
    # Each claim names the kit's version and notes that it is not supported.
    assert sbom.count("Tool: cisco-ai-provenance-kit 1.3.0 |") >= 2
    assert sbom.count(f"; {UNSUPPORTED_NOTE}") >= 2
