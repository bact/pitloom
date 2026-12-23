# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""Which package of a merged document a fragment's base-model stub is
joined to, on graphs no ``loom enrich`` fragment gives alone: one stub of
two models, one the model's document holds already, an end that is no stub.

See also: tests/assemble/test_fragments_base_stubs.py (through the CLI).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_base_stubs import join_base_stubs
from pitloom.assemble.spdx3._fragments_ids import rename_id_clash
from pitloom.core.model_stub import (
    BASE_MODEL_REF_COMMENT,
    BASE_MODEL_STUB_COMMENT,
    is_base_model_stub,
)

from .conftest import _make_ci

_NS = "https://example.com/d#"


def _package(name: str, spdx_id: str, stub: bool = True) -> spdx3.ai_AIPackage:
    package = spdx3.ai_AIPackage(
        spdxId=_NS + spdx_id, name=name, creationInfo=_make_ci()
    )
    if stub:
        package.comment = BASE_MODEL_STUB_COMMENT
    return package


def _edge(spdx_id: str, model: str, to: str) -> spdx3.Relationship:
    return spdx3.Relationship(
        spdxId=_NS + spdx_id,
        from_=_NS + model,
        to=[_NS + to],
        relationshipType=spdx3.RelationshipType.descendantOf,
        creationInfo=_make_ci(),
    )


def _set(*objects: spdx3.SHACLObject) -> spdx3.SHACLObjectSet:
    held = spdx3.SHACLObjectSet()
    for obj in objects:
        held.add(obj)
    return held


def _short(ref: str | spdx3.Element) -> str:
    return str(ref if isinstance(ref, str) else ref.spdxId).removeprefix(_NS)


def _join(
    own: list[tuple[str, str]], stated: list[tuple[str, str]], *others: spdx3.Element
) -> set[str]:
    """What a fragment's relationships name, *stated* of models that
    descend from *own* in another document; each base model but *others*
    is a stub named ``Llama``."""
    given = {_short(str(other.spdxId)): other for other in others}

    def part(edges: list[tuple[str, str]], prefix: str) -> list[spdx3.SHACLObject]:
        names = sorted({to for _, to in edges})
        found = [_edge(f"{prefix}{at}", *edge) for at, edge in enumerate(edges)]
        return [*found, *(given.get(name) or _package("Llama", name) for name in names)]

    models = [_package(m, m, stub=False) for m in sorted({m for m, _ in own})]
    fragment = _set(*part(stated, "f"))
    join_base_stubs(_set(*models, *part(own, "own")), [fragment])
    rels = [o for o in fragment.objects if isinstance(o, spdx3.Relationship)]
    return {_short(to) for rel in rels for to in rel.to}


@pytest.mark.parametrize(
    ("own", "stated", "joined"),
    [
        ([("m", "x")], [("m", "s")], {"s": "x"}),
        ([("m", "x"), ("n", "x")], [("m", "s"), ("n", "s")], {"s": "x"}),
        ([("m", "x"), ("n", "y")], [("m", "s"), ("n", "s")], {}),
        ([("m", "x")], [("m", "s"), ("n", "s")], {}),
        ([("m", "x"), ("m", "s")], [("m", "s")], {}),
        ([("m", "s")], [("m", "s")], {}),
        ([("m", "x"), ("m", "y")], [("m", "s")], {}),
    ],
    ids=[
        "one",
        "two-models-of-one",
        "two-models-of-two",
        "one-model-has-none",
        "held-already-with-another",
        "held-already",
        "two-of-one-model",
    ],
)
def test_a_stub_is_joined_to_one_package_only(
    own: list[tuple[str, str]], stated: list[tuple[str, str]], joined: dict[str, str]
) -> None:
    assert _join(own, stated) == {joined.get(to, to) for _, to in stated}


