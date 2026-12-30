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

import json
import logging
import zipfile
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from pitloom import generate_project_sbom
from tests._code_records import coded

pytestmark = pytest.mark.platform

_CODE = "installed-metadata-unusable/name"
_FOLDER = "loom_a-1.0.dist-info"


class _Copy(NamedTuple):
    """An installed folder: its name, what its metadata states, and the
    directory it is in."""

    folder: str
    name: str
    version: str | None
    site: str = "site"


def _install(tmp_path: Path, copy: _Copy) -> None:
    info = tmp_path / copy.site / copy.folder
    info.mkdir(parents=True)
    text = f"Metadata-Version: 2.1\nName: {copy.name}\n"
    text += "" if copy.version is None else f"Version: {copy.version}\n"
    text += "License-Expression: MIT\nAuthor: Ann\nHome-page: https://example.com/x\n"
    file = "PKG-INFO" if copy.folder.endswith(".egg-info") else "METADATA"
    (info / file).write_bytes(text.encode())


def _elements(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    needs: list[str],
    *copies: _Copy,
    pins: str = "",
) -> list[dict[str, Any]]:
    """The SBOM of a project that *needs* these, with *copies* installed, each
    directory on the search path in its first order."""
    for copy in copies:
        _install(tmp_path, copy)
    for site in reversed(list(dict.fromkeys(copy.site for copy in copies))):
        monkeypatch.syspath_prepend(str(tmp_path / site))
    project = tmp_path / "p"
    project.mkdir()
    (project / "demo.py").write_text("", encoding="utf-8")
    (project / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n[project]\nname = "demo"\n'
        f'version = "1"\ndependencies = {json.dumps(needs)}\n',
        encoding="utf-8",
    )
    if pins:
        (project / "requirements.txt").write_text(pins, encoding="utf-8")
    graph: list[dict[str, Any]] = json.loads(
        generate_project_sbom(project, offline=True)
    )["@graph"]
    return graph


def _packages(graph: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        one["name"]: one
        for one in graph
        if one["type"] == "software_Package" and one["name"] != "demo"
    }


def _versions(graph: list[dict[str, Any]]) -> dict[str, str | None]:
    return {
        name: one.get("software_packageVersion")
        for name, one in _packages(graph).items()
    }


def _records(graph: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    subject = _packages(graph)[name]["spdxId"]
    return [
        json.loads(one["statement"])
        for one in graph
        if one["type"] == "Annotation" and one["subject"] == subject
    ]


def _notes(graph: list[dict[str, Any]], name: str) -> list[str]:
    """The note of each source outcome of *name*."""
    found = [
        one
        for record in _records(graph, name)
        for one in record.get("source_outcome", ())
    ]
    assert all("| Outcome: failed | Reason: source-malformed |" in one for one in found)
    return [one.partition(" | Note: ")[2] for one in found]


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [text for code, text in coded(caplog) if code == _CODE]


_AGREED = _Copy(_FOLDER, "loom-b", "1.0")
_DIFFER = "the two versions differ"
_MISSING = "a version is missing or is not a version"
_BOTH = "the project needs both"
_OTHERS = "other such directories give no version or another"

#: What is needed, what is installed, the versions the SBOM has, and for each
#: package without one why.
_CASES: dict[
    str, tuple[list[str], list[_Copy], dict[str, str | None], dict[str, list[str]]]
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
        [_AGREED._replace(version="1.0.0"), _Copy("loom_c-1.dist-info", "loom-b", "1")],
        {"loom-b": "1"},
        {},
    ),
    "two-folders-disagree": (
        ["loom-b"],
        [_AGREED, _Copy("loom_c-2.dist-info", "loom-b", "2")],
        {"loom-b": None},
        {"loom-b": [_OTHERS, _OTHERS]},
    ),
    "two-folders-of-one-name": (
        ["loom-a"],
        [_AGREED, _Copy("loom_a-2.dist-info", "loom-b", "2")],
        {"loom-a": None},
        {"loom-a": [_OTHERS, _OTHERS]},
    ),
    "one-of-two-contradicts-itself": (
        ["loom-b"],
        [_AGREED, _Copy("loom_c-2.dist-info", "loom-b", "1.0")],
        {"loom-b": None},
        {"loom-b": [_OTHERS, _DIFFER]},
    ),
    "own-copy": (
        ["loom-a"],
        [_AGREED, _Copy("loom_a-3.dist-info", "loom-a", "3", "later")],
        {"loom-a": "3"},
        {},
    ),
    "own-copy-by-metadata": (
        ["loom-b"],
        [_AGREED, _Copy("loom_b-3.dist-info", "loom-b", "3", "later")],
        {"loom-b": "3"},
        {},
    ),
    "own-copy-without-a-version": (
        ["loom-a"],
        [_AGREED, _Copy("loom_a-3.dist-info", "loom-a", None, "later")],
        {"loom-a": None},
        {},
    ),
    "pin": (["loom-b==7"], [_AGREED], {"loom-b": "7"}, {}),
}


