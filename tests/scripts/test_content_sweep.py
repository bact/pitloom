# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The content-facts sweep (``scripts/content_sweep``): reading the facts
of a synthetic SBOM, the classes of a change, the lost-record listing and
the report.

See also: ``test_content_sweep_run.py`` (the corpus, the runs and the
exit codes).
"""

import functools
import json
from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform

DOC = "https://spdx.org/spdxdocs/d-1#"
PKG = DOC + "AIPackage-m-1"


def _annotation(subject: str, statement: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "Annotation",
        "spdxId": DOC + "Annotation-" + str(len(statement)),
        "subject": subject,
        "statement": json.dumps(statement),
    }


def _sbom(
    *,
    element: dict[str, Any] | None = None,
    fields: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """A one-element SBOM; *fields* / *metadata* are the statements of its
    fields and artifact-metadata Annotations."""
    package = {"type": "ai_AIPackage", "spdxId": PKG, **(element or {})}
    graph: list[dict[str, Any]] = [{"type": "CreationInfo"}, package]
    if fields is not None:
        graph.append(_annotation(PKG, {"kind": "fields", "fields": fields}))
    if metadata is not None:
        graph.append(
            _annotation(PKG, {"kind": "artifact-metadata", "metadata": metadata})
        )
    return {"@graph": graph}


def _hash(algorithm: str, value: str) -> dict[str, str]:
    return {"type": "Hash", "algorithm": algorithm, "hashValue": value}


def _by_field(facts: list[Any]) -> dict[str, Any]:
    return {fact.field: fact for fact in facts}


def test_digest_size_and_counts_are_read_as_data(
    content_sweep: dict[str, ModuleType],
) -> None:
    sbom = _sbom(
        element={
            "verifiedUsing": [_hash("sha512", "bb"), _hash("sha256", "aa")],
            "dataset_datasetSize": 2000,
            "ai_hyperparameter": [
                {"key": "lr", "value": "0.1"},
                {"key": "parameters", "value": "80074"},
            ],
        },
        metadata={
            "archive_member_count": "3",
            "tokenizer.tokens.length": 9,
            "date": "x",
        },
    )
    found = _by_field(content_sweep["_cs_facts"].facts_of("r", sbom))
    assert {n: (f.kind, f.value) for n, f in found.items()} == {
        "verifiedUsing.sha256": ("digest", "aa"),
        "verifiedUsing.sha512": ("digest", "bb"),
        "dataset_datasetSize": ("size", "2000"),
        "parameter_count": ("count", "80074"),
        "properties.archive_member_count": ("count", "3"),
        "properties.tokenizer.tokens.length": ("count", "9"),
    }
    assert all(f.run == "r" and f.element == PKG for f in found.values())


def test_provenance_is_kept_from_the_annotation_and_from_the_comment(
    content_sweep: dict[str, ModuleType],
) -> None:
    entry = {"location": "tensor shapes", "method": "tensor_element_sum", "source": "m"}
    sbom = _sbom(
        element={
            "ai_hyperparameter": [{"key": "parameters", "value": "5"}],
            "comment": "Parameter count: text\nMetadata provenance: name: Source: m | "
            "Field: x; parameter_count: Source: m | Field: t | Method: s; "
            "framework: Source: m",
        },
        fields={"parameter_count": entry, "name": {"source": "m"}},
    )
    fact = _by_field(content_sweep["_cs_facts"].facts_of("r", sbom))["parameter_count"]
    assert fact.annotation == json.dumps(entry, sort_keys=True, separators=(",", ":"))
    assert fact.comment == "Source: m | Field: t | Method: s"
    assert fact.value == "5"
    assert set(_by_field(content_sweep["_cs_facts"].facts_of("r", sbom))) == {
        "parameter_count"
    }


def test_an_entry_of_a_digest_is_a_fact_of_each_digest_or_a_fact_without_value(
    content_sweep: dict[str, ModuleType],
) -> None:
    facts_of = content_sweep["_cs_facts"].facts_of
    entry = {"source": "f.bin", "method": "lfs_pointer"}
    with_hash = _sbom(
        element={"verifiedUsing": [_hash("sha256", "aa"), _hash("sha512", "bb")]},
        fields={"verified_using": entry},
    )
    found = _by_field(facts_of("r", with_hash))
    assert set(found) == {"verifiedUsing.sha256", "verifiedUsing.sha512"}
    assert all(f.annotation is not None for f in found.values())
    pointer = _by_field(facts_of("r", _sbom(fields={"verified_using": entry})))
    assert [(f.field, f.value) for f in pointer.values()] == [("verifiedUsing", None)]
    sized = _by_field(
        facts_of("r", _sbom(fields={"byte_size": entry, "sha256": entry}))
    )
    assert {n: f.kind for n, f in sized.items()} == {
        "byte_size": "size",
        "sha256": "digest",
    }


@pytest.mark.parametrize(
    "sbom",
    [
        {},
        [],
        {"@graph": "no"},
        {"@graph": [1, None, {"type": "Annotation"}, {"spdxId": 5}]},
        {"@graph": [{"spdxId": "x", "verifiedUsing": "no"}]},
        {"@graph": [{"spdxId": "x", "verifiedUsing": [1, {"hashValue": "a"}]}]},
        {"@graph": [{"spdxId": "x", "ai_hyperparameter": "no", "comment": 5}]},
    ],
    ids=[
        "empty",
        "list",
        "graph-str",
        "junk-items",
        "digests-str",
        "bad-hash",
        "bad-hp",
    ],
)
def test_a_document_that_is_not_a_graph_of_facts_has_none(
    content_sweep: dict[str, ModuleType], sbom: Any
) -> None:
    assert content_sweep["_cs_facts"].facts_of("r", sbom) == []


def test_a_statement_that_is_not_an_object_is_ignored(
    content_sweep: dict[str, ModuleType],
) -> None:
    graph: list[dict[str, Any]] = [
        {"type": "ai_AIPackage", "spdxId": PKG, "verifiedUsing": [_hash("a", "1")]}
    ]
    for statement in ("not json", "[1]", 7, '{"kind":"fields","fields":[1]}'):
        graph.append({"type": "Annotation", "subject": PKG, "statement": statement})
    facts = content_sweep["_cs_facts"].facts_of("r", {"@graph": graph})
    assert [f.field for f in facts] == ["verifiedUsing.a"]


@pytest.mark.parametrize(
    ("comment", "expected"),
    [
        (None, {}),
        ("no provenance line", {}),
        (
            "Metadata provenance: a: Source: x; b: Source: y | Method: m",
            {"a": "Source: x", "b": "Source: y | Method: m"},
        ),
        (
            "A\nMetadata provenance/2: a: Source: x | Kind: k",
            {"a": "Source: x | Kind: k"},
        ),
        ("Metadata provenance: a: Source: x; and so on", {"a": "Source: x; and so on"}),
    ],
    ids=["none", "no-line", "two", "marker-2", "semicolon-in-text"],
)
def test_comment_entries(
    content_sweep: dict[str, ModuleType], comment: Any, expected: dict[str, str]
) -> None:
    assert content_sweep["_cs_facts"].comment_entries(comment) == expected


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("parameter_count", True),
        ("properties.archive_member_count", True),
        ("properties.GGUF.kv_count", True),
        ("properties.tokenizer.ggml.tokens.length", True),
        ("properties.llama.block_count", False),
        ("hyperparameters.x.length", False),
        ("name", False),
    ],
)
def test_count_fields(
    content_sweep: dict[str, ModuleType], field: str, expected: bool
) -> None:
    assert content_sweep["_cs_constants"].is_count_field(field) is expected


def _fact(
    cs: dict[str, ModuleType],
    *,
    run: str = "r",
    field: str = "parameter_count",
    value: str | None = "5",
    annotation: str | None = None,
    comment: str | None = None,
) -> Any:
    return cs["_cs_facts"].Fact(run, PKG, field, "count", value, annotation, comment)


@pytest.mark.parametrize(
    ("base", "head", "expected"),
    [
        ({}, {}, None),
        ({"annotation": "a"}, {"annotation": "a"}, None),
        ({}, {"value": "6"}, "value-changed"),
        ({"value": None}, {"value": "6"}, "value-changed"),
        ({"annotation": "a"}, {"annotation": "b"}, "provenance-changed"),
        ({"comment": "a"}, {"comment": "b"}, "provenance-changed"),
        ({"annotation": "a"}, {"annotation": None}, "provenance-changed"),
        (
            {"value": "5", "comment": "a"},
            {"value": "6", "comment": "b"},
            "value-changed",
        ),
    ],
    ids=[
        "same",
        "same-prov",
        "value",
        "value-from-none",
        "ann",
        "com",
        "ann-gone",
        "both",
    ],
)
def test_the_class_of_a_move(
    content_sweep: dict[str, ModuleType],
    base: dict[str, Any],
    head: dict[str, Any],
    expected: str | None,
) -> None:
    diff = content_sweep["_cs_diff"]
    result = diff.classify(_fact(content_sweep, **base), _fact(content_sweep, **head))
    assert result == expected


def test_a_record_on_one_side_is_added_or_lost_and_none_on_both_is_a_mistake(
    content_sweep: dict[str, ModuleType],
) -> None:
    diff, fact = content_sweep["_cs_diff"], _fact(content_sweep)
    assert diff.classify(None, fact) == "record-added"
    assert diff.classify(fact, None) == "record-lost"
    with pytest.raises(ValueError, match="at least one side"):
        diff.classify(None, None)
    with pytest.raises(ValueError, match="at least one fact"):
        _ = diff.Change("x", None, None).fact


def test_compare_lists_the_worst_class_first_then_by_key(
    content_sweep: dict[str, ModuleType],
) -> None:
    cs = content_sweep
    f = functools.partial(_fact, cs)
    base = [f(run="a"), f(run="b"), f(run="c", annotation="x"), f(run="d"), f(run="e")]
    head = [f(run="a"), f(run="b", value="9"), f(run="c", annotation="y"), f(run="f")]
    changes = cs["_cs_diff"].compare(base, head)
    assert [(c.kind, c.fact.run) for c in changes] == [
        ("record-lost", "d"),
        ("record-lost", "e"),
        ("value-changed", "b"),
        ("provenance-changed", "c"),
        ("record-added", "f"),
    ]
    assert cs["_cs_diff"].compare(base, base) == []


def test_an_input_that_lost_every_record_is_listed(
    content_sweep: dict[str, ModuleType],
) -> None:
    cs = content_sweep
    base = [
        _fact(cs, run="gone"),
        _fact(cs, run="gone", field="properties.archive_member_count"),
        _fact(cs, run="partly"),
        _fact(cs, run="partly", field="properties.archive_member_count"),
        _fact(cs, run="kept"),
    ]
    head = [_fact(cs, run="partly"), _fact(cs, run="kept"), _fact(cs, run="new")]
    assert cs["_cs_diff"].lost_inputs(base, head) == ["gone"]
    assert cs["_cs_diff"].lost_inputs([], head) == []
    assert cs["_cs_diff"].lost_inputs(base, base) == []


def test_byte_diffs_name_each_file_and_a_run_of_one_side_only(
    content_sweep: dict[str, ModuleType],
) -> None:
    diff = content_sweep["_cs_diff"]
    files = diff.RunFiles
    same = files(0, b"o", b"e", b"{}")
    base = {"a": same, "b": same, "c": same, "d": same, "only-base": same}
    head = {
        "a": same,
        "b": files(1, b"o", b"e", b"{}"),
        "c": files(0, b"o", b"E", None),
        "d": files(0, b"O", b"e", b"[]"),
        "only-head": same,
    }
    assert diff.byte_diffs(base, head) == [
        ("b", "exit"),
        ("c", "sbom"),
        ("c", "stderr"),
        ("d", "sbom"),
        ("d", "stdout"),
        ("only-base", "sbom"),
        ("only-base", "stdout"),
        ("only-base", "stderr"),
        ("only-base", "exit"),
        ("only-head", "sbom"),
        ("only-head", "stdout"),
        ("only-head", "stderr"),
        ("only-head", "exit"),
    ]
    assert diff.byte_diffs(base, base) == []


def test_two_digests_of_one_algorithm_are_both_compared(
    content_sweep: dict[str, ModuleType],
) -> None:
    def facts(second: str) -> list[Any]:
        element = {"verifiedUsing": [_hash("sha256", "bb"), _hash("sha256", second)]}
        found: list[Any] = content_sweep["_cs_facts"].facts_of(
            "r", _sbom(element=element)
        )
        return found

    first = facts("aa")
    assert [(f.field, f.value) for f in first] == [("verifiedUsing.sha256", "aa,bb")]
    assert facts("aa")[0].value == facts("aa")[0].value
    changes = content_sweep["_cs_diff"].compare(first, facts("cc"))
    assert [(c.kind, c.head.value) for c in changes if c.head] == [
        ("value-changed", "bb,cc")
    ]
    swapped = [_hash("sha256", "aa"), _hash("sha256", "bb")][::-1]
    same = content_sweep["_cs_facts"].facts_of(
        "r", _sbom(element={"verifiedUsing": swapped})
    )
    assert content_sweep["_cs_diff"].compare(first, same) == []
