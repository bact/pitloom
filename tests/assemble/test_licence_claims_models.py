# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence claims of a model, a dataset and a source file: on the element
that has the licence, one for each licence stated, and none on the licence
element or the relationship to it.

See also: tests/assemble/test_license_package_claims.py (a package),
tests/assemble/test_licence_lists_notes.py (which licence each reader takes).
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim_entry import claim_entry
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.provenance import ProvenanceConfig
from tests._assembling import build_model
from tests._author_routes import CREATED
from tests._claim_entries import file_entry, words_entry
from tests._root_licence import APACHE_TEXT, graph_of_sbom
from tests.assemble._licence_notes_models import (
    _dataset_directory,
    _hub,
    _hub_graph,
    _run_loom,
    _safetensors,
)
from tests.provenance_helpers import licence_claims

pytestmark = pytest.mark.platform  # files written and read

_Graph = list[dict[str, Any]]
_TAG = "SPDX-License-Identifier"
_STATED = {"asserter": "originator", "basis": "declared"}
_REPOSITORY = "https://huggingface.co/acme/model"


def _claims(graph: _Graph, kind: str, name: str | None = None) -> list[dict[str, Any]]:
    """The licence claims of the one element of type *kind* (named *name*);
    nothing else of the licence has any."""
    (element,) = [
        e for e in graph if e["type"] == kind and name in (None, e.get("name"))
    ]
    apart = {
        e["spdxId"]
        for e in graph
        if e["type"].startswith("simplelicensing_")
        or e.get("relationshipType", "").endswith("License")
    }
    assert apart
    assert not [e for e in graph if e["type"] == "Annotation" and e["subject"] in apart]
    return licence_claims(graph, element["spdxId"])


def _relationships(graph: _Graph) -> list[str]:
    kinds = [e.get("relationshipType", "") for e in graph]
    return sorted(k for k in kinds if k.endswith("License"))


def _card(location: str = "#/license", **more: str) -> dict[str, str]:
    return {
        "source": "README.md",
        "kind": "card",
        "location": location,
        **_STATED,
        **more,
    }


def test_a_model_files_licence_is_the_models_claim(tmp_path: Path) -> None:
    """With the value as recorded, and what changed it."""
    path = _safetensors(tmp_path, {"license": "Apache License 2.0"})
    sbom = generate_model_sbom(path, creation_metadata=CREATED)
    claim, concluded = _claims(graph_of_sbom(sbom), "ai_AIPackage")
    assert (concluded["asserter"], concluded["rule"]) == ("sbom-tool", "sole-statement")
    tool = claim.pop("tool")
    assert tool.startswith("licenseid ")
    assert claim == {
        "source": "m.safetensors",
        "kind": "artifact-content",
        "location": "#/__metadata__/license",
        "value": "Apache-2.0",
        "written": "Apache License 2.0",
        "change": ["respelled"],
        "resolution": claim["resolution"],
        **_STATED,
    }


def test_a_hub_card_gives_one_claim_for_each_licence(tmp_path: Path) -> None:
    graph = _hub_graph(tmp_path, {"license": ["mit", "other", "apache-2.0"]})
    found = _claims(graph, "ai_AIPackage")
    assert [c["value"] for c in found] == ["MIT", "Apache-2.0"]
    for claim in found:
        assert claim == _card(
            container=_REPOSITORY, value=claim["value"], change=claim["change"]
        )
    assert _relationships(graph) == ["hasDeclaredLicense"] * 2


@pytest.mark.parametrize(
    ("commit", "rule"), [("a" * 40, {}), (None, {"rule": "default-branch"})]
)
def test_a_hub_licence_file_is_a_match_of_its_text(
    tmp_path: Path, commit: str | None, rule: dict[str, str]
) -> None:
    """With the rule of the branch it was read at, when at no commit."""
    files = {"LICENSE": APACHE_TEXT}
    graph = _hub_graph(tmp_path, {"license": "other"}, files, commit=commit)
    claim, concluded = _claims(graph, "ai_AIPackage")
    assert concluded["rule"] == "sole-statement"
    assert claim.pop("tool").startswith("licenseid ")
    assert claim == {
        "source": "LICENSE",
        "kind": "package-file",
        "container": _REPOSITORY,
        "method": "matched",
        "technique": "license-text",
        "value": "Apache-2.0",
        **_STATED,
        **rule,
    }


