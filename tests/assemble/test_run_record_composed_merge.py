# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entries of composed identifiers through folds: of another commit's
model, a base model's stub, a renamed model, a default with a word of a later
Pitloom, and in a merge of a merged SBOM.

See also: tests/assemble/test_run_record_composed.py (the two defaults),
tests/assemble/test_run_record_write_out.py (the entry of the hashes).
"""

# pylint: disable=redefined-outer-name

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import FIELDS_SCHEMA_V2
from tests.assemble.test_run_record_composed import (
    _HUB_PAGE,
    _PURL,
    _URL,
    _composed,
    _edit,
    _entries,
    _Graph,
    _hub,
    _lines,
    _packages,
    _scoped,
)
from tests.assemble.test_run_record_remerge import _merge, _other, _runs, _vu_entry

pytestmark = pytest.mark.platform  # wheels and fragments on disk

#: The ``safe`` and ``all`` runs of one wheel.
runs = _runs

_NEW = "Metadata provenance/2: "


def _model(graph: _Graph, name: str = "o/m") -> dict[str, Any]:
    (found,) = [
        e for e in graph if e["type"] == "ai_AIPackage" and e.get("name") == name
    ]
    return dict(found)


@pytest.fixture(name="hub", scope="module")
def _hub_runs() -> dict[str, _Graph]:
    """Runs of the Hub model of one element id: ``a`` and ``full`` of one
    commit, ``b`` and ``b-full`` of another."""
    first = _hub()
    namespace = _model(first)["spdxId"].split("#")[0]
    found = {"a": first, "full": _hub("full")}
    for name, detail in (("b", "minimal"), ("b-full", "full")):
        graph = _hub(detail, sha="2" * 40)
        own = _model(graph)["spdxId"].split("#")[0]
        assert own != namespace
        found[name] = json.loads(json.dumps(graph).replace(own, namespace))
    return found


def _state(graph: _Graph, name: str = "o/m") -> tuple[Any, ...]:
    """Of the model: its purl, whether a scope holds it, its entries of the
    composed identifiers in each form, and its comment."""
    model = _model(graph, name)
    spdx_id = model["spdxId"]
    return (
        model["software_packageUrl"],
        spdx_id in _scoped(graph),
        *(_entries(graph, spdx_id, f) for f in (_PURL, _URL)),
        *(_lines(graph, spdx_id, f) for f in (_PURL, _URL)),
        model.get("comment"),
    )


def _steps(folder: Path, inputs: dict[str, _Graph], steps: list[Any]) -> _Graph:
    """The merge of *steps*: names of *inputs*, a list being a merge first."""
    parts = {}
    for index, step in enumerate(steps):
        nested = isinstance(step, list)
        parts[f"f{index}"] = (
            _steps(folder / f"s{index}", inputs, step) if nested else inputs[step]
        )
    folder.mkdir(parents=True, exist_ok=True)
    return _merge(folder / "m", **parts)


@pytest.mark.parametrize(
    ("steps", "sha", "scoped"),
    [
        (["b", ["a", "full"]], "2", True),
        ([["a", "full"], "b"], "1", False),
        (["a", ["a", "full"]], "1", False),
        (["b", ["a", "full"], "b-full"], "2", False),
        ([["b", ["a", "full"]], "b-full"], "2", False),
        ([["a", "full"], ["b", "b-full"]], "1", False),
    ],
    ids=[
        "other-first",
        "other-last",
        "same-first",
        "then-another",
        "nested",
        "two-merges",
    ],
)
def test_an_entry_of_another_commit_goes(
    steps: list[Any], sha: str, scoped: bool, hub: dict[str, _Graph], tmp_path: Path
) -> None:
    """The purl kept is what the entry names, or the scope covers it; merging
    at once and in steps end the same."""

    def flat(names: list[Any]) -> list[str]:
        return [n for s in names for n in (flat(s) if isinstance(s, list) else [s])]

    merged = _steps(tmp_path / "steps", hub, steps)
    purl, in_scope, purls, pages, *_ = state = _state(merged)
    assert (purl, in_scope) == (f"pkg:huggingface/o/m@{sha * 40}", scoped)
    assert purls == ([] if scoped else [_composed(purl)])
    assert pages == ([] if scoped else [_composed(_HUB_PAGE)])
    assert state == _state(_steps(tmp_path / "once", hub, flat(steps)))


def test_a_comment_of_nothing_but_entries_that_go_goes(
    hub: dict[str, _Graph], tmp_path: Path
) -> None:
    """No empty comment is left where the entries were all it held."""
    earlier = _steps(tmp_path / "earlier", hub, ["a", "full"])
    spdx_id = _model(earlier)["spdxId"]
    lines = [line for f in (_PURL, _URL) for line in _lines(earlier, spdx_id, f)]
    assert lines
    other = json.loads(json.dumps(hub["b"]))
    for element in (*earlier, *other):
        if element.get("spdxId") == spdx_id:
            element.pop("comment", None)
    next(e for e in earlier if e.get("spdxId") == spdx_id)["comment"] = "\n".join(lines)
    merged = _merge(tmp_path / "m", a=other, b=earlier)
    assert "comment" not in _model(merged)


@pytest.mark.parametrize(
    "more",
    [
        {"asserter": "user"},
        {"note": "n"},
        {"source": "x", "kind": "manifest"},
        {"tool": "t"},
        None,
    ],
    ids=["user", "note", "source", "tool", "not-alone"],
)
def test_an_entry_no_merge_wrote_out_stays(
    more: dict[str, str] | None, hub: dict[str, _Graph], tmp_path: Path
) -> None:
    """Of the same field and of a value the element does not hold."""
    graph = json.loads(json.dumps(hub["a"]))
    model = _model(graph)
    claim = {**_composed(model["software_packageUrl"]), **(more or {})}
    field: dict[str, Any] = {_PURL: claim}
    if more is None:
        field["name"] = {"asserter": "user", "basis": "declared"}
    like = next(e for e in graph if '"kind":"fields"' in e.get("statement", ""))
    statement = {"schema": FIELDS_SCHEMA_V2, "kind": "fields", "field": field}
    held = {
        **like,
        "spdxId": f"{model['spdxId']}-held",
        "subject": model["spdxId"],
        "statement": canonical_json(statement),
    }
    merged = _merge(tmp_path / "m", a=hub["b"], b=[*graph, held])
    assert _model(merged)["software_packageUrl"].endswith("2" * 40)
    assert _entries(merged, model["spdxId"], _PURL) == [claim]


def test_a_base_model_has_no_page_of_its_own(tmp_path: Path) -> None:
    """Its URL is the one a source states: no default is written out of it."""
    minimal, full = (_hub(d, base_model="a/b") for d in ("minimal", "full"))
    stub = _model(minimal, "a/b")
    assert stub["externalRef"][0]["locator"] == ["https://huggingface.co/a/b"]
    merged = _merge(tmp_path / "m", a=minimal, b=full)
    kept = _model(merged, "a/b")["spdxId"]
    assert kept not in _scoped(merged)
    assert not _entries(merged, kept, _URL) and not _lines(merged, kept, _URL)
    model = _model(merged)["spdxId"]
    assert _entries(merged, model, _URL) == [_composed(_HUB_PAGE)]


def _unrecorded(graph: _Graph) -> _Graph:
    """A copy of *graph* with no Annotation, so no run record."""
    out: _Graph = json.loads(json.dumps(graph))
    return [e for e in out if e["type"] != "Annotation"]


def _pageless(graph: _Graph) -> _Graph:
    """A copy of *graph* whose model has no page."""
    out: _Graph = json.loads(json.dumps(graph))
    (model,) = [e for e in out if e["type"] == "ai_AIPackage"]
    del model["externalRef"]
    return out


def _renamed(graph: _Graph) -> _Graph:
    """*graph* with its model under another name, no run record and no
    provenance, as another tool copies it."""
    out = _unrecorded(graph)
    (model,) = [e for e in out if e["type"] == "ai_AIPackage"]
    model.update(name="Renamed")
    model.pop("comment", None)
    return out


@pytest.mark.parametrize(
    ("steps", "scoped"),
    [
        (["renamed", "a"], True),
        ([["renamed", "a"]], True),
        (["renamed", "a", "full"], False),
        ([["renamed", "a"], "full"], False),
        (["renamed", ["a", "full"]], False),
        (["renamed", "a", "copy"], True),
        ([["renamed", "a"], "copy"], True),
        (["renamed", "a", "pageless"], True),
    ],
    ids=[
        "one-run",
        "one-run-again",
        "two-runs",
        "steps",
        "merged-second",
        "then-a-copy",
        "steps-then-a-copy",
        "then-a-run-without-the-page",
    ],
)
def test_a_renamed_hub_model_keeps_the_entry_of_its_page(
    steps: list[Any], scoped: bool, hub: dict[str, _Graph], tmp_path: Path
) -> None:
    """Its name no longer says the page is its own, so the entry does, also
    in the scope of the one run."""
    inputs = {
        **hub,
        "renamed": _renamed(hub["a"]),
        "copy": _unrecorded(hub["a"]),
        "pageless": _pageless(hub["full"]),
    }
    merged = _steps(tmp_path / "s", inputs, steps)
    purl, in_scope, purls, pages, _, lines, _ = _state(merged, "Renamed")
    assert in_scope is scoped
    assert purls == ([] if scoped else [_composed(purl)])
    assert pages == [_composed(_HUB_PAGE)]
    assert len(lines) == 1


def test_a_renamed_models_page_tells_that_both_runs_reach_it(
    hub: dict[str, _Graph], tmp_path: Path
) -> None:
    """The entry an earlier merge wrote says the page is composed, as a
    default does: in steps the model leaves both scopes, as at once."""
    inputs = {**hub, "renamed": _renamed(hub["a"])}
    steps = _steps(tmp_path / "s", inputs, ["full", ["renamed", "a"]])
    once = _steps(tmp_path / "o", inputs, ["full", "renamed", "a"])
    assert _state(steps) == _state(once)
    assert _model(once)["spdxId"] not in _scoped(once)


@pytest.mark.parametrize("run", ["none", "later-word"])
def test_a_page_no_readable_default_is_of_gets_no_entry(
    run: str, hub: dict[str, _Graph], tmp_path: Path
) -> None:
    """The renamed model alone, and with a run whose default is not read whole."""

    def newer(default: dict[str, Any]) -> None:
        default[_URL]["technique"] = "later-technique"

    parts = {"a": _renamed(hub["a"])}
    if run == "later-word":
        parts["b"] = _edit(hub["a"], newer)
    merged = _merge(tmp_path / "m", **parts)
    model = _model(merged, "Renamed")
    assert not _entries(merged, model["spdxId"], _URL)
    assert not _lines(merged, model["spdxId"], _URL)


@pytest.mark.parametrize(
    ("later", "written"), [(_PURL, _URL), (_URL, _PURL)], ids=["purl", "page"]
)
def test_a_later_word_in_one_default_leaves_the_others(
    later: str, written: str, hub: dict[str, _Graph], tmp_path: Path
) -> None:
    def newer(default: dict[str, Any]) -> None:
        default[later]["technique"] = "later-technique"

    first, second = (_edit(hub[name], newer) for name in ("a", "full"))
    merged = _merge(tmp_path / "m", a=first, b=second)
    spdx_id = _model(merged)["spdxId"]
    assert spdx_id not in _scoped(merged)
    assert not _entries(merged, spdx_id, later)
    assert len(_entries(merged, spdx_id, written)) == 1


def test_a_later_word_in_the_purls_default_leaves_the_hashes(
    runs: dict[str, _Graph], tmp_path: Path
) -> None:
    def newer(default: dict[str, Any]) -> None:
        default[_PURL]["technique"] = "later-technique"

    merged = _merge(
        tmp_path / "m", a=_edit(runs["safe"], newer), b=_edit(runs["all"], newer)
    )
    hashed = [
        e
        for e in merged
        if e["type"] in ("software_File", "ai_AIPackage") and e.get("verifiedUsing")
    ]
    assert {e["type"] for e in hashed} == {"software_File", "ai_AIPackage"}
    for element in hashed:
        entry = _vu_entry(merged, element["spdxId"])
        assert entry is not None and entry["basis"] == "measured"
    for element in _packages(merged):
        assert not _entries(merged, element["spdxId"], _PURL)


@pytest.mark.parametrize(
    ("asked", "sha"),
    [("o/m", None), ("O/M", "1" * 40), ("old/m", "1" * 40)],
    ids=["no-commit", "letter-case", "moved"],
)
def test_the_page_and_purl_of_a_hub_model_are_written_as_composed(
    asked: str, sha: str | None, tmp_path: Path
) -> None:
    first, second = (_hub(d, asked=asked, sha=sha) for d in ("minimal", "full"))
    merged = _merge(tmp_path / "m", a=first, b=second)
    (model,) = [e for e in merged if e["type"] == "ai_AIPackage"]
    spdx_id, purl = model["spdxId"], model["software_packageUrl"]
    assert purl.endswith(f"@{sha}") is (sha is not None)
    assert _entries(merged, spdx_id, _PURL) == [_composed(purl)]
    page = f"https://huggingface.co/{model['name']}"
    assert model["externalRef"][-1]["locator"] == [page]
    assert _entries(merged, spdx_id, _URL) == [_composed(page)]


def test_a_merge_with_one_of_its_inputs_leaves_no_model_in_scope(
    hub: dict[str, _Graph], tmp_path: Path
) -> None:
    """The entries tell that an earlier merge took it out, with no hash."""
    merged = _steps(tmp_path / "s", hub, [["a", "full"], "a"])
    assert "verifiedUsing" not in _model(merged)
    assert _state(merged) == _state(_steps(tmp_path / "o", hub, ["a", "full"]))
    assert _model(merged)["spdxId"] not in _scoped(merged)


def test_each_entry_takes_both_forms_where_the_document_has_none(
    hub: dict[str, _Graph], tmp_path: Path
) -> None:
    """The first entry written gives the next no form."""

    def bare(graph: _Graph) -> _Graph:
        return [
            {k: v for k, v in e.items() if k != "comment"}
            for e in graph
            if '"kind":"fields"' not in e.get("statement", "")
        ]

    merged = _merge(tmp_path / "m", a=bare(hub["a"]), b=bare(hub["full"]))
    spdx_id = _model(merged)["spdxId"]
    for field in (_PURL, _URL):
        assert len(_entries(merged, spdx_id, field)) == 1
        assert len(_lines(merged, spdx_id, field)) == 1


@pytest.mark.parametrize(
    "others",
    [["safe"], ["all"], [["safe", "all"]]],
    ids=["same-readers", "other-readers", "two-merged"],
)
def test_a_run_that_lacks_the_purl_does_not_take_the_model_out(
    others: list[Any], runs: dict[str, _Graph], tmp_path: Path
) -> None:
    """The model of the first keeps its purl, which its own run covers; the
    second's record, whose run composed none, does not reach it, and an entry
    of the hashes two such runs left goes: the scope covers them."""

    def lacking(graph: _Graph) -> _Graph:
        out: _Graph = json.loads(json.dumps(graph))
        (other,) = [e for e in out if e["type"] == "ai_AIPackage"]
        assert other.pop("software_packageUrl")
        # A setting tells the records of one run apart.
        for element in out:
            if '"kind":"run"' in element.get("statement", ""):
                statement = json.loads(element["statement"])
                statement["setting"]["provenance_detail"] = "full"
                element["statement"] = canonical_json(statement)
        return out

    inputs = {name: lacking(graph) for name, graph in runs.items()}
    inputs["whole"] = runs["safe"]
    merged = _steps(tmp_path / "s", inputs, ["whole", *others])
    (model,) = [e for e in merged if e["type"] == "ai_AIPackage"]
    spdx_id = model["spdxId"]
    assert model["software_packageUrl"] and spdx_id in _scoped(merged)
    assert not _entries(merged, spdx_id, _PURL) and not _lines(merged, spdx_id, _PURL)
    assert _vu_entry(merged, spdx_id) is None


_LOOM = (
    "verified_using: Source: x | Kind: artifact-content | Asserter: sbom-tool | "
    "Tool: pitloom.loom | Method: derived | Technique: content-hash | "
    "Basis: measured | Value: sha256:00"
)
_OWN = (
    "verified_using: Source: mine | Kind: artifact-content | Asserter: user | "
    "Basis: declared | Value: sha256:00"
)


@pytest.mark.parametrize(
    ("held", "written"),
    [
        ([_LOOM], True),
        ([_LOOM, _OWN], False),
        ([_OWN, _LOOM], False),
        ([_LOOM.replace("content-hash", "merkle-root")], False),
    ],
    ids=["loom", "loom-and-own", "own-and-loom", "a-tools-other-words"],
)
def test_a_loom_entry_beside_another_does_not_let_one_be_written(
    held: list[str], written: bool, runs: dict[str, _Graph], tmp_path: Path
) -> None:
    graph: _Graph = json.loads(json.dumps(runs["safe"]))
    file = next(
        e for e in graph if e["type"] == "software_File" and e.get("verifiedUsing")
    )
    file["comment"] = "\n".join(_NEW + line for line in held)
    merged = _merge(tmp_path / "m", a=graph, b=_other(file["spdxId"]))
    kept = next(e for e in merged if e.get("spdxId") == file["spdxId"])
    assert len(kept["verifiedUsing"]) > len(file["verifiedUsing"])
    assert kept["comment"].startswith(file["comment"])
    assert (kept["comment"] != file["comment"]) is written
