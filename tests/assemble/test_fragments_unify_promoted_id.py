# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An element kept from one fragment takes the id of a later one's: what the
merge noted under its first id follows it.

See also: test_fragments_unify_pinned_survivor.py (which id survives).
"""

from __future__ import annotations

import itertools
import json
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.config import FragmentConfig
from tests._license_graph import fragment_graph, write_fragment
from tests.core.test_fragments_merge_id_types import _base

_DOCS = "https://spdx.org/spdxdocs"
_A, _B, _C = "a" * 64, "b" * 64, "c" * 64


def _package(spdx_id: str, **digests: str) -> dict[str, Any]:
    return {
        "type": "software_Package",
        "spdxId": f"{_DOCS}/{spdx_id}",
        "name": "demo",
        "verifiedUsing": [
            {"type": "Hash", "algorithm": name, "hashValue": value}
            for name, value in digests.items()
        ],
    }


def _edge(spdx_id: str, start: str, end: str) -> dict[str, Any]:
    """A relationship of a type two of which are one only with equal ends."""
    return {
        "type": "Relationship",
        "spdxId": f"{_DOCS}/{spdx_id}",
        "from": f"{_DOCS}/{start}",
        "to": [f"{_DOCS}/{end}"],
        "relationshipType": "descendantOf",
    }


def _ends(graph: list[dict[str, Any]]) -> tuple[str, str]:
    """The ends of the one relationship of *graph*: the digest an element
    has, or its short id when it has none."""
    said = {
        e["spdxId"]: e.get("verifiedUsing", [{}])[-1].get("hashValue") or e["spdxId"]
        for e in graph
        if e["type"] == "software_Package"
    }
    (found,) = (e for e in graph if e["type"] == "Relationship")
    (end,) = found["to"]
    return said[found["from"]], said[end]


def _merged(
    tmp_path: Path,
    fragments: Sequence[tuple[str, list[dict[str, Any]]]],
    own: Sequence[dict[str, Any]] = (),
) -> list[dict[str, Any]]:
    """The graph of *fragments* (a document name and its elements, the first
    one its root, or what that names) merged as ``loom merge`` does, into a
    document of the elements *own*."""
    tmp_path.mkdir(exist_ok=True)
    configs = []
    for number, (name, elements) in enumerate(fragments):
        document = f"{_DOCS}/{name}"
        root = elements[0].get("from", elements[0]["spdxId"])
        envelope = [{"type": "SpdxDocument", "spdxId": document, "rootElement": [root]}]
        path = f"{number}.spdx3.json"
        write_fragment(
            tmp_path / path, fragment_graph([*envelope, *elements], ns=f"{document}-c")
        )
        configs.append(FragmentConfig(path=path))
    base = _base(list(own))
    assert merge_fragments(tmp_path, configs, base, adopt_fragment_roots=True)
    return list(json.loads(base.to_json(pretty=True))["@graph"])


def _ids(graph: list[dict[str, Any]], kind: str) -> list[str]:
    return [e["spdxId"] for e in graph if e["type"] == kind]


def _roots(graph: list[dict[str, Any]]) -> list[str]:
    (document,) = (e for e in graph if e["type"] == "SpdxDocument")
    return list(document["rootElement"])


@pytest.mark.parametrize("order", list(itertools.permutations("NAB")), ids="".join)
def test_the_root_of_an_earlier_fragment_follows_its_new_id(
    order: tuple[str, ...], tmp_path: Path
) -> None:
    """Two runs of one document id and one of another describe the same
    package: one element, one root, whichever comes first."""
    inputs = {
        "N": ("n", [_package("n#Package-1", sha256=_A)]),
        "A": ("s", [_package("s#Package-1", sha256=_A)]),
        "B": ("s", [_package("s#Package-1", sha256=_A)]),
    }
    graph = _merged(tmp_path / "f", [inputs[name] for name in order])
    assert _ids(graph, "software_Package") == [f"{_DOCS}/s#Package-1"]
    assert _roots(graph) == [f"{_DOCS}/s#Package-1"]


def test_a_root_is_not_taken_for_a_later_element_of_its_old_id(
    tmp_path: Path,
) -> None:
    """The first id is free once the package has the other: a fragment with
    another package of that id, no root, keeps it, and the root of the first
    fragment is still the first package."""
    other = _package("z#P", sha256=_C)
    graph = _merged(
        tmp_path / "f",
        [
            ("n", [_package("n#Package-1", sha256=_A)]),
            *[("s", [other, _package("s#Package-1", sha256=_A)])] * 3,
            ("m", [other, _package("n#Package-1", sha256=_B)]),
        ],
    )
    found = ["n#Package-1", "s#Package-1", "z#P"]
    assert sorted(_ids(graph, "software_Package")) == [f"{_DOCS}/{i}" for i in found]
    assert _roots(graph) == [f"{_DOCS}/{i}" for i in found[1:]]


def test_a_copy_folded_before_the_id_changed_follows_it(tmp_path: Path) -> None:
    """One fragment holds the bytes twice: under an id of its own, folded
    into the element kept, then under the shared id, which it takes."""
    own, shared = _package("a#Package-1", sha256=_A), _package("s#P", sha256=_A)
    relationship = _edge("a#R", "a#Package-1", "a#Other")
    graph = _merged(
        tmp_path / "f",
        [
            ("n", [_package("n#Package-1", sha256=_A)]),
            ("a", [own, shared, _package("a#Other", sha256=_B), relationship]),
            ("b", [_package("s#P", sha256=_A)]),
        ],
    )
    assert f"{_DOCS}/s#P" in _ids(graph, "software_Package")
    (found,) = (e for e in graph if e["type"] == "Relationship")
    assert found["from"] == f"{_DOCS}/s#P"
    assert _roots(graph) == [f"{_DOCS}/s#P"]


def test_a_digest_an_element_gained_unifies_a_later_copy(tmp_path: Path) -> None:
    """An element first stated with a SHA-1 only gains a SHA-256: a later
    copy of those bytes under another id is the same element."""
    graph = _merged(
        tmp_path / "f",
        [
            ("n", [_package("s#P", sha1="c" * 40)]),
            ("a", [_package("s#P", sha1="c" * 40, sha256=_A)]),
            ("b", [_package("b#P", sha256=_A)]),
        ],
    )
    assert _ids(graph, "software_Package") == [f"{_DOCS}/s#P"]


_OVERLAY = ("o", [_edge("o#R", "n#P", "o#X"), _package("o#X", sha256=_C)])


@pytest.mark.parametrize("order", list(itertools.permutations("NABO")), ids="".join)
def test_an_input_that_names_an_id_dropped_in_another_names_the_element_kept(
    order: tuple[str, ...], tmp_path: Path
) -> None:
    """An enrichment of one of two SBOMs of the same bytes, in any order."""
    inputs = {
        "N": ("n", [_package("n#P", sha256=_A)]),
        "A": ("s", [_package("s#P", sha256=_A)]),
        "B": ("s", [_package("s#P", sha256=_A)]),
        "O": _OVERLAY,
    }
    graph = _merged(tmp_path / "f", [inputs[name] for name in order])
    assert _ends(graph) == (_A, _C)
    assert _roots(graph) == [f"{_DOCS}/s#P"]


def test_an_id_dropped_by_a_digest_gained_is_followed(tmp_path: Path) -> None:
    graph = _merged(
        tmp_path / "f",
        [
            ("s", [_package("s#P", sha1="c" * 40)]),
            ("s", [_package("s#P", sha1="c" * 40, sha256=_A)]),
            ("n", [_package("n#P", sha256=_A)]),
            _OVERLAY,
        ],
    )
    assert _ends(graph) == (_A, _C)


def test_an_id_two_folded_elements_had_names_the_first(tmp_path: Path) -> None:
    """``n#P`` is folded into ``s#P``, then, of other bytes, into ``s#Q``."""
    graph = _merged(
        tmp_path / "f",
        [
            *[("s", [_package("s#P", sha256=_A), _package("s#Q", sha256=_B)])] * 3,
            ("n", [_package("n#P", sha256=_A)]),
            ("n", [_package("n#P", sha256=_B)]),
            _OVERLAY,
        ],
    )
    assert _ends(graph) == (_A, _C)


