# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A merge across the flip keeps one form per element without loss
(:mod:`pitloom.assemble.spdx3._fragments_flip`): the ``fields/2``
statement over a ``fields/1`` one that names no field it lacks, and, in
the comment, a claim over today's entry of its field; in either order.

See also: tests/assemble/test_run_record_merge.py (the same merge's run
records).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom, generate_model_sbom
from pitloom.assemble.spdx3._fragments_flip import (
    newer_fields_statement,
    one_comment_form,
)
from pitloom.core.claim import (
    FIELDS_SCHEMA_V1,
    FIELDS_SCHEMA_V2,
    claim_record,
    parse_claim_string,
)

_GGUF = Path(__file__).resolve().parents[1] / "fixtures" / "aimodels" / "gguf"
_V1 = {
    "name": {"source": "m"},
    "parameter_count": {"source": "m", "method": "tensor_element_sum"},
}
_CLAIM = {
    "asserter": "sbom-tool",
    "basis": "declared",
    "kind": "artifact-content",
    "method": "derived",
    "source": "m",
    "technique": "tensor-element-sum",
}
#: The old ``Method`` word of each content-fact technique the GGUF reader
#: writes (``array_length`` for an array's length, counted or stated); a value it
#: reads had a ``Field`` and no ``Method``.
_OLD_WORDS = {
    "tensor-element-sum": "tensor_element_sum",
    "element-count": "array_length",
    "stated-count": "array_length",
}


def _v1(fields: dict[str, Any]) -> str:
    return json.dumps({"schema": FIELDS_SCHEMA_V1, "kind": "fields", "fields": fields})


def _v2(claims: dict[str, Any], legacy: dict[str, Any]) -> str:
    statement = {"schema": FIELDS_SCHEMA_V2, "kind": "fields", "legacy": legacy}
    if claims:
        statement["field"] = claims
    return json.dumps(statement)


_NEW = _v2({"parameter_count": _CLAIM}, {"name": {"source": "m"}})


@pytest.mark.parametrize("order", ["old-first", "new-first"])
def test_the_new_form_that_loses_nothing_is_kept(order: str) -> None:
    pair = (_v1(_V1), _NEW) if order == "old-first" else (_NEW, _v1(_V1))
    assert newer_fields_statement(*pair) == _NEW


@pytest.mark.parametrize(
    "new",
    [
        _v2({}, {"name": {"source": "m"}}),  # lacks parameter_count
        _v2({"parameter_count": _CLAIM}, {"name": {"source": "other"}}),
        _v2({"parameter_count": {**_CLAIM, "source": "n"}}, {"name": {"source": "m"}}),
        _v2(
            {"parameter_count": {**_CLAIM, "technique": "element-count"}},
            {"name": {"source": "m"}},
        ),
        _v2(
            {"parameter_count": {**_CLAIM, "basis": "junk"}}, {"name": {"source": "m"}}
        ),
        _v2({"parameter_count": "junk"}, {"name": {"source": "m"}}),
    ],
    ids=[
        "field-missing",
        "entry-differs",
        "claim-source-differs",
        "claim-fits-no-row",
        "claim-malformed",
        "claim-not-object",
    ],
)
def test_a_new_form_that_would_lose_something_is_not_preferred(new: str) -> None:
    assert newer_fields_statement(_v1(_V1), new) is None


@pytest.mark.parametrize(
    ("notes", "kept"),
    [(["a", "b"], True), (["a | b"], True), (["a", "c"], False)],
    ids=["same-notes", "same-when-joined", "other-notes"],
)
def test_a_note_list_is_compared_as_the_old_form_joined_it(
    notes: list[str], kept: bool
) -> None:
    """A version 1 entry held its notes joined (``"a | b"``), a version 2
    one holds a list: compared as the old writer joined it."""
    old = {**_V1, "name": {"source": "m", "note": "a | b"}}
    new = _v2({"parameter_count": _CLAIM}, {"name": {"source": "m", "note": notes}})
    assert (newer_fields_statement(_v1(old), new) == new) is kept


@pytest.mark.parametrize(
    "pair",
    [(_NEW, _NEW), (_v1(_V1), _v1(_V1)), ("{}", _NEW), ("not json", _NEW)],
    ids=["two-new", "two-old", "no-fields", "no-json"],
)
def test_any_other_pair_is_left_to_the_conflict_rule(pair: tuple[str, str]) -> None:
    assert newer_fields_statement(*pair) is None


