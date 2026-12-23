# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A relationship stated twice, beyond the two-edge case: a root or another
relationship naming the folded one, a statement made three times, one
restated under its own id, ids in natural order, a pair kept apart said
once.

See also: tests/assemble/test_fragments_relationships.py (the rule on two
statements, every surface), tests/assemble/test_document_finish.py (one
build stating a relationship twice) and
:mod:`pitloom.assemble.spdx3._fragments_relationships`.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from tests._license_graph import fragment_graph
from tests.assemble.test_fragments_relationships import (
    _BASE,
    _FRAG,
    _KEPT,
    _OTHER,
    _base,
    _coded,
    _edge,
    _merged,
    _relationships,
    _same,
)

pytestmark = pytest.mark.platform

#: Not ``other``, whose comments are never joined.
_ON_EDGE = "hasDocumentation"


def _on(spdx_id: str, end: str, **extra: Any) -> dict[str, Any]:
    """A relationship from the model to the relationship *end*."""
    return {
        "type": "Relationship",
        "spdxId": spdx_id,
        "from": f"{_BASE}#model",
        "to": [end],
        "relationshipType": _ON_EDGE,
    } | extra


@pytest.fixture(autouse=True, name="_pinned")
def pinned_fixture(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")


def test_an_envelope_rooting_the_restated_edge_roots_the_one_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    envelope = {
        "type": "SpdxDocument",
        "spdxId": f"{_FRAG}#doc",
        "rootElement": [_OTHER],
    }
    fragment = fragment_graph([_edge(_OTHER, comment="c"), envelope], _FRAG)
    sbom = _same(_merged(tmp_path, _base(_edge(_KEPT)), fragment, monkeypatch))
    (doc,) = [e for e in json.loads(sbom)["@graph"] if e["type"] == "SpdxDocument"]
    assert _OTHER not in doc["rootElement"]
    assert _KEPT in doc["rootElement"]


def test_a_relationship_on_a_folded_one_folds_once_re_pointed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = _base(_edge(_KEPT), _on(f"{_BASE}#Relationship-2", _KEPT, comment="a"))
    fragment = fragment_graph(
        [_edge(_OTHER), _on(f"{_FRAG}#Relationship-8", _OTHER, comment="b")], _FRAG
    )
    got = _relationships(_same(_merged(tmp_path, base, fragment, monkeypatch)))
    assert [(e["spdxId"], e["to"], e.get("comment")) for e in got] == [
        (_KEPT, [f"{_BASE}#base"], None),
        (f"{_BASE}#Relationship-2", [_KEPT], "a; b"),
    ]


def test_a_root_on_a_relationship_folded_twice_names_the_last_one_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    on_kept = f"{_BASE}#Relationship-2"
    first, second = f"{_FRAG}#Relationship-6", f"{_FRAG}#Relationship-7"
    envelope = {"type": "SpdxDocument", "spdxId": f"{_FRAG}#doc"}
    fragment = fragment_graph(
        [
            _edge(_OTHER),
            # One statement now (both on _OTHER), then, once _OTHER is
            # folded, the base's on _KEPT.
            _on(first, _OTHER),
            _on(second, _OTHER),
            envelope | {"rootElement": [second]},
        ],
        _FRAG,
    )
    base = _base(_edge(_KEPT), _on(on_kept, _KEPT))
    sbom = _same(_merged(tmp_path, base, fragment, monkeypatch))
    assert [e["spdxId"] for e in _relationships(sbom)] == [_KEPT, on_kept]
    (doc,) = [e for e in json.loads(sbom)["@graph"] if e["type"] == "SpdxDocument"]
    assert on_kept in doc["rootElement"]


def test_a_list_naming_two_folded_ids_names_the_kept_one_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    on_both = _on(f"{_FRAG}#Relationship-8", _KEPT) | {"to": [_KEPT, _OTHER]}
    fragment = fragment_graph([_edge(_OTHER), on_both], _FRAG)
    got = _relationships(
        _same(_merged(tmp_path, _base(_edge(_KEPT)), fragment, monkeypatch))
    )
    assert [e["to"] for e in got if e["relationshipType"] == _ON_EDGE] == [[_KEPT]]


def test_a_comment_stated_again_is_not_joined_or_said_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    base = _base(_edge(_KEPT, comment="one"))
    fragment = fragment_graph(
        [
            _edge(f"{_FRAG}#Relationship-8", comment="two"),
            _edge(_OTHER, comment="one"),
        ],
        _FRAG,
    )
    with caplog.at_level(logging.INFO):
        outputs = _merged(tmp_path, base, fragment, monkeypatch)
    got = _relationships(_same(outputs))
    assert [(e["spdxId"], e["comment"]) for e in got] == [(_KEPT, "one; two")]
    assert len(_coded(caplog)) == 2  # "two" joined, once per input order


@pytest.mark.parametrize(
    ("extras", "kept", "warned"),
    [
        pytest.param(
            ({"completeness": "noAssertion"}, {"completeness": "complete"}),
            {"completeness": "complete"},
            False,
            id="no-assertion-yields",
        ),
        pytest.param(
            ({"completeness": "complete"}, {"completeness": "noAssertion"}),
            {"completeness": "complete"},
            False,
            id="no-assertion-yields-later",
        ),
        pytest.param(
            ({"completeness": "complete"}, {"completeness": "incomplete"}),
            {"completeness": "complete"},
            True,
            id="two-values",
        ),
        pytest.param(
            ({"comment": "one"}, {"comment": "two"}),
            {"comment": "one; two"},
            False,
            id="comments-joined",
        ),
    ],
)
def test_a_restatement_under_the_same_id_is_one_element(
    extras: tuple[dict[str, Any], dict[str, Any]],
    kept: dict[str, Any],
    warned: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    base_extra, frag_extra = extras
    fragment = fragment_graph([_edge(_KEPT, **frag_extra)], _FRAG)
    base = _base(_edge(_KEPT, **base_extra))
    with caplog.at_level(logging.INFO):
        # The base file first: under one id the earlier file's value is kept.
        outputs = _merged(tmp_path, base, fragment, monkeypatch)
    (edge,) = _relationships(outputs["ab"])
    assert {k: edge[k] for k in kept} == kept
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count("fragment-conflict") == (2 if warned else 0)
    assert "relationship-conflict" not in codes


def test_ids_fold_to_the_lowest_in_natural_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fragment = fragment_graph(
        [
            _edge(f"{_FRAG}#Relationship-10", comment="ten"),
            _edge(f"{_FRAG}#Relationship-9", comment="nine"),
            _edge(f"{_FRAG}#Relationship-8", comment="eight"),
        ],
        _FRAG,
    )
    got = _relationships(_same(_merged(tmp_path, _base(), fragment, monkeypatch)))
    # In string order -10 is lowest: "ten; eight; nine" on Relationship-10.
    assert [(e["spdxId"], e["comment"]) for e in got] == [
        (f"{_FRAG}#Relationship-8", "eight; nine; ten")
    ]


def test_a_pair_kept_apart_is_said_once_when_another_fold_repeats_the_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    base = _base(
        _edge(_KEPT, completeness="complete"),
        _on(f"{_BASE}#Relationship-2", f"{_BASE}#base"),
    )
    fragment = fragment_graph(
        [
            _edge(_OTHER, completeness="incomplete"),
            # Folded into Relationship-2: a second pass groups the two above
            # again.
            _on(f"{_FRAG}#Relationship-8", f"{_BASE}#base", comment="z"),
        ],
        _FRAG,
    )
    with caplog.at_level(logging.INFO):
        outputs = _merged(tmp_path, base, fragment, monkeypatch)
    got = _relationships(_same(outputs))
    assert [e["spdxId"] for e in got] == [_KEPT, f"{_BASE}#Relationship-2", _OTHER]
    assert (
        _coded(caplog)
        == [
            f"Merge: ELEMENT={_KEPT}: relationship also stated as {_OTHER} with "
            "another completeness; both kept"
        ]
        * 2
    )  # once per input order


@pytest.mark.parametrize(
    ("states", "kept", "said"),
    [
        pytest.param(
            ("noAssertion", "complete", "incomplete"),
            [(_KEPT, "complete"), (_OTHER, "incomplete")],
            [(_KEPT, _OTHER)],
            id="second-folds-into-first-third-clashes",
        ),
        pytest.param(
            ("complete", "incomplete", "incomplete"),
            [(_KEPT, "complete"), (f"{_FRAG}#Relationship-8", "incomplete")],
            [(_KEPT, f"{_FRAG}#Relationship-8")],
            id="third-folds-into-the-second",
        ),
    ],
)
def test_the_pair_that_clashed_is_named_with_three_statements(
    states: tuple[str, str, str],
    kept: list[tuple[str, str]],
    said: list[tuple[str, str]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    base = _base(_edge(_KEPT, completeness=states[0]))
    ids = (f"{_FRAG}#Relationship-8", _OTHER)
    fragment = fragment_graph(
        [_edge(i, completeness=s) for i, s in zip(ids, states[1:], strict=True)],
        _FRAG,
    )
    with caplog.at_level(logging.INFO):
        outputs = _merged(tmp_path, base, fragment, monkeypatch)
    got = _relationships(_same(outputs))
    assert [(e["spdxId"], e["completeness"]) for e in got] == kept
    assert (
        _coded(caplog)
        == [
            f"Merge: ELEMENT={one}: relationship also stated as {other} with "
            "another completeness; both kept"
            for one, other in said
        ]
        * 2
    )