def test_what_a_hub_card_says_beside_its_licence_is_the_cards(tmp_path: Path) -> None:
    """``license_name`` and a vague ``license``, kept as properties."""
    card = {"license": "other", "license_name": "tbd"}
    with _hub(card, {}, tmp_path):
        sbom = generate_model_sbom(
            "acme/model",
            creation_metadata=CREATED,
            provenance=ProvenanceConfig(detail="full"),
        )
    fields: dict[str, Any] = {}
    for element in graph_of_sbom(sbom):
        if element["type"] == "Annotation" and element["statement"].startswith("{"):
            held = json.loads(element["statement"]).get("field")
            fields.update(held if isinstance(held, dict) else {})
    assert fields["extra_data.hf.license_raw"] == _card(container=_REPOSITORY)
    assert fields["extra_data.hf.license_name"] == _card(
        "#/license_name", container=_REPOSITORY
    )


def test_an_enriched_licence_says_what_it_left_out(tmp_path: Path) -> None:
    path = _safetensors(tmp_path)
    (tmp_path / "README.md").write_bytes(b"---\nlicense: [MIT, other]\n---\n")
    sbom = generate_model_sbom(path, creation_metadata=CREATED, enrich=True)
    enriched, claim, _concluded = _claims(graph_of_sbom(sbom), "ai_AIPackage")
    assert enriched == claim  # of the enrichment run, and of the package
    assert "other" in claim["note"]
    assert claim == _card(value="MIT", note=claim["note"])


def test_a_file_tag_is_the_claim_of_its_file(tmp_path: Path) -> None:
    """Of each file, also where it shares the package's licence element, and
    of none that has no tag."""
    (tmp_path / "pyproject.toml").write_bytes(
        b'[project]\nname = "demo"\nversion = "1"\nlicense = "MIT"\n'
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
    )
    source = tmp_path / "src" / "demo"
    source.mkdir(parents=True)
    tags = {"__init__.py": "MIT", "b.py": "gpl-2.0", "c.py": "Foo Terms"}
    for name, tag in tags.items():
        (source / name).write_bytes(f"# {_TAG}: {tag}\nX = 1\n".encode())
    (source / "plain.py").write_bytes(b"X = 1\n")
    sbom = generate_project_sbom(
        tmp_path, extract_file_header=True, offline=True, creation_metadata=CREATED
    )
    graph = graph_of_sbom(sbom)
    found = {
        name: _claims(graph, "software_File", f"demo/{name}")
        for name in (*tags, "plain.py")
    }
    assert found.pop("plain.py") == []
    values = {"__init__.py": "MIT", "b.py": "GPL-2.0", "c.py": "Foo Terms"}
    for name, (claim,) in found.items():
        want = {
            "source": f"src/demo/{name}",
            "kind": "artifact-content",
            "location": _TAG,
            "value": values[name],
            **_STATED,
        }
        assert claim.items() >= want.items()
    mit = [e for e in graph if e.get("simplelicensing_licenseExpression") == "MIT"]
    assert len(mit) == 1  # shared with the package


def test_a_dataset_cards_licences_are_the_datasets_claims(tmp_path: Path) -> None:
    root = _dataset_directory(tmp_path)
    (root / "data" / "README.md").write_bytes(b"---\nlicense: [mit, isc]\n---\n")
    found = _claims(_run_loom(root), "dataset_DatasetPackage")
    assert [(c["value"], c["source"], c["location"]) for c in found] == [
        ("MIT", "data/README.md", "#/license"),
        ("ISC", "data/README.md", "#/license"),
    ]


def test_other_with_a_name_and_a_link_is_one_claim_of_the_keys(tmp_path: Path) -> None:
    root = _dataset_directory(tmp_path)
    (root / "data" / "README.md").write_bytes(
        b"---\nlicense: other\nlicense_name: Foo\nlicense_link: https://x.org/y\n---\n"
    )
    (claim,) = _claims(_run_loom(root), "dataset_DatasetPackage")
    assert claim["location"] == ["#/license", "#/license_name", "#/license_link"]
    assert claim["value"] == "Foo (https://x.org/y)"


@pytest.mark.parametrize("key", ["license", "sc:license"])
def test_a_croissant_licence_names_the_key_it_is_at(tmp_path: Path, key: str) -> None:
    root = _dataset_directory(tmp_path)
    (root / "data" / "README.md").unlink()
    (root / "c.json").write_text(json.dumps({"name": "data", key: "MIT"}))
    graph = _run_loom(root, croissant="c.json")
    (claim,) = _claims(graph, "dataset_DatasetPackage")
    assert (claim["source"], claim["location"]) == ("c.json", f"#/{key}")


def test_a_hub_datasets_licence_names_its_page(tmp_path: Path) -> None:
    graph = _hub_graph(tmp_path, {"datasets": ["acme/data"]})
    (claim,) = _claims(graph, "dataset_DatasetPackage")
    page = "https://huggingface.co/datasets/acme/data"
    assert claim.items() >= _card(container=page, value="Apache-2.0").items()


