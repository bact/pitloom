# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which package a base model's link goes to when the document holds more
than one spelling of it (a Hub id in several letter cases): the same pick
whatever order the document's object set is met in.

See also: tests/assemble/test_ai_base_model.py (the base-model link and its
stub).
"""

from __future__ import annotations

from typing import cast

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import _add_base_model_lineage
from pitloom.assemble.spdx3._ai_package import _build_ai_package, _LineageContext
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

_NS = "https://ids.example/ns"


class _InOrder(list[spdx3.SHACLObject]):
    """An object set's ``objects`` met in the order the test gives."""

    def add(self, obj: spdx3.SHACLObject) -> None:
        """Keep *obj*, last."""
        self.append(obj)


@pytest.mark.parametrize(
    ("names", "picked"),
    [
        (["Org/Base", "ORG/BASE", "org/base"], "org/base"),  # spelt as the card
        (["Org/Base", "ORG/BASE"], "ORG/BASE"),  # else the lowest spdxId
    ],
    ids=["exact", "lowest-id"],
)
@pytest.mark.parametrize("reverse", [False, True], ids=["forward", "reversed"])
def test_of_several_spellings_of_a_base_one_is_picked_whatever_the_order(
    names: list[str], picked: str, reverse: bool
) -> None:
    """The document's object set has no order: a package spelt as the card
    wins, then the lowest spdxId (``ORG/BASE``'s ``-1``)."""
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(name="tuned", base_models=["org/base"])
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    numbers = {"ORG/BASE": 1, "Org/Base": 2, "org/base": 3}
    bases = [
        spdx3.ai_AIPackage(spdxId=f"{_NS}#m-{numbers[n]}", name=n, creationInfo=ci)
        for n in names
    ]
    ordered = _InOrder([pkg, *(reversed(bases) if reverse else bases)])
    exporter.object_set.objects = cast(set[spdx3.SHACLObject], ordered)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    elements = _add_base_model_lineage(pkg, model, ctx)
    (relationship,) = [e for _, e in elements if isinstance(e, spdx3.Relationship)]
    assert relationship.to == [f"{_NS}#m-{numbers[picked]}"]
