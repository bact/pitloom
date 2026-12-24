# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""An enrichment fragment of one of several models of one name: with no ID
registry nothing says which, so its base models are not drawn on another.

See also: tests/assemble/test_fragments_base_stubs.py (one model of a name).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests._author_routes import isolate
from tests._spdx3_validate import assert_spdx3_valid

from ._base_model_projects import (
    HF,
    Model,
    edges,
    gguf_project,
    graph_of,
    loom,
    loom_merges,
    merge_all,
    packages,
)

pytestmark = pytest.mark.platform  # files written, read and merged

_CODE = "field-not-recordable/fragment-merge"
_CARD = "base_model: org/{}\nbase_model_relation: {}\ndatasets: [org/d]\n"


def _named(first: str, second: str) -> list[Model]:
    """Two models, one of a GGUF base model and one of a card's."""
    entry = {"name": "A", "organization": "Org", "repo_url": f"{HF}/org/a"}
    return [
        Model(first, [entry], _CARD.format("a", "finetune")),
        Model(second, [], _CARD.format("b", "adapter")),
    ]


def _warned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", "") == _CODE
    ]


@pytest.fixture(name="here")
def _here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    pytest.importorskip("gguf")
    isolate(tmp_path, monkeypatch)
    return tmp_path


@pytest.mark.parametrize("enriched", [[1], [0, 1]], ids=["second", "both"])
def test_no_model_takes_another_s_base_model(
    here: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    enriched: list[int],
) -> None:
    base, merges = merge_all(here, monkeypatch, _named("m", "m"), enriched)
    said = _warned(caplog)
    assert len(said) == len(merges)  # once a merge, not once a fragment
    assert "several models are named m;" in said[0]
    assert "use an ID registry" in said[0]
    agents = [e["name"] for e in graph_of(base) if e["type"] == "Agent"]
    for merged in merges:
        assert edges(merged) == edges(base) == [("m", "org/a", "", "")]
        assert packages(merged) == packages(base), merged.name
        graph = graph_of(merged)
        assert not [e for e in graph if e.get("relationshipType") == "dependsOn"]
        assert [e["name"] for e in graph if e["type"] == "Agent"] == agents
    assert_spdx3_valid(merges[0])


@pytest.mark.parametrize(
    ("names", "registry"), [(("m", "m"), True), (("m", "m-2"), False)], ids=str
)
def test_a_model_the_fragment_tells_apart_has_its_base_models(
    here: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    names: tuple[str, str],
    registry: bool,
) -> None:
    ids = ("--id-registry", here / "ids.json") if registry else ()
    _, merges = merge_all(here, monkeypatch, _named(*names), [0, 1], *ids)
    for merged in merges:
        assert edges(merged) == [
            (names[0], "org/a", "", "derivation: finetune"),
            (names[1], "org/b", "", "derivation: adapter"),
        ], merged.name
    assert _warned(caplog) == []


