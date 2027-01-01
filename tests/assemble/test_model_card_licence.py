# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model file that states one licence beside a card that states another: each
is declared with its own claim, one ``conflict/1`` record lists them, and one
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
from pitloom.core.claim_entry import claims_entry
from pitloom.enrich.readme import ReadmeEnricher
from tests._author_routes import hook_sbom, isolate
from tests._enrichment import card_field, enriched_values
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


def _assert_both(
    graph: list[dict[str, Any]], no_conclusion: str | None = "differs"
) -> None:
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
    assert record.get("no_conclusion") == no_conclusion and "rule" not in record
    assert not license_targets(graph, ("hasConcludedLicense",))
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


def _licence_claims(graph: list[dict[str, Any]]) -> list[str]:
    """The values the ``fields/1`` record states of a licence."""
    said = [json.loads(e["statement"]) for e in graph if e["type"] == "Annotation"]
    return [
        one["value"]
        for s in said
        if s["kind"] == "fields"
        for one in s["field"]["license"]
    ]


@pytest.mark.parametrize(
    ("own", "card", "added", "raw"),
    [
        ("MIT", ["mit", "gpl-3.0", "other"], "GPL-3.0", "other"),
        ("BSD", ["bsd-3-clause", "gpl-3.0"], "GPL-3.0", None),
        ("MIT", ["MIT OR Apache-2.0", "gpl-3.0"], "GPL-3.0", None),
    ],
)
def test_what_a_card_adds_is_what_differs(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    own: str,
    card: list[str],
    added: str,
    raw: str | None,
) -> None:
    """The line, the claims and the enrichment record name no licence of the
    card that the file states; the record lists none that is not declared."""
    model = _model(tmp_path, own, f"[{', '.join(card)}]")
    graph = _graph(generate_model_sbom(model, enrich=True))
    declared = _declared(graph)
    assert added in declared and len(declared) == 2
    assert enriched_values(graph) == {"license": "gpl-3.0"}
    assert sorted(_licence_claims(graph)) == declared
    (record,) = _records(graph)
    agrees = [one for c in record["candidate"] for one in c.get("agrees", ())]
    assert len(agrees) == ("mit" in card)
    assert sorted(one["value"] for one in record["candidate"]) == declared
    (line,) = [ln for ln in capsys.readouterr().err.splitlines() if _CODE in ln]
    assert f"FILE={tmp_path.as_posix()}/README.md: " in line.replace("\\", "/")
    assert "the file states 'gpl-3.0', m.safetensors" in line
    held = AiModelMetadata(
        license=own,
        provenance={"license": claims_entry(card_field("license", own).claim)},
    )
    ReadmeEnricher().enrich(held, model_dir=tmp_path)
    assert held.extra_data.get("hf.license_raw") == raw


def test_a_card_with_one_licence_lists_not_several(tmp_path: Path) -> None:
    model = _model(tmp_path, "MIT", "apache-2.0")
    graph = _graph(generate_model_sbom(model, enrich=True))
    (package,) = (e for e in graph if e["type"] == "ai_AIPackage")
    assert "lists several licences" not in package["comment"]


def test_each_model_beside_one_card_has_its_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, model = _project(tmp_path)
    shutil.copyfile(model, model.with_name("other.safetensors"))
    graph = _graph(generate_project_sbom(root, offline=True))
    assert len(_records(graph)) == 2
    lines = [ln for ln in capsys.readouterr().err.splitlines() if _CODE in ln]
    assert ["other.safetensors" in ln for ln in sorted(lines)] == [False, True]


def test_an_unsafe_character_is_escaped_and_said_in_a_fragment(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One of the model file alone, which only the record's statement holds."""
    graph = _graph(enrich_model(_model(tmp_path, "Our \u202e terms", "mit")))
    assert _declared(graph) == ["MIT", r"Our \u202e terms"]
    err = capsys.readouterr().err
    assert "\u202e" not in err + "".join(map(str, graph))
    (line,) = [ln for ln in err.splitlines() if ln.endswith("[text-unsafe]")]
    assert "in license name, license simplelicensing_licenseText, statement" in line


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


_NAMED = "[apache-2.0, other]\nlicense_name: %s\nlicense_link: https://acme.example/L"


def test_an_other_beside_the_licence_of_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each licence of the card has the claim of its own keys, in the claims
    and in the record; a fragment declares the same."""
    model = _model(tmp_path / "x", "MIT", _NAMED % "Acme")
    base, fragment = tmp_path / "base.json", tmp_path / "fragment.json"
    generate_model_sbom(model, output_path=base)
    enrich_model(model, output_path=fragment)
    whole = _graph(generate_model_sbom(model, enrich=True))
    merged = _merged(tmp_path, monkeypatch, base, fragment)
    keys = ["#/license", "#/license_name", "#/license_link"]
    for graph in (whole, merged):
        assert _declared(graph) == [
            "Acme (https://acme.example/L)",
            "Apache-2.0",
            "MIT",
        ]
        (record,) = _records(graph)
        assert {one["value"]: one["location"] for one in record["candidate"]} == {
            "MIT": "#/__metadata__/modelspec.license",
            "Apache-2.0": "#/license",
            "Acme (https://acme.example/L)": keys,
        }


@pytest.mark.parametrize(
    ("name", "differs"), [("acme-license", False), ("Foo Terms", True)]
)
def test_a_converter_copies_the_name_alone(
    tmp_path: Path, name: str, differs: bool
) -> None:
    """A model file that states the card's ``license_name`` without its link
    agrees with it: only the other licence of the card is beside it."""
    model = _model(tmp_path, "Acme License", _NAMED % name)
    graph = _graph(generate_model_sbom(model, enrich=True))
    named = [f"{name} (https://acme.example/L)"] if differs else []
    assert _declared(graph) == sorted(["Acme License", "Apache-2.0", *named])


def test_a_password_in_a_link_is_not_said(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    card = (_NAMED % "Acme").replace("https://", "https://bob:FAKEpw12345@")
    graph = _graph(generate_model_sbom(_model(tmp_path, "MIT", card), enrich=True))
    assert len(_declared(graph)) == 3
    err = capsys.readouterr().err
    assert _CODE in err and "FAKEpw" not in err


def test_a_card_whose_licences_all_agree_with_the_file(tmp_path: Path) -> None:
    card = (_NAMED % "acme-license").replace("apache-2.0", "ACME license")
    graph = _graph(generate_model_sbom(_model(tmp_path, "Acme", card), enrich=True))
    assert _declared(graph) == ["Acme"]
    assert not _records(graph)
