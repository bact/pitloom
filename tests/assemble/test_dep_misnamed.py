# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency whose one installed folder is named for one package while its
metadata states another: what the SBOM takes of it, and the line that says so.

See also: tests/extract/test_installed_misnamed.py (the folders themselves,
and ``loom env``), tests/assemble/test_installed_metadata_unusable.py.
"""

from __future__ import annotations

import logging
import sys
import zipfile
from pathlib import Path

import pytest

from pitloom.assemble.spdx3._dep_groups import project_dependencies
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.project import ProjectMetadata
from tests._code_records import coded
from tests._installed_dependencies import (
    Copy,
    elements,
    install,
    notes_of,
    packages_of,
    records_of,
    version_claim,
    versions_of,
)
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform

_CODE = "installed-metadata-unusable/name"
_FOLDER = "loom_a-1.0.dist-info"


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [text for code, text in coded(caplog) if code == _CODE]


_AGREED = Copy(_FOLDER, "loom-b", "1.0")
_DIFFER = "the two versions differ"
_MISSING = "a version is missing or is not a version"
_BOTH = "the project names both"
_PINNED = "the project pins it"
_OTHERS = "other such directories give no version or another"

#: What is needed, what is installed, the versions the SBOM has, and for each
#: package without one why.
_CASES: dict[
    str, tuple[list[str], list[Copy], dict[str, str | None], dict[str, list[str]]]
] = {
    "by-folder": (["loom-a"], [_AGREED], {"loom-a": "1.0"}, {}),
    "by-metadata": (["loom-b"], [_AGREED], {"loom-b": "1.0"}, {}),
    "named-twice": (["Loom_B", "loom-b>=0"], [_AGREED], {"loom-b": "1.0"}, {}),
    "two-spellings": (
        ["loom-b"],
        [_AGREED._replace(version="1.0.0")],
        {"loom-b": "1.0.0"},
        {},
    ),
    "differ": (
        ["loom-a"],
        [_AGREED._replace(version="2.0")],
        {"loom-a": None},
        {"loom-a": [_DIFFER]},
    ),
    "differ-by-metadata": (
        ["loom-b"],
        [_AGREED._replace(version="2.0")],
        {"loom-b": None},
        {"loom-b": [_DIFFER]},
    ),
    "no-version": (
        ["loom-b"],
        [_AGREED._replace(version=None)],
        {"loom-b": None},
        {"loom-b": [_MISSING]},
    ),
    "invalid-version": (
        ["loom-b"],
        [_AGREED._replace(version="one")],
        {"loom-b": None},
        {"loom-b": [_MISSING]},
    ),
    "same-name-in-two-directories": (
        ["loom-a"],
        [_AGREED._replace(version="2"), _AGREED._replace(version="2", site="later")],
        {"loom-a": None},
        {"loom-a": [_DIFFER]},
    ),
    "both-needed-and-another-folder": (
        ["loom-a", "loom-b"],
        [_AGREED, Copy("loom_c-1.0.dist-info", "loom-b", "1.0")],
        {"loom-a": None, "loom-b": None},
        {"loom-a": [_BOTH], "loom-b": [_BOTH, _OTHERS]},
    ),
    "hyphen-in-the-folder": (
        ["loom-kit"],
        [Copy("loom-kit-1.0.dist-info", "other", "1.0")],
        {"loom-kit": "1.0"},
        {},
    ),
    "no-folder-version": (
        ["loom-b"],
        [_AGREED._replace(folder="loom_a.egg-info")],
        {"loom-b": None},
        {"loom-b": [_MISSING]},
    ),
    "both-needed": (
        ["loom-a", "loom-b"],
        [_AGREED],
        {"loom-a": None, "loom-b": None},
        {"loom-a": [_BOTH], "loom-b": [_BOTH]},
    ),
    "both-needed-one-pinned": (
        ["loom-a==1.0", "loom-b"],
        [_AGREED],
        {"loom-a": "1.0", "loom-b": None},
        {"loom-b": [_BOTH]},
    ),
    "two-folders-agree": (
        ["loom-b"],
        [_AGREED._replace(version="1.0.0"), Copy("loom_c-1.dist-info", "loom-b", "1")],
        {"loom-b": "1"},
        {},
    ),
    "two-folders-disagree": (
        ["loom-b"],
        [_AGREED, Copy("loom_c-2.dist-info", "loom-b", "2")],
        {"loom-b": None},
        {"loom-b": [_OTHERS, _OTHERS]},
    ),
    "two-folders-of-one-name": (
        ["loom-a"],
        [_AGREED, Copy("loom_a-2.dist-info", "loom-b", "2")],
        {"loom-a": None},
        {"loom-a": [_OTHERS, _OTHERS]},
    ),
    "one-of-two-contradicts-itself": (
        ["loom-b"],
        [_AGREED, Copy("loom_c-2.dist-info", "loom-b", "1.0")],
        {"loom-b": None},
        {"loom-b": [_OTHERS, _DIFFER]},
    ),
    "own-copy": (
        ["loom-a"],
        [_AGREED, Copy("loom_a-3.dist-info", "loom-a", "3", "later")],
        {"loom-a": "3"},
        {},
    ),
    "own-copy-by-metadata": (
        ["loom-b"],
        [_AGREED, Copy("loom_b-3.dist-info", "loom-b", "3", "later")],
        {"loom-b": "3"},
        {},
    ),
    "own-copy-without-a-version": (
        ["loom-a"],
        [_AGREED, Copy("loom_a-3.dist-info", "loom-a", None, "later")],
        {"loom-a": None},
        {},
    ),
    "pin": (["loom-b==7"], [_AGREED], {"loom-b": "7"}, {}),
    "placeholder-pin": (
        ["loom-b===UNKNOWN"],
        [_AGREED],
        {"loom-b": None},
        {"loom-b": [_PINNED]},
    ),
    "pinned-elsewhere": (
        ["loom-b==1.0", "loom-b"],
        [_AGREED],
        {"loom-b": None},
        {"loom-b": [_PINNED]},
    ),
    "own-name": (
        ["loom-b"],
        [Copy("demo-1.dist-info", "loom-b", "1")],
        {"loom-b": None},
        {"loom-b": [_BOTH]},
    ),
    "own-name-stated": (
        ["loom-a"],
        [_AGREED._replace(name="Demo")],
        {"loom-a": None},
        {"loom-a": [_BOTH]},
    ),
    "post-release": (
        ["loom-b"],
        [Copy("loom_a-1.0_1.dist-info", "loom-b", "1.0-1")],
        {"loom-b": "1.0-1"},
        {},
    ),
}


@pytest.mark.parametrize("case", _CASES)
def test_what_a_dependency_takes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """The version, if the folder and its metadata agree, and nothing else."""
    needs, copies, versions, problems = _CASES[case]
    graph = elements(tmp_path, monkeypatch, needs, *copies)
    assert versions_of(graph) == versions
    for name in versions:
        notes = notes_of(graph, name)
        wanted = problems.get(name, [])
        assert [note.rpartition("; ")[2] for note in notes] == wanted
    if not case.startswith("own-copy"):
        for one in packages_of(graph).values():
            assert "software_homePage" not in one
            assert "originatedBy" not in one
        licences = [
            one
            for one in graph
            if one.get("relationshipType") == "hasDeclaredLicense"
            and one["from"] in {p["spdxId"] for p in packages_of(graph).values()}
        ]
        assert not licences


def test_the_search_path_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two folders that agree, in either order of their directories: one
    version, in one spelling, and the same claims."""
    one, two = _AGREED, Copy("loom_c-1.dist-info", "loom-b", "1", "z")
    for run, copies in (("x", (one, two)), ("y", (two, one))):
        with monkeypatch.context() as patch:
            (tmp_path / run).mkdir()
            graph = elements(tmp_path / run, patch, ["loom-b"], *copies)
        assert versions_of(graph) == {"loom-b": "1"}
        claim = version_claim(graph, "loom-b")
        assert claim["source"] == "loom_c-1.dist-info/METADATA"
        assert claim["note"] == "directory named for loom_c 1, metadata states loom-b 1"
        assert sorted(tuple(sorted(one.items())) for one in claim["agrees"]) == [
            (("kind", "artifact-name"), ("source", _FOLDER)),
            (("kind", "artifact-name"), ("source", "loom_c-1.dist-info")),
            (("kind", "environment"), ("source", f"{_FOLDER}/METADATA")),
        ]


