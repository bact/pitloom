# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict record of a dependency's version, and the entry that names
the rule of its pin, in the sweeps.

See also: test_content_sweep_conflict_form.py (the record of a field).
"""

from __future__ import annotations

import importlib
import json
from types import ModuleType
from typing import Any

import pytest

from tests._sweep_sboms import annotation, claim_text, document, fields

pytestmark = pytest.mark.platform


@pytest.fixture(name="form")
def form_fixture(content_sweep: dict[str, ModuleType]) -> ModuleType:
    """The compare of the two forms, loaded with the sweep's folder on the
    path."""
    assert content_sweep
    return importlib.import_module("_cs_conflict_form")


_LOCK = (
    claim_text("pylock.toml")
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


_LIST = claim_text("pyproject.toml")
_PIN = [_held("1", _LIST), _held("2", _LOCK)]
_RANGE = [_held(">=4", _LIST), _held("3", _LOCK)]
_NOTED = [_RANGE[0], _held("3", f"{_LOCK} | Note: supersedes a.lock")]
_SCRIPT = [_held(">=4", f"{_LIST} | Technique: call-keyword"), _RANGE[1]]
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
        (_RANGE, [_KEPT, _OVER | {"method": "derived"}], False),
        (_NOTED, [_KEPT | {"note": "supersedes a.lock"}, _OVER], True),
        (_NOTED, [_KEPT, _OVER], False),
        (_SCRIPT, [_KEPT, _OVER], True),
        (_SCRIPT, [_KEPT, _OVER | {"technique": "call-keyword"}], False),
        ([_RANGE[0], _held("3", f"{_LOCK} | Technique: x")], [_KEPT, _OVER], False),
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
        "other-method",
        "note",
        "note-lost",
        "list-technique",
        "list-technique-kept",
        "lock-technique-lost",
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
        ({"statement": json.dumps({"kind": "conflict", "candidate": [_KEPT]})}, False),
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
    before, after = (annotation("A", said) for said in (one, two))
    texts = json.dumps(before), json.dumps(after | change)
    assert form.same_conflict_element(*texts) is same
    assert not form.same_conflict_element(None, texts[1])


@pytest.mark.parametrize(
    ("kept", "version", "entry", "same"),
    [
        ({}, "3.6", {}, True),
        ({}, "3.6.0", {}, True),
        ({"value": "x"}, "x", {}, True),
        ({}, "3.7", {}, False),
        ({}, "3.6", None, True),
        ({"note": "n"}, "3.6", {}, True),
        ({}, "3.6", {"source": "setup.py"}, False),
        ({}, "3.6", {"agrees": [_NAMED]}, False),
        ({"agrees": [_NAMED]}, "3.6", {"agrees": [_NAMED]}, True),
        ({"status": "passed-over"}, "3.6", {}, False),
    ],
)
def test_the_version_kept_is_the_packages(
    form: ModuleType,
    kept: dict[str, Any],
    version: str,
    entry: dict[str, Any] | None,
    same: bool,
) -> None:
    said = [{"status": "selected", "value": "3.6", "source": "a", **kept}, _OVER]
    held = None if entry is None else {"source": "a", "rule": "explicit-pin", **entry}
    assert form.states_the_version(said, version, held) is same


def _fields_node(version: dict[str, Any], **extra: Any) -> dict[str, Any]:
    said = {"kind": "fields", "field": {"version": {"source": "a", **version}}}
    return {"type": "Annotation", "statement": json.dumps(said), **extra}


_RULED: dict[str, Any] = {"rule": "explicit-pin", "agrees": [_NAMED]}
_LINE = "Metadata provenance/2: version: Source: a | Basis: declared"
_AGREED_LINE = _LINE + " | Agrees: uv.lock | Rule: explicit-pin"


@pytest.mark.parametrize(
    ("one", "two", "same"),
    [
        ({"comment": _LINE}, {"comment": _AGREED_LINE}, True),
        (
            {"comment": _LINE + "; name: b"},
            {"comment": _AGREED_LINE + "; name: b"},
            True,
        ),
        ({"comment": _LINE}, {"comment": _AGREED_LINE + " | Note: x"}, False),
        ({"comment": _LINE, "name": "p"}, {"comment": _AGREED_LINE}, False),
        (_fields_node({}), _fields_node(_RULED), True),
        (_fields_node({}), _fields_node({"rule": "source-order"}), False),
        (_fields_node({}), _fields_node(_RULED, comment="x"), False),
        (_fields_node({}), {"statement": json.dumps({"kind": "conflict"})}, False),
        (None, {"comment": _AGREED_LINE}, False),
    ],
)
def test_a_version_that_also_names_the_rule_of_a_pin(
    form: ModuleType, one: Any, two: Any, same: bool
) -> None:
    texts = (None if node is None else json.dumps(node) for node in (one, two))
    assert form.same_version_element(*texts) is same


@pytest.mark.parametrize("disputed", [True, False])
def test_the_project_sweep_reads_the_rule_of_a_dependencys_pin(
    content_sweep: dict[str, ModuleType], disputed: bool
) -> None:
    """Only on a package that has a conflict record of its version."""
    assert content_sweep
    records = importlib.import_module("_cs_project_records")
    classify = importlib.import_module("_cs_project_classify").classify_run
    said = {"kind": "conflict", "field": "dependency_version", "candidates": _RANGE}
    views = []
    for line, extra in ((_LINE, {}), (_AGREED_LINE, _RULED)):
        notes = [annotation("Annotation-1", fields(**extra))]
        notes += [annotation("Annotation-9", said)] if disputed else []
        for note in notes:
            note["subject"] = "urn:x#D"
        sbom = document(*notes)
        dependency = {"type": "software_Package", "spdxId": "urn:x#D", "name": "d"}
        sbom["@graph"].append(dependency | {"comment": line})
        views.append(records.read_view(sbom))
    found = [f.cls for f in classify("c/both-full", tuple(views), None)]
    assert found == ["conflict-rule" if disputed else "UNEXPLAINED"] * 2
