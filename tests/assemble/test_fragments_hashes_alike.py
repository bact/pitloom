# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A merge compares the digests of two packages by what each is of
(:mod:`pitloom.assemble.spdx3._fragments_hashes`): the SBOMs of one release,
in every order.

See also: tests/assemble/test_fragments_unify_hash_conflict.py (two elements
of one id) and tests/assemble/test_fragments_unify.py (two of one name).
"""

from __future__ import annotations

import itertools
import json
import logging
from pathlib import Path
from typing import Any, Final, cast

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom
from pitloom.assemble.spdx3 import _fragments_hashes as hashes
from pitloom.assemble.spdx3._fragments_hash_index import HashIndex
from pitloom.assemble.spdx3._fragments_package_groups import PackageGroups
from pitloom.core.hash_comments import (
    ARCHIVE_HASH_COMMENT,
    PAYLOAD_ROOT_COMMENT,
)
from pitloom.export.spdx3_json import sha256_hash
from tests._license_graph import fragment_graph, write_fragment

pytestmark = pytest.mark.platform  # fragments on disk

_FILES: Final = "https://files.example/demo-1.0"

#: Each SBOM's package: its digests, one letter each, before ``@`` the Merkle
#: root (``r``) or the archive's (``a``), else with no comment; then the end
#: of its download location, if any.
_PACKAGES: Final = {
    "wheel": ("r@1 a@2", ".whl"),
    "rezipped": ("r@1 a@3", ".whl"),
    "other-wheel": ("r@4 a@5", ".whl"),
    "sdist": ("a@6", ".tar.gz"),
    "regzipped": ("a@7", ".tar.gz?x=1.whl#y.whl"),
    "project": ("r@1", ""),
    "embedded": ("r@1", ""),
    "lock-wheel": ("2", ""),
    "lock-sdist": ("6", ""),
    "foreign": ("8", ""),
    "foreign-list": ("2 6", ""),
    "foreign-wheels": ("2 5", ""),
}
_COMMENTS: Final = {"r": PAYLOAD_ROOT_COMMENT, "a": ARCHIVE_HASH_COMMENT}


def _hashes(text: str) -> list[dict[str, str]]:
    found = []
    for one in text.split():
        of, at, digit = one.rpartition("@")
        found.append(
            {"type": "Hash", "algorithm": "sha256", "hashValue": digit * 64}
            | ({"comment": _COMMENTS[of]} if at else {})
        )
    return found


def _sbom(name: str, spdx_id: str = "", namespace: str = "") -> dict[str, Any]:
    """A fragment of the package *name* of :data:`_PACKAGES`, ``demo``, which
    contains one file of its own; *spdx_id*: the package's, else a new one."""
    digests, end = _PACKAGES[name]
    namespace = namespace or f"urn:t:{name}"
    package = {
        "type": "software_Package",
        "spdxId": spdx_id or f"{namespace}#Package-1",
        "name": "demo",
        "verifiedUsing": _hashes(digests),
    }
    if end:
        package["software_downloadLocation"] = f"{_FILES}{end}"
    file = {
        "type": "software_File",
        "spdxId": f"urn:t:{name}#File",
        "name": f"{name}.txt",
    }
    contains = {
        "type": "Relationship",
        "spdxId": f"{namespace}#Relationship-1",
        "from": package["spdxId"],
        "relationshipType": "contains",
        "to": [file["spdxId"]],
    }
    return fragment_graph([package, file, contains], ns=namespace)


# pylint: disable-next=too-few-public-methods
class _Merged:
    """What the merge of *sboms*, in order, holds and says."""

    def __init__(
        self, folder: Path, caplog: pytest.LogCaptureFixture, *sboms: dict[str, Any]
    ) -> None:
        for number, sbom in enumerate(sboms):
            write_fragment(folder / f"{number}.json", sbom)
        caplog.clear()
        with caplog.at_level(logging.INFO):
            self.sbom = generate_merged_sbom(folder)
        self.lines = [
            f"{r.pitloom_code}: {r.getMessage()}"
            for r in caplog.records
            if hasattr(r, "pitloom_code")
        ]
        graph = json.loads(self.sbom)["@graph"]
        #: The digits of each package, and the files it contains.
        self.packages: list[str] = []
        self.contained: list[list[str]] = []
        for package in graph:
            if package["type"] != "software_Package":
                continue
            digits = {h["hashValue"][0] for h in package["verifiedUsing"]}
            self.packages.append("".join(sorted(digits)))
            self.contained.append(
                sorted(
                    to.rpartition(":")[2].partition("#")[0]
                    for edge in graph
                    if edge.get("from") == package["spdxId"]
                    for to in edge["to"]
                )
            )
        self.packages.sort()
        self.contained.sort()

    def codes(self) -> list[str]:
        return [line.partition(":")[0] for line in self.lines]


