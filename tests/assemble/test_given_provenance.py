# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a library caller gives in ``provenance`` and ``field_conflicts``: a
text is refused in every place, a claim string is as good as an entry, and a
conflict record that cannot be whole is left out, with a warning.

See also: :mod:`pitloom.assemble.spdx3._given_provenance`,
tests/core/test_invalid_claim.py (a claim that breaks a rule).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_comment import build_provenance_comment
from pitloom.assemble.spdx3._provenance_encoders import fields_statement
from pitloom.assemble.spdx3._provenance_minimal import filter_high_signal
from pitloom.assemble.spdx3.document import build_enrichment_fragment
from pitloom.assemble.spdx3.provenance import build_provenance_annotation
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.document import DocumentModel
from pitloom.core.field_conflict import ConflictSide, source_order_conflict
from pitloom.core.invalid_claim import given_claims, refuse_text
from pitloom.core.legacy_entry import claims_entry, stand_in_mark
from pitloom.core.model_name_entry import cut_name_entry
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.messages import CodedValueError
from tests._assembling import build, build_deployed, build_model
from tests._code_records import coded

#: What the documentation of an earlier release told a caller to write.
_WORDS = "Source: my notes | Field: x"
_CREATED = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")


def _left_out(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [text for code, text in coded(caplog) if code == "claim-invalid/record"]


def _claim(field: str, **facets: Any) -> cm.Claim:
    lock = cm.SourceRef(label="my.lock", kind=cm.KIND_LOCK_FILE)
    stated = cm.Claim(
        field=field, source=lock, asserter=cm.ORIGINATOR, basis=cm.DECLARED
    )
    return replace(stated, **facets)


def _document(*models: AiModelMetadata, **project: Any) -> DocumentModel:
    return DocumentModel(
        project=ProjectMetadata(name="demo", version="1", **project),
        ai_models=list(models),
        creation_metadata=_CREATED,
    )


def _sbom(**project: Any) -> str:
    return build(_document(**project), offline=True).to_json()


def _statements(text: str, kind: str) -> list[dict[str, Any]]:
    held = (e.get("statement") for e in json.loads(text)["@graph"])
    found = [json.loads(one) for one in held if one]
    return [one for one in found if one["kind"] == kind]


def _model(provenance: Any) -> AiModelMetadata:
    return AiModelMetadata(name="m", provenance=provenance)


def _dataset(provenance: Any) -> AiModelMetadata:
    held = DatasetReference("trainedOn", DatasetMetadata("d", provenance=provenance))
    return AiModelMetadata(name="m", datasets=[held])


_PLACES: dict[str, Callable[[Any], object]] = {
    "project": lambda given: build(_document(provenance=given)),
    "environment": lambda given: build_deployed(_document(provenance=given), []),
    "model": lambda given: build(_document(_model(given))),
    "dataset": lambda given: build(_document(_dataset(given))),
    "model alone": lambda given: build_model(_model(given), _CREATED),
    "enrichment": lambda given: build_enrichment_fragment(_model(given), []),
    "statement": lambda given: fields_statement("urn:x", given),
    "comment": build_provenance_comment,
    "minimal": filter_high_signal,
    "check": refuse_text,
}


@pytest.mark.parametrize("given", [_WORDS, "notes", 3], ids=["old", "words", "number"])
@pytest.mark.parametrize("place", _PLACES)
def test_a_text_is_refused_in_every_place(place: str, given: object) -> None:
    """Also of a field no element gets: the caller hears of each."""
    entries = {"keywords": given}
    with pytest.raises(CodedValueError, match="keywords: .*claim_text") as raised:
        _PLACES[place](entries)
    assert raised.value.pitloom_code == "claim-invalid/entry"
    assert "my notes" not in str(raised.value)


def _written(place: str, given: Any) -> str:
    made = _PLACES[place](given)
    return made.to_json() if isinstance(made, Spdx3JsonExporter) else str(made)


@pytest.mark.parametrize("blank", ["", " "], ids=["empty", "space"])
@pytest.mark.parametrize("place", _PLACES)
def test_a_blank_entry_is_none(place: str, blank: str) -> None:
    none = _written(place, {})
    assert _written(place, {"name": blank}) == none
    if place not in ("enrichment", "check"):  # neither writes one
        claim = cm.claim_text(_claim("name", method="synthesized"))
        assert _written(place, {"name": claim}) != none


def test_a_blank_entry_of_a_list_is_none() -> None:
    """The list is then the caller's own, as with no entry."""
    lists = {"dependencies": ["six"], "locked_dependencies": ["six==1"]}
    blank = _sbom(provenance={"locked_dependencies": " "}, **lists)
    assert blank == _sbom(**lists)


def test_the_error_names_the_model_file_and_an_unread_claim_its_rule() -> None:
    model = _model({"base_model": _WORDS})
    model.format_info.file_name = "a.onnx"
    with pytest.raises(CodedValueError, match="FILE=a.onnx: base_model: "):
        build_model(model, _CREATED)
    unread = cm.ClaimText("Source: a | Asserter: nobody")
    with pytest.raises(CodedValueError, match=r"FILE=a: keywords: .*value-not-in"):
        _sbom(provenance={"keywords": unread})


def test_given_claims_and_a_cut_name() -> None:
    claim = _claim("name")
    assert given_claims(None, "name") == given_claims(" ", "name") == ()
    assert given_claims(cm.claim_text(claim), "name") == (claim,)
    mark = stand_in_mark(
        cm.StandIn(field="name", technique=cm.STAND_IN_NAME, value="unknown")
    )
    assert cut_name_entry(mark) is mark
    with pytest.raises(CodedValueError, match=": name: "):
        cut_name_entry(_WORDS)


@pytest.mark.parametrize(
    ("field", "given", "values"),
    [
        (
            "locked_dependencies",
            {"dependencies": ["idna==3.7"], "locked_dependencies": ["idna==3.8"]},
            ["3.7", "3.8"],
        ),
        (
            "locked_dependencies",
            {"locked_dependencies": ["idna==3.7", "idna==3.8"]},
            ["3.7", "3.8"],
        ),
        ("description", {"description": "a"}, ["a", "b"]),
    ],
    ids=["against-the-lock", "several-versions", "own-record"],
)
def test_a_claim_given_as_its_string_is_as_good_as_an_entry(
    field: str, given: dict[str, Any], values: list[str]
) -> None:
    """A conflict has its record, and the entry its rule, either way."""
    if field == "description":
        given = {**given, "field_conflicts": {field: (_record(*values),)}}
    texts = [
        _sbom(provenance={field: entry}, **given)
        for entry in (cm.claim_text(_claim(field)), claims_entry(_claim(field)))
    ]
    assert texts[0] == texts[1]
    (record,) = _statements(texts[0], "conflict")
    assert [c["value"] for c in record["candidate"]] == values
    assert field != "description" or "Rule: source-order" in texts[0]


@pytest.mark.parametrize("kind", [cm.KIND_LOCK_FILE, cm.KIND_CONFIG])
def test_a_locked_list_is_told_by_its_key_and_not_its_kind(kind: Any) -> None:
    source = cm.SourceRef(label="my.toml", kind=kind)
    claim = _claim("locked_dependencies", source=source)
    texts = [
        _sbom(
            locked_dependencies=["idna==3.8"],
            provenance={"locked_dependencies": entry},
        )
        for entry in (cm.claim_text(claim), claims_entry(claim))
    ]
    assert texts[0] == texts[1]
    assert f"Kind: {kind} | Package: idna" in texts[0]


@pytest.mark.parametrize("key", ["dependencies", "locked_dependencies"])
def test_a_list_of_several_claims_has_no_record_of_a_conflict(
    key: str, caplog: pytest.LogCaptureFixture
) -> None:
    entry = claims_entry(_claim(key), _claim(key, note="again"))
    text = _sbom(
        dependencies=["idna==3.7"],
        locked_dependencies=["idna==3.8"],
        provenance={key: entry},
    )
    assert not _statements(text, "conflict")
    assert '"software_packageVersion":"3.7"' in text
    (line,) = _left_out(caplog)
    assert "PACKAGE=idna: version: " in line and "(not-one-claim)" in line


def test_two_strings_written_alike_are_one_candidate(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The control character is written as its escape, which the second is."""
    text = _sbom(
        dependencies=["idna===1*\u202e", "idna===1*\\u202e"],
        locked_dependencies=["idna==3.7"],
    )
    (record,) = _statements(text, "conflict")
    assert [c["status"] for c in record["candidate"]] == ["selected", "passed-over"]
    assert not _left_out(caplog)


def _record(*values: str) -> cm.ConflictRecord:
    return cm.ConflictRecord(
        field="description",
        candidates=tuple(
            cm.Candidate(
                claim=_claim("description", value=value),
                status=cm.PASSED_OVER if at else cm.SELECTED,
                slot=None if at else "description",
            )
            for at, value in enumerate(values)
        ),
        rules=(("description", cm.RULE_SOURCE_ORDER),),
    )


def test_a_given_record_that_breaks_a_rule_is_left_out(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The whole one beside it is written."""
    held = (_record("a"), _record("a", "b"))
    text = _sbom(description="a", field_conflicts={"description": held})
    assert len(_statements(text, "conflict")) == 1
    (line,) = _left_out(caplog)
    assert "PACKAGE=demo: description: " in line and "(candidates-too-few)" in line


def test_a_claim_of_the_url_table_is_that_of_each_label() -> None:
    text = _sbom(
        urls={"Homepage": "https://a.example", "Docs": "https://b.example"},
        provenance={"urls": cm.claim_text(_claim("urls"))},
    )
    comments = [e.get("comment", "") for e in json.loads(text)["@graph"]]
    (line,) = [one for one in comments if "project_url." in one]
    assert "project_url.Homepage: Source: my.lock" in line


@pytest.mark.parametrize("given", [_WORDS, cm.ClaimText("Nothing")])
def test_the_error_of_a_dataset_s_entry_names_it(given: str) -> None:
    model = _dataset({"license": given})
    model.format_info.file_name = "a.onnx"
    with pytest.raises(CodedValueError, match="FILE=a.onnx: dataset [^:]+: license: "):
        build_model(model, _CREATED)


def test_the_example_of_the_docs_is_written_by_default() -> None:
    page = Path(__file__).parents[2] / "docs" / "python-api.md"
    part = page.read_text(encoding="utf-8").split("### Provenance of your own values")
    code = part[1].split("```python\n")[1].split("```")[0]
    metadata = ProjectMetadata(name="demo", version="0")
    exec(code, {"metadata": metadata})  # pylint: disable=exec-used  # nosec
    text = build(DocumentModel(project=metadata, creation_metadata=_CREATED)).to_json()
    assert metadata.version == "1.2.3"
    assert "Source: release.py" in text and "Note: read from" in text


@pytest.mark.parametrize("given", [_WORDS, cm.ClaimText("Nothing")])
def test_an_annotation_refuses_it_with_the_code(given: str) -> None:
    info = spdx3.CreationInfo()
    with pytest.raises(CodedValueError, match=": name: a provenance entry"):
        build_provenance_annotation("urn:x", {"name": given}, info, "d", "u")


def test_two_projects_whose_callers_gave_strings_have_a_record() -> None:
    """A conflict of two claims given as strings is not said to be of none."""
    first, second = (
        ProjectMetadata(
            name="demo",
            version=version,
            provenance={"version": cm.claim_text(_claim("version", note=version))},
        )
        for version in ("1", "2")
    )
    sides = [ConflictSide(p.version, p.provenance["version"]) for p in (first, second)]
    first.field_conflicts["version"] = (source_order_conflict("version", *sides),)
    text = build(
        DocumentModel(project=first, creation_metadata=_CREATED), offline=True
    ).to_json()
    (record,) = _statements(text, "conflict")
    assert [c["value"] for c in record["candidate"]] == ["1", "2"]