@pytest.mark.parametrize("case", _CASES)
def test_what_a_dependency_takes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """The version, if the folder and its metadata agree, and nothing else."""
    needs, copies, versions, problems = _CASES[case]
    graph = _elements(tmp_path, monkeypatch, needs, *copies)
    assert _versions(graph) == versions
    for name in versions:
        notes = _notes(graph, name)
        wanted = problems.get(name, [])
        assert [note.rpartition("; ")[2] for note in notes] == wanted
    if not case.startswith("own-copy"):
        for one in _packages(graph).values():
            assert "software_homePage" not in one
            assert "originatedBy" not in one
        licences = [
            one
            for one in graph
            if one.get("relationshipType") == "hasDeclaredLicense"
            and one["from"] in {p["spdxId"] for p in _packages(graph).values()}
        ]
        assert not licences


def test_the_search_path_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two folders that agree, in either order of their directories: one
    version, in one spelling, and the same claims."""
    one, two = _AGREED, _Copy("loom_c-1.dist-info", "loom-b", "1", "z")
    found = []
    for run, copies in (("x", (one, two)), ("y", (two, one))):
        with monkeypatch.context() as patch:
            (tmp_path / run).mkdir()
            graph = _elements(tmp_path / run, patch, ["loom-b"], *copies)
        fields = [
            r["field"]["version"] for r in _records(graph, "loom-b") if "field" in r
        ]
        found.append((_versions(graph), fields))
    assert found[0] == found[1]
    assert found[0][0] == {"loom-b": "1"}


def test_the_claim_names_both_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    graph = _elements(tmp_path, monkeypatch, ["loom-b"], _AGREED)
    (fields,) = [r["field"] for r in _records(graph, "loom-b") if "field" in r]
    claim = fields["version"]
    claim = claim[0] if isinstance(claim, list) else claim
    assert claim["source"] == f"{_FOLDER}/METADATA"
    assert claim["kind"] == "environment"
    assert claim["agrees"] == [{"kind": "artifact-name", "source": _FOLDER}]
    assert claim["note"] == "directory named for loom_a 1.0, metadata states loom-b 1.0"
    assert _packages(graph)["loom-b"]["software_packageUrl"] == "pkg:pypi/loom-b@1.0"


@pytest.mark.parametrize(
    ("needs", "version", "ending"),
    [
        (["loom-a"], "1.0", "only the version is taken, for loom-a"),
        (["loom-b"], "2.0", "nothing is taken for loom-b"),
        (["loom-b==1.0"], "1.0", "nothing is taken for loom-b"),
        (["loom-b", "loom-a"], "1.0", "nothing is taken for loom-a and loom-b"),
        (["loom-b>=0", "loom-b<9"], "1.0", "only the version is taken, for loom-b"),
    ],
    ids=["used", "differ", "pinned", "both", "twice"],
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
        _elements(tmp_path, monkeypatch, needs, copy)
    assert _said(caplog) == [
        f"DIR={tmp_path / 'site' / _FOLDER}: named for loom_a 1.0, its "
        f"metadata states loom-b {version}; {ending}"
    ]


def test_a_right_copy_found_first_or_by_metadata_is_not_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Nothing is passed over on the way to it."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        _elements(
            tmp_path,
            monkeypatch,
            ["loom-a", "loom-b"],
            _Copy("loom_a-3.dist-info", "loom-a", "3", "first"),
            _Copy("loom_b-3.dist-info", "loom-b", "3", "first"),
            _AGREED,
        )
    assert not _said(caplog)


def test_a_range_the_version_does_not_meet_is_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """As of any installed version, and the record has the claim of the folder."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _elements(tmp_path, monkeypatch, ["loom-b>=2"], _AGREED)
    assert "dependency-pin-conflict" in {code for code, _ in coded(caplog)}
    (record,) = [r for r in _records(graph, "loom-b") if r["kind"] == "conflict"]
    selected, passed = record["candidate"]
    assert (selected["value"], selected["source"]) == ("1.0", f"{_FOLDER}/METADATA")
    assert (passed["value"], passed["status"]) == (">=2", "passed-over")


