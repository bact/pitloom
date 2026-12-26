# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model file that states one licence beside a card that states another: each
is declared with its own claim, one ``conflict/2`` record lists them, and one
``WARNING:`` says so, on every route that reads a local card; an enrichment
fragment declares them for the base document, and merging it again adds none.

See also: tests/extract/test_model_licence_conflict.py (when two differ) and
tests/enrich/test_readme_licence.py (a card beside a silent file).
"""

from __future__ import annotations

import json
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import enrich_model, generate_model_sbom, generate_project_sbom
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.enrich.readme import ReadmeEnricher
from tests._author_routes import hook_sbom, isolate
from tests._enrichment import enriched_values
from tests._license_graph import license_targets
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import safetensors_bytes, write_model_wheel

pytestmark = pytest.mark.platform  # files written, read and merged

_CODE = "[license-conflict/license-file]"
_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"

[tool.hatch.build.targets.wheel]
packages = ["demo"]

[tool.pitloom]
enrich = %s
"""


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)


def _model(folder: Path, own: str | None, card: str) -> Path:
    """A Safetensors file that states the licence *own*, beside a card."""
    folder.mkdir(parents=True, exist_ok=True)
    stated = {} if own is None else {"modelspec.license": own}
    path = folder / "m.safetensors"
    path.write_bytes(safetensors_bytes(metadata={"k": "v", **stated}))
    (folder / "README.md").write_text(f"---\nlicense: {card}\n---\n", "utf-8")
    return path


def _project(base: Path, *, enrich: bool = True) -> tuple[Path, Path]:
    root = base / "proj"
    model = _model(root / "demo" / "mod", "MIT", "apache-2.0")
    (root / "demo" / "__init__.py").write_text("", "utf-8")
    text = _PYPROJECT % str(enrich).lower()
    (root / "pyproject.toml").write_text(text, "utf-8")
    return root, model


def _graph(sbom: str) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return graph


def _declared(graph: list[dict[str, Any]]) -> list[str]:
    return sorted(license_targets(graph, ("hasDeclaredLicense",)))


