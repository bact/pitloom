# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance of a fragment that restates a value Pitloom generated for
a base model: it goes with the base's when another fragment's value replaces
the generated one, and stays whenever the value it describes is the one kept.

See also: tests/assemble/test_fragments_generated.py (the replacement itself)
and tests/assemble/test_fragments_generated_provenance.py (the base's
provenance).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from itertools import permutations
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core import claim as cm
from pitloom.core.config import FragmentConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._license_graph import fragment_graph, write_fragment

# pylint: disable-next=unused-import
from tests.assemble.test_fragments_generated import (  # noqa: F401
    _MODEL,
    _NS,
    _base,
    _claim,
    _levels,
    _merge,
    _statement,
)
from tests.provenance_helpers import statement_entries

_GENERATED = "label-summary"
_DERIVED = "format-implied"
_APPLICATION = "ai_informationAboutApplication"
_DIGEST = "ab" * 32
_LINE = "Metadata provenance/2: "
_CLAIM = "description: " + cm.claim_string(_claim("description", _GENERATED))
_OWN_CLAIM = _CLAIM.replace("Source: m", "Source: f")
_FOREIGN = '{"fields": {"description": {"method": "label-summary"}}}'


def _fields(annotations: list[dict[str, Any]], fragment: int) -> list[str] | None:
    """The fields of the ``fields`` Annotation fragment number *fragment*
    brought, or ``None`` when the output has no such Annotation."""
    for annotation in annotations:
        if annotation["spdxId"] == f"{_NS}#FA-{fragment}":
            return sorted(statement_entries(json.loads(annotation["statement"])))
    return None


def _base_model(base: Spdx3JsonExporter) -> spdx3.ai_AIPackage:
    return next(o for o in base.object_set.objects if isinstance(o, spdx3.ai_AIPackage))


def _in_order(order: str, **fragments: dict[str, Any]) -> list[dict[str, Any]]:
    """The fragments named by each letter of *order*."""
    return [fragments[letter] for letter in order]


@pytest.mark.parametrize("order", ["RC", "CR"])
@pytest.mark.parametrize(
    ("restated", "comment_left", "fields_left"),
    [
        ({"_provenance": {"description": _GENERATED}}, "", None),
        ({"comment": _LINE + _CLAIM}, "", None),  # the base's own line
        ({"comment": _LINE + _OWN_CLAIM}, "", None),
        (
            {
                "comment": f"note\n{_LINE}{_CLAIM}; framework: Source: f",
                "_provenance": {"description": _GENERATED, "framework": None},
            },
            f"note\n{_LINE}framework: Source: f",
            ["framework"],
        ),
    ],
    ids=["annotation", "comment", "comment-own-source", "other-fields-stay"],
)
def test_a_restating_fragments_provenance_goes_with_the_replaced_value(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    order: str,
    restated: dict[str, Any],
    comment_left: str,
    fields_left: list[str] | None,
) -> None:
    """A fragment that says again what Pitloom generated, with its own claim
    that it was generated, keeps no claim of it once another fragment's value
    replaced it, before or after: only that field's entry goes, an Annotation
    left with no field goes whole, and the replacing fragment's own provenance
    of its value stays."""
    base = _base({"description": _GENERATED})
    fragments = _in_order(
        order,
        R={"description": "generated", **restated},
        C={"description": "curated", "_provenance": {"description": None}},
    )
    model, records, annotations = _merge(tmp_path, caplog, base, fragments)
    assert (model["description"], _levels(records)) == ("curated", [logging.INFO])
    assert _GENERATED not in json.dumps([model, annotations])
    assert model.get("comment", "") == comment_left
    assert _fields(annotations, order.index("R")) == fields_left
    assert _fields(annotations, order.index("C")) == ["description"]