def test_one_folder_name_in_two_directories_is_one_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Each is said, by its path."""
    later = _AGREED._replace(site="later")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, ["loom-a"], _AGREED, later)
    assert version_claim(graph, "loom-a")["agrees"] == [
        {"kind": "artifact-name", "source": _FOLDER}
    ]
    assert len(_said(caplog)) == 2


def test_a_folder_of_a_longer_name_is_not_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Python finds both for ``loom``, the text before the first hyphen."""
    right = Copy("loom-kit-1.0.dist-info", "loom-kit", "1.0")
    other = Copy("loom-set-1.0.dist-info", "other", "1.0")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, ["loom"], right, other)
    assert versions_of(graph) == {"loom": None}
    assert not notes_of(graph, "loom") and not _said(caplog)


@pytest.mark.parametrize("name", ["loom-a", "loom-b"])
@pytest.mark.parametrize("entry", ["", "."])
def test_the_current_directory_on_the_search_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, entry: str
) -> None:
    """``""`` is what an interactive Python puts there."""
    install(tmp_path, _AGREED)
    monkeypatch.chdir(tmp_path / "site")
    monkeypatch.setattr(sys, "path", [entry, *sys.path])
    assert versions_of(elements(tmp_path, monkeypatch, [name])) == {name: "1.0"}


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs symlinks")
def test_a_directory_on_the_search_path_by_two_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "site").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "site", target_is_directory=True)
    monkeypatch.syspath_prepend(str(tmp_path / "link"))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(
            tmp_path, monkeypatch, ["loom-a"], _AGREED._replace(site="link")
        )
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    assert versions_of(graph) == {"loom-a": "1.0"}
    assert len(_said(caplog)) == 1