def test_a_fragments_own_element_of_the_old_id_keeps_its_references(
    tmp_path: Path,
) -> None:
    """The fragment that gives the package another id has a package of other
    bytes under the old one, held elsewhere: its reference is to that."""
    shared = [("z", [_package("z#P", sha256=_A)])] * 3
    own = [_package("n#P", sha256=_B), _package("z#P", sha256=_A)]
    edge = _edge("z#R", "z#Q", "n#P")
    graph = _merged(
        tmp_path / "f",
        [
            ("n", [_package("n#P", sha256=_A)]),
            ("k", [_package("k#K", sha256=_B)]),
            ("z", [*own, _package("z#Q", sha256=_C), edge]),
            *shared,
        ],
    )
    assert _ends(graph) == (_C, _B)


def test_an_id_made_in_a_merge_is_never_made_again(tmp_path: Path) -> None:
    """Of two packages that clash with ``s#P``, the first gets an id of the
    document's, then another; the second is not given the freed one, which
    the root of the first had."""
    clash = [_package("s#P", sha256=_B)]
    graph = _merged(
        tmp_path / "f",
        [
            ("s", [_package("s#P", sha256=_A)]),
            ("x", clash),
            *[("e", [_package("e#P", sha256=_B)])] * 3,
            ("y", [_package("s#P", sha256=_C)]),
        ],
    )
    made = f"{_DOCS}/main#Package-2"
    assert _ids(graph, "software_Package") == sorted(
        [f"{_DOCS}/e#P", made, f"{_DOCS}/s#P"]
    )
    assert made in _roots(graph)


