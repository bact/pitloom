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
from pitloom.core.config import FragmentConfig
from tests._license_graph import fragment_graph, write_fragment
from tests.assemble.test_fragments_generated import _MODEL, _NS, _base, _statement
from tests.provenance_helpers import statement_entries

_GENERATED = "label-summary"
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
        if e["type"] == "Annotation" and "RunRecord" not in e["spdxId"]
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
