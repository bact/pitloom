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


@pytest.mark.parametrize(
    ("one", "two", "ruled"),
    [
        ({"source": "a"}, {"source": "a", "rule": "source-order"}, True),
        ({"source": "a"}, {"source": "a", "rule": "variant-default"}, False),
        ({"source": "a"}, {"source": "b", "rule": "source-order"}, False),
        (["Source: a"], ["Source: a | Rule: source-order"], True),
        ("Source: a", "Source: a", False),
        (1, 2, False),
    ],
)
def test_an_entry_that_also_names_the_rule(
    form: ModuleType, one: Any, two: Any, ruled: bool
) -> None:
    assert form.names_the_rule(one, two) is ruled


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