def _parts(here: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """The SBOM of two models of one name, and the second's fragment."""
    files = gguf_project(here / "p", _named("m", "m"))
    base, part = here / "base.json", here / "part.json"
    loom(monkeypatch, "project", here / "p", "-o", base)
    loom(monkeypatch, "enrich", files[1], "--project-dir", here / "p", "-o", part)
    return base, part


def test_a_merged_fragment_is_still_one(
    here: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Merged alone before: its SBOM roots the base model's package."""
    base, part = _parts(here, monkeypatch)
    folder = here / "alone"
    folder.mkdir()
    (folder / "0.json").write_bytes(part.read_bytes())
    table = json.loads(part.read_text("utf-8"))["@graph"]
    model = next(e["subject"] for e in table if e["type"] == "Annotation")
    # What the fragment is of is in it: the merge needs every end.
    (folder / "1.json").write_bytes(base.read_bytes())
    alone = here / "alone.json"
    loom(monkeypatch, "merge", folder, "-o", alone)
    assert model in alone.read_text("utf-8")
    for merged in loom_merges(here, monkeypatch, [alone, part]):
        assert edges(merged) == edges(base), merged.name
    assert _warned(caplog)


@pytest.mark.parametrize("rooted", [False, True], ids=["plain", "rooted"])
def test_what_else_a_fragment_says_stays(
    here: Path, monkeypatch: pytest.MonkeyPatch, rooted: bool
) -> None:
    """Of a note about its relationship and a root, only what is of an
    element that is left out goes."""
    base, part = _parts(here, monkeypatch)
    held = json.loads(part.read_text("utf-8"))
    graph: list[dict[str, Any]] = held["@graph"]
    (edge,) = (e for e in graph if e.get("relationshipType") == "descendantOf")
    info = {"creationInfo": edge["creationInfo"]}
    note = {"type": "Annotation", "annotationType": "other", **info}
    graph.append(
        {**note, "spdxId": "https://ex.org/n#1", "subject": edge["spdxId"]}
        | {"statement": "about the relationship"}
    )
    (stub,) = (e for e in graph if e["type"] == "ai_AIPackage")
    if rooted:
        document = {"type": "SpdxDocument", "spdxId": "https://ex.org/n"}
        (tool, *_) = (e["spdxId"] for e in graph if e["type"] == "Tool")
        roots = {"rootElement": [stub["spdxId"], tool], "profileConformance": ["core"]}
        graph.append({**document, **roots, **info})
    part.write_text(json.dumps(held), "utf-8")
    for merged in loom_merges(here, monkeypatch, [base, part]):
        assert edges(merged) == edges(base), merged.name
        assert packages(merged) == packages(base), merged.name
        assert "about the relationship" not in merged.read_text("utf-8")
        (made,) = {e["type"] for e in graph_of(merged) if e.get("name") == "org/d"}
        assert made == "dataset_DatasetPackage"


def test_a_base_model_another_relationship_names_stays(
    here: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What the fragment says of two base models is of no described one."""
    base, part = _parts(here, monkeypatch)
    held = json.loads(part.read_text("utf-8"))
    graph: list[dict[str, Any]] = held["@graph"]
    (stub,) = (e for e in graph if e["type"] == "ai_AIPackage")
    (edge,) = (e for e in graph if e.get("relationshipType") == "descendantOf")
    other = {**stub, "spdxId": "https://ex.org/n#root", "name": "org/root"}
    ends = {"from": stub["spdxId"], "to": [other["spdxId"]], "comment": "by hand"}
    graph += [other, {**edge, **ends, "spdxId": "https://ex.org/n#1"}]
    part.write_text(json.dumps(held), "utf-8")
    want = sorted([*edges(base), ("org/b", "org/root", "", "by hand")])
    for merged in loom_merges(here, monkeypatch, [base, part]):
        assert edges(merged) == want, merged.name


def _enrichment_note(held: dict[str, Any]) -> dict[str, Any]:
    graph: list[dict[str, Any]] = held["@graph"]
    (note,) = (e for e in graph if "/enrichment/2" in e.get("statement", ""))
    return note


def test_an_enrichment_record_of_the_older_schema_is_one(
    here: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    base, part = _parts(here, monkeypatch)
    held = json.loads(part.read_text("utf-8"))
    schema = "https://bact.github.io/pitloom/provenance/enrichment/1"
    old = {"changes": [], "kind": "enrichment", "schema": schema}
    _enrichment_note(held)["statement"] = json.dumps(old)
    part.write_text(json.dumps(held), "utf-8")
    merges = loom_merges(here, monkeypatch, [base, part])
    for merged in merges:
        assert edges(merged) == edges(base), merged.name
    assert len(_warned(caplog)) == len(merges)


def test_a_statement_that_is_no_enrichment_is_drawn(
    here: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Written by hand, of the id read in the SBOM."""
    base, part = _parts(here, monkeypatch)
    held = json.loads(part.read_text("utf-8"))
    _enrichment_note(held)["statement"] = "said by hand"
    part.write_text(json.dumps(held), "utf-8")
    for merged in loom_merges(here, monkeypatch, [base, part]):
        assert ("m", "org/b", "", "derivation: adapter") in edges(merged)
    assert _warned(caplog) == []


def _statements(edge: str, tool: str, case: str) -> list[dict[str, Any]]:
    """Elements added by hand that name the relationship *edge*; the id of
    each ends in ``gone`` or ``kept``."""
    url = "https://ex.org/n#"
    about = {"type": "Relationship", "relationshipType": "other"}
    note = {"type": "Annotation", "annotationType": "other", "statement": "x"}
    cases: dict[str, list[dict[str, Any]]] = {
        "to": [{**about, "spdxId": f"{url}gone", "from": tool, "to": [edge]}],
        "from": [{**about, "spdxId": f"{url}gone", "from": edge, "to": [tool]}],
        "note-of-note": [
            {**note, "spdxId": f"{url}b-gone", "subject": f"{url}a-gone"},
            {**note, "spdxId": f"{url}a-gone", "subject": edge},
        ],
        "one-of-two": [
            {**about, "spdxId": f"{url}kept", "from": tool, "to": [edge, tool]}
        ],
        "bundle": [
            {
                "type": "Bundle",
                "spdxId": f"{url}kept",
                "element": [edge, tool],
                "rootElement": [tool],
                "profileConformance": ["core"],
            }
        ],
    }
    return cases[case]


@pytest.mark.parametrize("case", ["to", "from", "note-of-note", "one-of-two", "bundle"])
def test_nothing_left_names_what_is_left_out(
    here: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    base, part = _parts(here, monkeypatch)
    held = json.loads(part.read_text("utf-8"))
    graph: list[dict[str, Any]] = held["@graph"]
    (edge,) = (e for e in graph if e.get("relationshipType") == "descendantOf")
    (tool, *_) = (e["spdxId"] for e in graph if e["type"] == "Tool")
    made = _statements(edge["spdxId"], tool, case)
    graph += [{**e, "creationInfo": edge["creationInfo"]} for e in made]
    part.write_text(json.dumps(held), "utf-8")
    kept = {e["spdxId"] for e in made if e["spdxId"].endswith("kept")}
    for merged in loom_merges(here, monkeypatch, [base, part]):
        ids = {e.get("spdxId") for e in graph_of(merged)}
        assert {i for i in ids if str(i).startswith("https://ex.org/n#")} == kept
        assert edge["spdxId"] not in merged.read_text("utf-8")
        assert edges(merged) == edges(base), merged.name


def test_a_relationship_added_by_hand_stays(
    here: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only what the enrichment drew is of an unsettled model."""
    base, part = _parts(here, monkeypatch)
    held = json.loads(part.read_text("utf-8"))
    graph: list[dict[str, Any]] = held["@graph"]
    (edge,) = (e for e in graph if e.get("relationshipType") == "descendantOf")
    by_hand = {"relationshipType": "other", "comment": "by hand"}
    graph.append({**edge, **by_hand, "spdxId": "https://ex.org/n#1"})
    part.write_text(json.dumps(held), "utf-8")
    for merged in loom_merges(here, monkeypatch, [base, part]):
        (stays,) = (e for e in graph_of(merged) if e.get("comment") == "by hand")
        assert stays["from"] == edge["from"]
        assert edges(merged) == edges(base), merged.name
