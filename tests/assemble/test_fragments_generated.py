# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment's value for a property Pitloom generated from the model file
(a claim of the technique ``label-summary`` or ``format-implied``) replaces
it, with one ``INFO:`` and the property's provenance dropped; a value read from
the file, and every other conflict, keeps the base's with plain field merge's
``fragment-conflict`` warning. An entry of today's form marks no value as
generated, whatever its ``Method`` word.

See also: tests/assemble/test_fragments_model_names.py (the same for a name)
tests/assemble/test_fragments_generated_provenance.py (what the readers
write, equivalent values, odd provenance shapes) and
tests/assemble/test_fragments_generated_v2.py (what happens to the base's and
the fragments' provenance Annotations).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_generated import _agreed
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core import claim as cm
from pitloom.core.claim import FIELDS_SCHEMA_V1, FIELDS_SCHEMA_V2
from pitloom.core.claim.technique_names import GENERATED_TECHNIQUES
from pitloom.core.config import FragmentConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._license_graph import fragment_graph, write_fragment
from tests.provenance_helpers import statement_entries

_NS = "https://spdx.org/spdxdocs/base"
_MODEL = f"{_NS}#M"
_READ = "Source: m.crfsuite | Field: doc_string"


#: Technique -> the method class and the basis of its claim; any other
#: technique is one of a value Pitloom composed.
_FACETS: dict[str, tuple[cm.MethodClass, cm.Basis]] = {
    "packed-version": (cm.DERIVED, cm.MEASURED)
}


def _claim(name: str, technique: str) -> cm.Claim:
    """The claim that Pitloom made the field *name* by *technique*."""
    method, basis = _FACETS.get(technique, (cm.SYNTHESIZED, cm.INFERRED))
    kind: cm.SourceKind = cm.KIND_ARTIFACT_CONTENT
    if technique == "file-name-stem":
        kind = cm.KIND_ARTIFACT_NAME
    return cm.Claim(
        field=name,
        source=cm.SourceRef(label="m", kind=kind),
        asserter=cm.SBOM_TOOL,
        method=method,
        technique=technique,
        basis=basis,
    )


def _statement(fields: dict[str, str | None]) -> str:
    """A ``fields`` statement: a claim for each field given a technique, an
    entry of today's form (a plain read) for each given ``None``."""
    body: dict[str, Any] = {"kind": "fields", "schema": FIELDS_SCHEMA_V2}
    claims = {
        name: cm.claim_record(_claim(name, technique))
        for name, technique in fields.items()
        if technique
    }
    read = {
        name: {"source": "m"} for name, technique in fields.items() if not technique
    }
    if claims:
        body["field"] = claims
    if read:
        body["legacy"] = read
    return json.dumps(body)


def _comment(fields: dict[str, str | None]) -> str:
    """The provenance lines of the same entries: today's form on the first
    line, the claims on the ``/2`` line."""
    read = [f"{n}: Source: m | Field: {n}" for n, t in fields.items() if not t]
    claims = [f"{n}: {cm.claim_string(_claim(n, t))}" for n, t in fields.items() if t]
    lines = []
    if read:
        lines.append("Metadata provenance: " + "; ".join(read))
    if claims:
        lines.append("Metadata provenance/2: " + "; ".join(claims))
    return "\n".join(lines)


def _creation_info() -> spdx3.CreationInfo:
    return spdx3.CreationInfo(
        specVersion="3.0.1",
        created=datetime(2026, 1, 1, tzinfo=timezone.utc),
        createdBy=[f"{_NS}#A"],
    )


def _base(
    methods: dict[str, str | None],
    *,
    comment: bool = True,
    annotation: bool = True,
    description: str = "generated",
    name: str | None = "m",
) -> Spdx3JsonExporter:
    """A base document with model ``M``: *description*, domain ``d0``, an
    ``outputs`` text, and provenance of the fields in *methods* (field ->
    the technique of its claim, ``None``: a plain read in today's form) in
    its comment and in one Annotation (each when asked for)."""
    ci = _creation_info()
    exporter = Spdx3JsonExporter()
    exporter.add_document(spdx3.SpdxDocument(spdxId=_NS, creationInfo=ci))
    exporter.add_agent(spdx3.Agent(spdxId=f"{_NS}#A", name="A", creationInfo=ci))
    model = spdx3.ai_AIPackage(
        spdxId=_MODEL,
        creationInfo=ci,
        description=description,
        ai_domain=["d0"],
        ai_informationAboutApplication='{"outputs":["x"]}',
    )
    if name is not None:
        model.name = name
    if comment and methods:
        model.comment = _comment(methods)
    exporter.add_package(model)
    if annotation:
        exporter.add_annotation(
            spdx3.Annotation(
                spdxId=f"{_NS}#Annotation-0",
                creationInfo=ci,
                annotationType=spdx3.AnnotationType.other,
                contentType="application/json",
                subject=_MODEL,
                statement=_statement(methods),
            )
        )
    return exporter


def _merge(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    base: Spdx3JsonExporter,
    fragments: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[tuple[int, str]], list[dict[str, Any]]]:
    """Merge one fragment per field set in *fragments* into *base*; return the
    model, the ``Merge:`` records (level, message) and the Annotations."""
    configs = []
    for n, fields in enumerate(fragments):
        fields = dict(fields)
        provenance = fields.pop("_provenance", None)
        element = {"type": "ai_AIPackage", "spdxId": _MODEL, "name": "m", **fields}
        elements = [element]
        if provenance is not None:  # the fragment's own provenance Annotation
            elements.append(
                {
                    "type": "Annotation",
                    "spdxId": f"{_NS}#FA-{n}",
                    "annotationType": "other",
                    "contentType": "application/json",
                    "subject": _MODEL,
                    "statement": provenance  # a str is another statement
                    if isinstance(provenance, str)
                    else _statement(provenance),
                }
            )
        path = f"f{n}.spdx3.json"
        write_fragment(tmp_path / path, fragment_graph(elements))
        configs.append(FragmentConfig(path=path))
    caplog.clear()
    with caplog.at_level(logging.INFO):
        merge_fragments(tmp_path, configs, base)
    graph = json.loads(base.to_json())["@graph"]
    model = next(e for e in graph if e["type"] == "ai_AIPackage")
    records = [
        (r.levelno, r.getMessage())
        for r in caplog.records
        if "Merge:" in r.getMessage()
    ]
    return model, records, [e for e in graph if e["type"] == "Annotation"]


def _provenance_fields(
    model: dict[str, Any], annotations: list[dict[str, Any]]
) -> set[str]:
    """The fields the model's comment and ``fields`` Annotations give
    provenance for."""
    found: set[str] = set()
    for line in model.get("comment", "").split("\n"):
        if line.startswith("Metadata provenance"):
            parts = line.split(": ", 1)[1].split("; ")
            found |= {part.split(": ", 1)[0] for part in parts if ": " in part}
    for annotation in annotations:
        found |= set(statement_entries(json.loads(annotation["statement"])))
    return found


def _levels(records: list[tuple[int, str]]) -> list[int]:
    return [level for level, _ in records]


@pytest.mark.parametrize("form", ["comment", "annotation"])
def test_either_provenance_form_says_the_value_is_generated(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, form: str
) -> None:
    base = _base(
        {"description": "label-summary"},
        comment=form == "comment",
        annotation=form == "annotation",
    )
    model, records, _ = _merge(tmp_path, caplog, base, [{"description": "curated"}])
    assert (model["description"], _levels(records)) == ("curated", [logging.INFO])


@pytest.mark.parametrize(
    ("methods", "fragment", "levels", "kept"),
    [
        # Read from the file, not generated: the base's value stays.
        ({"description": None}, "curated", [logging.WARNING], "generated"),
        ({"description": "packed-version"}, "c", [logging.WARNING], "generated"),
        # A generated value the fragment does not state, or states alike.
        ({"description": "label-summary"}, None, [], "generated"),
        ({"description": "label-summary"}, "generated", [], "generated"),
        # No provenance for it at all.
        ({"framework": None}, "curated", [logging.WARNING], "generated"),
        # The one case that replaces it.
        ({"description": "label-summary"}, "c", [logging.INFO], "c"),
    ],
    ids=["read", "other-method", "silent", "equal", "no-provenance", "replaced"],
)
def test_only_a_differing_value_for_a_generated_one_replaces_it(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    methods: dict[str, str | None],
    fragment: str | None,
    levels: list[int],
    kept: str,
) -> None:
    fields = {} if fragment is None else {"description": fragment}
    model, records, _ = _merge(tmp_path, caplog, _base(methods), [fields])
    assert (model["description"], _levels(records)) == (kept, levels)


@pytest.mark.parametrize(
    "statement",
    [
        "not json",
        "[" * 200_000,  # nested too deeply to read: no crash
        "[1, 2]",
        '{"fields": [1], "schema": "x"}',
        '{"fields": {}}',
        # A disagreeing method that would end "generated" if the schema
        # (Pitloom's own) were not required.
        '{"fields": {"description": {"method": "other"}}}',
        '{"fields": {"description": {"method": "other"}}, "schema": "x"}',
    ],
    ids=[
        "malformed",
        "too-deep",
        "not-an-object",
        "fields-not-an-object",
        "no-schema",
        "no-schema-with-fields",
        "foreign-schema",
    ],
)
def test_an_annotation_that_is_no_provenance_is_ignored(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, statement: str
) -> None:
    """Another Annotation of the model, or a damaged one, neither stops nor
    fakes the generated mark the comment gives."""
    base = _base({"description": "label-summary"})
    base.add_annotation(
        spdx3.Annotation(
            spdxId=f"{_NS}#Annotation-1",
            creationInfo=_creation_info(),
            annotationType=spdx3.AnnotationType.other,
            contentType="application/json",
            subject=_MODEL,
            statement=statement,
        )
    )
    model, records, _ = _merge(tmp_path, caplog, base, [{"description": "curated"}])
    assert (model["description"], _levels(records)) == ("curated", [logging.INFO])


def test_a_stray_part_and_another_models_annotation_are_ignored(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A comment part with no ``field: source`` shape is skipped, and the
    Annotation of another element does not mark this model's value."""
    base = _base({"description": None})
    model = next(
        o for o in base.object_set.objects if isinstance(o, spdx3.ai_AIPackage)
    )
    model.comment = (
        "Metadata provenance: stray; " + str(model.comment).split(": ", 1)[1]
    )
    assert "\n" not in model.comment  # one line, of today's form
    base.add_annotation(
        spdx3.Annotation(
            spdxId=f"{_NS}#Annotation-9",
            creationInfo=_creation_info(),
            annotationType=spdx3.AnnotationType.other,
            contentType="application/json",
            subject=f"{_NS}#A",
            statement=_statement({"description": "label-summary"}),
        )
    )
    model_json, records, _ = _merge(tmp_path, caplog, base, [{"description": "x"}])
    assert (model_json["description"], _levels(records)) == (
        "generated",
        [logging.WARNING],
    )


@pytest.mark.parametrize("form", ["comment", "annotation", "both"])
def test_a_renamed_model_loses_its_generated_provenance_too(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, form: str
) -> None:
    """A fragment that renames the model and gives a description: the rename
    rebuilds the model's comment, and must not bring the dropped entry back."""
    base = _base(
        {"description": "label-summary", "name": "file-name-stem"},
        comment=form != "annotation",
        annotation=form != "comment",
    )
    model, records, annotations = _merge(
        tmp_path, caplog, base, [{"name": "renamed", "description": "curated"}]
    )
    assert (model["name"], model["description"]) == ("renamed", "curated")
    assert _levels(records) == [logging.INFO, logging.INFO]
    assert not _provenance_fields(model, annotations) & {"description", "name"}


@pytest.mark.parametrize(
    "fields",
    [
        {"ai_domain": ["b", "a"]},
        {"ai_informationAboutApplication": '{ "inputs": [1], "outputs": ["x"] }'},
    ],
    ids=["list-order", "json-spelling"],
)
def test_the_same_value_in_another_spelling_replaces_nothing(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    fields: dict[str, Any],
) -> None:
    base = _base({"domain": "format-implied", "output": "format-implied"})
    model = next(
        o for o in base.object_set.objects if isinstance(o, spdx3.ai_AIPackage)
    )
    model.ai_domain = ["a", "b"]
    model.ai_informationAboutApplication = '{"outputs":["x"],"inputs":[1]}'
    merged, records, annotations = _merge(tmp_path, caplog, base, [fields])
    # No replacement; the plain field merge says what it always did.
    assert logging.INFO not in _levels(records)
    assert merged["ai_domain"] == ["a", "b"]
    assert merged["ai_informationAboutApplication"] == '{"outputs":["x"],"inputs":[1]}'
    assert _provenance_fields(merged, annotations) >= {"domain", "output"}


def test_an_empty_generated_value_is_filled_without_a_replacement_notice(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Nothing was generated for an empty value: the fragment's is taken like
    any fragment value for an empty field, and the mark of it goes."""
    base = _base({"description": "label-summary"}, description="")
    model, records, annotations = _merge(
        tmp_path, caplog, base, [{"description": "curated"}]
    )
    assert model["description"] == "curated"
    assert records == []
    assert "description" not in _provenance_fields(model, annotations)


def test_a_base_model_with_no_name_loses_its_generated_provenance_too(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The name is no condition: the fragment's name fills the empty one, as
    before, and the generated value is replaced like any other."""
    base = _base({"description": "label-summary"}, name=None)
    model, records, annotations = _merge(
        tmp_path,
        caplog,
        base,
        [{"name": "n", "description": "curated", "comment": "FRAGMENT NOTE"}],
    )
    assert (model["name"], model["description"]) == ("n", "curated")
    assert "FRAGMENT NOTE" in model["comment"]  # the fragment's text survives
    assert _levels(records) == [logging.INFO]
    assert "description" not in _provenance_fields(model, annotations)


@pytest.mark.parametrize(
    ("sources", "agreed"),
    [
        ([{"a": "label-summary"}, {"a": "format-implied"}], True),
        ([{"a": "label-summary"}, {"a": None}], False),
        ([{"a": None}, {"a": "label-summary"}], False),
        ([{"a": "label-summary"}, {"b": None}], True),
        ([{"a": "other"}, {"a": "label-summary"}], False),
    ],
    ids=["both-generated", "read-after", "read-before", "other-field", "other-method"],
)
def test_sources_that_disagree_read_a_field_as_not_generated_in_any_order(
    sources: list[dict[str, str | None]], agreed: bool
) -> None:
    """The Annotations come from a set: a field they disagree on must not
    depend on which is read last."""
    for order in (sources, sources[::-1]):
        assert (_agreed(order).get("a") in GENERATED_TECHNIQUES) is agreed


def test_two_annotations_that_disagree_give_the_same_result_every_time(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    results = set()
    for n in range(12):
        base = _base({"description": "label-summary"})
        base.add_annotation(
            spdx3.Annotation(
                spdxId=f"{_NS}#Annotation-x{n}",
                creationInfo=_creation_info(),
                annotationType=spdx3.AnnotationType.other,
                contentType="application/json",
                subject=_MODEL,
                statement=_statement({"description": None}),
            )
        )
        model, records, _ = _merge(
            tmp_path / str(n), caplog, base, [{"description": "curated"}]
        )
        results.add((model["description"], tuple(_levels(records))))
    assert results == {("generated", (logging.WARNING,))}


def test_a_second_fragment_conflicts_with_the_first(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Once a fragment's value stands, the base's value is no longer generated."""
    base = _base({"description": "label-summary"})
    model, records, _ = _merge(
        tmp_path, caplog, base, [{"description": "one"}, {"description": "two"}]
    )
    assert model["description"] == "one"
    assert _levels(records) == [logging.INFO, logging.WARNING]
    assert records[1][1].endswith(": description differs; kept 'one', dropped 'two'")


def test_a_generated_domain_is_replaced_not_unioned(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    base = _base({"domain": "format-implied", "framework": None})
    model, records, annotations = _merge(
        tmp_path, caplog, base, [{"ai_domain": ["curated"]}]
    )
    assert model["ai_domain"] == ["curated"]
    assert _levels(records) == [logging.INFO]
    assert "domain" not in _provenance_fields(model, annotations)


def test_a_read_domain_is_unioned_as_before(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    base = _base({"domain": None})
    model, records, _ = _merge(tmp_path, caplog, base, [{"ai_domain": ["curated"]}])
    assert sorted(model["ai_domain"]) == ["curated", "d0"]
    assert records == []


@pytest.mark.parametrize(
    ("methods", "replaced"),
    [
        ({"output": "format-implied"}, True),
        ({"output": "format-implied", "input": "format-implied"}, True),
        ({"output": "format-implied", "input": None}, False),
        ({"output": None, "input": "format-implied"}, False),
    ],
    ids=["outputs-generated", "both-generated", "inputs-read", "outputs-read"],
)
def test_a_property_two_fields_write_is_generated_only_when_both_are(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    methods: dict[str, str | None],
    replaced: bool,
) -> None:
    base = _base({**methods, "framework": None})
    model, records, annotations = _merge(
        tmp_path,
        caplog,
        base,
        [{"ai_informationAboutApplication": '{"outputs":["y"]}'}],
    )
    assert (model["ai_informationAboutApplication"] == '{"outputs":["y"]}') is replaced
    assert _levels(records) == ([logging.INFO] if replaced else [logging.WARNING])
    # Replaced, every field that wrote it loses its provenance, in both forms.
    gone = set() if not replaced else set(methods)
    assert _provenance_fields(model, annotations) == (
        {"framework"} | (set(methods) - gone)
    )


@pytest.mark.parametrize(
    ("fields", "levels"),
    [
        ({"description": ""}, []),
        ({"ai_domain": []}, []),
        ({"description": "", "ai_domain": ["curated"]}, [logging.INFO]),
    ],
    ids=["empty-text", "empty-list", "empty-and-real"],
)
def test_an_empty_fragment_value_replaces_nothing(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    fields: dict[str, Any],
    levels: list[int],
) -> None:
    base = _base({"description": "label-summary", "domain": "format-implied"})
    model, records, _ = _merge(tmp_path, caplog, base, [fields])
    assert model["description"] == "generated"
    assert model["ai_domain"] == (["curated"] if levels else ["d0"])
    assert _levels(records) == levels


def test_two_properties_in_one_fold_give_one_info_each_in_a_fixed_order(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    base = _base({"description": "label-summary", "domain": "format-implied"})
    model, records, annotations = _merge(
        tmp_path, caplog, base, [{"description": "c", "ai_domain": ["c"]}]
    )
    assert (model["description"], model["ai_domain"]) == ("c", ["c"])
    assert _levels(records) == [logging.INFO, logging.INFO]
    assert ": ai_domain generated from the model" in records[0][1]
    assert ": description generated from the model" in records[1][1]
    assert not _provenance_fields(model, annotations) & {"description", "domain"}


@pytest.mark.parametrize("schema", [FIELDS_SCHEMA_V1, FIELDS_SCHEMA_V2])
def test_an_entry_of_todays_form_marks_no_value_as_generated(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, schema: str
) -> None:
    """The word a release before the claim form wrote for a generated value
    is not read: the base's value stays, as any value read from the file."""
    entries = {"description": {"method": "generated_from_labels", "source": "m"}}
    key = "fields" if schema == FIELDS_SCHEMA_V1 else "legacy"
    base = _base({}, comment=False, annotation=False)
    model = next(
        o for o in base.object_set.objects if isinstance(o, spdx3.ai_AIPackage)
    )
    model.comment = (
        "Metadata provenance: description: Source: m | Method: generated_from_labels"
    )
    base.add_annotation(
        spdx3.Annotation(
            spdxId=f"{_NS}#Annotation-0",
            creationInfo=_creation_info(),
            annotationType=spdx3.AnnotationType.other,
            contentType="application/json",
            subject=_MODEL,
            statement=json.dumps({key: entries, "kind": "fields", "schema": schema}),
        )
    )
    merged, records, _ = _merge(tmp_path, caplog, base, [{"description": "curated"}])
    assert (merged["description"], _levels(records)) == (
        "generated",
        [logging.WARNING],
    )
