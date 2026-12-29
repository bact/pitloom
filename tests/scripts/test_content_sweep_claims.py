# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The content-facts sweep (``scripts/content_sweep``) reading the claim
form: version 2 of the fields statement, the two comment lines, the run
record, and the writer and shape of each claim-form entry.

See also: ``test_content_sweep.py`` (the facts), ``test_content_sweep_writers.py``
(the writers in the old words).
"""

import json
from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform

EL = "https://x/d#P-1"
LEGACY = {"method": "tensor_element_sum", "source": "m"}
CLAIM = {
    "asserter": "sbom-tool",
    "basis": "declared",
    "kind": "artifact-content",
    "source": "m",
    "technique": "tensor-element-sum",
}


def _graph(*statements: dict[str, Any], comment: str | None = None) -> dict[str, Any]:
    element: dict[str, Any] = {
        "type": "ai_AIPackage",
        "spdxId": EL,
        "ai_hyperparameter": [{"key": "parameters", "value": "5"}],
    }
    if comment is not None:
        element["comment"] = comment
    notes = [
        {"type": "Annotation", "subject": EL, "statement": json.dumps(s)}
        for s in statements
    ]
    return {"@graph": [element, *notes]}


def _v1() -> dict[str, Any]:
    fields = {"parameter_count": LEGACY}
    return _graph(
        {
            "kind": "fields",
            "fields": fields,
            "schema": "https://pitloom.dev/provenance/fields/1",
        }
    )


def _v2(**maps: Any) -> dict[str, Any]:
    return _graph({"kind": "fields", "schema": ".../fields/1", **maps})


def test_version_1_and_version_2_with_the_same_entries_give_the_same_records(
    content_sweep: dict[str, ModuleType],
) -> None:
    facts = content_sweep["_cs_facts"].facts_of
    same = facts("r", _v2(legacy={"parameter_count": LEGACY}))
    assert same == facts("r", _v1())
    assert same[0].annotation == json.dumps(
        LEGACY, sort_keys=True, separators=(",", ":")
    )
    claim = facts("r", _v2(fields={"parameter_count": CLAIM}))
    assert [f.field for f in claim] == [f.field for f in same]
    assert claim[0].annotation != same[0].annotation  # provenance-changed
    assert claim[0].value == same[0].value == "5"


def test_a_run_record_is_not_a_fields_statement(
    content_sweep: dict[str, ModuleType],
) -> None:
    facts = content_sweep["_cs_facts"].facts_of
    run = {"kind": "run", "schema": ".../run/1", "fields": {"parameter_count": CLAIM}}
    sbom = _graph(run)
    assert facts("r", sbom)[0].annotation is None
    sbom["@graph"].append(_v2(legacy={"parameter_count": LEGACY})["@graph"][1])
    assert facts("r", sbom) == facts("r", _v1())


def test_both_comment_lines_are_read_and_merged(
    content_sweep: dict[str, ModuleType],
) -> None:
    comment = (
        "Metadata provenance: a: Source: x | Method: m; b: Source: y\n"
        "Metadata provenance/1: c: Source: z | Technique: element-count"
    )
    entries = content_sweep["_cs_facts"].comment_entries(comment)
    assert entries == {
        "a": "Source: x | Method: m",
        "b": "Source: y",
        "c": "Source: z | Technique: element-count",
    }
    sbom = _graph(comment="Metadata provenance/1: parameter_count: Source: z")
    assert content_sweep["_cs_facts"].facts_of("r", sbom)[0].comment == "Source: z"


_PC, _LEN = "parameter_count", "properties.t.length"
_ARCH, _SHA = "properties.archive_member_count", "verifiedUsing.sha256"
_LOOM, _PLAIN = "loom-plain/default", "m/x"
_SIZE = "dataset_datasetSize"
_CLAIM_CASES = [
    (_PLAIN, _PC, "count", "technique=tensor-element-sum", "W1:tensor-element-sum"),
    (_PLAIN, _PC, "count", "technique=stated-count", "W2:stated-count"),
    (_PLAIN, _LEN, "count", "technique=element-count basis=measured", "W3:measured"),
    (_PLAIN, _LEN, "count", "technique=stated-count", "W3:stated-count"),
    (_PLAIN, _ARCH, "count", "technique=element-count", "W4:element-count"),
    (_PLAIN, _PC, "count", "source=Hugging~Face~Hub basis=detected", "W5:detected"),
    (_PLAIN, _SHA, "digest", "technique=pointer-oid", "W6:pointer-oid"),
    (_LOOM, _SHA, "digest", "technique=pointer-oid", "W7:pointer-oid"),
    (
        _LOOM,
        "verifiedUsing",
        "digest",
        "basis=not-measured reason=over-dataset-hash-size technique=content-hash",
        "W8:not-measured/over-dataset-hash-size",
    ),
    (
        _LOOM,
        _SIZE,
        "size",
        "basis=not-measured reason=file-unreadable technique=file-stat",
        "W8:not-measured/file-unreadable",
    ),
    (_LOOM, _SIZE, "size", "basis=measured technique=file-stat", "W8:file-stat"),
    (_LOOM, _SIZE, "size", "basis=measured technique=byte-count", "W8:byte-count"),
    (
        _PLAIN,
        "sha256",
        "digest",
        "basis=measured technique=content-hash value=ab",
        "W9:content-hash",
    ),
    (
        _PLAIN,
        "sha256_declared",
        "digest",
        "basis=detected technique=x value=ab",
        "W9:detected",
    ),
]
_CLAIM_IDS = [
    "w1", "w2", "w3-measured", "w3-stated", "w4", "w5", "w6", "w7",
    "w8-hash", "w8-size", "w8-stat", "w8-count", "w9-hash", "w9-declared",
]  # fmt: skip


def _record(words: str) -> dict[str, str]:
    """``k=v k=v`` (``~`` is a space) as a claim record."""
    pairs = (word.split("=") for word in words.split())
    return {k: v.replace("~", " ") for k, v in pairs}


def _claim_string(record: dict[str, Any]) -> str:
    return " | ".join(f"{k.capitalize()}: {v}" for k, v in record.items())


@pytest.mark.parametrize(
    ("run", "field", "kind", "words", "shape"), _CLAIM_CASES, ids=_CLAIM_IDS
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_claim_form_entry_has_its_writer_and_shape(
    content_sweep: dict[str, ModuleType],
    run: str,
    field: str,
    kind: str,
    words: str,
    shape: str,
) -> None:
    record = _record(words)
    fact_type = content_sweep["_cs_facts"].Fact
    texts = {
        "annotation": json.dumps(record, sort_keys=True),
        "comment": _claim_string(record),
    }
    for form, text in texts.items():
        fact = fact_type(run, EL, field, kind, "5", None, None)._replace(**{form: text})
        assert content_sweep["_cs_writers"].writer_of(fact) == shape.split(":")[0]
        assert content_sweep["_cs_shapes"].shape_of(fact) == shape


def test_a_renamed_shape_is_not_lost_and_a_dropped_one_is(
    content_sweep: dict[str, ModuleType],
) -> None:
    fact_type = content_sweep["_cs_facts"].Fact
    shapes = content_sweep["_cs_shapes"]
    old = fact_type(
        "m/x", EL, _PC, "count", "5", '{"method":"tensor_element_sum"}', None
    )
    new = old._replace(annotation=json.dumps({"technique": "tensor-element-sum"}))
    other = old._replace(annotation="Method: one_weight_per_feature")
    assert shapes.lost_shapes([old], [new]) == ([], [])
    assert shapes.lost_shapes([old, other], [new]) == (
        ["W2:one_weight_per_feature"],
        ["W2"],
    )
    assert shapes.missing_shapes([new], ["W1:tensor_element_sum"]) == []
    assert shapes.missing_shapes([new], ["W2:one_weight_per_feature"]) != []


_OUTCOME = (
    "Source: m.pth | Kind: artifact-content | Outcome: refused | Reason: reader-not-run"
)


def test_a_source_outcome_is_a_record_of_either_form(
    content_sweep: dict[str, ModuleType],
) -> None:
    """One ``outcome`` record per source, from the statement's list and the
    ``/2`` line's ``source_outcome`` entries, keyed by its source; its value
    the string from ``Outcome:`` on; its writer ``source-outcome``."""
    facts = content_sweep["_cs_facts"].facts_of
    alone = [
        f for f in facts("r", _v2(source_outcome=[_OUTCOME])) if f.kind == "outcome"
    ]
    assert [(f.field, f.value, f.annotation, f.comment) for f in alone] == [
        (
            "source_outcome.m.pth",
            "Outcome: refused | Reason: reader-not-run",
            _OUTCOME,
            None,
        )
    ]
    other = _OUTCOME.replace("m.pth", "n.gguf")
    comment = (
        f"Metadata provenance/1: a: Source: x\nSource outcome/1: {_OUTCOME}\n"
        f"Source outcome/1: {other}"
    )
    sbom = _v2(source_outcome=[_OUTCOME])
    sbom["@graph"][0]["comment"] = comment
    sbom["@graph"][1]["statement"] = json.dumps(
        {"kind": "fields", "source_outcome": [_OUTCOME, _OUTCOME + " | Note: n"]}
    )
    found = [f for f in facts("r", sbom) if f.kind == "outcome"]
    assert [(f.field, f.annotation, f.comment) for f in found] == [
        ("source_outcome.m.pth", _OUTCOME, _OUTCOME),
        ("source_outcome.n.gguf", None, other),
    ]
    assert content_sweep["_cs_writers"].writer_of(found[0]) == "source-outcome"
    odd = facts("r", _v2(source_outcome=["Source: x", 1]))
    assert [(f.field, f.value) for f in odd if f.kind == "outcome"] == [
        ("source_outcome.x", "Source: x")
    ]
