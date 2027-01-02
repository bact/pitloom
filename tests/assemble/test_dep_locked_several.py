# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency its lock holds at several versions: the installed version stands
only when it is one of them.

See also: tests/assemble/test_locked_conflicts_document.py (the lock's own
record), tests/assemble/test_dep_locked_others.py (what is no pin of the
project's), tests/extract/lock/test_several_versions.py (the lock readers).
"""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from pathlib import Path

import pytest

from pitloom.assemble.spdx3._dep_groups import (
    group_dependencies,
    project_dependencies,
)
from pitloom.assemble.spdx3._dep_installed_version import by_name
from pitloom.assemble.spdx3._dep_version_record import version_conflict
from pitloom.core import claim as cm
from pitloom.core.claim_entry import claims_entry
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.project import ProjectMetadata
from pitloom.messages import CodedValueError
from tests._code_records import coded
from tests._forked_locks import (
    LOCKS,
    conflicts,
    install,
    locked_graph,
    packages,
    pylock,
    uv,
)

pytestmark = pytest.mark.platform

_CODE = "dependency-pin-conflict/not-locked"
_INSTALLED = "installed metadata"


@pytest.mark.parametrize("lock", LOCKS)
def test_an_installed_version_that_is_not_locked_is_not_taken(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    lock: str,
) -> None:
    """Nor is anything else of that copy; the record has the three versions."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = locked_graph(tmp_path, monkeypatch, LOCKS[lock]("1.0", "2.0"), "3.0")
    (package,) = packages(graph)
    assert {
        "software_packageVersion",
        "software_homePage",
        "description",
        "originatedBy",
    }.isdisjoint(package)
    assert package["software_packageUrl"] == "pkg:pypi/loom-a"
    licensed = [
        one
        for one in graph
        if one.get("relationshipType") == "hasDeclaredLicense"
        and one["from"] == package["spdxId"]
    ]
    assert not licensed
    (record,) = conflicts(graph)
    file = LOCKS[lock]("1")[0]
    assert (record["field"], record["rule"]) == ("version", {"version": "no-rule"})
    assert [
        (one["value"], one["source"], one["status"]) for one in record["candidate"]
    ] == [
        ("1.0", file, "passed-over"),
        ("2.0", file, "passed-over"),
        ("3.0", _INSTALLED, "passed-over"),
    ]
    assert [text for code, text in coded(caplog) if code == _CODE] == [
        "PACKAGE=loom-a: installed version is none of the several the lock holds, "
        "'1.0', '2.0'; not used, dropped the installed '3.0'"
    ]


@pytest.mark.parametrize(
    ("installed", "version"),
    [
        ("1.0", "1.0"),
        ("2.0", "2.0"),
        ("2.0.0", "2.0.0"),
        ("2.0+local", None),
        ("2.0.1", None),
        (None, None),
    ],
)
def test_the_versions_are_compared_by_pep_440(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    installed: str | None,
    version: str | None,
) -> None:
    """One locked for a marker that is false here (``1.0``) is one of them; one
    that is not installed has no record and no line of its own."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = locked_graph(tmp_path, monkeypatch, uv("1.0", "2.0"), installed)
    (package,) = packages(graph)
    assert package.get("software_packageVersion") == version
    assert ("description" in package) is (version is not None)
    refused = version is None and installed is not None
    assert len(conflicts(graph)) == refused
    assert (_CODE in {code for code, _ in coded(caplog)}) is refused


@pytest.mark.parametrize(
    ("needs", "versions", "lines"),
    [
        (("loom-a==3.0",), ["3.0"], 0),
        (("loom-a==5.0", "loom-a>=1", "loom-a"), ["5.0"], 0),
        (("loom-a==5.0", "loom-a<5"), ["5.0", None], 1),
        (("loom-a==5.0", "loom-a==4.0", "loom-a"), ["5.0", "4.0"], 0),
        (("loom-a==5.0; python_version < '3'", "loom-a"), ["5.0", None], 1),
        (("loom-a==3.0; python_version < '3'", "loom-a"), ["3.0"], 0),
        (("loom-a==3.0.0; python_version < '3'", "loom-a"), ["3.0.0"], 0),
        (("loom-b==3.0; python_version < '3'", "loom-a"), [None], 1),
        (("loom-a===UNKNOWN", "loom-a>=1"), [None], 1),
        (("loom-a===UNKNOWN", "loom-a"), [None], 1),
        (("loom-a===UNKNOWN",), [None], 1),
        (("loom-a===UNKNOWN", "loom-a==5.0"), ["5.0"], 0),
        (("loom-a==5.0", "loom-a @ https://example.com/a.zip"), ["5.0", None], 1),
        (("loom-a>=1", "Loom_A<9"), [None], 1),
        (("loom-a>=4",), [None], 1),
    ],
    ids=(
        "pin joined two-pins not-met pin-elsewhere pinned-elsewhere "
        "pinned-elsewhere-respelled other-package-pinned placeholder "
        "bare-placeholder lone-placeholder placeholder-and-pin url two-strings range"
    ).split(),
)
def test_the_strings_of_one_package(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    needs: tuple[str, ...],
    versions: list[str | None],
    lines: int,
) -> None:
    """A pin that applies here stands, and a string that allows it joins the
    first; the installed release stands when a pin for elsewhere is of it;
    several strings are one package, said once; a range the dropped version does
    not meet is not said too. Each line has its record."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = locked_graph(tmp_path, monkeypatch, pylock("1.0", "2.0"), "3.0", needs)
    found = [one.get("software_packageVersion") for one in packages(graph)]
    assert found == versions
    codes = [code for code, _ in coded(caplog)]
    assert codes.count(_CODE) == lines == len(conflicts(graph))
    assert not lines or not any("description" in one for one in packages(graph))
    assert "dependency-pin-conflict" not in codes


def test_one_locked_version_is_the_locks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Two spellings of one release are no several versions."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = locked_graph(tmp_path, monkeypatch, pylock("1.0", "1.0.0"), "3.0")
    (package,) = packages(graph)
    assert package["software_packageVersion"] in ("1.0", "1.0.0")
    assert not coded(caplog)


def test_a_folder_of_two_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Its version is held to the lock's too, and its claim names it."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = locked_graph(
            tmp_path, monkeypatch, pylock("1.0", "2.0"), "3.0", folder="loom_b"
        )
    assert "software_packageVersion" not in packages(graph)[0]
    (record,) = conflicts(graph)
    assert record["candidate"][-1]["source"] == "loom_b-3.0.dist-info/METADATA"
    assert "source_outcome" not in json.dumps(graph)
    lines = dict(coded(caplog))
    assert _CODE in lines
    assert lines["installed-metadata-unusable/name"].endswith(
        "nothing is taken for loom-a"
    )


