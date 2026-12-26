# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The run record's two defaults of composed identifiers, ``package_url``
and ``extra_data.hf.url``: what is written, which record a merge adopts,
which elements each default covers, and the entries a merge writes out when
an element leaves its scope.

See also: tests/assemble/test_run_record.py (the record),
tests/assemble/test_run_record_composed_merge.py (merges of merges, base
models, renamed models),
tests/assemble/test_run_record_one_scope.py (the hashes of the same).
"""

# pylint: disable=redefined-outer-name

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom, generate_model_sbom
from pitloom.assemble.spdx3._run_record import (
    add_run_record,
    composed_claim,
    run_statement,
)
from pitloom.assemble.spdx3._run_record_check import run_record_is_valid
from pitloom.assemble.spdx3._run_record_values import covered_fields, held_values
from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json
from pitloom.core.creation import CreationMetadata
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import composed_entry
from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.run_settings import RunSettings
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests.assemble.test_run_record_remerge import _merge, _other, _runs
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
)

pytestmark = pytest.mark.platform  # wheels and fragments on disk

#: The ``safe`` and ``all`` runs of one wheel.
runs = _runs

_Graph = list[Any]
_PURL = "package_url"
_URL = "extra_data.hf.url"
_HUB_PAGE = "https://huggingface.co/o/m"


def _record(graph: _Graph) -> dict[str, Any]:
    (found,) = [e for e in graph if '"kind":"run"' in e.get("statement", "")]
    statement: dict[str, Any] = json.loads(found["statement"])
    return statement


def _edit(graph: _Graph, edit: Callable[[dict[str, Any]], object]) -> _Graph:
    """*graph* with the ``default`` of its run record changed by *edit*."""
    out: _Graph = json.loads(json.dumps(graph))
    for element in out:
        if '"kind":"run"' in element.get("statement", ""):
            statement = json.loads(element["statement"])
            edit(statement["default"])
            element["statement"] = canonical_json(statement)
    return out


def _before_this_default(graph: _Graph) -> _Graph:
    """*graph* as written before there was a default for an identifier."""

    def strip(default: dict[str, Any]) -> None:
        del default[_PURL], default[_URL]

    return _edit(graph, strip)


def _packages(graph: _Graph) -> _Graph:
    return [e for e in graph if e.get("software_packageUrl")]


def _entries(graph: _Graph, spdx_id: str, field: str) -> list[dict[str, Any]]:
    """Each entry of *field* in the Annotations of *spdx_id*."""
    found = []
    for element in graph:
        if element.get("type") == "Annotation" and element.get("subject") == spdx_id:
            claims = json.loads(element["statement"]).get("field", {})
            if isinstance(claims, dict) and field in claims:
                found.append(claims[field])
    return found


def _lines(graph: _Graph, spdx_id: str, field: str) -> list[str]:
    element = next(e for e in graph if e.get("spdxId") == spdx_id)
    start = f"Metadata provenance/2: {field}: "
    return [x for x in element.get("comment", "").split("\n") if x.startswith(start)]


def _composed(value: str) -> dict[str, str]:
    return {
        "asserter": "sbom-tool",
        "basis": "inferred",
        "method": "synthesized",
        "technique": "identifier-composition",
        "value": value,
    }


def _scoped(graph: _Graph) -> set[str]:
    """The ids the scopes of the run records of *graph* name."""
    ids = {e["spdxId"] for e in graph if "spdxId" in e}
    found: set[str] = set()
    for element in graph:
        if '"kind":"run"' not in element.get("statement", ""):
            continue
        scope = json.loads(element["statement"])["scope"]
        namespace = scope.get("namespace", "\0")
        found |= {i for i in ids if i == namespace or i.startswith(namespace + "#")}
        found |= set(scope.get("element", ()))
    return found


def _hub(
    detail: str = "minimal",
    *,
    asked: str = "o/m",
    sha: str | None = "1" * 40,
    base_model: str | None = None,
) -> _Graph:
    """The SBOM of the Hub model ``o/m``, *asked* for by that id, at *sha*."""
    info: dict[str, Any] = {"id": "o/m", "author": "o", "tags": []}
    if sha is not None:
        info["sha"] = sha
    card = _make_card_data(base_model=base_model)
    with _patch_hf_calls(hub_info=info, card_data=card):
        sbom = generate_model_sbom(
            asked,
            creation_metadata=CreationMetadata(
                creation_datetime="2026-11-10T00:00:00Z"
            ),
            provenance=ProvenanceConfig(detail=detail, format="both"),
        )
    graph: _Graph = json.loads(sbom)["@graph"]
    return graph


def test_a_composed_identifier_has_no_entry_of_its_own() -> None:
    graph = _hub("full")
    (model,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    assert model["software_packageUrl"].startswith("pkg:huggingface/o/m@")
    assert model["externalRef"][-1]["locator"] == [_HUB_PAGE]
    fields = {
        field
        for e in graph
        if e.get("subject") == model["spdxId"]
        for field in json.loads(e["statement"]).get("field", {})
    }
    assert "extra_data.hf.model_id" in fields
    assert not fields & {"extra_data", _URL, _PURL}
    default = _record(graph)["default"]
    assert default[_URL]["applies_to"] == ["model"]
    assert default[_PURL]["applies_to"] == ["dataset", "model", "package"]
    assert model["spdxId"] in _scoped(graph)


@pytest.mark.parametrize(
    "element",
    [spdx3.software_Package, spdx3.dataset_DatasetPackage],
    ids=["package", "dataset"],
)
def test_the_scope_names_an_element_only_a_composed_default_holds_for(
    element: type[spdx3.software_Package],
) -> None:
    """One whose id is outside the document's namespace, as a registry gives."""
    info = spdx3.CreationInfo(specVersion="3.0.1")
    exporter = Spdx3JsonExporter()
    exporter.object_set.add(
        element(spdxId="https://example.org/p", name="p", creationInfo=info)
    )
    annotation = add_run_record(
        exporter,
        "https://example.org/doc",
        info,
        "doc",
        "0",
        RunSettings(output=None),
    )
    scope = json.loads(annotation.statement or "")["scope"]
    assert scope["element"] == ["https://example.org/p"]


