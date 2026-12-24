# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``conflict/1`` record against its ``conflict/2`` one, in the sweeps:
the same values and sources, or an unexplained difference.

See also: test_content_sweep_deps_rules.py (the other classes).
"""

from __future__ import annotations

import importlib
import json
from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform

_ROOT = "https://spdx.org/spdxdocs/d#Package-1"
_CLAIM = (
    "Source: {} | Kind: manifest | Location: version | Asserter: originator"
    " | Basis: declared"
)


def _old(source: str, value: str) -> dict[str, Any]:
    return {"value": value, "role": "declared", "source": _CLAIM.format(source)}


def _new(source: str, value: str, kept: bool = False) -> dict[str, Any]:
    found = {
        "value": value,
        "source": source,
        "kind": "manifest",
        "location": "version",
        "asserter": "originator",
        "basis": "declared",
        "status": "selected" if kept else "passed-over",
    }
    return found | ({"slot": "version", "rule": "source-order"} if kept else {})


_ONE = [_old("setup.py", "2"), _old("setup.cfg", "1")]
_TWO = [_new("setup.py", "2", kept=True), _new("setup.cfg", "1")]
_LICENCE = {**_ONE[0], "source": "Source: setup.py | Field: setup(license=...)"}

#: Two lists of candidates, and whether they state the same.
_PAIRS: list[Any] = [
    pytest.param(_ONE, _TWO, True, id="same"),
    pytest.param(_ONE, _TWO[::-1], True, id="other-order"),
    pytest.param([_LICENCE, _ONE[1]], _TWO, True, id="string-of-no-claim"),
    pytest.param(
        [_ONE[0], {**_ONE[1], "source": "Source: p.egg-info | File: PKG-INFO"}],
        [_TWO[0], {**_new("PKG-INFO", "1"), "container": "p.egg-info"}],
        True,
        id="installed-file",
    ),
    pytest.param(
        [_ONE[0], {**_ONE[1], "source": "Source: PKG-INFO | File: p.egg-info"}],
        [_TWO[0], {**_new("PKG-INFO", "1"), "container": "p.egg-info"}],
        True,
        id="installed-file-first",
    ),
    pytest.param(
        [_ONE[0], {**_ONE[1], "source": "Source: p.egg-info | File: PKG-INFO"}],
        [_TWO[0], {**_new("PKG-INFO", "1"), "container": "q.egg-info"}],
        False,
        id="other-installed-file",
    ),
    pytest.param(_ONE, _TWO[:1], False, id="one-lost"),
    pytest.param(_ONE, [*_TWO, _new("x", "3")], False, id="one-added"),
    pytest.param(_ONE, [_TWO[0], _new("setup.cfg", "9")], False, id="other-value"),
    pytest.param(_ONE, [_TWO[0], _new("x", "1")], False, id="other-source"),
    pytest.param(
        _ONE, [_TWO[0], {**_TWO[1], "location": "x"}], False, id="other-facet"
    ),
    pytest.param(
        _ONE, [_TWO[0], {**_TWO[1], "asserter": "sbom-tool"}], False, id="other-role"
    ),
    pytest.param(
        _ONE,
        [_new("setup.py", "2"), _new("setup.cfg", "1", kept=True)],
        False,
        id="other-kept",
    ),
    pytest.param(
        _ONE,
        [{k: v for k, v in _TWO[0].items() if k != "rule"}, _TWO[1]],
        False,
        id="no-rule",
    ),
    pytest.param(_ONE, _ONE, False, id="still-the-first-form"),
    pytest.param(_TWO, _TWO, False, id="base-of-the-second-form"),
    pytest.param(None, _TWO, False, id="none"),
]


@pytest.fixture(name="form")
def form_fixture(content_sweep: dict[str, ModuleType]) -> ModuleType:
    """The compare of the two forms, loaded with the sweep's folder on the
    path."""
    assert content_sweep
    return importlib.import_module("_cs_conflict_form")


@pytest.mark.parametrize(("one", "two", "same"), _PAIRS)
def test_two_forms_state_the_same(
    form: ModuleType, one: Any, two: Any, same: bool
) -> None:
    assert form.same_conflict(one, two, field="version") is same


@pytest.mark.parametrize(
    ("field", "extra", "same"),
    [
        ("license", {}, True),
        ("version", {}, False),
        ("license", {"rule": "source-order"}, False),
        ("license", {"slot": "declared_license"}, False),
    ],
)
def test_only_a_licence_conflict_may_keep_neither(
    form: ModuleType, field: str, extra: dict[str, Any], same: bool
) -> None:
    two = [_new("setup.py", "2") | extra, _new("setup.cfg", "1")]
    assert form.same_conflict(_ONE, two, field=field) is same


_LOCK = (
    _CLAIM.format("pylock.toml")
    .replace("manifest", "lock-file")
    .replace(" | Location: version", "")
)
_FACETS = {
    "pyproject.toml": {"kind": "manifest", "location": "version"},
    "pylock.toml": {"kind": "lock-file", "location": "version"},
}


def _without(candidate: dict[str, Any], key: str) -> dict[str, Any]:
    return {name: value for name, value in candidate.items() if name != key}


def _version(source: str, value: str, status: str, **extra: Any) -> dict[str, Any]:
    ruled = {"rule": "explicit-pin", "slot": "version"} if status == "selected" else {}
    stated = {"asserter": "originator", "basis": "declared", **_FACETS[source]}
    return {
        "value": value,
        "source": source,
        "status": status,
        **stated,
        **ruled,
        **extra,
    }


def _held(value: str, source: str) -> dict[str, Any]:
    return {"value": value, "role": "declared", "source": source}


_LIST = _CLAIM.format("pyproject.toml")
_PIN = [_held("1", _LIST), _held("2", _LOCK)]
_RANGE = [_held(">=4", _LIST), _held("3", _LOCK)]
_NOTED = [_RANGE[0], _held("3", f"{_LOCK} | Note: supersedes a.lock")]
_KEPT = _version("pylock.toml", "3", "selected")
_OVER = _version("pyproject.toml", ">=4", "passed-over", value_type="specifier")
_NAMED = {
    "source": "pylock.toml",
    "kind": "lock-file",
    "asserter": "originator",
    "basis": "declared",
}
_AGREED = _version("pyproject.toml", "3", "selected", agrees=[_NAMED])


@pytest.mark.parametrize(
    ("one", "two", "same"),
    [
        (
            _PIN,
            [
                _version("pyproject.toml", "1", "selected"),
                _version("pylock.toml", "2", "passed-over"),
            ],
            True,
        ),
        (_RANGE, [_KEPT, _OVER], True),
        (_RANGE, [_AGREED, _OVER], True),
        (_RANGE, [_AGREED | {"agrees": [_NAMED | {"source": "x"}]}, _OVER], False),
        (_RANGE, [_KEPT], False),
        (_RANGE, [_KEPT, _OVER, _OVER], False),
        (_RANGE, [_KEPT, _OVER | {"value": ">=5"}], False),
        (_RANGE, [_KEPT, _OVER | {"value_type": None}], False),
        (_RANGE, [_KEPT, _OVER | {"asserter": "sbom-tool"}], False),
        (_RANGE, [_KEPT, _OVER | {"basis": "measured"}], False),
        (_RANGE, [_KEPT, _OVER | {"kind": "lock-file"}], False),
        (_RANGE, [_KEPT, _OVER | {"status": "coexisting"}], False),
        (_RANGE, [_KEPT, _without(_OVER, "location")], False),
        (_RANGE, [_KEPT, _OVER | {"location": "tool.other"}], False),
        (_RANGE, [_KEPT, _OVER | {"technique": "x"}], False),
        (_NOTED, [_KEPT | {"note": "supersedes a.lock"}, _OVER], True),
        (_NOTED, [_KEPT, _OVER], False),
        (_RANGE, [_KEPT | {"rule": "source-order"}, _OVER], False),
        (_RANGE, [_KEPT | {"slot": None}, _OVER], False),
        (_RANGE, [_KEPT | {"status": "passed-over"}, _OVER], False),
    ],
    ids=[
        "pin",
        "range",
        "agreeing-pin",
        "other-lock",
        "range-lost",
        "range-twice",
        "other-range",
        "range-as-version",
        "other-role",
        "other-basis",
        "other-kind",
        "other-status",
        "location-lost",
        "other-location",
        "facet-added",
        "note",
        "note-lost",
        "other-rule",
        "no-slot",
        "none-kept",
    ],
)
def test_a_dependencys_version_is_compared_by_its_own_rule(
    form: ModuleType, one: Any, two: Any, same: bool
) -> None:
    said = {"candidate": two, "field": "version", "rule": {"version": "explicit-pin"}}
    field = form.conflict_field(said)
    assert field == "dependency_version"
    assert form.same_conflict(one, two, field=field) is same


@pytest.mark.parametrize(
    ("change", "same"),
    [
        ({}, True),
        ({"subject": "x"}, False),
        ({"statement": json.dumps({"kind": "note"})}, False),
        ({"statement": json.dumps({"kind": "conflict", "candidate": _TWO})}, False),
    ],
    ids=["same", "other-subject", "no-conflict", "other-conflict"],
)
def test_a_dependencys_conflict_is_one_element_in_both_forms(
    form: ModuleType, change: dict[str, Any], same: bool
) -> None:
    field, rule = "version", {"version": "explicit-pin"}
    one = {"kind": "conflict", "field": "dependency_version", "candidates": _RANGE}
    two = {
        "kind": "conflict",
        "field": field,
        "rule": rule,
        "candidate": [_KEPT, _OVER],
    }
    before, after = (_annotation("A", said) for said in (one, two))
    texts = json.dumps(before), json.dumps(after | change)
    assert form.same_conflict_element(*texts) is same
    assert not form.same_conflict_element(None, texts[1])


def _locked(package: str | None, value: str, **extra: Any) -> dict[str, Any]:
    found = {"status": "passed-over", "value_type": "version", "value": value}
    found["source"] = "pylock.toml"
    return found | ({} if package is None else {"package": package}) | extra


@pytest.mark.parametrize(
    ("two", "new"),
    [
        ([_locked("a", "1"), _locked("a", "2")], True),
        ([_locked(n, v) for n in "ab" for v in "12"], True),
        ([_locked("a", "1"), _locked("b", "2")], False),
        ([_locked("a", "1"), _locked("a", "1")], False),
        ([_locked("a", "1"), _locked("a", "2"), _locked("a", "1")], False),
        ([_locked("a", "1"), _locked("a", "2", status="selected")], False),
        ([_locked("a", "1"), _locked("a", "2", value_type=None)], False),
        ([_locked(None, "1"), _locked(None, "2")], False),
        ([_locked("a", "1"), _locked("a", "2", source=None)], False),
        ([_locked("a", "1")], False),
        ([], False),
        (None, False),
    ],
    ids=[
        "one-package",
        "two-packages",
        "one-version-each",
        "one-version-twice",
        "a-version-again",
        "one-kept",
        "no-version",
        "no-package",
        "no-source",
        "one",
        "empty",
        "none",
    ],
)
def test_a_package_locked_at_several_versions_is_a_new_record(
    form: ModuleType, two: Any, new: bool
) -> None:
    assert form.locked_versions_record(None, two, field="locked_dependency") is new
    assert not form.locked_versions_record([], two, field="locked_dependency")
    assert not form.locked_versions_record(None, two, field="version")


@pytest.mark.parametrize(
    ("package", "same"), [("foo-bar", True), (None, True), ("six", False)]
)
def test_a_candidate_names_its_own_package(
    form: ModuleType, package: str | None, same: bool
) -> None:
    assert form.of_package([{"package": package}, {}], "Foo._Bar") is same


@pytest.mark.parametrize(
    ("disputed", "cls"),
    [("dependency_version", "conflict-rule"), ("license", "UNEXPLAINED")],
)
def test_a_rule_with_no_version_conflict_is_unexplained(
    content_sweep: dict[str, ModuleType], disputed: str, cls: str
) -> None:
    assert content_sweep
    records = importlib.import_module("_cs_deps_records")
    classify = importlib.import_module("_cs_deps_classify").classify_run
    said = {"kind": "conflict", "field": disputed, "candidates": _ONE}
    held = [_annotation("Annotation-9", said)]
    base = _document(_annotation("Annotation-1", _fields()), *held)
    head = _document(_annotation("Annotation-1", _fields(rule="explicit-pin")), *held)
    views = tuple(records.read_sbom_view(found) for found in (base, head))
    assert [f.cls for f in classify("c/annotation-full", views, None)] == [cls]


@pytest.mark.parametrize(
    ("one", "two", "ruled"),
    [
        ({"source": "a"}, {"source": "a", "rule": "source-order"}, True),
        ({"source": "a"}, {"source": "a", "rule": "variant-default"}, False),
        ({"source": "a"}, {"source": "b", "rule": "source-order"}, False),
        (["Source: a"], ["Source: a | Rule: source-order"], True),
        ({"a": 1}, {"a": 1, "rule": "explicit-pin", "agrees": []}, True),
        ({"a": 1}, {"a": 1, "rule": "source-order", "agrees": []}, False),
        ({"a": 1}, {"a": 1, "rule": "explicit-pin", "agrees": [_NAMED]}, True),
        ({"a": 1}, {"a": 1, "rule": "explicit-pin", "agrees": [{}]}, False),
        ("Source: a", "Source: a | Rule: explicit-pin", True),
        ("Source: a", "Source: a | Agrees: b | Rule: explicit-pin", True),
        ("Source: a", "Source: a | Agrees: b | Rule: source-order", False),
        ("Source: a", "Source: a", False),
        (1, 2, False),
    ],
)
def test_an_entry_that_also_names_the_rule(
    form: ModuleType, one: Any, two: Any, ruled: bool
) -> None:
    assert form.names_the_rule(one, two, form.VERSION_RULES) is ruled


@pytest.mark.parametrize("mode", ["project", "deps"])
@pytest.mark.parametrize(("rule", "plain"), [(None, True), ("source-order", False)])
def test_a_claim_kept_by_a_rule_is_not_transparent(
    content_sweep: dict[str, ModuleType], mode: str, rule: str | None, plain: bool
) -> None:
    assert content_sweep
    rules = importlib.import_module(f"_cs_{mode}_rules")
    claim = {"kind": "manifest", "asserter": "originator", "basis": "declared"}
    assert rules.transparent(claim | ({"rule": rule} if rule else {})) is plain


def _annotation(ident: str, said: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "Annotation",
        "spdxId": f"https://spdx.org/spdxdocs/d#{ident}",
        "annotationType": "other",
        "subject": _ROOT,
        "statement": json.dumps(said),
    }


def _document(*annotations: dict[str, Any]) -> dict[str, Any]:
    return {
        "@graph": [
            {"type": "software_Sbom", "spdxId": "s", "rootElement": [_ROOT]},
            {"type": "software_Package", "spdxId": _ROOT, "name": "p"},
            *annotations,
        ]
    }


def _fields(**extra: str) -> dict[str, Any]:
    return {"kind": "fields", "field": {"version": {"source": "setup.py", **extra}}}


@pytest.mark.parametrize("mode", ["project", "deps"])
@pytest.mark.parametrize("lost", [False, True])
def test_the_sweep_classes_the_new_form(
    content_sweep: dict[str, ModuleType], mode: str, lost: bool
) -> None:
    """The record, the entry's rule and the ids, each by its class; a value
    lost between the two is unexplained."""
    assert content_sweep
    records = importlib.import_module(f"_cs_{mode}_records")
    classify = importlib.import_module(f"_cs_{mode}_classify").classify_run
    read = records.read_view if mode == "project" else records.read_sbom_view
    last = {"kind": "note", "text": "x"}
    # One record for the two author options, then one each.
    base = _document(
        _annotation("Annotation-1", _fields()),
        _annotation(
            "Annotation-2",
            {"kind": "conflict", "field": "authors", "candidates": _ONE + _ONE},
        ),
        _annotation("Annotation-3", last),
    )
    each = {"kind": "conflict", "field": "author", "candidate": _TWO}
    head = _document(
        _annotation("Annotation-1", _fields(rule="source-order")),
        _annotation("Annotation-conflict-1", each),
        *([] if lost else [_annotation("Annotation-conflict-2", each)]),
        _annotation("Annotation-2", last),
    )
    found = classify("c/annotation-full", (read(base), read(head)), None)
    want = {
        "conflict-rule": 1,
        ("UNEXPLAINED" if lost else "conflict-record-2"): 1,
    }
    if mode == "project":
        want["annotation-renumbered"] = 2
    counts: dict[str, int] = {}
    for finding in found:
        counts[finding.cls] = counts.get(finding.cls, 0) + 1
    assert counts == want
