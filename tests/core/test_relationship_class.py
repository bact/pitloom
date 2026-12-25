# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which relationship types are written as a ``LifecycleScopedRelationship``:
those the SPDX model defines "during a LifecycleScopeType period".

See also: tests/assemble/test_fragments_lifecycle.py (a merge).
"""

from __future__ import annotations

import re

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.models import build_relationship
from pitloom.core.relationship_class import LIFECYCLE_TYPES, relationship_class
from tests._spdx3_validate import SPDX_MODEL_DIR


def test_the_types_are_those_of_the_model() -> None:
    model = (SPDX_MODEL_DIR / "v3.0.1" / "spdx-model.ttl").read_text("utf-8")
    comments = re.findall(
        r'^<(\S+/RelationshipType/\w+)> a [^"]*rdfs:label "\w+" ;\s*'
        r'rdfs:comment "([^"]*)"',
        model,
        re.M,
    )
    assert len(comments) > 50
    named = {iri for iri, comment in comments if "LifecycleScopeType" in comment}
    assert named == LIFECYCLE_TYPES


@pytest.mark.parametrize(
    ("rel_type", "given", "want"),
    [
        ("dependsOn", None, spdx3.LifecycleScopedRelationship),
        ("contains", None, spdx3.Relationship),
        (
            "generates",
            spdx3.LifecycleScopedRelationship,
            spdx3.LifecycleScopedRelationship,
        ),
    ],
)
def test_the_builder_writes_the_class_of_the_type(
    rel_type: str,
    given: type[spdx3.Relationship] | None,
    want: type[spdx3.Relationship],
) -> None:
    iri = getattr(spdx3.RelationshipType, rel_type)
    rel = build_relationship(
        "https://example.org/a",
        ["https://example.org/b"],
        iri,
        "d",
        "u",
        spdx3.CreationInfo(),
        rel_class=given,
    )
    assert rel is not None and rel.__class__ is want
    assert getattr(rel, "scope", None) is None
    assert given is not None or relationship_class(iri) is want