def test_an_id_dropped_twice_over_is_followed_to_the_last(tmp_path: Path) -> None:
    """``n#P`` is folded into ``s#P``, which then takes the id ``t#P``."""
    graph = _merged(
        tmp_path / "f",
        [
            _OVERLAY,
            ("s", [_package("s#P", sha256=_A)]),
            ("n", [_package("n#P", sha256=_A)]),
            *[("t", [_package("t#P", sha256=_A)])] * 3,
        ],
    )
    assert _ends(graph) == (_A, _C)
    assert _roots(graph) == [f"{_DOCS}/t#P"]


@pytest.mark.parametrize("start", ["n#P", "a#P", "s#P"])
def test_a_relationship_stated_by_another_id_of_its_end_is_one(
    start: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The fragment that gives ``n#P`` the id ``s#P`` restates the overlay's
    relationship, by any id the package has or had: nothing says that both
    are kept."""
    caplog.set_level(logging.INFO, logger="pitloom")
    own = [_package("s#P", sha256=_A), _package("a#P", sha256=_A)]
    graph = _merged(
        tmp_path / "f",
        [
            ("n", [_package("n#P", sha256=_A)]),
            _OVERLAY,
            ("s", [*own[: 1 + (start == "a#P")], _edge("o#R", start, "o#X")]),
            *[("s", own[:1])] * 2,
        ],
    )
    assert _ends(graph) == (_A, _C)
    assert "relationship also stated" not in caplog.text


def test_a_relationship_restated_by_an_id_dropped_before_is_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A merged SBOM, then an input of that merge."""
    caplog.set_level(logging.INFO, logger="pitloom")
    kept = _package("s#P", sha256=_A)
    restated = [kept, _package("o#X", sha256=_C), _edge("o#R", "s#P", "o#X")]
    graph = _merged(
        tmp_path / "f",
        [*[("s", [kept])] * 2, ("n", [_package("n#P", sha256=_A)]), ("s", restated)]
        + [_OVERLAY],
    )
    assert _ends(graph) == (_A, _C)
    assert "relationship also stated" not in caplog.text