def test_a_package_of_another_name_or_no_stub_is_not_joined() -> None:
    real = _package("Llama", "s", stub=False)
    assert _join([("m", "x")], [("m", "s")], real) == {"s"}
    other = _package("Other", "x")
    assert _join([("m", "x")], [("m", "s")], other) == {"s"}


def test_an_end_that_is_no_model_is_not_joined() -> None:
    package = spdx3.software_Package(
        spdxId=_NS + "x", name="Llama", creationInfo=_make_ci()
    )
    assert _join([("m", "x")], [("m", "s")], package) == {"s"}


def test_a_later_fragment_s_stub_is_the_one_an_earlier_kept() -> None:
    """A base model no document of the model states: one, not two."""
    held = _set(_package("m", "m", stub=False))
    parts = [
        _set(_edge(f"e{at}", "m", f"s{at}"), _package("Llama", f"s{at}"))
        for at in (1, 2)
    ]
    join_base_stubs(held, parts)
    ends = [
        _short(to)
        for part in parts
        for rel in part.objects
        if isinstance(rel, spdx3.Relationship)
        for to in rel.to
    ]
    assert ends == ["s1", "s1"]


def test_a_reference_of_another_fragment_follows_the_joined_stub() -> None:
    held = _set(_package("m", "m", stub=False), _edge("o", "m", "x"))
    held.add(_package("Llama", "x"))
    note = spdx3.Annotation(
        spdxId=_NS + "note",
        subject=_NS + "s",
        annotationType=spdx3.AnnotationType.other,
        creationInfo=_make_ci(),
    )
    parts = [_set(_edge("e", "m", "s"), _package("Llama", "s")), _set(note)]
    join_base_stubs(held, parts)
    assert note.subject == _NS + "x"


def test_two_stubs_of_one_fragment_never_take_one_id() -> None:
    held = _set(_package("m", "m", stub=False), _edge("o", "m", "x"))
    held.add(_package("Llama", "x"))
    stubs = [_package("Llama", name) for name in ("s", "t")]
    part = _set(_edge("e", "m", "s"), _edge("f", "m", "t"), *stubs)
    join_base_stubs(held, [part])
    assert [_short(str(stub.spdxId)) for stub in stubs] == ["x", "t"]


def test_a_digest_that_differs_is_what_an_id_clash_names(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Of two relationships too, whatever their ends."""
    rels = [_edge("e", "m", "x"), _edge("e", "m", "y")]
    for rel, value in zip(rels, "ab", strict=True):
        rel.verifiedUsing = [
            spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha256, hashValue=value * 64)
        ]
    rename_id_clash(rels[0], rels[1], _NS.rstrip("#"), set())
    (record,) = caplog.records
    assert getattr(record, "pitloom_code", "") == "fragment-id-conflict"


@pytest.mark.parametrize("located", [False, True], ids=["unlocated", "located"])
def test_the_stubs_of_two_fragments_are_one_and_keep_their_facts(
    located: bool,
) -> None:
    """A joined stub is still a stub, not a model a document describes."""

    def stub(name: str) -> spdx3.ai_AIPackage:
        package = _package("Llama", name, stub=not located)
        if located:
            package.externalRef = [
                spdx3.ExternalRef(
                    comment=BASE_MODEL_REF_COMMENT,
                    externalRefType=spdx3.ExternalRefType.altWebPage,
                    locator=["https://example.com/llama"],
                )
            ]
        return package

    held = _set(_package("m", "m", stub=False), _edge("o", "m", "x"), stub("x"))
    stubs = [stub("s"), stub("t")]
    stubs[0].description, stubs[1].summary = "one", "two"
    parts = [_set(_edge("e", "m", _short(str(s.spdxId))), s) for s in stubs]
    join_base_stubs(held, parts)
    assert [_short(str(s.spdxId)) for s in stubs] == ["x", "x"]
    assert all(
        s in part.objects and is_base_model_stub(s)
        for s, part in zip(stubs, parts, strict=True)
    )
    assert (stubs[0].description, stubs[1].summary) == ("one", "two")