def test_a_callers_versions_and_an_entry_of_two_claims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The several versions met in a list a caller made; when its entry keeps two
    claims, no record can be made, which is said."""
    install(tmp_path, monkeypatch, "3.0")
    metadata = ProjectMetadata(name="demo", version="1", dependencies=["loom-a"])
    several = [SeveralVersions("Loom_A", ("1.0", "2.0"))]
    first, second = (
        cm.Claim(
            field="locked_dependencies",
            source=cm.SourceRef(label=label, kind=cm.KIND_LOCK_FILE),
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
        )
        for label in ("a.lock", "b.lock")
    )
    unsound = replace(first, source=None)
    for claims, records in (((first,), 1), ((first, second), 0)):
        listing = claims_entry(*claims)
        groups = project_dependencies(metadata, [], {}, several).direct
        caplog.clear()
        (group,) = groups.groups
        assert group.version == "unknown" and group.not_locked is not None
        with caplog.at_level(logging.WARNING, logger="pitloom"):
            found = version_conflict(group, "", listing)
        assert (found is not None) == records
        assert len(coded(caplog)) == 1 - records
    with pytest.raises(CodedValueError, match="locked_dependencies"):
        version_conflict(group, "", claims_entry(held=[unsound]))


def test_the_only_locked_package_of_a_caller(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Its list has no provenance: the caller claims the versions."""
    install(tmp_path, monkeypatch, "3.0")
    metadata = ProjectMetadata(name="demo", version="1", dependencies=["loom-a"])
    several = [SeveralVersions("loom-a", ("1.0", "2.0"))]
    found = project_dependencies(metadata, [], {}, several)
    record = version_conflict(found.direct.groups[0], "", found.locked_provenance)
    assert record is not None
    assert [code for code, _ in coded(caplog)] == [_CODE]


def test_names_and_versions_of_the_lock() -> None:
    """A name in any spelling, the first entry of two, and one of two versions
    that differ only in a credential, which the SBOM masks."""
    urls = [f"https://u:{one}@example.com/a.zip" for one in "xy"]
    found = by_name(
        [
            SeveralVersions("Loom_A", ("2.0", "1.0")),
            SeveralVersions("loom-a", ("3.0", "4.0")),
            SeveralVersions("loom-b", (*urls, "1.0")),
        ]
    )
    assert found == {"loom-a": ("1.0", "2.0"), "loom-b": ("1.0", urls[0])}


def test_another_spelling_of_the_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    install(tmp_path, monkeypatch, "3.0")
    several = [SeveralVersions("loom-a", ("1.0", "2.0"))]
    for needs, versions in (
        (["Loom_A"], ["unknown"]),
        (["Loom_A==5.0", "loom-a"], ["5.0"]),
        (["loom-a==5.0", "Loom_A>=4"], ["5.0"]),
    ):
        groups = group_dependencies(needs, "demo", several=several).groups
        assert [group.version for group in groups] == versions


def test_a_placeholder_beside_a_pin_under_another_spelling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Nothing of the installed copy is asked for: the pin is of the package."""
    install(tmp_path, monkeypatch, "3.0")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        (group,) = group_dependencies(
            ["Loom_A===UNKNOWN", "loom-a==5.0"],
            "demo",
            several=[SeveralVersions("loom-a", ("1.0", "2.0"))],
        ).groups
    assert (group.version, group.not_locked) == ("5.0", None)
    assert _CODE not in {code for code, _ in coded(caplog)}