@pytest.mark.parametrize(
    ("field", "words", "valid"),
    [
        (_PURL, ["dataset", "model", "package"], True),
        (_PURL, ["package"], True),
        (_PURL, ["package", "shelf"], True),  # a word a later Pitloom added
        (_PURL, ["file", "package"], False),
        (_URL, ["model"], True),
        (_URL, ["model", "package"], False),
        ("verified_using", ["file", "model"], True),
        ("verified_using", ["package"], False),
        ("verified_using", ["dataset", "file"], False),
    ],
)
def test_a_default_names_only_the_words_of_its_field(
    field: str, words: list[str], valid: bool
) -> None:
    statement = run_statement(RunSettings(output=None), scope={})
    statement["default"][field]["applies_to"] = words
    assert run_record_is_valid(statement) is valid


def test_a_merge_adopts_the_defaults(
    runs: dict[str, _Graph], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    merged = _merge(tmp_path / "m", a=runs["safe"])
    assert "fragment-invalid" not in caplog.text
    kept = [
        json.loads(e["statement"])["default"]
        for e in merged
        if '"provenance_detail"' in e.get("statement", "")
    ]
    assert kept == [_record(runs["safe"])["default"]]
    assert {_PURL, _URL} < set(kept[0])
    assert _packages(merged)
    for element in _packages(merged):
        assert element["spdxId"] in _scoped(merged)
        assert not _entries(merged, element["spdxId"], _PURL)


@pytest.mark.parametrize("form", ["annotation", "comment", "both"])
def test_two_runs_with_different_defaults_write_the_purls_out(
    form: str, runs: dict[str, _Graph], tmp_path: Path
) -> None:
    """One SBOM from before these defaults and one after, in either order,
    merged at once or in two steps."""
    new = runs["safe"]
    if form == "comment":
        new = [e for e in new if '"kind":"fields"' not in e.get("statement", "")]
    if form == "annotation":
        new = [
            {k: v for k, v in e.items() if k != "comment"}
            if "Metadata provenance" in e.get("comment", "")
            else e
            for e in new
        ]
    old = _before_this_default(new)
    merged = _merge(tmp_path / "ab", a=old, b=new)
    other = _merge(tmp_path / "ba", a=new, b=old)
    again = _merge(tmp_path / "steps", a=merged, b=new)
    for graph in (merged, other, again):
        by_type = {e["type"]: e for e in _packages(graph)}
        model, package = by_type["ai_AIPackage"], by_type["software_Package"]
        # Both records reach the model, only the newer one the package.
        assert model["spdxId"] not in _scoped(graph)
        assert package["spdxId"] in _scoped(graph)
        assert not _entries(graph, package["spdxId"], _PURL)
        _assert_written(graph, model, form)


def _assert_written(graph: _Graph, element: dict[str, Any], form: str) -> None:
    """*element* holds one entry of its purl, in *form*."""
    spdx_id, purl = element["spdxId"], element["software_packageUrl"]
    assert _entries(graph, spdx_id, _PURL) == (
        [] if form == "comment" else [_composed(purl)]
    )
    lines = _lines(graph, spdx_id, _PURL)
    assert len(lines) == (form != "annotation")
    assert all(line.endswith(f"| Value: {purl}") for line in lines)


def test_two_runs_that_differ_write_every_purl_out(
    runs: dict[str, _Graph], tmp_path: Path
) -> None:
    """The same defaults, another setting: the package leaves too, and a
    merge of the result with one of its inputs restates nothing."""
    merged = _merge(tmp_path / "m", a=runs["safe"], b=runs["all"])
    again = _merge(tmp_path / "again", m=merged, s=runs["safe"])
    for graph in (merged, again):
        assert len(_packages(graph)) == 2  # the main package and the model
        for element in _packages(graph):
            assert element["spdxId"] not in _scoped(graph)
            _assert_written(graph, element, "both")


def test_the_merge_is_the_same_bytes_again(
    runs: dict[str, _Graph], tmp_path: Path
) -> None:
    folder = tmp_path / "in"
    folder.mkdir()
    for name, graph in {
        "a": _before_this_default(runs["safe"]),
        "b": runs["safe"],
    }.items():
        (folder / f"{name}.json").write_text(
            json.dumps(
                {
                    "@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld",
                    "@graph": graph,
                }
            ),
            encoding="utf-8",
        )
    assert generate_merged_sbom(folder) == generate_merged_sbom(folder)


def test_a_default_covers_only_its_own_kinds(
    runs: dict[str, _Graph], tmp_path: Path
) -> None:
    """The record's hash default reaches the package's scope, not its purl."""

    def models_only(default: dict[str, Any]) -> None:
        default[_PURL]["applies_to"] = ["model"]

    narrow = _edit(runs["safe"], models_only)
    merged = _merge(tmp_path / "m", a=narrow, b=_before_this_default(narrow))
    (package,) = [e for e in _packages(merged) if e["type"] == "software_Package"]
    (model,) = [e for e in _packages(merged) if e["type"] == "ai_AIPackage"]
    assert not _entries(merged, package["spdxId"], _PURL)
    assert _entries(merged, model["spdxId"], _PURL)


def _bare_package(spdx_id: str, purl: str | None) -> _Graph:
    """Another tool's fragment naming *spdx_id*, with *purl*, and no record."""
    graph = [e for e in _other() if e["type"] != "software_File"]
    graph[-1]["rootElement"] = [graph[1]["spdxId"]]
    package = {
        "type": "software_Package",
        "spdxId": spdx_id,
        "name": "demo",
        "software_packageVersion": "1.0",
        "creationInfo": "_:ci",
    }
    if purl:
        package["software_packageUrl"] = purl
    return [*graph, package]


def test_a_purl_from_a_run_with_no_default_is_not_covered(
    runs: dict[str, _Graph], tmp_path: Path
) -> None:
    """The package had none, and a fragment with no record gives one: it
    leaves every scope, and no entry says Pitloom composed it."""
    without = json.loads(json.dumps(runs["safe"]))
    (package,) = [e for e in without if e["type"] == "software_Package"]
    spdx_id = package["spdxId"]
    del package["software_packageUrl"]
    merged = _merge(
        tmp_path / "m", a=without, b=_bare_package(spdx_id, "pkg:pypi/other@9")
    )
    found = next(e for e in merged if e.get("spdxId") == spdx_id)
    assert found["software_packageUrl"] == "pkg:pypi/other@9"
    assert spdx_id not in _scoped(merged)
    assert not _entries(merged, spdx_id, _PURL)


@pytest.mark.parametrize("purl", [None, "pkg:pypi/other@9"], ids=["none", "other"])
def test_a_fold_that_leaves_the_purl_keeps_the_scope(
    purl: str | None, runs: dict[str, _Graph], tmp_path: Path
) -> None:
    (package,) = [e for e in runs["safe"] if e["type"] == "software_Package"]
    spdx_id = package["spdxId"]
    merged = _merge(tmp_path / "m", a=runs["safe"], b=_bare_package(spdx_id, purl))
    found = next(e for e in merged if e.get("spdxId") == spdx_id)
    assert found["software_packageUrl"] == package["software_packageUrl"]
    assert spdx_id in _scoped(merged)


def test_a_hash_is_written_when_the_records_cannot_reach_it(
    runs: dict[str, _Graph], tmp_path: Path
) -> None:
    """Another tool's model, first, holds a purl of its own and no record:
    the run's default does not reach it, so its hashes get their entry."""
    (model,) = [e for e in runs["safe"] if e["type"] == "ai_AIPackage"]
    spdx_id = model["spdxId"]
    other = _bare_package(spdx_id, "pkg:generic/theirs")
    other[-1].update(type="ai_AIPackage", name=model["name"])
    other[-1]["verifiedUsing"] = model["verifiedUsing"]
    merged = _merge(tmp_path / "m", a=other, b=runs["safe"])
    found = next(e for e in merged if e.get("spdxId") == spdx_id)
    assert found["software_packageUrl"] == "pkg:generic/theirs"
    assert spdx_id not in _scoped(merged)
    assert _entries(merged, spdx_id, "verified_using")
    assert not _entries(merged, spdx_id, _PURL)


def test_two_hub_runs_that_differ_write_the_page_out(tmp_path: Path) -> None:
    merged = _merge(tmp_path / "m", a=_hub("minimal"), b=_hub("full"))
    (model,) = [e for e in merged if e["type"] == "ai_AIPackage"]
    spdx_id = model["spdxId"]
    assert spdx_id not in _scoped(merged)
    assert _entries(merged, spdx_id, _URL) == [_composed(_HUB_PAGE)]
    assert _entries(merged, spdx_id, _PURL) == [_composed(model["software_packageUrl"])]
    assert len(_lines(merged, spdx_id, _URL)) == 1
    for claim in _entries(merged, spdx_id, _URL):
        parsed = cm.parse_claim_record(claim, field=_URL)
        assert not parsed.problems and not cm.claim_problems(parsed.claim)


@pytest.mark.parametrize(
    ("name", "page", "hashed", "held"),
    [
        ("o/m", _HUB_PAGE, False, True),
        ("gpt2", "https://huggingface.co/gpt2", False, True),
        ("o/m", _HUB_PAGE, True, False),  # a file that states its own page
        ("m", _HUB_PAGE, False, False),
        ("o/m", "https://example.org/o/m", False, False),
    ],
)
def test_the_page_is_a_hub_models_own(
    name: str, page: str, hashed: bool, held: bool
) -> None:
    model = spdx3.ai_AIPackage(spdxId="https://example.org/m", name=name)
    model.externalRef = [
        spdx3.ExternalRef(
            externalRefType=spdx3.ExternalRefType.altWebPage, locator=[page]
        )
    ]
    if hashed:
        model.verifiedUsing = [
            spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha256, hashValue="a" * 64)
        ]
    assert ((_URL, page) in held_values(model)) is held


