# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What follows an element that takes a later id
(:mod:`pitloom.assemble.spdx3._fragments_later_id`) is what reading the whole
document for each one would change, in the time of what names it.

See also: tests/assemble/test_fragments_unify_promoted_id.py (whole merges).
"""

from __future__ import annotations

import io
import random
from collections.abc import Iterable
from datetime import datetime, timezone

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import _fragments_later_id as later_id
from pitloom.assemble.spdx3._fragments_rewrite import rewrite_references

_IDS = [f"urn:{space}#{n}" for space in "abc" for n in range(4)]
#: One text names an id and refers to nothing.
_TEXT = _IDS[0]
_WHEN = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _document(rng: random.Random) -> spdx3.SHACLObjectSet:
    """Elements that refer to others by id or as the object, to themselves,
    each other, twice, and in an object with no id."""
    info = spdx3.CreationInfo(
        specVersion="3.0.1", createdBy=[rng.choice(_IDS)], created=_WHEN
    )
    objects = spdx3.SHACLObjectSet()
    files = [
        spdx3.software_File(spdxId=spdx_id, creationInfo=info, comment=_TEXT)
        for spdx_id in _IDS[:4]
    ]
    ends: list[str | spdx3.Element] = [*_IDS, *files]
    made: list[spdx3.SHACLObject] = [info, *files]
    for n in range(6):
        made.append(
            spdx3.Relationship(
                spdxId=f"urn:r#{n}",
                creationInfo=info,
                from_=rng.choice(ends),
                relationshipType=spdx3.RelationshipType.contains,
                to=rng.choices(ends, k=3),
            )
        )
    entry = spdx3.DictionaryEntry(key="LicenseRef-x", value=rng.choice(_IDS))
    licence = spdx3.simplelicensing_LicenseExpression(
        spdxId="urn:l#1",
        creationInfo=info,
        simplelicensing_licenseExpression="LicenseRef-x",
        simplelicensing_customIdToUri=[entry],
    )
    note = spdx3.Annotation(
        spdxId="urn:n#1",
        creationInfo=info,
        annotationType=spdx3.AnnotationType.other,
        subject="urn:n#1",
        statement=_TEXT,
    )
    for obj in (*made, licence, note):
        objects.add(obj)
    return objects


def _text(objects: spdx3.SHACLObjectSet) -> bytes:
    stream = io.BytesIO()
    spdx3.JSONLDSerializer().write(objects, stream, indent=1)
    return stream.getvalue()


def test_renames_one_after_another_are_those_of_the_whole_document() -> None:
    """A new id may be named before it is taken, be given up again, or be one
    that was given up."""
    chained = 0
    for seed in range(60):
        whole, indexed = (_document(random.Random(seed)) for _ in range(2))
        rng = random.Random(seed)
        roots = rng.choices(_IDS, k=5)
        followed = list(roots)
        referrers = later_id.Referrers(indexed.objects, followed)
        taken: set[str] = set()
        for _ in range(12):
            old_id, new_id = rng.sample(_IDS, 2)
            chained += old_id in taken
            taken.add(new_id)
            rewrite_references(whole.objects, {old_id: new_id})
            roots = [new_id if root == old_id else root for root in roots]
            referrers.rename(old_id, new_id)
            assert (_text(indexed), followed) == (_text(whole), roots)
    assert chained > 100


def test_dropped_ids_follow_as_in_the_whole_map() -> None:
    """Also one mapped to another id since it was noted."""
    for seed in range(200):
        rng = random.Random(seed)
        whole: list[dict[str, str]] = [{}, {}]
        followed: list[dict[str, str]] = [{}, {}]
        dropped_for = later_id.DroppedFor()
        for _ in range(30):
            one, other = rng.sample(_IDS, 2)
            if rng.random() < 0.5:
                at = rng.randrange(2)
                whole[at][one] = followed[at][one] = other
                dropped_for.note(one, other)
                continue
            for ids in whole:
                ids.update({k: other for k, kept in ids.items() if kept == one})
            dropped_for.follow(one, other, *followed)
            assert followed == whole


def test_a_rename_reads_only_what_names_the_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The first reads every object, and each later one those that refer to it:
    a merge of files that each take a later id was quadratic."""
    read: list[int] = []

    def counted(objects: Iterable[spdx3.SHACLObject], id_map: dict[str, str]) -> None:
        objects = list(objects)
        read.append(len(objects))
        rewrite_references(objects, id_map)

    monkeypatch.setattr(later_id, "rewrite_references", counted)
    objects = spdx3.SHACLObjectSet()
    for n in range(50):
        objects.add(
            spdx3.Annotation(
                spdxId=f"urn:n#{n}",
                annotationType=spdx3.AnnotationType.other,
                subject=f"urn:old#{n}",
            )
        )
    referrers = later_id.Referrers(objects.objects, [])
    for n in range(50):
        referrers.rename(f"urn:old#{n}", f"urn:new#{n}")
    assert read == [50, *[1] * 49]