_ONE: Final = [
    ("wheel", "rezipped"),
    ("wheel", "project"),
    ("wheel", "embedded"),
    ("wheel", "lock-wheel"),
    ("wheel", "foreign-list"),
    ("sdist", "lock-sdist"),
    ("sdist", "foreign-list"),
    ("lock-wheel", "foreign-list"),
    ("lock-sdist", "foreign-list"),
    ("project", "embedded"),
]
_CONFLICTS: Final = [
    ("wheel", "other-wheel"),
    ("sdist", "regzipped"),
    ("other-wheel", "project"),
    ("lock-wheel", "lock-sdist"),
    ("lock-wheel", "foreign"),
    ("foreign", "foreign-list"),
]


@pytest.mark.parametrize(
    "names",
    [
        pair
        for some in itertools.combinations(_PACKAGES, 2)
        if "foreign-wheels" not in some
        for pair in (some, some[::-1])
    ],
    ids="+".join,
)
def test_two_sboms_of_one_release(
    names: tuple[str, str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """One package when they share a digest; else two, with a line only when
    two digests of one thing differ. Each keeps what it contains."""

    def listed(pairs: list[tuple[str, str]]) -> bool:
        return names in pairs or names[::-1] in pairs

    one = listed(_ONE) or set(names) == {"rezipped", "project"}
    one = one or set(names) == {"rezipped", "embedded"}
    conflict = listed(_CONFLICTS) or set(names) in (
        {"rezipped", "other-wheel"},
        {"other-wheel", "embedded"},
        {"lock-sdist", "foreign"},
    )
    merged = _Merged(tmp_path, caplog, *map(_sbom, names))
    assert len(merged.packages) == (1 if one else 2)
    expected = [sorted(names)] if one else sorted([name] for name in names)
    assert merged.contained == expected
    said = [code for code in merged.codes() if code == "fragment-hash-conflict"]
    assert said == ["fragment-hash-conflict"] * conflict


@pytest.mark.parametrize(
    ("names", "packages"),
    [
        (("lock-wheel", "embedded", "wheel"), 1),
        (("lock-wheel", "project", "rezipped", "wheel"), 1),
        (("wheel", "sdist", "foreign-list"), 2),
        (("wheel", "other-wheel", "foreign-wheels"), 2),
        (("lock-wheel", "lock-sdist", "foreign-list"), 1),
        (("lock-wheel", "lock-sdist", "wheel"), 2),
    ],
    ids=["bridge", "long-bridge", "wheel-and-sdist", "two-payloads", "unlabelled"]
    + ["lock-entries"],
)
def test_the_order_of_several_does_not_matter(
    names: tuple[str, ...],
    packages: int,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A digest one SBOM states beside another joins the packages of both; a
    list of a release's files does not join its wheels, or a wheel and an
    sdist. Which join, and whether two are said to differ, is of no order."""
    found = []
    for number, order in enumerate(itertools.permutations(names)):
        merged = _Merged(tmp_path / str(number), caplog, *map(_sbom, order))
        assert len(merged.packages) == packages, order
        assert sorted(sum(merged.contained, [])) == sorted(names)
        assert merged.lines == [] or "foreign-wheels" in names
        found.append((merged.contained, merged.codes()))
    assert all(one == found[0] for one in found)


@pytest.mark.parametrize(
    ("names", "one"),
    [
        (("wheel", "sdist"), True),
        (("wheel", "lock-sdist", "sdist"), True),
        (("sdist", "regzipped"), False),
        (("wheel", "other-wheel"), False),
        (("sdist", "regzipped", "regzipped"), False),
    ],
    ids=["wheel-sdist", "with-a-lock", "sdists", "wheels", "sdist-again"],
)
def test_packages_of_one_id(
    names: tuple[str, ...], one: bool, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """An ID registry gives the wheel and the sdist of a release one id: one
    package. Two sdists, or two payloads, are two under one id; the
    relationships of the later, of ids the earlier's have, stay its own."""
    spdx_id = "urn:t:registry#Package-1"
    for number, order in enumerate(sorted(set(itertools.permutations(names)))):
        sboms = [_sbom(name, spdx_id, "urn:t:registry") for name in order]
        merged = _Merged(tmp_path / str(number), caplog, *sboms)
        assert len(merged.packages) == (1 if one else 2)
        assert sorted(sum(merged.contained, [])) == sorted(set(names))
        codes = merged.codes()
        assert ("fragment-id-conflict" in codes) is not one
        assert "fragment-hash-conflict" not in codes
        assert not [line for line in merged.lines if "from differs; kept" in line]
        if not one:
            assert merged.contained == [[name] for name in sorted(set(names))]
            assert any("with another from; both kept" in x for x in merged.lines)


def test_a_digest_of_its_own_group_is_no_unification_of_two_ids(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Two digests of one id that a third SBOM joins: one package, by its id."""
    spdx_id = "urn:t:registry#Package-1"
    sboms = [_sbom("lock-wheel", spdx_id), _sbom("lock-sdist", spdx_id)]
    merged = _Merged(tmp_path, caplog, *sboms, _sbom("foreign-list", spdx_id))
    assert merged.packages == ["26"]
    assert merged.lines == []
    assert "unification" not in merged.sbom


def _package(digests: str, location: str | None = None) -> spdx3.software_Package:
    package = spdx3.software_Package(spdxId="urn:t#p", name="demo")
    package.verifiedUsing = [
        sha256_hash(one["hashValue"], comment=one.get("comment"))
        for one in _hashes(digests)
    ]
    if location:
        package.software_downloadLocation = location
    return package


@pytest.mark.parametrize(
    ("digests", "location", "kinds"),
    [
        ("a@1", "https://e.org/x.whl", ["wheel"]),
        ("a@1", "https://e.org/x.WHL?y#z", ["wheel"]),
        ("a@1", "https://e.org/x.zip", ["sdist"]),
        # What a project states of its source says nothing of the file read.
        ("r@2 a@1", "https://e.org/x.tar.gz", ["root", "wheel"]),
        ("r@2 a@1", "https://e.org/get", ["root", "wheel"]),
        ("r@2 a@1", None, ["root", "wheel"]),
        ("a@1", None, ["sdist"]),
        ("a@1", "http://[bad", ["sdist"]),
        ("1 a@1 3", "https://e.org/x.whl", ["wheel", "wheel", "content"]),
        ("1", "https://e.org/x.whl", ["content"]),
    ],
)
def test_what_a_digest_is_of(
    digests: str, location: str | None, kinds: list[str]
) -> None:
    found = hashes.digests_of(_package(digests, location))
    assert [digest.of for digest in found] == kinds


def test_a_package_of_no_input_has_no_group() -> None:
    package = _package("1")
    groups = PackageGroups([[_package("1")]])
    assert (groups.of(package), groups.digests(package)) == (None, [])


def test_the_kind_of_an_archive_is_told_by_its_sha256_only() -> None:
    """Its SHA-512 is no second archive."""
    package = _package("a@1 a@2", "https://e.org/x.whl")
    second = cast(spdx3.Hash, package.verifiedUsing[1])
    second.algorithm = spdx3.HashAlgorithm.sha512
    assert [digest.of for digest in hashes.digests_of(package)] == ["wheel"] * 2


def _count(*packages: spdx3.software_Package) -> int:
    """How many packages the inputs that each hold one of *packages* list."""
    groups = PackageGroups([[one] for one in packages])
    return len({groups.of(one) for one in packages})


def test_one_archive_whose_root_was_computed_otherwise_is_one() -> None:
    """The archive's own digest tells more than a root another version of
    Pitloom made in another way."""
    one, two = _package("r@1 a@3"), _package("r@2 a@3")
    assert hashes.hash_conflict(one, two) is None
    assert _count(one, two) == 1
    merged = _package("r@1 a@3 a@4"), _package("r@2 a@3 a@4")  # of no one kind
    assert hashes.hash_conflict(*merged) is None
    listed = _package("r@2 3")
    assert hashes.hash_conflict(one, listed) == "sha256"
    assert _count(one, listed) == 2


def test_the_index_finds_a_package_by_its_group_and_a_file_by_its_digest() -> None:
    package, twin, none = _package("1 2"), _package("2"), _package("")
    none.spdxId = "urn:t#none"
    file, other = (spdx3.software_File(spdxId=f"urn:t#{n}", name="x") for n in "ab")
    file.verifiedUsing = [sha256_hash("1" * 64)]
    index = HashIndex(PackageGroups([[package], [twin, none, file]]))
    for element in (
        package,
        package,
        none,
        spdx3.Agent(spdxId="urn:t#a", name="a"),
        other,
    ):
        index.add(element)
    assert index.find(twin) is package
    assert index.find(file) is None and index.find(none) is none
    index.add(file)
    assert index.find(file) is file