def test_the_page_is_a_web_page_of_a_model() -> None:
    """Not another reference with its URL, nor a dataset's, nor the reference
    a base-model stub points at its repository by."""

    def held(kind: type[spdx3.software_Package], ref_type: str, *comments: str) -> bool:
        element = kind(spdxId="https://example.org/m", name="o/m")
        element.externalRef = [
            spdx3.ExternalRef(
                externalRefType=ref_type, locator=[_HUB_PAGE], comment=comment
            )
            for comment in comments
        ]
        return (_URL, _HUB_PAGE) in held_values(element)

    page = spdx3.ExternalRefType.altWebPage
    assert held(spdx3.ai_AIPackage, page, "")
    assert not held(spdx3.ai_AIPackage, spdx3.ExternalRefType.documentation, "")
    assert not held(spdx3.dataset_DatasetPackage, page, "")
    assert not held(spdx3.ai_AIPackage, page, BASE_MODEL_REF_COMMENT)
    # A model that a stub of it folded with has both.
    assert held(spdx3.ai_AIPackage, page, BASE_MODEL_REF_COMMENT, "")


@pytest.mark.parametrize(
    ("element", "fields"),
    [
        (spdx3.software_Package, (_PURL,)),
        (spdx3.dataset_DatasetPackage, (_PURL,)),
        (spdx3.software_File, ("verified_using",)),
        (spdx3.ai_AIPackage, (_URL, _PURL, "verified_using")),
    ],
    ids=["package", "dataset", "file", "model"],
)
def test_an_element_is_covered_for_the_fields_of_its_kind(
    element: type[spdx3.Element], fields: tuple[str, ...]
) -> None:
    statement = run_statement(RunSettings(output=None))
    assert covered_fields(statement, element()) == fields


@pytest.mark.parametrize(
    "change",
    [{"source": cm.SourceRef(label="a")}, {"basis": "measured"}],
    ids=["source", "problem"],
)
def test_a_composed_entry_is_sound_and_names_no_source(change: dict[str, Any]) -> None:
    """A default names no source, so its written-out entry takes none."""
    sound = composed_claim("package_url", "pkg:pypi/a")
    assert composed_entry(sound)
    with pytest.raises(InternalError):
        composed_entry(dataclasses.replace(sound, **change))
