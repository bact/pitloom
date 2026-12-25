# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.assemble.spdx3._fragments_sources`: which element
the input of a relationship says it is from."""

from __future__ import annotations

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_sources import RelationshipSources


def _from(source: str) -> spdx3.Relationship:
    return spdx3.Relationship(spdxId="urn:t#R", from_=source)


def test_a_relationship_keeps_the_source_of_each_folded_into_it() -> None:
    """One folded in from ``urn:b`` adds a source, and the first stays."""
    held, folded = _from("urn:a"), _from("urn:b")
    sources = RelationshipSources([held], lambda one: one)
    sources.open_fragment([folded], {})
    sources.note(held, folded)
    for source in ("urn:a", "urn:b", "urn:c"):
        later = _from(source)
        # The fragment's element of that id has another id in the document.
        sources.open_fragment([later], {source: "urn:new"})
        assert sources.differ(held, later) is (source != "urn:c")


def test_a_relationship_is_from_the_element_its_id_now_names() -> None:
    """The document's own element was folded into another since."""
    held, later = _from("urn:gone"), _from("urn:gone")
    sources = RelationshipSources([held], {"urn:gone": "urn:kept"}.__getitem__)
    sources.open_fragment([later], {"urn:gone": "urn:kept"})
    assert not sources.differ(held, later)
    sources.open_fragment([later], {"urn:gone": "urn:other"})
    assert sources.differ(held, later)
