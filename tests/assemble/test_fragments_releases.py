# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Packages of one ``spdxId`` that say they are two releases
(:mod:`pitloom.assemble.spdx3._fragments_releases`), and which of them a third
is one with, whatever the order the inputs come in.

See also: tests/assemble/test_fragments_package_groups.py (the digests alone).
"""

from __future__ import annotations

import itertools
import json
import logging
import random
from pathlib import Path
from typing import Any, Final

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom
from pitloom.assemble.spdx3 import _fragments_package_groups as groups_module
from pitloom.assemble.spdx3._fragments_package_groups import PackageGroups
from pitloom.assemble.spdx3._fragments_releases import release_of
from pitloom.core.hash_comments import PAYLOAD_ROOT_COMMENT
from tests._license_graph import fragment_graph, write_fragment

_IRI: Final = "https://spdx.org/rdf/3.0.1/terms/Core/HashAlgorithm/"
_SCOPED: Final = "LifecycleScopedRelationship"


def _hashes(digests: str) -> list[dict[str, str]]:
    """Each a digit, before it ``r`` for a root or ``h`` for a SHA-512."""
    found = []
    for one in digests.split():
        algorithm, size = ("sha512", 128) if one[0] == "h" else ("sha256", 64)
        used = {"algorithm": algorithm, "hashValue": one[-1] * size}
        found.append(used | ({"comment": PAYLOAD_ROOT_COMMENT} if "r" in one else {}))
    return found


def _split(text: str) -> tuple[str, str, str, str]:
    """``ID[@VERSION][!PURL][:DIGESTS]``."""
    stated, _, digests = text.partition(":")
    stated, _, purl = stated.partition("!")
    spdx_id, _, version = stated.partition("@")
    return spdx_id, version, f"pkg:{purl}" if purl else "", digests


def _package(text: str) -> spdx3.software_Package:
    spdx_id, version, purl, digests = _split(text)
    package = spdx3.software_Package(spdxId=f"urn:t#{spdx_id}", name="lib")
    if version:
        package.software_packageVersion = version
    if purl:
        package.software_packageUrl = purl
    package.verifiedUsing = [
        spdx3.Hash(**(one | {"algorithm": _IRI + one["algorithm"]}))
        for one in _hashes(digests)
    ]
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
        # Two releases, by the version or by the package URL.
        (["p@1:r1", "p@2:6"], [["p@1:r1"], ["p@2:6"]]),
        (["p!pypi/a:r1", "p!pypi/b:6"], [["p!pypi/a:r1"], ["p!pypi/b:6"]]),
        (["p!pypi/a@1:r1", "p@2:6"], [["p!pypi/a@1:r1"], ["p@2:6"]]),
        # One, whatever they state, by a digest of any algorithm.
        (["p@1:r1 2", "p@2:2"], [["p@1:r1 2", "p@2:2"]]),
        (["p@1:r1 h7", "p@2:6 h7"], [["p@1:r1 h7", "p@2:6 h7"]]),
        # One release, spelled in two ways; one that a package does not state.
        (["p@1.0:r1", "p@1:6"], [["p@1.0:r1", "p@1:6"]]),
        (["p:r1", "p@2:6"], [["p:r1", "p@2:6"]]),
        # Of a digest in one alone: two values of one package's version.
        (["p@1:r1", "p@2:"], [["p@1:r1", "p@2:"]]),
        (["p@1:", "p@2:"], [["p@1:", "p@2:"]]),
        # A third that has a digest of each does not make them one.
        (["p@1:r1", "p@2:6", "l:1 6"], [["l:1 6", "p@1:r1"], ["p@2:6"]]),
        (["a@1:3", "b@2:4", "l:3 4"], [["a@1:3", "l:3 4"], ["b@2:4"]]),
        # The third is of the one it shares most with.
        (["p@1:r1", "p@2:r2", "p@2:"], [["p@1:r1"], ["p@2:", "p@2:r2"]]),
        (["p@1:r1", "p@2:r2", "p@2:6"], [["p@1:r1"], ["p@2:6", "p@2:r2"]]),
        (["p:r1", "p:r2 h7", "p:h7"], [["p:h7", "p:r2 h7"], ["p:r1"]]),
        (["p@1:r1", "p@2:r2 h7", "p@1:h7"], [["p@1:h7", "p@2:r2 h7"], ["p@1:r1"]]),
        (
            ["p!pypi/a:r1", "p!pypi/b:r2", "p!pypi/B:"],
            [["p!pypi/B:", "p!pypi/b:r2"], ["p!pypi/a:r1"]],
        ),
        (
            ["p@1!pypi/a:r1", "p@2!pypi/a:r2", "p@2!pypi/b:"],
            [["p@1!pypi/a:r1"], ["p@2!pypi/a:r2", "p@2!pypi/b:"]],
        ),
        # Nothing tells: the first by digest, whatever each is one with.
        (["p@1:r2", "p@2:r1", "p:"], [["p:", "p@2:r1"], ["p@1:r2"]]),
        (["p@2:", "p@2:2", "p@1:1", "p:"], [["p:", "p@1:1"], ["p@2:", "p@2:2"]]),
        (
            ["p@1:", "p@1:1", "p@3:", "p@3:2", "p:"],
            [["p:", "p@1:", "p@1:1"], ["p@3:", "p@3:2"]],
        ),
        # A name that is one in any case.
        (
            ["p!github/A/b:r1", "p!github/a/B:6"],
            [["p!github/A/b:r1", "p!github/a/B:6"]],
        ),
    ],
    ids=[
        "versions",
        "purls",
        "purl-and-version",
        "one-digest",
        "one-sha512",
        "spelled-twice",
        "unstated",
        "one-without",
        "both-without",
        "bridge-of-one-id",
        "bridge-of-three-ids",
        "third-version",
        "third-version-with-a-digest",
        "third-sha512",
        "sha512-before-version",
        "third-purl",
        "version-before-purl",
        "third-that-tells-nothing",
        "one-without-first",
        "two-without-first",
        "github",
    ],
)
def test_the_packages_of_two_releases(
    inputs: list[str], groups: list[list[str]]
) -> None:
    for order in itertools.permutations(inputs):
        assert _partition([[one] for one in order]) == groups


def test_too_many_releases_that_share_no_one_digest_are_not_compared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(groups_module, "_MAX_RELEASES", 2)
    names = ["p@1:1 2", "p@2:2 3", "p@3:1 3", "p@4:1 2 3 4"]
    assert _partition([[name] for name in names]) == [names[:3], names[3:]]


@pytest.mark.parametrize(
    ("version", "purl", "found"),
    [
        (None, None, (None, None, None)),
        ("NOASSERTION", "pkg:pypi/A_b@1.0", ("1", ("pypi", "", "a-b"), "1")),
        ("2.0", "pkg:PyPI/a@1?x=/y@z#w/v@2", ("2", ("pypi", "", "a"), "1")),
        (None, "pkg:npm/%40s/A", (None, ("npm", "@s", "A"), None)),
        (None, "pkg:npm/@s/A", (None, ("npm", "@s", "A"), None)),
        (None, "pkg://npm/@s/A@3", ("3", ("npm", "@s", "A"), "3")),
        (None, "pkg:npm/@A", (None, ("npm", "", "@A"), None)),
        ("1", "pkg:pypi", ("1", None, None)),
        ("1", "http://e.org/a@2", ("1", None, None)),
    ],
)
def test_what_a_package_is_a_release_of(
    version: str | None, purl: str | None, found: tuple[object, ...]
) -> None:
    package = _package("p")
    if version:
        package.software_packageVersion = version
    if purl:
        package.software_packageUrl = purl
    assert tuple(release_of(package)) == found


def test_no_order_and_no_two_releases_without_a_digest_of_both() -> None:
    """Drawn with a fixed seed: 1500 sets of inputs, each in three orders. In
    each package merged, two versions stated beside digests share one."""
    draw = random.Random(20261226)
    joined = apart = 0
    for _ in range(1500):
        inputs = [
            sorted(
                f"{'pq'[number] if draw.random() < 0.6 else f'i{name}{number}'}"
                f"{draw.choice(['', '@1', '@2', '@3'])}:"
                + " ".join(
                    sorted(
                        {
                            draw.choice(["", "", "r", "h"]) + draw.choice("1234")
                            for _ in range(draw.randint(0, 2))
                        }
                    )
                )
                for number in range(draw.randint(1, 2))
            )
            for name in range(draw.randint(2, 5))
        ]
        first = _partition(inputs)
        joined += len(first) < sum(map(len, inputs))
        for group in first:
            versions: dict[str, set[str]] = {}
            for text in group:
                _, version, _, digests = _split(text)
                if version and digests:
                    values = {one.replace("r", "") for one in digests.split()}
                    versions.setdefault(version, set()).update(values)
            for one, other in itertools.combinations(versions.values(), 2):
                assert one & other, group
        ids = [_split(text)[0] for group in first for text in {*group}]
        apart += len(set(ids)) < len(first)
        for _ in range(2):
            draw.shuffle(inputs)
            assert _partition(inputs) == first
    assert joined > 200 and apart > 50


# --- the merged document ---


def _sbom(tag: str, *packages: str) -> dict[str, Any]:
    """A fragment of *packages*, the first of which contains a file."""
    file = {"type": "software_File", "spdxId": f"urn:{tag}#File", "name": tag}
    elements: list[dict[str, Any]] = [file]
    for text in packages:
        spdx_id, version, purl, digests = _split(text)
        package = {"type": "software_Package", "spdxId": f"urn:t#{spdx_id}"}
        package |= {"name": "lib"}
        if version:
            package["software_packageVersion"] = version
        if purl:
            package["software_packageUrl"] = purl
        used = [{"type": "Hash"} | one for one in _hashes(digests)]
        elements.append(package | {"verifiedUsing": used})
    contains = {"type": "Relationship", "spdxId": f"urn:{tag}#Contains"}
    contains |= {"relationshipType": "contains", "from": elements[1]["spdxId"]}
    elements.append(contains | {"to": [file["spdxId"]]})
    return fragment_graph(elements, ns=f"urn:{tag}")


def _merged(
    folder: Path, *sboms: dict[str, Any]
) -> list[tuple[str | None, list[str], list[str]]]:
    """The version, the digests (a digit each) and the files of each package."""
    for number, sbom in enumerate(sboms):
        write_fragment(folder / f"{number}.json", sbom)
    graph = json.loads(generate_merged_sbom(folder))["@graph"]
    return sorted(
        (
            one.get("software_packageVersion", ""),
            sorted(used["hashValue"][0] for used in one.get("verifiedUsing", [])),
            sorted(
                to.partition(":")[2].partition("#")[0]
                for edge in graph
                if edge.get("from") == one["spdxId"]
                for to in edge["to"]
            ),
        )
        for one in graph
        if one["type"] == "software_Package"
    )


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    said = [getattr(record, "pitloom_code", "") for record in caplog.records]
    return [code for code in said if code.endswith("conflict")]


def test_two_releases_of_one_id_stay_two_and_are_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Neither has the digests, the files or the version of the other."""
    sboms = [_sbom("a", "P@1.0:r1"), _sbom("b", "P@2.0:6"), _sbom("c", "P@2.0")]
    for number, order in enumerate(itertools.permutations(sboms)):
        caplog.clear()
        assert _merged(tmp_path / str(number), *order) == [
            ("1.0", ["1"], ["a"]),
            ("2.0", ["6"], ["b", "c"]),
        ]
        assert _codes(caplog)[0] == "fragment-id-conflict"
        assert "of different sha256 digests" in caplog.text