def test_the_comment_keeps_one_form_per_field_and_each_entry_once() -> None:
    comment = "\n".join(
        [
            "A note",
            "Metadata provenance: name: Source: m; parameter_count: Source: m",
            "A note",
            "Metadata provenance: name: Source: m",
            "Metadata provenance/2: parameter_count: Source: m | Basis: declared",
            "Metadata provenance/2: parameter_count: Source: m | Basis: declared",
        ]
    )
    assert one_comment_form(comment) == "\n".join(
        [
            "A note",
            "Metadata provenance: name: Source: m",
            "A note",
            "Metadata provenance/2: parameter_count: Source: m | Basis: declared",
        ]
    )


def _old_release(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """*graph* as an earlier release wrote it: no run record, ``fields/1``
    statements, the content facts on today's comment line."""
    old: list[dict[str, Any]] = []
    for element in graph:
        element = dict(element)
        statement = str(element.get("statement", ""))
        if '"kind":"run"' in statement:
            continue
        if FIELDS_SCHEMA_V2 in statement:
            found = json.loads(statement)
            legacy = found.get("legacy", {})
            for name, record in found.get("field", {}).items():
                legacy[name] = _old_record(record)
            element["statement"] = _v1(legacy)
        comment = element.get("comment")
        if isinstance(comment, str) and "Metadata provenance/2: " in comment:
            lines = comment.split("\n")
            claims = [ln for ln in lines if ln.startswith("Metadata provenance/2: ")]
            parts = claims[0].removeprefix("Metadata provenance/2: ").split("; ")
            olds = [_old_entry(part) for part in parts]
            kept = [ln for ln in lines if ln not in claims]
            element["comment"] = "\n".join(
                [*kept, "Metadata provenance: " + "; ".join(olds)]
            )
        old.append(element)
    return old


def _write(path: Path, graph: list[dict[str, Any]]) -> None:
    document = {"@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"}
    path.write_text(json.dumps({**document, "@graph": graph}), encoding="utf-8")


@pytest.mark.platform
@pytest.mark.parametrize("old_first", [True, False], ids=["main-first", "new-first"])
def test_a_merge_across_the_flip_keeps_one_form(
    old_first: bool, tmp_path: Path
) -> None:
    out = tmp_path / "new.json"
    generate_model_sbom(_GGUF / "stories260K.gguf", output_path=out, offline=True)
    new = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    folder = tmp_path / "fragments"
    folder.mkdir()
    old_name, new_name = ("a.json", "b.json") if old_first else ("b.json", "a.json")
    _write(folder / old_name, _old_release(new))
    _write(folder / new_name, new)
    merged = json.loads(generate_merged_sbom(folder))["@graph"]
    (model,) = [e for e in merged if e["type"] == "ai_AIPackage"]
    statements = [
        json.loads(e["statement"])
        for e in merged
        if e["type"] == "Annotation" and e["subject"] == model["spdxId"]
    ]
    fields = [s for s in statements if s.get("kind") == "fields"]
    assert [s["schema"] for s in fields] == [FIELDS_SCHEMA_V2]
    lines = [ln for ln in model["comment"].split("\n") if ln.startswith("Metadata ")]
    # Every entry of the model is a claim: the old line's entries, each of
    # a field the claims name, all go.
    assert [ln.split(":")[0] for ln in lines] == ["Metadata provenance/2"]
    names = [
        p.partition(": ")[0] for ln in lines for p in ln.split(": ", 1)[1].split("; ")
    ]
    assert len(names) == len(set(names))
    assert "Method: tensor_element_sum" not in model["comment"]


def _old_record(record: dict[str, Any]) -> dict[str, str]:
    """A claim *record* as today's form wrote that fact: a content fact by
    its old ``Method`` word, a value read by the key read (``Field``)."""
    old: dict[str, str] = {"source": record["source"]}
    word = _OLD_WORDS.get(record.get("technique", ""))
    if word is not None:
        old["method"] = word
    elif "location" in record:
        old["location"] = record["location"]
    return old


def _old_entry(part: str) -> str:
    """A ``/2`` line's entry *part* as today's form wrote that fact."""
    name, _, text = part.partition(": ")
    claim = parse_claim_string(text, field=name).claim
    assert claim.source is not None
    old = _old_record(claim_record(claim))
    entry = f"{name}: Source: {old['source']}"
    if "method" in old:
        return f"{entry} | Method: {old['method']}"
    return f"{entry} | Field: {old['location']}" if "location" in old else entry


def test_an_old_entry_of_another_fact_stays_beside_the_claim() -> None:
    """Two forms that do not state one fact are both kept: no loss."""
    old = "Metadata provenance: parameter_count: Source: other | Method: x"
    claim = "Metadata provenance/2: parameter_count: " + (
        "Source: m | Kind: artifact-content | Asserter: sbom-tool | "
        "Method: derived | Technique: tensor-element-sum | Basis: declared"
    )
    assert one_comment_form(f"{old}\n{claim}") == f"{old}\n{claim}"