def test_a_script_that_states_a_licence_is_the_claims_source(tmp_path: Path) -> None:
    """With the function; the card's other licence is a claim beside it."""
    root = _dataset_directory(tmp_path)
    graph = _run_loom(root, license_declared="mit")
    claims = _claims(graph, "dataset_DatasetPackage")
    (claim,) = [c for c in claims if c["kind"] == "caller"]
    assert claim["location"] == "license_declared"
    assert claim["note"].startswith("function ")
    assert (claim["value"], claim["asserter"]) == ("MIT", "originator")


def _one(kind: str, entry: str | None, licence: str | None = "mit") -> _Graph:
    """The graph of a model, or a dataset, a library caller made."""
    provenance = {} if entry is None else {"license": entry}
    if kind == "ai_AIPackage":
        model = AiModelMetadata(name="m", license=licence, provenance=provenance)
    else:
        data = DatasetMetadata(name="d", license=licence, provenance=provenance)
        model = AiModelMetadata(
            name="m", datasets=[DatasetReference("trainedOn", metadata=data)]
        )
    return graph_of_sbom(build_model(model, CREATED).to_json())


_KINDS = pytest.mark.parametrize("kind", ["ai_AIPackage", "dataset_DatasetPackage"])


def _declared(graph: _Graph, kind: str) -> dict[str, Any]:
    """The claim of the one licence declared; a model's is concluded too."""
    claim, *concluded = _claims(graph, kind)
    of_model = ["hasConcludedLicense"] * (kind == "ai_AIPackage")
    assert [c["rule"] for c in concluded] == ["sole-statement"] * len(of_model)
    assert _relationships(graph) == [*of_model, "hasDeclaredLicense"]
    return claim


@_KINDS
def test_a_library_callers_words_are_the_note_of_its_claim(kind: str) -> None:
    graph = _one(kind, words_entry("license", "I asked"))
    assert _declared(graph, kind) == {
        "asserter": "sbom-author",
        "basis": "declared",
        "change": ["form"],
        "kind": "caller",
        "note": "I asked",
        "source": "tests/my.py",
        "value": "MIT",
    }


@_KINDS
def test_a_library_callers_own_claim_is_kept(kind: str) -> None:
    given = cm.Claim(
        field=cm.LICENSE_FIELD,
        source=cm.SourceRef(label="notes.txt", kind=cm.KIND_MANIFEST),
        asserter=cm.OTHER_PARTY,
        basis=cm.DECLARED,
    )
    claim = _declared(_one(kind, claim_entry(given)), kind)
    assert (claim["source"], claim["asserter"]) == ("notes.txt", "other-party")
    assert claim["value"] == "MIT"


@_KINDS
@pytest.mark.parametrize("entry", [None, " "], ids=["absent", "blank"])
def test_a_licence_given_with_no_entry_is_the_callers(
    kind: str, entry: str | None
) -> None:
    """Every reader records its source, so only a caller leaves it out."""
    claim = _declared(_one(kind, entry, "MIT License"), kind)
    assert claim.items() >= {
        "asserter": "sbom-author",
        "source": "tests/assemble/test_licence_claims_models.py",
        "location": "license",
        "written": "MIT License",
        "value": "MIT",
    }.items()  # fmt: skip
    assert "note" not in claim


@_KINDS
@pytest.mark.parametrize("entry", [None, " "], ids=["absent", "blank"])
def test_no_claim_is_made_up_where_no_script_called(
    kind: str, entry: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "pitloom.core.invocation.find_caller_file", lambda *_: threading.__file__
    )
    graph = _one(kind, entry)
    assert _claims(graph, kind) == []
    assert _relationships(graph) == ["hasDeclaredLicense"]


@_KINDS
def test_an_entry_with_no_licence_is_dropped(kind: str) -> None:
    """Nothing of the SBOM is what it states."""
    graph = _one(kind, file_entry("x"), None)
    assert not [e for e in graph if '"license"' in e.get("statement", "")]
    assert _relationships(graph) == []


@pytest.mark.parametrize("order", [1, -1], ids=["family-first", "member-first"])
def test_a_datasets_family_is_a_claim_beside_its_members(order: int) -> None:
    """Whichever reference is read first."""
    stated = {"a.json": "BSD License", "b.json": "BSD-3-Clause"}
    datasets = []
    for source, licence in list(stated.items())[::order]:
        entry = file_entry(source)
        data = DatasetMetadata("d", license=licence, provenance={"license": entry})
        datasets.append(DatasetReference("trainedOn", metadata=data))
    model = AiModelMetadata(name="m", datasets=datasets)
    graph = graph_of_sbom(build_model(model, CREATED).to_json())
    found = _claims(graph, "dataset_DatasetPackage")
    assert [(c["value"], c["source"]) for c in found] == [
        ("BSD-3-Clause", "b.json"),
        ("BSD License", "a.json"),
    ]
    assert _relationships(graph) == ["hasDeclaredLicense"]
