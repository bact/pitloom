# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which packages of several inputs are one
(:mod:`pitloom.assemble.spdx3._fragments_package_groups`), whatever the order
the inputs come in, and that neither loses a relationship of its own
(:mod:`pitloom.assemble.spdx3._fragments_sources`).

See also: tests/assemble/test_fragments_hashes_alike.py (the SBOMs of one
release).
"""

from __future__ import annotations

import itertools
import json
import random
from pathlib import Path
from typing import Any, Final

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom
from pitloom.assemble.spdx3 import _fragments_package_groups as groups_module
from pitloom.assemble.spdx3._fragments_package_groups import PackageGroups
from pitloom.assemble.spdx3._fragments_read import read_fragment_set
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.config import FragmentConfig
from pitloom.core.hash_comments import (
    ARCHIVE_HASH_COMMENT,
    PAYLOAD_ROOT_COMMENT,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter, sha256_hash
from tests._license_graph import fragment_graph, write_fragment

_COMMENTS: Final = {"r": PAYLOAD_ROOT_COMMENT, "w": ARCHIVE_HASH_COMMENT}
_COMMENTS["s"] = ARCHIVE_HASH_COMMENT


def _package(text: str) -> spdx3.software_Package:
    """``ID:DIGESTS``: each digest a digit, before it ``r`` for a root, ``w``
    or ``s`` for a wheel's or an sdist's hash, or nothing."""
    spdx_id, _, digests = text.partition(":")
    package = spdx3.software_Package(spdxId=f"urn:t#{spdx_id}", name="demo")
    package.verifiedUsing = [
        sha256_hash(one[-1] * 64, comment=_COMMENTS.get(one[:-1]))
        for one in digests.split()
    ]
    if "w" in digests:
        package.software_downloadLocation = "https://e.org/x.whl"
    return package


def _partition(inputs: list[list[str]]) -> list[list[str]]:
    """The packages of *inputs* that are one, together."""
    built = [[(text, _package(text)) for text in one] for one in inputs]
    groups = PackageGroups([[package for _, package in one] for one in built])
    found: dict[object, list[str]] = {}
    for text, package in itertools.chain(*built):
        found.setdefault(groups.of(package), []).append(text)
    return sorted(sorted(one) for one in found.values())


@pytest.mark.parametrize(
    ("inputs", "groups"),
    [
        # A release's list joins one of the two, never both, in one input too.
        ([["l:2 6"], ["w:r1 w2", "s:s6"]], [["l:2 6", "w:r1 w2"], ["s:s6"]]),
        ([["l:1 4"], ["a:r1", "b:r4"]], [["a:r1", "l:1 4"], ["b:r4"]]),
        ([["l:6 7"], ["s:s6"], ["t:s7"]], [["l:6 7", "s:s6"], ["t:s7"]]),
        # The same digest is surer than one of a list, which must not join
        # what an input lists as two.
        ([["a:2", "b:5"], ["k:5"], ["l:2 5"]], [["a:2", "l:2 5"], ["b:5", "k:5"]]),
        # One id of a registry: the lock entry of either file is of it.
        ([["p:r1 w2"], ["p:s6"], ["k:6"]], [["k:6", "p:r1 w2", "p:s6"]]),
        ([["p:r1"], ["p:2"], ["k:2"]], [["k:2", "p:2", "p:r1"]]),
        ([["p:r1 w2"], ["p:s6"], ["p:s7"]], [["p:r1 w2", "p:s6"], ["p:s7"]]),
        # Two builds of one payload; two of none in common.
        ([["a:r1 w2"], ["b:r1 w3"]], [["a:r1 w2", "b:r1 w3"]]),
        ([["a:w2 9"], ["b:w3 9"]], [["a:w2 9"], ["b:w3 9"]]),
        ([["a:r1 w2"], ["b:r4 w2"]], [["a:r1 w2", "b:r4 w2"]]),
        # A merged SBOM's package of a wheel and an sdist, and the sdist.
        ([["a:r1 w2 w6"], ["b:s6"]], [["a:r1 w2 w6", "b:s6"]]),
        # That package, another sdist beside it, and that sdist under its id.
        (
            [["p:r1 w2 w6", "z:s7"], ["p:s7"]],
            [["p:r1 w2 w6"], ["p:s7", "z:s7"]],
        ),
        # Of one id, only one of two that conflict with each other.
        ([["p:r1 w2"], ["p:6"], ["p:7"]], [["p:6", "p:r1 w2"], ["p:7"]]),
        # An id tells less than an input that lists the digest as another's.
        ([["p:6", "z:8"], ["p:8"]], [["p:6"], ["p:8", "z:8"]]),
        ([["p:"], ["p:2"], ["k:2"]], [["k:2", "p:", "p:2"]]),
        ([["a:r1"], ["b:r1 w2"], ["c:2"]], [["a:r1", "b:r1 w2", "c:2"]]),
        # The smallest inputs that tell each rule from its absence.
        ([["a:w3"], ["c:s3"]], [["a:w3", "c:s3"]]),
        ([["p:r3 s2"], ["q:r3 w1"]], [["p:r3 s2", "q:r3 w1"]]),
        ([["p:1"], ["p:s4", "d:4"]], [["d:4"], ["p:1", "p:s4"]]),
        ([["a:w3"], ["p:r3 w1", "d:r3"]], [["a:w3"], ["d:r3", "p:r3 w1"]]),
        ([["a:2 s3", "q:s3"]], [["a:2 s3", "q:s3"]]),
        ([["a:2 r1", "p:r1"]], [["a:2 r1", "p:r1"]]),
        ([["c:1", "p:1 3"]], [["c:1"], ["p:1 3"]]),
        ([["d:3", "p:3"]], [["d:3", "p:3"]]),
        ([["p:2 4"], ["p:w4", "d:4"]], [["d:4"], ["p:2 4", "p:w4"]]),
        ([["p:", "b:4"], ["p:4"]], [["b:4"], ["p:", "p:4"]]),
        ([["p:4"], ["p:6", "z:4"]], [["p:4", "z:4"], ["p:6"]]),
        ([["p:r1", "z:8"], ["p:8"]], [["p:8", "z:8"], ["p:r1"]]),
        ([["q:w3"], ["q:s2 s4"]], [["q:s2 s4"], ["q:w3"]]),
        ([["q:"], ["p:1 4", "q:1"]], [["p:1 4"], ["q:", "q:1"]]),
        ([["q:2", "q:1 3"], ["q:"]], [["q:", "q:2"], ["q:1 3"]]),
        (
            [["p:r1"], ["p:s6"], ["q:r1 w2"], ["q:s7"]],
            [["p:r1", "p:s6"], ["q:r1 w2", "q:s7"]],
        ),
        ([["a:"], ["a:"]], [["a:", "a:"]]),
    ],
    ids=[
        "list-wheel-sdist",
        "list-two-roots",
        "list-two-sdists",
        "same-before-list",
        "id-with-lock",
        "id-root-lock",
        "id-two-sdists",
        "one-payload",
        "two-wheels-no-root",
        "root-made-otherwise",
        "merged-again",
        "merged-again-another",
        "id-two-locked",
        "id-listed-apart",
        "id-gains-a-digest",
        "root-then-archive",
        "one-archive-of-two-kinds",
        "root-beside-archives",
        "labelled-first",
        "archive-before-same",
        "archive-in-one-input",
        "root-in-one-input",
        "list-in-one-input",
        "same-in-one-input",
        "digest-shared-under-one-id",
        "none-beside-its-digest",
        "later-listed-apart",
        "root-listed-apart",
        "archives-of-no-kind",
        "input-of-a-group",
        "fewest-digests-first",
        "sdists-of-one-payload",
        "no-digest",
    ],
)
def test_the_groups_are_the_same_in_every_order(
    inputs: list[list[str]], groups: list[list[str]]
) -> None:
    for order in itertools.permutations(inputs):
        assert _partition(list(order)) == groups


def test_the_groups_of_many_inputs_do_not_depend_on_the_order() -> None:
    """Drawn with a fixed seed: 400 sets of inputs, each in three orders."""
    draw = random.Random(20261225)
    joined = 0
    for _ in range(400):
        inputs = [
            sorted(
                f"{'pq'[number] if draw.random() < 0.3 else f'i{name}{number}'}:"
                + " ".join(
                    sorted(
                        {
                            draw.choice(["", "", "r", "w", "s"]) + draw.choice("1234")
                            for _ in range(draw.randint(1, 3))
                        }
                    )
                )
                for number in range(draw.randint(1, 2))
            )
            for name in range(draw.randint(2, 5))
        ]
        first = _partition(inputs)
        joined += len(first) < sum(map(len, inputs))
        for _ in range(2):
            draw.shuffle(inputs)
            assert _partition(inputs) == first
    assert joined > 100


def test_a_digest_of_many_packages_that_are_not_one_is_bounded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each is compared with a bounded number of the others."""
    monkeypatch.setattr(groups_module, "_MAX_APART", 3)
    asked: list[object] = []
    # pylint: disable-next=protected-access
    group = groups_module._Group
    may_join = group.may_join

    def spied(one: Any, other: Any) -> bool:
        asked.append(other)
        return may_join(one, other)

    monkeypatch.setattr(group, "may_join", spied)
    packages = [_package(f"p{digit}:r{digit} 0") for digit in "123456789"]
    groups = PackageGroups([[package] for package in packages])
    assert len({groups.of(package) for package in packages}) == 9
    assert len(asked) == 1 + 2 + 3 * 6