def test_long_text_is_cut_in_the_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    copy = _AGREED._replace(name="b" * 100_000, version="2")
    graph = elements(tmp_path, monkeypatch, ["loom-a"], copy)
    (note,) = notes_of(graph, "loom-a")
    assert "..." in note and len(note) < 1000


def test_the_claim_names_both_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    graph = elements(tmp_path, monkeypatch, ["loom-b"], _AGREED)
    claim = version_claim(graph, "loom-b")
    assert claim["source"] == f"{_FOLDER}/METADATA"
    assert claim["kind"] == "environment"
    assert claim["agrees"] == [{"kind": "artifact-name", "source": _FOLDER}]
    assert claim["note"] == "directory named for loom_a 1.0, metadata states loom-b 1.0"
    assert packages_of(graph)["loom-b"]["software_packageUrl"] == "pkg:pypi/loom-b@1.0"


@pytest.mark.parametrize(
    ("needs", "version", "ending"),
    [
        (["loom-a"], "1.0", "only the version is taken, for loom-a"),
        (["loom-b"], "2.0", "nothing is taken for loom-b"),
        (["loom-b==1.0"], "1.0", "nothing is taken for loom-b"),
        (["loom-b", "loom-a"], "1.0", "nothing is taken for loom-a and loom-b"),
        (["Loom_B>=0", "loom-b<9"], "1.0", "only the version is taken, for loom-b"),
        (["loom-b", "loom-b==7"], "1.0", "nothing is taken for loom-b"),
    ],
    ids=["used", "differ", "pinned", "both", "twice", "once-pinned"],
)
def test_each_folder_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    needs: list[str],
    version: str,
    ending: str,
) -> None:
    copy = _AGREED._replace(version=version)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        elements(tmp_path, monkeypatch, needs, copy)
    assert _said(caplog) == [
        f"DIR={tmp_path / 'site' / _FOLDER}: named for loom_a 1.0, its "
        f"metadata states loom-b {version}; {ending}"
    ]


def test_a_right_copy_found_first_or_by_metadata_is_not_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Nothing is passed over on the way to it."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        elements(
            tmp_path,
            monkeypatch,
            ["loom-a", "loom-b"],
            Copy("loom_a-3.dist-info", "loom-a", "3", "first"),
            Copy("loom_b-3.dist-info", "loom-b", "3", "first"),
            _AGREED,
        )
    assert not _said(caplog)


def test_a_range_the_version_does_not_meet_is_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """As of any installed version, and the record has the claim of the folder."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, ["loom-b>=2"], _AGREED)
    assert "dependency-pin-conflict" in {code for code, _ in coded(caplog)}
    (record,) = [r for r in records_of(graph, "loom-b") if r["kind"] == "conflict"]
    selected, passed = record["candidate"]
    assert (selected["value"], selected["source"]) == ("1.0", f"{_FOLDER}/METADATA")
    assert (passed["value"], passed["status"]) == (">=2", "passed-over")


def test_a_pin_that_meets_the_range_is_taken_and_not_the_folders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, ["loom-b>=2", "loom-b==2.0"], _AGREED)
    assert versions_of(graph) == {"loom-b": "2.0"}
    assert [line.rpartition("; ")[2] for line in _said(caplog)] == [
        "nothing is taken for loom-b"
    ]


def test_a_name_only_the_lock_holds_counts_as_needed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The one folder may be that package; it is said once for both lists."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(
            tmp_path, monkeypatch, ["loom-a"], _AGREED, pins="Loom_B==1.0\n"
        )
    assert versions_of(graph) == {"loom-a": None, "loom-b": "1.0"}
    assert [note.rpartition("; ")[2] for note in notes_of(graph, "loom-a")] == [_BOTH]
    assert len(_said(caplog)) == 1


def test_a_name_the_lock_pins_twice_counts_as_needed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Though it is in no list of packages."""
    entry = '[[packages]]\nname = "loom-b"\nversion = "%s"\n'
    lock = 'lock-version = "1.0"\ncreated-by = "t"\n' + entry % "1.0" + entry % "2.0"
    graph = elements(tmp_path, monkeypatch, ["loom-a"], _AGREED, lock=lock)
    assert versions_of(graph) == {"loom-a": None}
    assert [note.rpartition("; ")[2] for note in notes_of(graph, "loom-a")] == [_BOTH]