@pytest.mark.parametrize("order", ["AB", "BA"])
@pytest.mark.parametrize(
    ("first", "second", "kept"),
    [
        # Nothing replaces the generated value: the restated claim is true.
        ("generated", None, "generated"),
        # The fragment's own generated value replaces the base's.
        ("generated anew", "generated anew", "generated anew"),
        # A claim for the value another fragment gives too.
        ("curated", "curated", "curated"),
    ],
    ids=["not-replaced", "own-value-wins", "equal-to-the-kept"],
)
def test_a_fragments_claim_for_the_value_kept_stays(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    order: str,
    first: str,
    second: str | None,
    kept: str,
) -> None:
    claims = {
        "description": first,
        "comment": _LINE + _OWN_CLAIM,
        "_provenance": {"description": _GENERATED},
    }
    other = {} if second is None else {"description": second}
    fragments = _in_order(order, A=claims, B=other)
    model, records, annotations = _merge(
        tmp_path, caplog, _base({"description": _GENERATED}), fragments
    )
    assert model["description"] == kept
    assert logging.WARNING not in _levels(records)
    assert _OWN_CLAIM in model["comment"]
    assert _fields(annotations, order.index("A")) == ["description"]


@pytest.mark.parametrize("order", ["RC", "CR"])
def test_a_restating_fragments_other_annotation_is_untouched(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, order: str
) -> None:
    """An Annotation that is no Pitloom ``fields`` statement is not read as
    provenance, whatever it names."""
    fragments = _in_order(
        order,
        R={"description": "generated", "_provenance": _FOREIGN},
        C={"description": "curated"},
    )
    model, _, annotations = _merge(
        tmp_path, caplog, _base({"description": _GENERATED}), fragments
    )
    assert model["description"] == "curated"
    assert [a["statement"] for a in annotations] == [_FOREIGN]


@pytest.mark.parametrize("order", ["".join(p) for p in permutations("ABC")])
def test_every_restating_fragment_loses_its_claim(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, order: str
) -> None:
    """Two fragments restate, one replaces: wherever the replacement comes."""
    restated = {"description": "generated", "_provenance": {"description": _GENERATED}}
    curated = {"description": "curated", "_provenance": {"description": None}}
    fragments = _in_order(order, A=restated, B=restated, C=curated)
    model, records, annotations = _merge(
        tmp_path, caplog, _base({"description": _GENERATED}), fragments
    )
    assert (model["description"], _levels(records)) == ("curated", [logging.INFO])
    assert _GENERATED not in json.dumps([model, annotations])
    left = [_fields(annotations, order.index(letter)) for letter in "ABC"]
    assert left == [None, None, ["description"]]


#: A property's value restated in another order or spelling, and a new one.
_RESPELT: dict[str, tuple[Any, Any]] = {
    "ai_domain": (["d0", "d1"], ["curated"]),
    _APPLICATION: ('{ "outputs": ["x"] }', '{"outputs":["y"]}'),
}


@pytest.mark.parametrize("order", ["RC", "CR"])
@pytest.mark.parametrize(
    ("key", "claimed"),
    [
        ("ai_domain", ["domain"]),
        (_APPLICATION, ["input"]),
        (_APPLICATION, ["output"]),
        (_APPLICATION, ["input", "output"]),
    ],
    ids=["list-reordered", "json-inputs", "json-outputs", "json-both"],
)
def test_a_reordered_or_respelt_restatement_loses_its_claim(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    order: str,
    key: str,
    claimed: list[str],
) -> None:
    """A restatement in another list order or JSON spelling is one all the
    same: every field of the property goes from its provenance, no other."""
    base = _base({"domain": _DERIVED, "output": _DERIVED})
    _base_model(base).ai_domain = ["d1", "d0"]
    restated, curated = _RESPELT[key]
    claims = {**dict.fromkeys(claimed, _DERIVED), "framework": None}
    fragments = _in_order(
        order, R={key: restated, "_provenance": claims}, C={key: curated}
    )
    model, records, annotations = _merge(tmp_path, caplog, base, fragments)
    assert (model[key], _levels(records)) == (curated, [logging.INFO])
    assert _fields(annotations, order.index("R")) == ["framework"]