def test_a_pin_that_meets_the_range_is_taken_and_not_the_folders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _elements(tmp_path, monkeypatch, ["loom-b>=2", "loom-b==2.0"], _AGREED)
    assert _versions(graph) == {"loom-b": "2.0"}
    assert [line.rpartition("; ")[2] for line in _said(caplog)] == [
        "nothing is taken for loom-b"
    ]


def test_a_name_only_the_lock_holds_counts_as_needed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The one folder may be that package; it is said once for both lists."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _elements(
            tmp_path, monkeypatch, ["loom-a"], _AGREED, pins="loom-b==1.0\n"
        )
    assert _versions(graph) == {"loom-a": None, "loom-b": "1.0"}
    assert [note.rpartition("; ")[2] for note in _notes(graph, "loom-a")] == [_BOTH]
    assert len(_said(caplog)) == 1


@pytest.mark.parametrize("content", [None, b""], ids=["absent", "empty"])
def test_what_an_uninstall_left_is_no_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, content: bytes | None
) -> None:
    left = tmp_path / "site" / "loom_b-3.dist-info"
    left.mkdir(parents=True)
    if content is not None:
        (left / "METADATA").write_bytes(content)
    graph = _elements(tmp_path, monkeypatch, ["loom-b"], _AGREED)
    assert _versions(graph) == {"loom-b": "1.0"}


def test_a_copy_that_is_refused_stands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What it holds is not known. A folder is refused as a file everywhere."""
    (tmp_path / "site" / "loom_b-3.dist-info" / "METADATA").mkdir(parents=True)
    graph = _elements(tmp_path, monkeypatch, ["loom-b"], _AGREED)
    assert _versions(graph) == {"loom-b": None}


def test_a_folder_in_an_archive_gives_no_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """One on the search path as a ZIP file: found by the folder's name, said."""
    archive = tmp_path / "site.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr(f"{_FOLDER}/METADATA", "Name: loom-b\nVersion: 1.0\n")
    monkeypatch.syspath_prepend(str(archive))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _elements(tmp_path, monkeypatch, ["loom-a"])
    assert _versions(graph) == {"loom-a": None}
    (note,) = _notes(graph, "loom-a")
    assert note == (
        "directory named for loom-a, metadata states loom-b; it is in no directory, "
        "so no version of it is read"
    )
    assert [line.partition(": ")[2] for line in _said(caplog)] == [
        "named for loom-a, its metadata states loom-b; nothing is taken for loom-a"
    ]


def test_odd_text_is_escaped_and_said_on_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    copy = _AGREED._replace(name="b\x1b[31m | Kind: x", version="1.0 | y")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _elements(tmp_path, monkeypatch, ["loom-a"], copy)
    (line,) = _said(caplog)
    assert "\x1b" not in line and "\n" not in line
    comment = _packages(graph)["loom-a"]["comment"]
    assert "\x1b" not in comment and "| Kind: x" not in comment
