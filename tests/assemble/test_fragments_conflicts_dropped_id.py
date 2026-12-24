# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict record of an element two documents hold under two ids, of
which one is dropped: one record, of the id kept.

See also: test_fragments_conflicts.py (the records),
test_fragments_unify_promoted_id.py (the references to a dropped id).
"""

from __future__ import annotations

import itertools
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from tests._merge_conflicts import Merged, annotation, document, merge

pytestmark = pytest.mark.platform  # paths and files

_DOCS = "https://spdx.org/spdxdocs"
_N, _S, _X = f"{_DOCS}/n#P", f"{_DOCS}/s#P", f"{_DOCS}/x#P"


def _package(spdx_id: str, digest: str = "a", **fields: Any) -> dict[str, Any]:
    held = {"type": "Hash", "algorithm": "sha256", "hashValue": digest * 64}
    return {
        "type": "software_Package",
        "spdxId": spdx_id,
        "name": "p",
        "verifiedUsing": [held],
        **fields,
    }


def _values(merged: Merged, field: str) -> tuple[str, set[str | None], str | None]:
    """The element of the one record of *field*, its values and the one
    selected."""
    ((subject, found), record), *more = merged.records.items()
    assert not more
    assert found == field
    values = {one.claim.value for one in record.candidates}
    assert len(values) == len(record.candidates)
    chosen = [o.claim.value for o in record.candidates if o.status == cm.SELECTED]
    assert len(chosen) == 1
    return subject, values, chosen[0]


@pytest.mark.parametrize("order", list(itertools.permutations("NABO")), ids="".join)
def test_an_element_of_two_ids_has_one_record(
    order: tuple[str, ...], tmp_path: Path
) -> None:
    """``B`` states another version than ``A`` of ``s#P``, which ``N`` holds
    as ``n#P``; ``O`` is a note about ``n#P``."""
    held = {
        "N": [_package(_N)],
        "A": [_package(_S, software_packageVersion="1")],
        "B": [_package(_S, software_packageVersion="2")],
        "O": [annotation("seen", of=_N)],
    }
    files = [(f"{name}.json", held[name]) for name in order]
    merged = merge(tmp_path, document("d"), files, directory=True)
    subject, values, chosen = _values(merged, "version")
    assert values == {"1", "2"}
    (package,) = (e for e in merged.elements.values() if "Package" in e["type"])
    assert (package["spdxId"], package["software_packageVersion"]) == (subject, chosen)
    (note,) = (e for e in merged.elements.values() if e.get("statement") == "seen")
    assert note["subject"] == subject


@pytest.mark.parametrize("order", list(itertools.permutations("NSM")), ids="".join)
def test_a_record_of_a_dropped_id_is_the_elements(
    order: tuple[str, ...], tmp_path: Path
) -> None:
    """``M`` is a merged SBOM of ``n#P``, its record with it: the element has
    that one record, whichever id is kept."""
    versions = [_package(_N, software_packageVersion=value) for value in "12"]
    files = [(f"{n}.json", [one]) for n, one in enumerate(versions)]
    first = merge(tmp_path / "a", document("m"), files, directory=True)
    held: dict[str, Any] = {
        "N": [_package(_N)],
        "S": [_package(_S, software_packageVersion="1")],
        "M": first,
    }
    again = [(f"{name}.json", held[name]) for name in order]
    merged = merge(tmp_path / "b", document("d"), again, directory=True)
    subject, values, chosen = _values(merged, "version")
    assert values == {"1", "2"}
    assert merged.elements[subject]["software_packageVersion"] == chosen


@pytest.mark.parametrize("order", list(itertools.permutations("NSAB")), ids="".join)
def test_a_candidate_that_equals_a_dropped_id_is_text(
    order: tuple[str, ...], tmp_path: Path
) -> None:
    held = {
        "N": [_package(_N)],
        "S": [_package(_S)],
        "A": [_package(_X, "b", summary=_N)],
        "B": [_package(_X, "b", summary="other")],
    }
    files = [(f"{name}.json", held[name]) for name in order]
    merged = merge(tmp_path, document("d"), files, directory=True)
    chosen = _N if order.index("A") < order.index("B") else "other"
    assert _values(merged, "summary") == (_X, {_N, "other"}, chosen)


@pytest.mark.parametrize("late", [True, False])
def test_a_candidate_names_the_id_kept(late: bool, tmp_path: Path) -> None:
    """Two files give a relationship two starts; the id one names is dropped
    before or after."""
    links = [
        {
            "type": "Relationship",
            "spdxId": f"{_DOCS}/o#R",
            "relationshipType": "dependsOn",
            "from": start,
            "to": [f"{_DOCS}/x#Q"],
        }
        for start in (_N, _X)
    ]
    stated = [("0.json", links[:1]), ("1.json", links[1:])]
    rest = [_package(_X, "b"), _package(f"{_DOCS}/x#Q", "c")]
    held = [("s.json", [_package(_S), *rest]), ("n.json", [_package(_N)])]
    files = [*stated, *held] if late else [*held, *stated]
    merged = merge(tmp_path, document("d"), files, directory=True)
    assert _values(merged, "from") == (f"{_DOCS}/o#R", {_S, _X}, _S)
    links[1]["from"] = _S  # the same element, by the two ids
    merged = merge(tmp_path, document("d"), files, directory=True)
    assert not merged.records