def _records(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The conflict records of a licence in *graph*."""
    said = [json.loads(e["statement"]) for e in graph if e["type"] == "Annotation"]
    return [s for s in said if s["kind"] == "conflict" and s["field"] == "license"]


def _loom(monkeypatch: pytest.MonkeyPatch, *argv: str | Path) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *map(str, argv)])
    assert __main__.main() == 0


def _assert_both(graph: list[dict[str, Any]]) -> None:
    """The model of *graph* declares MIT and Apache-2.0, each of which the one
    record lists, by the source, the status and the element of each."""
    assert _declared(graph) == ["Apache-2.0", "MIT"]
    (record,) = _records(graph)
    held = [
        (one["value"], one["source"], one["status"], one["slot"], one["asserter"])
        for one in record["candidate"]
    ]
    rest = "coexisting", "license_declared", "originator"
    assert held == [
        ("Apache-2.0", "README.md", *rest),
        ("MIT", "m.safetensors", *rest),
    ]
    assert record["grade"] == [{"grade": "compatible", "pair": [0, 1]}]
    assert "no_conclusion" not in record and "rule" not in record
    targets = {
        target
        for one in graph
        if one.get("relationshipType") == "hasDeclaredLicense"
        for target in one["to"]
    }
    assert {one["ref"] for one in record["candidate"]} == targets


def _cli_model(tmp: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    model = _model(tmp / "x", "MIT", "apache-2.0")
    _loom(monkeypatch, "model", model, "--enrich", "-o", tmp / "o.json")
    return (tmp / "o.json").read_text("utf-8")


def _cli_folder(tmp: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    folder = _model(tmp / "x", "MIT", "apache-2.0").parent
    _loom(monkeypatch, "model", folder, "--enrich", "-o", tmp / "o.json")
    return (tmp / "o.json").read_text("utf-8")


def _library(tmp: Path, _monkeypatch: pytest.MonkeyPatch) -> str:
    return generate_model_sbom(_model(tmp / "x", "MIT", "apache-2.0"), enrich=True)


def _library_project(tmp: Path, _monkeypatch: pytest.MonkeyPatch) -> str:
    return generate_project_sbom(_project(tmp)[0], offline=True)


def _hook(tmp: Path, _monkeypatch: pytest.MonkeyPatch) -> str:
    return hook_sbom(_project(tmp)[0])


def _embed(tmp: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """The SBOM ``embed-wheel --project-dir`` puts in a wheel of the model."""
    root, model = _project(tmp)
    members = {"demo/__init__.py": b"", "demo/mod/m.safetensors": model.read_bytes()}
    wheel = write_model_wheel(tmp / "w", members, tags=("py3-none-any",))
    out = tmp / "o.json"
    options = "--project-dir", root, "--offline", "-o", out
    _loom(monkeypatch, "embed-wheel", wheel, *options)
    return out.read_text("utf-8")


@pytest.mark.parametrize(
    "route", [_cli_model, _cli_folder, _library, _library_project, _hook, _embed]
)
def test_both_are_declared_on_every_route(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    route: Callable[[Path, pytest.MonkeyPatch], str],
) -> None:
    sbom = route(tmp_path, monkeypatch)
    graph = _graph(sbom)
    _assert_both(graph)
    assert enriched_values(graph) == {"license": "apache-2.0"}
    lines = [ln for ln in capsys.readouterr().err.splitlines() if _CODE in ln]
    assert len(lines) == 1
    assert "README.md: license: the file states 'apache-2.0'" in lines[0]
    assert "m.safetensors states 'MIT'; each is declared" in lines[0]
    written = tmp_path / "written.json"
    written.write_text(sbom, "utf-8")
    assert_spdx3_valid(written)


def test_the_claims_of_the_package_name_both_sources(tmp_path: Path) -> None:
    graph = _graph(_library(tmp_path, pytest.MonkeyPatch()))
    (fields,) = (
        said["field"]["license"]
        for e in graph
        if e["type"] == "Annotation"
        and (said := json.loads(e["statement"]))["kind"] == "fields"
    )
    assert [(one["value"], one["source"], one["kind"]) for one in fields] == [
        ("MIT", "m.safetensors", "artifact-content"),
        ("Apache-2.0", "README.md", "card"),
    ]


def test_a_blank_licence_of_a_card_states_none(tmp_path: Path) -> None:
    graph = _graph(generate_model_sbom(_model(tmp_path, "MIT", '"  "'), enrich=True))
    assert _declared(graph) == ["MIT"]
    assert not _records(graph)


@pytest.mark.parametrize("own", ["unknown", "other", None])
def test_the_card_stands_for_a_placeholder(tmp_path: Path, own: str | None) -> None:
    graph = _graph(generate_model_sbom(_model(tmp_path, own, "mit"), enrich=True))
    assert _declared(graph) == ["MIT"]
    assert not _records(graph)


def test_an_agreeing_card_changes_nothing(tmp_path: Path) -> None:
    model = _model(tmp_path, "MIT", "[MIT License, other]")
    graph = _graph(generate_model_sbom(model, enrich=True))
    assert _declared(graph) == ["MIT"]
    assert not _records(graph)
    assert not enriched_values(graph)


def test_a_card_that_lists_several(tmp_path: Path) -> None:
    """One the file states too: its candidate names both sources; the comment
    of the package says that the card does not tell AND from OR."""
    model = _model(tmp_path, "MIT", "[mit, apache-2.0, other]")
    graph = _graph(generate_model_sbom(model, enrich=True))
    assert _declared(graph) == ["Apache-2.0", "MIT"]
    (record,) = _records(graph)
    agrees = {one["value"]: one.get("agrees") for one in record["candidate"]}
    assert agrees["Apache-2.0"] is None
    assert [one["source"] for one in agrees["MIT"]] == ["README.md"]
    (package,) = (e for e in graph if e["type"] == "ai_AIPackage")
    assert "The model card lists several licences" in package["comment"]


def test_a_licence_that_is_a_text_or_none(tmp_path: Path) -> None:
    """One Pitloom cannot compare has no grade; ``NONE`` excludes any."""
    model = _model(tmp_path, "Our own terms", "[mit, none]")
    graph = _graph(generate_model_sbom(model, enrich=True))
    assert _declared(graph) == ["MIT", "NONE", "Our own terms"]
    (record,) = _records(graph)
    values = [one["value"] for one in record["candidate"]]
    assert all(one["ref"] for one in record["candidate"])
    grades = {
        frozenset(values[place] for place in one["pair"]): one["grade"]
        for one in record["grade"]
    }
    assert grades[frozenset(("MIT", "NONE"))] == "incompatible"
    assert frozenset(("MIT", "Our own terms")) not in grades


@pytest.mark.parametrize("own", ["unknown", "other"])
def test_a_placeholder_of_both_is_the_files(tmp_path: Path, own: str) -> None:
    model = _model(tmp_path, own, "unknown" if own == "other" else "other")
    graph = _graph(generate_model_sbom(model, enrich=True))
    assert _declared(graph) == _declared(_graph(generate_model_sbom(model)))
    assert not enriched_values(graph)


@pytest.mark.parametrize("own", ["MIT", "NOASSERTION"])
def test_a_callers_licence_is_never_held_to_a_card(tmp_path: Path, own: str) -> None:
    _model(tmp_path, None, "apache-2.0")
    model = AiModelMetadata(name="m", license=own)
    assert not ReadmeEnricher().enrich(model, model_dir=tmp_path).fields
    assert model.license == own and model.beside_licences is None


def _merged(
    tmp: Path, monkeypatch: pytest.MonkeyPatch, *parts: Path
) -> list[dict[str, Any]]:
    """The graph of *parts* merged, which is valid; kept as ``merged.json``."""
    folder = tmp / "parts"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    for number, part in enumerate(parts):
        shutil.copyfile(part, folder / f"{number}.json")
    _loom(monkeypatch, "merge", folder, "-o", tmp / "merged.json")
    assert_spdx3_valid(tmp / "merged.json")
    return _graph((tmp / "merged.json").read_text("utf-8"))


def _facts(graph: list[dict[str, Any]]) -> list[str]:
    """The ids of *graph* but those a merge gives its own document and its
    record of the elements it joined."""
    ids = (one.get("spdxId", "") for one in graph)
    return sorted(one for one in ids if "/merged-" not in one)


@pytest.mark.parametrize("enriched", [False, True], ids=["plain", "enriched"])
def test_a_fragment_adds_them_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, enriched: bool
) -> None:
    """Merged into the model's SBOM, made with enrichment or not, and again."""
    model = _model(tmp_path / "x", "MIT", "apache-2.0")
    base, fragment = tmp_path / "base.json", tmp_path / "fragment.json"
    generate_model_sbom(model, output_path=base, enrich=enriched)
    enrich_model(model, output_path=fragment)
    assert _declared(_graph(base.read_text("utf-8"))) == (
        ["Apache-2.0", "MIT"] if enriched else ["MIT"]
    )
    once = _merged(tmp_path, monkeypatch, base, fragment)
    _assert_both(once)
    again = tmp_path / "once.json"
    shutil.copyfile(tmp_path / "merged.json", again)
    twice = _merged(tmp_path, monkeypatch, again, fragment)
    _assert_both(twice)
    assert _facts(twice) == _facts(once)


def test_a_fragment_of_a_model_in_a_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, model = _project(tmp_path, enrich=False)
    base, fragment = tmp_path / "base.json", tmp_path / "fragment.json"
    generate_project_sbom(root, output_path=base, offline=True)
    enrich_model(model, project_target=root, output_path=fragment)
    assert _declared(_graph(base.read_text("utf-8"))) == ["MIT"]
    _assert_both(_merged(tmp_path, monkeypatch, base, fragment))


def test_a_fragment_declares_what_a_silent_file_lacks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = _model(tmp_path / "x", None, "[mit, isc]")
    base, fragment = tmp_path / "base.json", tmp_path / "fragment.json"
    generate_model_sbom(model, output_path=base)
    enrich_model(model, output_path=fragment)
    assert not _declared(_graph(base.read_text("utf-8")))
    graph = _merged(tmp_path, monkeypatch, base, fragment)
    assert _declared(graph) == ["ISC", "MIT"]
    assert not _records(graph)
