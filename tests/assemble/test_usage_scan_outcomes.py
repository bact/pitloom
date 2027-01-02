# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcomes of the usage scan in an SBOM: on every surface, and
nothing else of the SBOM, of the ID registry or of a merge changed by them.

See also: tests/extract/scanner/test_usage_outcomes.py (each cause).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import copy
import json
import logging
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate_merged_sbom
from pitloom.id_registry import IdRegistry
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import safetensors_bytes, write_model_wheel

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_BIG = b"#" * (1024 * 1024 + 1)
_SCRIPTS = {"big.py": _BIG, "bad.py": b"open('m.safetensors'\n", "ok.py": b"x = 1\n"}
_TAIL = (
    "Outcome: refused | Reason: over-reader-model-limit | Reason-Class: limit | "
    "Note: usage scan, byte limit 1048576"
)
_FAILED = (
    "Outcome: failed | Reason: source-malformed | Reason-Class: fault | "
    "Note: usage scan"
)


def _graph(path: Path) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["@graph"]
    return graph


def _outcomes(graph: list[dict[str, Any]]) -> list[str]:
    """Those of the one statement that has any, which the comment of the same
    element says too."""
    (note,) = [
        e for e in graph if "source_outcome" in json.loads(e.get("statement", "{}"))
    ]
    said: list[str] = json.loads(note["statement"])["source_outcome"]
    (model,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    assert note["subject"] == model["spdxId"]
    lines = model["comment"].split("\n")
    assert [x for x in lines if x.startswith("Source o")] == [
        f"Source outcome/1: {one}" for one in said
    ]
    return said


def _comment_without(element: dict[str, Any]) -> str:
    lines = element.get("comment", "").split("\n")
    return "\n".join(x for x in lines if not x.startswith("Source outcome/1"))


def _run(monkeypatch: pytest.MonkeyPatch, *argv: str | Path) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    monkeypatch.setattr(sys, "argv", ["loom", *map(str, argv)])
    assert main() == 0


def _project(root: Path) -> Path:
    pytest.importorskip("safetensors")
    package = root / "demo" / "src" / "demo"
    package.mkdir(parents=True)
    (root / "demo" / "pyproject.toml").write_bytes(
        b"[build-system]\nrequires = ['hatchling']\n"
        b"build-backend = 'hatchling.build'\n"
        b"[project]\nname = 'demo'\nversion = '1.0'\n"
    )
    (package / "__init__.py").write_bytes(b"")
    model = safetensors_bytes(metadata={"modelspec.license": "MIT"})
    (package / "m.safetensors").write_bytes(model)
    for name, data in _SCRIPTS.items():
        (package / name).write_bytes(data)
    return root / "demo"


def test_a_project_differs_in_the_outcomes_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ids, licences, relationships, the ID registry and the validation: as
    of a run that does not look for uses."""
    project = _project(tmp_path)
    registry = project / "ids.json"
    IdRegistry.new("demo", path=registry, project_root=project).save()
    empty = registry.read_bytes()
    found: dict[str, list[dict[str, Any]]] = {}
    registries: list[bytes] = []
    for flag in ("--no-scan-model-usage", "--scan-model-usage"):
        registry.write_bytes(empty)
        sbom = tmp_path / f"{flag}.json"
        _run(
            monkeypatch, "project", project, "--offline", flag, "-o", sbom,
            "--id-registry", registry, "--update-id-registry",
        )  # fmt: skip
        assert_spdx3_valid(sbom)
        found[flag] = _graph(sbom)
        registries.append(registry.read_bytes())
    without, scanned = found["--no-scan-model-usage"], found["--scan-model-usage"]
    assert _outcomes(scanned) == [
        f"Source: src/demo/bad.py | Kind: artifact-content | {_FAILED}",
        f"Source: src/demo/big.py | Kind: artifact-content | {_TAIL}",
    ]
    assert registries[0] == registries[1] and b"m.safetensors" in registries[0]

    def plain(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
        for element in graph:
            element["comment"] = _comment_without(element)
            statement = json.loads(element.get("statement", "{}"))
            statement.pop("source_outcome", None)
            statement.get("setting", {}).pop("model_usage_scan", None)
            element["statement"] = statement
        return graph

    types = {e.get("relationshipType") for e in scanned}
    assert "hasDeclaredLicense" in types and "hasDataFile" not in types
    assert plain(scanned) == plain(without)


@pytest.mark.parametrize("embed", [False, True], ids=["wheel", "embed-wheel"])
def test_a_wheel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, embed: bool) -> None:
    """Each script by its path as installed: a raw ``\\`` is a separator."""
    pytest.importorskip("safetensors")
    files = {f"demo/{name}": data for name, data in _SCRIPTS.items()}
    files["demo\\big.py"] = files.pop("demo/big.py")
    files["demo/m.safetensors"] = safetensors_bytes()
    wheel = write_model_wheel(tmp_path, files, tags=("py3-none-any",))
    sbom = tmp_path / "s.json"
    command = ("wheel", wheel, "--offline", "--scan-model-usage", "-o", sbom)
    _run(monkeypatch, *command)
    if embed:
        _run(monkeypatch, "embed-wheel", wheel, "--sbom", sbom)
        _run(monkeypatch, "verify-wheel", wheel)
        _run(monkeypatch, *command)
    held = f"Kind: artifact-content | Container: {wheel.name}"
    assert _outcomes(_graph(sbom)) == [
        f"Source: demo/bad.py | {held} | {_FAILED}",
        f"Source: demo/big.py | {held} | {_TAIL}",
    ]


def _without(document: dict[str, Any]) -> dict[str, Any]:
    """A copy of *document* with no source outcome."""
    other = copy.deepcopy(document)
    for element in other["@graph"]:
        if "comment" in element:
            element["comment"] = _comment_without(element)
        statement = json.loads(element.get("statement", "{}"))
        if statement.pop("source_outcome", None):
            element["statement"] = json.dumps(statement, sort_keys=True)
    assert other != document
    return other


@pytest.mark.parametrize("order", ["with-without", "without-with", "with-with"])
def test_a_merge_keeps_each_once_and_says_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    order: str,
) -> None:
    """Of two SBOMs of one model, one without the outcomes or both with."""
    sbom = tmp_path / "s.json"
    project = _project(tmp_path)
    command = ("project", project, "--offline", "--scan-model-usage", "-o", sbom)
    _run(monkeypatch, *command)
    document = json.loads(sbom.read_bytes())
    wanted = _outcomes(document["@graph"])
    assert len(wanted) == 2
    other = _without(document)
    folder = tmp_path / "in"
    folder.mkdir()
    for place, which in enumerate(order.split("-")):
        given = document if which == "with" else other
        (folder / f"{place}.json").write_text(json.dumps(given), encoding="utf-8")
    caplog.clear()
    with caplog.at_level(logging.INFO):
        merged = json.loads(generate_merged_sbom(folder))["@graph"]
    assert _outcomes(merged) == wanted
    assert not [r.getMessage() for r in caplog.records if "conflict" in r.getMessage()]
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
