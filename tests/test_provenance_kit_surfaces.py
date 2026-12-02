# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Model Provenance Kit report on every route that can read one: ``loom
model --provenance-report``, ``generate_model_sbom()`` (a local folder and a
Hugging Face model), ``loom enrich`` (a fragment), a project scan with the
``[tool.pitloom] provenance-report`` key (CLI and library) and the
Hatchling build hook through that shared config. Each SBOM is schema-valid
and names no temporary path; a report given but missing is a coded error;
one run twice, or the same report with other timing fields, is
byte-identical.

See also: :mod:`tests.assemble.test_ai_provenance_kit` (assembly) and
:mod:`tests.test_model_lineage_surfaces` (the declared lineage).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import (
    _model_generator,
    generate_model_sbom,
    generate_project_sbom,
)
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.messages import code_of
from tests._author_routes import CREATED, hook_sbom, isolate
from tests._model_fixtures import make_hf_folder
from tests._provenance_kit import bound_copy, capture_json
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform

_COMPARE = "compare-finetune-confirmed.json"
#: The kit's edge every route draws: (type, to name, comment start).
_EDGE = ("descendantOf", "distilbert/distilgpt2", "weights-agree-with-declared-base; ")


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)


def _kit_edges(sbom: str) -> list[tuple[str, str, str]]:
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    return sorted(
        (r["relationshipType"], str(names[r["to"][0]]), r["comment"][: len(_EDGE[2])])
        for r in graph
        if r["type"] == "Relationship"
        and r.get("comment", "").startswith(("weights-agree", "shares-weights"))
    )


def _run(mp: pytest.MonkeyPatch, base: Path, *args: str | Path) -> str:
    out = base / "out.json"
    mp.setattr(sys, "argv", ["loom", *map(str, args), "-o", str(out)])
    assert __main__.main() == 0
    return out.read_text(encoding="utf-8")


def _folder(base: Path) -> tuple[Path, Path]:
    """A model folder and a report about it."""
    folder = make_hf_folder(base / "hf")
    return folder / "model.safetensors", bound_copy(
        _COMPARE, base / "kit.json", str(folder)
    )


def _project(base: Path) -> Path:
    """A project whose ``[tool.pitloom]`` names a report (relative to it)."""
    project = base / "demo"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_bytes(b"")
    folder = make_hf_folder(project / "demo" / "model")
    bound_copy(_COMPARE, project / "kit.json", str(folder))
    (project / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        b'[project]\nname = "demo"\nversion = "1.0.0"\n'
        b'[tool.pitloom]\nenrich = true\nprovenance-report = "kit.json"\n'
        b'[tool.hatch.build.targets.wheel]\npackages = ["demo"]\n'
    )
    return project


def _cli_model(base: Path, mp: pytest.MonkeyPatch) -> str:
    model, report = _folder(base)
    return _run(mp, base, "model", model, "--enrich", "--provenance-report", report)


def _lib_model(base: Path, _mp: pytest.MonkeyPatch) -> str:
    model, report = _folder(base)
    return generate_model_sbom(
        model, enrich=True, provenance_report=report, creation_metadata=CREATED
    )


def _cli_enrich(base: Path, mp: pytest.MonkeyPatch) -> str:
    model, report = _folder(base)
    return _run(mp, base, "enrich", model, "--provenance-report", report)


def _cli_project(base: Path, mp: pytest.MonkeyPatch) -> str:
    return _run(mp, base, "project", _project(base), "--offline")


def _lib_project(base: Path, _mp: pytest.MonkeyPatch) -> str:
    return generate_project_sbom(
        _project(base), offline=True, creation_metadata=CREATED
    )


def _hook(base: Path, _mp: pytest.MonkeyPatch) -> str:
    return hook_sbom(_project(base))


_ROUTES: dict[str, Callable[[Path, pytest.MonkeyPatch], str]] = {
    "cli-model": _cli_model,
    "lib-model": _lib_model,
    "cli-enrich": _cli_enrich,
    "cli-project": _cli_project,
    "lib-project": _lib_project,
    "hook": _hook,
}


@pytest.mark.parametrize("route", _ROUTES)
def test_a_report_reaches_every_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, route: str
) -> None:
    sbom = _ROUTES[route](tmp_path, monkeypatch)
    assert _kit_edges(sbom) == [_EDGE]
    tools = [e["name"] for e in json.loads(sbom)["@graph"] if e["type"] == "Tool"]
    assert "Model Provenance Kit" in tools
    for spelling in (str(tmp_path), tmp_path.as_posix()):
        assert spelling not in sbom
        assert json.dumps(spelling)[1:-1] not in sbom
    if route != "cli-enrich":  # a fragment names the base SBOM's model package
        out = tmp_path / "check.json"
        out.write_text(sbom, encoding="utf-8")
        assert_spdx3_valid(out)


def test_a_hugging_face_model_binds_by_its_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _read(*_args: object, **_kwargs: object) -> AiModelMetadata:
        return AiModelMetadata(
            name="gpt2", extra_data={"hf.model_id": "openai-community/gpt2"}
        )

    monkeypatch.setattr(_model_generator, "read_huggingface", _read)
    report = tmp_path / "scan.json"
    report.write_text(json.dumps(capture_json("scan-confirmed.json")), encoding="utf-8")
    sbom = generate_model_sbom(
        "openai-community/gpt2", provenance_report=report, creation_metadata=CREATED
    )
    assert _kit_edges(sbom) == []  # the confirmed gpt2 is the model itself
    assert "mpk.arch_hash" in sbom  # the report bound


def test_a_report_given_but_missing_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    model, _report = _folder(tmp_path)
    monkeypatch.setattr(
        sys, "argv", ["loom", "model", str(model), "--provenance-report", "absent.json"]
    )
    assert __main__.main() == 1
    assert "provenance report not found: 'absent.json' [input-not-found]" in (
        capsys.readouterr().err
    )
    with pytest.raises(FileNotFoundError) as caught:
        generate_model_sbom(model, provenance_report="absent.json")
    assert code_of(caught.value) == "input-not-found"


def test_a_report_is_input_two_runs_and_new_timing_give_the_same_bytes(
    tmp_path: Path,
) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    model = folder / "model.safetensors"
    runs = []
    for label, seconds in (("a", 10.188), ("b", 10.188), ("c", 99.5)):
        data = capture_json(_COMPARE)
        data["model_b"] = str(folder)
        data["time_seconds"] = data["timing"]["total_seconds"] = seconds
        report = tmp_path / label / "kit.json"
        report.parent.mkdir()
        report.write_text(json.dumps(data, indent=2), encoding="utf-8")
        runs.append(
            (
                report.read_bytes(),
                generate_model_sbom(
                    model,
                    enrich=True,
                    provenance_report=report,
                    creation_metadata=CREATED,
                ),
            )
        )
    assert runs[0][0] == runs[1][0] != runs[2][0]  # the inputs differ in timing
    assert runs[0][1] == runs[1][1]
    assert "weights-agree-with-declared-base" in runs[0][1]
    # The report's digest differs, so its provenance does; nothing else.
    differ = runs[2][1].replace(_sha(runs[2][0]), _sha(runs[0][0]))
    assert differ == runs[0][1]


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()