@pytest.mark.parametrize("name", ["react", "left-pad"], ids=["name", "one-name"])
def test_a_sha512_joins_no_packages(tmp_path: Path, name: str) -> None:
    """Of two ids; two of one id are one unless it differs."""

    def sbom(tag: str, spdx_id: str, named: str, digit: str) -> dict[str, Any]:
        package = {"type": "software_Package", "spdxId": spdx_id, "name": named}
        used = {"type": "Hash", "algorithm": "sha512", "hashValue": digit * 128}
        return fragment_graph([package | {"verifiedUsing": [used]}], ns=f"urn:{tag}")

    graph = _merged(
        tmp_path / "f",
        sbom("a", "urn:a#P", "left-pad", "1"),
        sbom("b", "urn:b#P", name, "2"),
        sbom("c", "urn:b#P", name, "2"),
        sbom("d", "urn:b#P", name, "3"),
        sbom("e", "urn:e#P", "vue", "2"),
    )
    found = [
        (one["name"], one["verifiedUsing"][0]["hashValue"][0])
        for one in graph
        if one["type"] == "software_Package"
    ]
    names = [("left-pad", "1"), (name, "2"), (name, "3"), ("vue", "2")]
    assert sorted(found) == sorted(names)


@pytest.mark.parametrize("order", ["none-two-lock", "two-none-lock", "lock-none-two"])
def test_a_package_that_gains_its_digest_in_the_merge(
    tmp_path: Path, order: str
) -> None:
    """The one held states none till a second of its id; a third shares that."""
    sboms = {
        "none": _sbom("n", (_P, "")),
        "two": _sbom("t", (_P, "2")),
        "lock": _sbom("l", ("urn:l#Package-1", "2")),
    }
    graph = _merged(tmp_path / "f", *(sboms[name] for name in order.split("-")))
    assert len([one for one in graph if one["type"] == "software_Package"]) == 1