@pytest.mark.parametrize("listed", ["locked", "several"])
def test_a_folder_is_of_neither_of_two_lists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, listed: str
) -> None:
    """A locked name with no version, and a package given at several versions by
    a caller."""
    install(tmp_path, _AGREED)
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    metadata = ProjectMetadata(name="demo", version="1", dependencies=["loom-a"])
    several = SeveralVersions("loom-b", ("1", "2"))
    locked = ["loom-b"] if listed == "locked" else []
    found = project_dependencies(metadata, locked, {}, () if locked else [several])
    groups = [*found.direct.groups, *found.transitive.groups]
    assert [group.version for group in groups] == ["unknown"] * (1 + len(locked))


@pytest.mark.parametrize("content", [None, b""], ids=["absent", "empty"])
def test_what_an_uninstall_left_is_no_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, content: bytes | None
) -> None:
    left = tmp_path / "site" / "loom_b-3.dist-info"
    left.mkdir(parents=True)
    if content is not None:
        (left / "METADATA").write_bytes(content)
    graph = elements(tmp_path, monkeypatch, ["loom-b"], _AGREED)
    assert versions_of(graph) == {"loom-b": "1.0"}


def test_a_copy_that_is_refused_stands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What it holds is not known. A folder is refused as a file everywhere."""
    (tmp_path / "site" / "loom_b-3.dist-info" / "METADATA").mkdir(parents=True)
    graph = elements(tmp_path, monkeypatch, ["loom-b"], _AGREED)
    assert versions_of(graph) == {"loom-b": None}


def test_a_folder_in_an_archive_gives_no_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """One on the search path as a ZIP file: found by the folder's name, said."""
    archive = tmp_path / "site.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr(f"{_FOLDER}/METADATA", "Name: loom-b\nVersion: 1.0\n")
    monkeypatch.syspath_prepend(str(archive))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, ["loom-a"])
    assert versions_of(graph) == {"loom-a": None}
    (note,) = notes_of(graph, "loom-a")
    assert note == (
        "directory named for loom-a, metadata states loom-b; it is in no directory, "
        "so no version of it is read"
    )
    assert [line.partition(": ")[2] for line in _said(caplog)] == [
        "named for loom-a, its metadata states loom-b; nothing is taken for loom-a"
    ]


def test_two_folders_are_said_by_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Whatever the order of the dependencies; one in an archive passed over
    for an own copy is said too."""
    archive = tmp_path / "zip.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("loom_z-1.0.dist-info/METADATA", "Name: other\nVersion: 1.0\n")
    own = Copy("loom_z-3.dist-info", "loom-z", "3")
    second = Copy("loom_c-1.dist-info", "loom-d", "1")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        for copy in (own, second, _AGREED):
            install(tmp_path, copy)
        monkeypatch.syspath_prepend(str(tmp_path / "site"))
        monkeypatch.syspath_prepend(str(archive))
        graph = elements(tmp_path, monkeypatch, ["loom-z", "loom-d", "loom-a"])
    assert versions_of(graph) == {"loom-z": "3", "loom-d": "1", "loom-a": "1.0"}
    assert [line.partition(": named")[0] for line in _said(caplog)] == [
        f"DIR={tmp_path / 'site' / _FOLDER}",
        f"DIR={tmp_path / 'site' / second.folder}",
        f"DIR={archive}/loom_z-1.0.dist-info",
    ]


def test_odd_text_is_escaped_and_said_on_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    copy = _AGREED._replace(name="b\x1b[31m | Kind: x", version="1.0 | y")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, ["loom-a"], copy)
    (line,) = _said(caplog)
    assert "\x1b" not in line and "\n" not in line
    comment = packages_of(graph)["loom-a"]["comment"]
    assert "\x1b" not in comment and "| Kind: x" not in comment
