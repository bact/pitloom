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
from pitloom.core.model_stub import BASE_MODEL_STUB_COMMENT
from pitloom.export.spdx3_json import Spdx3JsonExporter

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


def _join(
    own: list[tuple[str, str]], stated: list[tuple[str, str]], *others: spdx3.Element
) -> tuple[dict[str, str], set[str]]:
    """The joined ids of a document whose models descend from *own* and of
    which a fragment has *stated* the rest, and the ids left; each base
    model but *others* is a stub named ``Llama``."""
    exporter = Spdx3JsonExporter()
    given = {str(other.spdxId).removeprefix(_NS) for other in others}
    for name in sorted({to for _, to in own + stated} - given):
        exporter.object_set.add(_package("Llama", name))
    for other in others:
        exporter.object_set.add(other)
    for at, (model, to) in enumerate(own):
        exporter.object_set.add(_edge(f"own{at}", model, to))
    amending = [_edge(f"f{at}", *edge) for at, edge in enumerate(stated)]
    for edge in amending:
        exporter.object_set.add(edge)
    joined = join_base_stubs(exporter, amending)
    targets = {
        str(to if isinstance(to, str) else to.spdxId).removeprefix(_NS)
        for edge in amending
        for to in edge.to
    }
    assert all(exporter.object_set.find_by_id(_NS + to) for to in targets)
    return (
        {old.removeprefix(_NS): new.removeprefix(_NS) for old, new in joined.items()},
        targets,
    )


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
    found, targets = _join(own, stated)
    assert found == joined
    assert targets == {joined.get(to, to) for _, to in stated}


def test_a_package_of_another_name_or_no_stub_is_not_joined() -> None:
    real = _package("Llama", "s", stub=False)
    assert _join([("m", "x")], [("m", "s")], real)[0] == {}
    other = _package("Other", "x")
    assert _join([("m", "x")], [("m", "s")], other)[0] == {}


def test_an_end_that_is_no_model_is_not_joined() -> None:
    package = spdx3.software_Package(
        spdxId=_NS + "x", name="Llama", creationInfo=_make_ci()
    )
    assert _join([("m", "x")], [("m", "s")], package)[0] == {}


@pytest.mark.parametrize("shared", [False, True], ids=["its-own", "shared"])
def test_the_organisation_only_a_joined_stub_names_goes(shared: bool) -> None:
    exporter = Spdx3JsonExporter()
    stubs = {"s": "org", "x": "base-org", **({"y": "org"} if shared else {})}
    for name, agent in stubs.items():
        stub = _package("Other" if name == "y" else "Llama", name)
        stub.originatedBy = [_NS + agent]
        exporter.object_set.add(stub)
    for agent in ("org", "base-org"):
        exporter.object_set.add(
            spdx3.Agent(spdxId=_NS + agent, name="Org", creationInfo=_make_ci())
        )
    edge = _edge("f", "m", "s")
    exporter.object_set.add(edge)
    exporter.object_set.add(_edge("o", "m", "x"))
    assert join_base_stubs(exporter, [edge]) == {_NS + "s": _NS + "x"}
    assert exporter.object_set.find_by_id(_NS + "s") is None
    assert (exporter.object_set.find_by_id(_NS + "org") is not None) == shared
    assert exporter.object_set.find_by_id(_NS + "base-org") is not None
