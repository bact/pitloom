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
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.config import FragmentConfig
from tests._license_graph import fragment_graph, write_fragment
from tests.core.test_fragments_merge_id_types import _base

_DOCS = "https://spdx.org/spdxdocs"
_A, _B = "a" * 64, "b" * 64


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


def _merged(
    tmp_path: Path, fragments: Sequence[tuple[str, list[dict[str, Any]]]]
) -> list[dict[str, Any]]:
    """The graph of *fragments* (a document name and its elements, the first
    one its root) merged as ``loom merge`` does."""
    tmp_path.mkdir(exist_ok=True)
    configs = []
    for number, (name, elements) in enumerate(fragments):
        document = f"{_DOCS}/{name}"
        root = elements[0]["spdxId"]
        envelope = [{"type": "SpdxDocument", "spdxId": document, "rootElement": [root]}]
        path = f"{number}.spdx3.json"
        write_fragment(
            tmp_path / path, fragment_graph([*envelope, *elements], ns=f"{document}-c")
        )
        configs.append(FragmentConfig(path=path))
    base = _base([])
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
    another package of that id keeps it, and both are roots."""
    graph = _merged(
        tmp_path / "f",
        [
            ("n", [_package("n#Package-1", sha256=_A)]),
            *[("s", [_package("s#Package-1", sha256=_A)])] * 3,
            ("m", [_package("n#Package-1", sha256=_B)]),
        ],
    )
    both = [f"{_DOCS}/n#Package-1", f"{_DOCS}/s#Package-1"]
    assert sorted(_ids(graph, "software_Package")) == both
    assert _roots(graph) == both


def test_a_copy_folded_before_the_id_changed_follows_it(tmp_path: Path) -> None:
    """One fragment holds the bytes twice: under an id of its own, folded
    into the element kept, then under the shared id, which it takes."""
    own, shared = _package("a#Package-1", sha256=_A), _package("s#P", sha256=_A)
    relationship = {
        "type": "Relationship",
        "spdxId": f"{_DOCS}/a#R",
        "from": own["spdxId"],
        "to": [f"{_DOCS}/a#Other"],
        "relationshipType": "contains",
    }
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
