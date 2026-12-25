# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One Annotation id in several fragments that say something of one base
model: a claim goes only with the value of each fragment that states it
(:mod:`pitloom.assemble.spdx3._fragments_model_names`).

See also: tests/assemble/test_fragments_generated_restated.py (Annotations
of their own ids).
"""

from __future__ import annotations

import json
from itertools import permutations
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core import claim as cm
from pitloom.core.claim import FIELDS_SCHEMA_V1, FIELDS_SCHEMA_V2
from pitloom.core.config import FragmentConfig
from tests._license_graph import fragment_graph, write_fragment
from tests.assemble.test_fragments_generated import (
    _MODEL,
    _NS,
    _base,
    _claim,
    _statement,
)
from tests.assemble.test_fragments_generated_restated import _base_model
from tests.provenance_helpers import statement_entries

_GENERATED = "label-summary"
_DIGEST = "ab" * 32
_OTHER = f"{_NS}#Other"
_BOTH: dict[str, str | None] = {"description": _GENERATED, "domain": None}
_Said = tuple[dict[str, Any], dict[str, str | None]]


def _orders(letters: str) -> list[tuple[str, ...]]:
    return list(permutations(letters))


def _left(
    tmp_path: Path,
    order: tuple[str, ...],
    said: dict[str, _Said],
    held: dict[str, str | None] | None = None,
) -> tuple[dict[str, Any], list[list[str]]]:
    """The model, and the fields of each Annotation of it, after the
    fragments *said* (the model's values, its claims) merge in *order* into
    a project whose own Annotation of that id, if any, claims *held*."""
    base = _base({"description": _GENERATED})
    own = next(o for o in base.object_set.objects if isinstance(o, spdx3.Annotation))
    if held is None:
        own.spdxId = f"{_NS}#own"
    else:
        own.spdxId = f"{_NS}#FA"
        own.statement = _statement(held)
    base.object_set.create_index()
    for letter, (values, fields) in said.items():
        annotation = {
            "type": "Annotation",
            "spdxId": f"{_NS}#FA",
            "annotationType": "other",
            "contentType": "application/json",
            "subject": _MODEL,
            "statement": _statement(fields),
        }
        model = {"type": "ai_AIPackage", "spdxId": _MODEL, "name": "m", **values}
        write_fragment(tmp_path / f"{letter}.json", fragment_graph([model, annotation]))
    merge_fragments(tmp_path, [FragmentConfig(path=f"{c}.json") for c in order], base)
    graph = json.loads(base.to_json())["@graph"]
    (merged,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    return merged, [
        sorted(statement_entries(json.loads(e["statement"])))
        for e in graph
        if e["type"] == "Annotation" and "#Annotation-run-" not in e["spdxId"]
    ]


@pytest.mark.parametrize("order", _orders("RC"), ids="".join)
def test_two_annotations_of_one_id_are_told_apart(
    tmp_path: Path, order: tuple[str, ...]
) -> None:
    """The restating fragment's claim goes with the value replaced, and the
    replacing one's stays, whichever comes first."""
    said: dict[str, _Said] = {
        "R": ({"description": "generated"}, {"description": _GENERATED}),
        "C": ({"description": "curated"}, {"description": None, "framework": None}),
    }
    _, left = _left(tmp_path, order, said)
    assert left == [["description", "framework"]]


@pytest.mark.parametrize("order", _orders("RCS"), ids="".join)
@pytest.mark.parametrize("held", [None, _BOTH], ids=["fragments", "and-the-project"])
def test_an_equal_claim_stays_with_the_value_kept(
    tmp_path: Path, order: tuple[str, ...], held: dict[str, str | None] | None
) -> None:
    """Two fragments restate the generated value and one replaces it, all
    with one equal Annotation: its claim is the replacing one's too."""
    said: dict[str, _Said] = {
        "R": ({"description": "generated"}, _BOTH),
        "C": ({"description": "curated"}, _BOTH),
        "S": ({"description": "generated"}, _BOTH),
    }
    model, left = _left(tmp_path, order, said, held)
    assert model["description"] == "curated"
    assert left == [["description", "domain"]]


@pytest.mark.parametrize("order", _orders("RCN"), ids="".join)
def test_a_claim_of_a_fragment_that_gives_no_value_stays(
    tmp_path: Path, order: tuple[str, ...]
) -> None:
    """The third fragment claims a description and gives none, so it did not
    restate the one replaced: its claim stays, as on a comment, whichever
    comes first."""
    said: dict[str, _Said] = {
        "R": ({"description": "generated"}, _BOTH),
        "C": ({"description": "curated"}, {"framework": None}),
        "N": ({}, _BOTH),
    }
    model, left = _left(tmp_path, order, said)
    assert model["description"] == "curated"
    assert {field for fields in left for field in fields} == {
        "description",
        "domain",
        "framework",
    }


def test_the_name_a_fragment_gives_keeps_its_equal_claim(tmp_path: Path) -> None:
    claims: dict[str, str | None] = {"name": None}
    model, left = _left(tmp_path, ("N",), {"N": ({"name": "nice"}, claims)}, claims)
    assert (model["name"], left) == ("nice", [["name"]])


_V1_DOMAIN = json.dumps(
    {
        "schema": FIELDS_SCHEMA_V1,
        "kind": "fields",
        "fields": {"domain": {"source": "m"}},
    }
)
_V2 = json.dumps(
    {
        "schema": FIELDS_SCHEMA_V2,
        "kind": "fields",
        "field": {
            name: dict(cm.claim_record(_claim(name, _GENERATED)))
            for name in ("description", "name")
        },
        "legacy": {"domain": {"source": "m"}},
    }
)


def _model(values: dict[str, Any], spdx_id: str = _MODEL) -> dict[str, Any]:
    return {
        "type": "ai_AIPackage",
        "spdxId": spdx_id,
        "name": "m",
        "verifiedUsing": [
            {"type": "Hash", "algorithm": "sha256", "hashValue": _DIGEST}
        ],
        **values,
    }


def _of_model(statement: str | None, subject: str = _MODEL) -> dict[str, Any]:
    """The Annotation every file of a merge has, ``#FA``."""
    annotation = {
        "type": "Annotation",
        "spdxId": f"{_NS}#FA",
        "annotationType": "other",
        "contentType": "application/json",
        "subject": subject,
    }
    return annotation if statement is None else {**annotation, "statement": statement}


def _merged(
    tmp_path: Path, held: str | None, *fragments: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """The ``fields`` Annotations after *fragments* merge into a project
    whose own ``#FA``, if any, states *held*."""
    base = _base({"description": _GENERATED})
    package = _base_model(base)
    package.verifiedUsing = [
        spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha256, hashValue=_DIGEST)
    ]
    own = next(o for o in base.object_set.objects if isinstance(o, spdx3.Annotation))
    own.spdxId = f"{_NS}#own" if held is None else f"{_NS}#FA"
    own.statement = own.statement if held is None else held
    base.object_set.create_index()
    for number, elements in enumerate(fragments):
        write_fragment(tmp_path / f"{number}.json", fragment_graph(elements))
    paths = [FragmentConfig(path=f"{n}.json") for n in range(len(fragments))]
    merge_fragments(tmp_path, paths, base)
    return [
        e
        for e in json.loads(base.to_json())["@graph"]
        if e["type"] == "Annotation"
        and "#Annotation-run-" not in e["spdxId"]
        and json.loads(e["statement"])["kind"] == "fields"
    ]


def _named(annotations: list[dict[str, Any]]) -> list[list[str]]:
    return [sorted(statement_entries(json.loads(a["statement"]))) for a in annotations]


@pytest.mark.parametrize("statement", [_V1_DOMAIN, None], ids=["fewer", "none"])
@pytest.mark.parametrize(
    ("values", "left"),
    [
        ({"description": "curated"}, ["domain", "name"]),
        ({"name": "nice"}, ["description", "domain"]),
    ],
    ids=["description", "name"],
)
def test_a_shared_claim_the_fragment_does_not_name_goes(
    tmp_path: Path, statement: str | None, values: dict[str, str], left: list[str]
) -> None:
    """The fragment's Annotation folds into the project's and says nothing
    of the value it replaces."""
    found = _merged(tmp_path, _V2, [_model(values), _of_model(statement)])
    assert _named(found) == [left]


@pytest.mark.parametrize("swap", [False, True], ids=["RC", "CR"])
def test_a_claim_shared_with_a_fragment_that_does_not_name_it_goes(
    tmp_path: Path, swap: bool
) -> None:
    fragments = [
        [_model({"description": "generated"}), _of_model(_V2)],
        [_model({"description": "curated"}), _of_model(_V1_DOMAIN)],
    ]
    found = _merged(tmp_path, None, *(fragments[::-1] if swap else fragments))
    assert _named(found) == [["domain", "name"]]


@pytest.mark.parametrize("held", [None, _V2], ids=["fragments", "and-the-project"])
@pytest.mark.parametrize("swap", [False, True], ids=["RC", "CR"])
@pytest.mark.parametrize("subject", [_MODEL, _OTHER], ids=["base-id", "own-id"])
def test_a_shared_claim_of_a_model_folded_by_digest_stays(
    tmp_path: Path, held: str | None, swap: bool, subject: str
) -> None:
    """The replacing model has an id of its own; its Annotation names it, or
    the project's model by that one's id."""
    fragments = [
        [_model({"description": "generated"}), _of_model(_V2)],
        [_model({"description": "curated"}, _OTHER), _of_model(_V2, subject)],
    ]
    found = _merged(tmp_path, held, *(fragments[::-1] if swap else fragments))
    assert _named(found) == [["description", "domain", "name"]]


@pytest.mark.parametrize("held", [None, _V2], ids=["fragments", "and-the-project"])
@pytest.mark.parametrize("swap", [False, True], ids=["RT", "TR"])
@pytest.mark.parametrize("replaces", [True, False], ids=["one", "neither"])
def test_a_shared_annotation_of_one_of_two_models(
    tmp_path: Path, held: str | None, swap: bool, replaces: bool
) -> None:
    """One fragment's two models fold into the project's, and its Annotation
    names that by id: whose it is cannot be told, so its claim goes only
    when both restated the value replaced."""
    second = "curated" if replaces else "generated"
    fragments = [
        [_model({"description": "generated"}), _of_model(_V2)],
        [
            _model({"description": "generated"}, f"{_NS}#T1"),
            _model({"description": second}, f"{_NS}#T2"),
            _of_model(_V2),
        ],
    ]
    curated = [_model({"description": "curated"}, f"{_NS}#C")]
    found = _merged(tmp_path, held, *(fragments[::-1] if swap else fragments), curated)
    described = ["description"] if replaces else []
    assert _named(found) == [[*described, "domain", "name"]]


@pytest.mark.parametrize("held", [None, _V2], ids=["fragments", "and-the-project"])
@pytest.mark.parametrize("swap", [False, True], ids=["RT", "TR"])
@pytest.mark.parametrize("letter", ["R", "C"])
def test_a_shared_annotation_of_one_of_two_models_by_its_id(
    tmp_path: Path, held: str | None, swap: bool, letter: str
) -> None:
    """As above, but it names the one model it is of: the claim goes with
    the restating one's value and stays with the replacing one's."""
    fragments = [
        [_model({"description": "generated"}), _of_model(_V2)],
        [
            _model({"description": "generated"}, f"{_NS}#R"),
            _model({"description": "curated"}, f"{_NS}#C"),
            _of_model(_V2, f"{_NS}#{letter}"),
        ],
    ]
    found = _merged(tmp_path, held, *(fragments[::-1] if swap else fragments))
    described = ["description"] if letter == "C" else []
    assert _named(found) == [[*described, "domain", "name"]]


def test_an_annotation_names_a_model_by_the_id_it_had(tmp_path: Path) -> None:
    """The restating fragment gives the project's model a pinned id, which
    more files use, and names it by the old one: still that fragment's."""
    pinned = "https://example.org/pinned"
    users: list[list[dict[str, Any]]] = [
        [{"type": "software_Package", "spdxId": f"{pinned}#X{n}", "name": f"x{n}"}]
        for n in range(3)
    ]
    statement = _statement({"description": _GENERATED, "domain": None})
    found = _merged(
        tmp_path,
        None,
        [_model({"description": "generated"}, f"{pinned}#M"), _of_model(statement)],
        [_model({"description": "curated"}, f"{pinned}#M")],
        *users,
    )
    assert [a["subject"] for a in found] == [f"{pinned}#M"]
    assert _named(found) == [["domain"]]


@pytest.mark.parametrize("held", [None, _V2], ids=["fragments", "and-the-project"])
@pytest.mark.parametrize("restated", [_V2, None], ids=["equal", "none"])
@pytest.mark.parametrize("order", _orders("ORC"), ids="".join)
def test_a_shared_claim_of_a_fragment_with_no_model_stays(
    tmp_path: Path, held: str | None, restated: str | None, order: tuple[str, ...]
) -> None:
    """A fragment holds only the Annotation, of the project's model: it
    restates no value, so its claim stays."""
    fragments = {
        "O": [_of_model(_V2)],
        "R": [_model({"description": "generated"}), _of_model(restated)],
        "C": [_model({"description": "curated"})],
    }
    found = _merged(tmp_path, held, *(fragments[letter] for letter in order))
    assert _named(found) == [["description", "domain", "name"]]