@pytest.mark.parametrize("reverse", [False, True], ids=["none-first", "none-last"])
def test_a_package_beside_one_of_its_digest_stays_its_own(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, reverse: bool
) -> None:
    """The input that states no digest for it lists another package with the
    one a second input states."""
    one, other = _sbom("a", (_P, ""), ("urn:a#Q", "6")), _sbom("b", (_P, "6"))
    graph = _merged(tmp_path / "f", *((other, one) if reverse else (one, other)))
    packages = [e["spdxId"] for e in graph if e["type"] == "software_Package"]
    assert sorted(packages) == ["urn:a#Q", _P]
    contained = [e["to"] for e in graph if e.get("from") == _P and "to" in e]
    assert sorted(itertools.chain(*contained)) == ["urn:a#File", "urn:b#File"]
    assert "conflict]" not in caplog.text


def test_the_algorithm_of_a_conflict_is_one_stated(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The holder states none; the second conflicts with the third, one with
    the holder."""
    sboms = [_sbom("a", (_P, "")), _sbom("b", (_P, "2")), _sbom("c", (_P, "1"))]
    for sbom in sboms:
        for one in sbom["@graph"]:
            for used in one.get("verifiedUsing", []):
                used |= {"algorithm": "sha512", "hashValue": used["hashValue"] * 2}
    _merged(tmp_path / "f", *sboms)
    assert "elements of different sha512 digests" in caplog.text


def test_two_that_no_digest_of_their_own_tells_apart_are_said_to_differ(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The later conflicts with a third the first is one with."""
    wheel = _sbom("w", (_P, "1"))
    for one in wheel["@graph"]:
        for used in one.get("verifiedUsing", []):
            used["comment"] = PAYLOAD_ROOT_COMMENT
    sboms = [_sbom("y", (_P, "7")), wheel, _sbom("x", (_P, "6"))]
    graph = _merged(tmp_path / "f", *sboms)
    assert len([one for one in graph if one["type"] == "software_Package"]) == 2
    assert "elements of different sha256 digests" in caplog.text


@pytest.mark.parametrize("kind", ["software_File", "dataset_DatasetPackage"])
def test_a_digest_of_a_file_is_of_its_content_whatever_its_comment(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, kind: str
) -> None:
    def sbom(tag: str, digit: str, **comment: str) -> dict[str, Any]:
        used = {"type": "Hash", "algorithm": "sha256", "hashValue": digit * 64}
        element: dict[str, Any] = {"type": kind, "spdxId": "urn:reg#F", "name": "a"}
        if kind != "software_File":
            element["dataset_datasetType"] = ["other"]
        element["verifiedUsing"] = [used | comment]
        return fragment_graph([element], ns=f"urn:{tag}")

    one, other = sbom("a", "1", comment=ARCHIVE_HASH_COMMENT), sbom("b", "2")
    graph = _merged(tmp_path / "f", one, other)
    assert len([element for element in graph if element["type"] == kind]) == 2
    assert "elements of different sha256 digests" in caplog.text


# --- the relationships of packages that had one id ---

_P: Final = "urn:reg#Package-1"
_R: Final = "urn:reg#Relationship-1"


def _sbom(name: str, *packages: tuple[str, str], note: bool = False) -> dict[str, Any]:
    """A fragment of *packages*, each an id and a digit; the first contains a
    file of the fragment, by the relationship id every fragment has."""
    file = {"type": "software_File", "spdxId": f"urn:{name}#File", "name": name}
    elements: list[dict[str, Any]] = [
        {
            "type": "software_Package",
            "spdxId": spdx_id,
            "name": "demo",
        }
        | {
            "verifiedUsing": [
                {"type": "Hash", "algorithm": "sha256", "hashValue": one * 64}
                for one in digit
            ]
        }
        for spdx_id, digit in packages
    ]
    if packages[0][0] == _P:
        contains: dict[str, Any] = {"type": "Relationship", "spdxId": _R, "from": _P}
        contains |= {"relationshipType": "contains", "to": [file["spdxId"]]}
        elements += [file, contains]
    if note:
        about = {"type": "Annotation", "spdxId": "urn:reg#Annotation-1", "subject": _R}
        elements.append(about | {"annotationType": "other", "statement": name})
    return fragment_graph(elements, ns=f"urn:{name}")


def _merged(folder: Path, *sboms: dict[str, Any]) -> list[dict[str, Any]]:
    for number, sbom in enumerate(sboms):
        write_fragment(folder / f"{number}.json", sbom)
    graph: list[dict[str, Any]] = json.loads(generate_merged_sbom(folder))["@graph"]
    return graph


def _contained(graph: list[dict[str, Any]]) -> dict[str, list[str]]:
    """The files of each package, by its digit."""
    return {
        one["verifiedUsing"][0]["hashValue"][0]: sorted(
            to
            for edge in graph
            if edge.get("from") == one["spdxId"] and "to" in edge
            for to in edge["to"]
        )
        for one in graph
        if one["type"] == "software_Package"
    }


@pytest.mark.parametrize(
    "order", list(itertools.permutations(range(3))), ids=lambda o: "".join(map(str, o))
)
def test_each_of_two_packages_of_one_id_keeps_its_files(
    tmp_path: Path, order: tuple[int, ...]
) -> None:
    """Also when the first of them was folded into a third by its digest, which
    freed the id."""
    sboms = [_sbom("q", ("urn:q#Q", "2")), _sbom("a", (_P, "1")), _sbom("b", (_P, "2"))]
    graph = _merged(tmp_path / "f", *(sboms[number] for number in order))
    assert _contained(graph) == {"1": ["urn:a#File"], "2": ["urn:b#File"]}


@pytest.mark.parametrize("kind", ["contains", "descendantOf"])
def test_each_of_three_packages_of_one_id_keeps_its_relationship(
    tmp_path: Path, kind: str
) -> None:
    """The third's is not the second's, renamed; nor is a derivation from
    another file, of a second copy of the third."""
    names = [("a", "1"), ("b", "2"), ("c", "3"), ("d", "3")]
    sboms = [_sbom(name, (_P, digit)) for name, digit in names]
    for sbom in sboms:
        for one in sbom["@graph"]:
            if one["type"] == "Relationship":
                one["relationshipType"] = kind
    graph = _merged(tmp_path / "f", *sboms)
    found = _contained(graph)
    assert found == {
        "1": ["urn:a#File"],
        "2": ["urn:b#File"],
        "3": ["urn:c#File", "urn:d#File"],
    }
    edges = [one["to"] for one in graph if one.get("relationshipType") == kind]
    assert (["urn:c#File", "urn:d#File"] in edges) is (kind == "contains")


def test_one_relationship_id_from_two_ids_is_one_relationship(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Restated of another element, not renamed with it: said, as any property
    that differs."""
    first, second = _sbom("a", (_P, "1")), _sbom("b", (_P, "2"))
    for one in second["@graph"]:
        if one["type"] == "software_Package":
            one["spdxId"] = "urn:b#P"
        elif one["type"] == "Relationship":
            one["from"] = "urn:b#P"
    graph = _merged(tmp_path / "f", first, second)
    assert len([one for one in graph if one["type"] == "Relationship"]) == 1
    assert "from differs; kept" in caplog.text


def test_a_relationship_met_again_is_one_of_its_class(tmp_path: Path) -> None:
    """The scope of the third is not lost in the second's, which has none."""
    sboms = [_sbom("a", (_P, "1")), _sbom("b", (_P, "2")), _sbom("c", (_P, "2"))]
    for number in (0, 2):
        for one in sboms[number]["@graph"]:
            if one["type"] == "Relationship":
                one["type"], one["scope"] = "LifecycleScopedRelationship", "test"
    graph = _merged(tmp_path / "f", *sboms)
    assert _contained(graph) == {"1": ["urn:a#File"], "2": ["urn:b#File", "urn:c#File"]}
    scoped = [one["to"] for one in graph if one.get("scope") == "test"]
    assert sorted(scoped) == [["urn:a#File"], ["urn:c#File"]]


def test_a_relationship_of_the_base_document_is_told_apart(tmp_path: Path) -> None:
    """The base is a project's SBOM: read before any fragment."""
    base = tmp_path / "base.json"
    write_fragment(base, _sbom("a", (_P, "1")))
    exporter = Spdx3JsonExporter()
    for element in read_fragment_set(base, file="base.json").objects:
        exporter.object_set.add(element)
    write_fragment(tmp_path / "b.json", _sbom("b", (_P, "2")))
    assert merge_fragments(tmp_path, [FragmentConfig(path="b.json")], exporter) == 1
    graph = json.loads(exporter.to_json())["@graph"]
    assert _contained(graph) == {"1": ["urn:a#File"], "2": ["urn:b#File"]}


def test_a_package_that_takes_another_id_keeps_its_files(tmp_path: Path) -> None:
    """The one kept takes the id of a second copy, which more inputs have."""
    second = _sbom("b", (_P, "2"), ("urn:reg#Package-2", "2"))
    sboms = [_sbom("a", (_P, "1")), _sbom("q", ("urn:q#Q", "2")), second]
    graph = _merged(tmp_path / "f", *sboms)
    assert _contained(graph) == {"1": ["urn:a#File"], "2": ["urn:b#File"]}
    assert "urn:reg#Package-2" in [one.get("spdxId") for one in graph]


def test_an_input_met_twice_adds_nothing(tmp_path: Path) -> None:
    """But the record of the package unified: a relationship renamed for the
    first is found for the second, and so is the note on it."""
    one, two = _sbom("a", (_P, "1"), note=True), _sbom("b", (_P, "2"), note=True)
    graphs = [
        _merged(tmp_path / str(number), one, *[two] * number) for number in (1, 2)
    ]
    kinds = [
        sorted(
            element["type"]
            for element in graph
            if '"unification"' not in element.get("statement", "")
        )
        for graph in graphs
    ]
    assert kinds[0] == kinds[1]
    notes = [e["statement"] for e in graphs[1] if e.get("statement") in ("a", "b")]
    assert sorted(notes) == ["a", "b"]
