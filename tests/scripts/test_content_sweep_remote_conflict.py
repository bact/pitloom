# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict record of a base model in both forms, in the remote-route
sweep (``scripts/content_sweep --remote``): each statement of the first in
the second, or an unexplained difference.

See also: test_content_sweep_conflict_form.py (a project field's record) and
test_content_sweep_remote_classify.py (the other classes).
"""

from __future__ import annotations

import json
from types import ModuleType
from typing import Any

import pytest

from tests._remote_sweep_seed import MODEL, classes

pytestmark = pytest.mark.platform

_FIELD = "base_model_relation"
_TAG = {
    "asserter": "other-party",
    "basis": "inferred",
    "kind": "registry",
    "location": "#/tags/0",
    "source": "Hub",
}
_NOTE = "of the base model o/b"
_KEPT = {
    **_TAG,
    "note": _NOTE,
    "rule": "source-order",
    "slot": _FIELD,
    "status": "selected",
    "value": "merge",
}
_GONE = {
    **_TAG,
    "location": "#/tags/1",
    "note": f"cut, {_NOTE}",
    "status": "passed-over",
    "value": "adapter",
}


def _old(value: str, place: int, role: str = "declared", more: str = "") -> Any:
    source = (
        f"Source: Hub | Kind: registry | Location: #/tags/{place} | "
        f"Asserter: other-party | Basis: inferred{more}"
    )
    return {"role": role, "source": source, "value": value}


_ONE = {
    "field": _FIELD,
    "kind": "conflict",
    "candidates": [_old("merge", 0), _old("adapter", 1, more=" | Note: cut")],
}


def _two(*candidates: Any, rule: Any = None, field: str = _FIELD) -> dict[str, Any]:
    named = {_FIELD: "source-order"} if rule is None else rule
    listed = list(candidates) or [_KEPT, _GONE]
    return {"field": field, "kind": "conflict", "candidate": listed, "rule": named}


_AGREES = {**_KEPT, "agrees": [{"source": "Hub"}]}
_THREE = {**_ONE, "candidates": [*_ONE["candidates"], _old("merge", 2)]}
_NONE = {**_ONE, "candidates": [_old("merge", 0), _old("", 1)]}
_BOTH = [
    {
        key: value
        for key, value in {**c, "status": "coexisting"}.items()
        if key != "rule"
    }
    for c in (_KEPT, {**_GONE, "slot": _FIELD})
]
_RULED = {
    **_ONE,
    "candidates": [
        _old("merge", 0, more=" | Rule: default-branch"),
        _old("adapter", 1, more=" | Rule: default-branch | Note: cut"),
    ],
}
_OWN = [{**c, "rule": "default-branch"} for c in (_KEPT, _GONE)]
_BASES, _MORE = (
    _two(
        {**kept, "slot": "base_model"},
        *others,
        rule={"base_model": "source-order"},
        field="base_model",
    )
    for kept, others in (
        (_AGREES, [_GONE]),
        (_KEPT, [_GONE, {**_GONE, "basis": "declared"}]),
    )
)


@pytest.mark.parametrize(
    ("one", "two", "same"),
    [
        (_ONE, _two(), True),
        (_ONE, _two(_GONE, _KEPT), True),
        (_THREE, _two(_AGREES, _GONE), True),
        (_NONE, _two(_KEPT, {**_GONE, "value": "[]", "value_type": "x"}), True),
        ({**_THREE, "field": "base_model"}, _BASES, True),
        (_ONE, _two(_KEPT, _GONE, {**_GONE, "basis": "declared"}), True),
        ({**_ONE, "field": "base_model"}, _MORE, False),
        (_ONE, _two(*_BOTH, rule={_FIELD: "no-rule"}), True),
        (_RULED, _two(*_OWN), True),
        (_ONE, _two(*_BOTH), False),
        (_ONE, _two(rule={_FIELD: "no-rule"}), False),
        (_RULED, _two(), False),
        (_ONE, _two(*_OWN), False),
        (_ONE, _two(_KEPT), False),
        (_ONE, _two(_KEPT, _GONE, {**_GONE, "value": "x"}), False),
        (_THREE, _two(), False),
        (_ONE, _two(_KEPT, {**_GONE, "value": "x"}), False),
        (_ONE, _two(_KEPT, {**_GONE, "location": "#/tags/9"}), False),
        (_ONE, _two(_KEPT, {**_GONE, "note": _NOTE}), False),
        (_ONE, _two(_KEPT, {**_GONE, "asserter": "sbom-tool"}), False),
        (_ONE, _two(_KEPT, {**_GONE, "slot": _FIELD}), False),
        (_ONE, _two(_KEPT, {**_GONE, "rule": "strength"}), False),
        (_ONE, _two({**_KEPT, "rule": "strength"}, _GONE), False),
        (_ONE, _two({**_KEPT, "slot": "x"}, _GONE), False),
        (_ONE, _two(rule={"x": "source-order"}), False),
        (_ONE, _two({**_KEPT, "rule": "x"}, _GONE, rule={_FIELD: "x"}), False),
        (_ONE, _two(rule="source-order"), False),
        (_ONE, _two(field="base_model"), False),
        (_ONE, _ONE, False),
        (_two(), _two(), False),
        (None, _two(), False),
    ],
)
def test_the_second_form_says_what_the_first_does(
    remote_sweep: dict[str, ModuleType], one: Any, two: Any, same: bool
) -> None:
    form = remote_sweep["_cs_remote_conflict"]
    assert form.same_base_conflict(one, two) is same


@pytest.mark.parametrize("lost", [False, True])
def test_the_sweep_classes_the_record_and_the_rule_of_its_entry(
    remote_sweep: dict[str, ModuleType], lost: bool
) -> None:
    """Whatever number the ids have; an entry that gains another key, or a
    record that is gone, is unexplained."""
    entry = {**_TAG, "rule": "source-order", **({"tool": "x"} if lost else {})}
    text = "Source: Hub | Kind: registry"
    ruled = " | Rule: strength" + (" | Tool: x" if lost else "")
    subject = "https://spdx.org/spdxdocs/d#AIPackage-1"

    def document(ident: str, said: Any, field: Any, comment: str) -> dict[str, Any]:
        line = f"Metadata provenance/2: base_model: {comment}"
        graph: list[dict[str, Any]] = [
            {
                "type": "ai_AIPackage",
                "spdxId": subject,
                "name": "sweep/full",
                "comment": line,
            }
        ]
        for name, one in (("Annotation-9", field), (ident, said)):
            if one is not None:
                graph.append(
                    {
                        "type": "Annotation",
                        "spdxId": f"https://spdx.org/spdxdocs/d#{name}",
                        "subject": subject,
                        "statement": json.dumps(one),
                    }
                )
        return {"@graph": graph}

    records = remote_sweep["_cs_remote_records"].document_records
    fields = {"kind": "fields", "field": {_FIELD: _TAG}}
    base = records(document("Annotation-1", _ONE, fields, text))
    second = None if lost else _two()
    ruled_fields = {"kind": "fields", "field": {_FIELD: entry}}
    head = records(
        document("Annotation-conflict-1", second, ruled_fields, text + ruled)
    )
    assert (MODEL, "statement.conflict", _FIELD) in base
    found = {cls for cls, _ in classes(remote_sweep, base, head)}
    assert found == (
        {"UNEXPLAINED"} if lost else {"conflict-record-2", "conflict-rule"}
    )


@pytest.mark.parametrize(
    ("field", "note", "cls"),
    [
        (_FIELD, "merge of the base model o/z, which is not linked", True),
        (_FIELD, "merge of the base model o/z", False),
        ("base_model", "merge of the base model o/z, which is not linked", False),
    ],
    ids=["unlinked", "other-note", "other-field"],
)
def test_the_sweep_classes_the_note_of_a_base_model_not_linked(
    remote_sweep: dict[str, ModuleType], field: str, note: str, cls: bool
) -> None:
    text = "Source: Hub | Kind: registry"
    noted = {**_TAG, "note": note}
    for part, one, two in (
        ("statement.field", json.dumps(_TAG), json.dumps(noted)),
        ("statement.field", json.dumps([_TAG, _KEPT]), json.dumps([noted, _KEPT])),
        ("comment.v2", text, f"{text} | Note: {note}"),
    ):
        key = (MODEL, part, field)
        found = {c for c, _ in classes(remote_sweep, {key: one}, {key: two})}
        assert ("unlinked-base-note" in found) is cls
        assert ("UNEXPLAINED" in found) is not cls


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("Annotation-1", "Annotation-fields-1"),
        ("Annotation-2", "Annotation-artifact-metadata-1"),
        ("RunRecord-1", "Annotation-run-1"),
    ],
)
def test_an_id_of_either_form_is_no_difference(
    remote_sweep: dict[str, ModuleType], old: str, new: str
) -> None:
    """The id where another element names it, too."""
    records = remote_sweep["_cs_remote_records"].document_records

    def said(ident: str) -> dict[str, Any]:
        spdx_id = f"https://spdx.org/spdxdocs/d#{ident}"
        document = {"type": "SpdxDocument", "spdxId": "d", "element": [spdx_id]}
        note = {"type": "Annotation", "spdxId": spdx_id, "subject": "d"}
        return {"@graph": [document, note]}

    assert records(said(old)) == records(said(new))
    assert records(said(old)) != records(said("Package-1"))
