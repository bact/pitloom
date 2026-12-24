# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``conflict/1`` record against its ``conflict/2`` one, in the sweeps:
the same values and sources, or an unexplained difference.

See also: test_content_sweep_version_conflict.py (a dependency's version),
test_content_sweep_deps_rules.py (the other classes).
"""

from __future__ import annotations

import importlib
from types import ModuleType
from typing import Any

import pytest

from tests._sweep_sboms import annotation, claim_text, document, fields

pytestmark = pytest.mark.platform


def _old(source: str, value: str) -> dict[str, Any]:
    return {"value": value, "role": "declared", "source": claim_text(source)}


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
        ("license", {"slot": "license_declared"}, False),
    ],
)
def test_only_a_licence_conflict_may_keep_neither(
    form: ModuleType, field: str, extra: dict[str, Any], same: bool
) -> None:
    two = [_new("setup.py", "2") | extra, _new("setup.cfg", "1")]
    assert form.same_conflict(_ONE, two, field=field) is same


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
    held = [annotation("Annotation-9", said)]
    base = document(annotation("Annotation-1", fields()), *held)
    head = document(annotation("Annotation-1", fields(rule="explicit-pin")), *held)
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
        (
            {"a": 1},
            {"a": 1, "rule": "explicit-pin", "agrees": [{"kind": "lock-file"}]},
            True,
        ),
        ({"a": 1}, {"a": 1, "rule": "explicit-pin", "agrees": [{}]}, False),
        ("Source: a", "Source: a | Rule: explicit-pin", True),
        ("Source: a", "Source: a | Agrees: uv.lock | Rule: explicit-pin", True),
        ("Source: a", "Source: a | Agrees: b.lock | V: z | Rule: explicit-pin", False),
        ("Source: a", "Source: a | Agrees: uv.lock | Rule: source-order", False),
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
    base = document(
        annotation("Annotation-1", fields()),
        annotation(
            "Annotation-2",
            {"kind": "conflict", "field": "authors", "candidates": _ONE + _ONE},
        ),
        annotation("Annotation-3", last),
    )
    each = {"kind": "conflict", "field": "author", "candidate": _TWO}
    head = document(
        annotation("Annotation-1", fields(rule="source-order")),
        annotation("Annotation-conflict-1", each),
        *([] if lost else [annotation("Annotation-conflict-2", each)]),
        annotation("Annotation-2", last),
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


def test_a_move_to_the_ids_of_each_kind_is_a_renumbering(
    content_sweep: dict[str, ModuleType],
) -> None:
    """From one count (0.25.2) to one per kind, the content as it was."""
    assert content_sweep
    read = importlib.import_module("_cs_project_records").read_view
    classify = importlib.import_module("_cs_project_classify").classify_run
    said = [fields(), {"kind": "artifact-metadata"}, {"kind": "run", "setting": {}}]
    old = ("Annotation-1", "Annotation-2", "RunRecord-1")
    new = ("Annotation-fields-1", "Annotation-artifact-metadata-1", "Annotation-run-1")
    base, head = (
        read(document(*(annotation(i, one) for i, one in zip(ids, said, strict=True))))
        for ids in (old, new)
    )
    found = classify("c/annotation-full", (base, head), None)
    assert [f.cls for f in found] == ["annotation-renumbered"] * 3
    assert classify("c/annotation-full", (head, head), None) == []


@pytest.mark.parametrize("namespace", ["d", "moved"])
def test_two_numbers_that_swap_in_one_form_are_unexplained(
    content_sweep: dict[str, ModuleType], namespace: str
) -> None:
    """Also when the document id moved."""
    assert content_sweep
    read = importlib.import_module("_cs_project_records").read_view
    classify = importlib.import_module("_cs_project_classify").classify_run
    said = [fields(), {"kind": "artifact-metadata"}]
    base = document(*(annotation(f"Annotation-{n}", s) for n, s in enumerate(said)))
    head = document(*(annotation(f"Annotation-{1 - n}", s) for n, s in enumerate(said)))
    for node in head["@graph"][2:]:
        node["spdxId"] = node["spdxId"].replace("/d#", f"/{namespace}#")
    found = classify("c/annotation-full", (read(base), read(head)), None)
    assert [f.cls for f in found] == ["UNEXPLAINED"] * 2