@pytest.mark.parametrize(
    ("by_id", "subject_base", "restated_left"),
    [
        ("R", False, None),
        ("C", False, None),
        # Both fold by digest and both Annotations name the base model: whose
        # each is cannot be told, so neither is touched.
        ("RC", True, ["description"]),
        ("CR", True, ["description"]),
    ],
    ids=["R-by-id", "C-by-id", "of-base-RC", "of-base-CR"],
)
def test_two_models_of_one_fragment_keep_their_annotations_apart(
    tmp_path: Path, by_id: str, subject_base: bool, restated_left: list[str] | None
) -> None:
    """One fragment file with a restating and a replacing model of one base
    model, one folded by id and one by digest: only the restating model's
    Annotation loses the field, as when each comes in a file of its own.
    The replacing model's is never touched, whichever sorts first."""
    base = _base({"description": _GENERATED})
    _base_model(base).verifiedUsing = [
        spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha256, hashValue=_DIGEST)
    ]
    said: dict[str, tuple[str, dict[str, str | None]]] = {
        "R": ("generated", {"description": _GENERATED}),
        "C": ("curated", {"description": None, "framework": None}),
    }
    elements: list[dict[str, Any]] = []
    for n, (letter, (description, fields)) in enumerate(said.items()):
        spdx_id = _MODEL if letter == by_id else f"{_NS}#o{by_id.find(letter)}"
        elements += [
            {
                "type": "ai_AIPackage",
                "spdxId": spdx_id,
                "name": "m",
                "description": description,
                "verifiedUsing": [
                    {"type": "Hash", "algorithm": "sha256", "hashValue": _DIGEST}
                ],
            },
            {
                "type": "Annotation",
                "spdxId": f"{_NS}#FA-{n}",
                "annotationType": "other",
                "contentType": "application/json",
                "subject": _MODEL if subject_base else spdx_id,
                "statement": _statement(fields),
            },
        ]
    write_fragment(tmp_path / "f.spdx3.json", fragment_graph(elements))
    merge_fragments(tmp_path, [FragmentConfig(path="f.spdx3.json")], base)
    graph = json.loads(base.to_json())["@graph"]
    models = [e for e in graph if e["type"] == "ai_AIPackage"]
    assert [m["description"] for m in models] == ["curated"]
    annotations = [e for e in graph if e["type"] == "Annotation"]
    assert _fields(annotations, 0) == restated_left
    assert _fields(annotations, 1) == ["description", "framework"]


@pytest.mark.parametrize("order", ["RC", "CR"])
def test_two_fragments_annotations_of_one_id_are_told_apart(
    tmp_path: Path, order: str
) -> None:
    """The restating fragment's claim goes with the value replaced, and the
    replacing one's stays, whichever comes first."""
    base = _base({"description": _GENERATED})
    said: dict[str, tuple[str, dict[str, str | None]]] = {
        "R": ("generated", {"description": _GENERATED}),
        "C": ("curated", {"description": None, "framework": None}),
    }
    for letter, (description, fields) in said.items():
        elements = [
            {
                "type": "ai_AIPackage",
                "spdxId": _MODEL,
                "name": "m",
                "description": description,
            },
            {
                "type": "Annotation",
                "spdxId": f"{_NS}#FA-0",
                "annotationType": "other",
                "contentType": "application/json",
                "subject": _MODEL,
                "statement": _statement(fields),
            },
        ]
        write_fragment(tmp_path / f"{letter}.json", fragment_graph(elements))
    merge_fragments(tmp_path, [FragmentConfig(path=f"{c}.json") for c in order], base)
    graph = json.loads(base.to_json())["@graph"]
    (statement,) = [
        json.loads(e["statement"])
        for e in graph
        if e["type"] == "Annotation" and "RunRecord" not in e["spdxId"]
    ]
    assert sorted(statement_entries(statement)) == ["description", "framework"]