def test_two_releases_of_no_algorithm_in_common(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The line names no algorithm that one of the two does not state."""
    sboms = [_sbom("a", "P@1:h4"), _sbom("b", "P@2:3")]
    for order in (sboms, sboms[::-1]):
        caplog.clear()
        assert len(_merged(tmp_path / "f", *order)) == 2
        assert _codes(caplog) == ["fragment-id-conflict"]
        assert "elements with no digest algorithm in common; both" in caplog.text


@pytest.mark.parametrize("reverse", [False, True], ids=["a-b", "b-a"])
def test_two_of_one_name_in_one_input_are_not_compared(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, reverse: bool
) -> None:
    """Nor when a package of another input is one with the first of them; two
    of two inputs are, though the one kept states no SHA-256 of its own."""
    one, two = _sbom("a", "P:h6"), _sbom("b", "P:3", "P1:5")
    sboms = [two, one] if reverse else [one, two]
    assert len(_merged(tmp_path / "f", *sboms)) == 2
    assert _codes(caplog) == []
    caplog.clear()
    # Two new ones together, the first one with a package of a later input.
    sboms = [_sbom("d", "P:3 4", "P1:5 6"), _sbom("e", "P:3 7")]
    assert len(_merged(tmp_path / "h", *(sboms[::-1] if reverse else sboms))) == 2
    assert _codes(caplog) == ["fragment-hash-conflict"]
    caplog.clear()
    sboms = [two, one] if reverse else [one, two]
    third = _sbom("c", "Q:8")
    assert len(_merged(tmp_path / "g", *sboms, third)) == 3
    assert _codes(caplog) == ["fragment-hash-conflict"]


@pytest.mark.parametrize(
    "packages",
    [("P@1:r1", "P@2:"), ("P@1:", "P@2:"), ("P@1:", "P@2:", "P@2:6")],
    ids=["one-with", "none-with", "one-of-three-with"],
)
def test_two_versions_that_one_digest_at_most_tells_apart_are_a_recorded_conflict(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, packages: tuple[str, ...]
) -> None:
    """One package, whatever the order: the line and the record name both."""
    sboms = [_sbom(tag, one) for tag, one in zip("abc", packages, strict=False)]
    for number, order in enumerate(itertools.permutations(sboms)):
        caplog.clear()
        folder = tmp_path / str(number)
        ((version, _, files),) = _merged(folder, *order)
        assert files == ["a", "b", "c"][: len(sboms)] and version in ("1", "2")
        assert set(_codes(caplog)) == {"fragment-conflict"}
        (record,) = [
            one["statement"]
            for one in json.loads(generate_merged_sbom(folder))["@graph"]
            if '"field":"version"' in one.get("statement", "")
        ]
        assert '"1"' in record and '"2"' in record


@pytest.mark.parametrize("reverse", [False, True], ids=["one-two", "two-one"])
def test_two_packages_of_one_digest_are_said_to_differ_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, reverse: bool
) -> None:
    """One file lists the digest twice; another has one more of the name."""
    sboms = [_sbom("a", "A:3", "B:3"), _sbom("b", "C:8")]
    _merged(tmp_path / "f", *(sboms[::-1] if reverse else sboms))
    assert _codes(caplog) == ["fragment-hash-conflict"]


def test_each_release_keeps_its_relationships_of_one_id_and_of_two_types(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """One id for a ``contains`` of each, another for a ``dependsOn`` of each,
    and a third copy adds none; each kept pair is said once."""

    def sbom(tag: str, package: str, dependency: str) -> dict[str, Any]:
        built = _sbom(tag, package, f"{dependency}:8")
        contains = built["@graph"].pop() | {"spdxId": "urn:t#Contains"}
        assert contains["relationshipType"] == "contains"
        depends = contains | {"spdxId": "urn:t#Depends", "type": _SCOPED}
        depends |= {"relationshipType": "dependsOn", "to": [f"urn:t#{dependency}"]}
        built["@graph"] += [contains, depends]
        return built

    caplog.set_level(logging.INFO, "pitloom")
    old, new = sbom("a", "P@1:1", "D"), sbom("b", "P@2:2", "D")
    for number, order in enumerate(itertools.permutations([old, new, new])):
        caplog.clear()
        found = _merged(tmp_path / str(number), *order)
        assert found == [
            ("", ["8"], []),
            ("1", ["1"], ["a", "t"]),
            ("2", ["2"], ["b", "t"]),
        ]
        said = [m for m in caplog.messages if "relationship also" in m]
        assert len(said) == 2 and all("with another from;" in one for one in said)


@pytest.mark.parametrize("ids", [("R1", "R2"), ("R2", "R1")], ids=["by-id", "by-edge"])
def test_two_relationships_of_one_sbom_never_take_one_kept_before(
    tmp_path: Path, ids: tuple[str, str]
) -> None:
    """One is met again by its id, one by what it states; the two conflict."""

    def sbom(package: str, *stated: dict[str, Any]) -> dict[str, Any]:
        built = _sbom("a", package, "D:8")
        contains = built["@graph"].pop() | {"to": ["urn:t#D"]}
        assert contains["relationshipType"] == "contains"
        built["@graph"] += [
            contains | {"spdxId": f"urn:t#{spdx_id}"} | one
            for spdx_id, one in zip(ids, stated, strict=False)
        ]
        return built

    depends = {"relationshipType": "dependsOn", "type": _SCOPED}
    values = ["complete", "incomplete"]
    sboms = [
        sbom("P@1:1", {}, depends),
        sbom("P@2:2", {}),
        sbom("P@2:2", *({"completeness": one} for one in values)),
    ]
    for number, order in enumerate(itertools.permutations(sboms)):
        folder = tmp_path / str(number)
        _merged(folder, *order)
        graph = json.loads(generate_merged_sbom(folder))["@graph"]
        assert sorted(filter(None, (e.get("completeness") for e in graph))) == values
