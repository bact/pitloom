# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency its lock holds at several versions: the installed version stands
only when it is one of them.

See also: tests/assemble/test_locked_conflicts_document.py (the lock's own
record), tests/extract/lock/test_several_versions.py (the lock readers).
"""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom import generate_project_sbom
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

pytestmark = pytest.mark.platform

_CODE = "dependency-pin-conflict/not-locked"
_INSTALLED = "installed metadata"

_ENTRY = '[[{table}]]\nname = "{name}"\nversion = "{version}"\n{more}\n'
_UV_SOURCE = 'source = { registry = "https://pypi.org/simple" }\n'
_UV_DEP = (
    '{{ name = "loom-a", version = "{0}", source = {{ registry = '
    '"https://pypi.org/simple" }}, marker = "python_full_version {1} \'3.8\'" }}'
)


def _pylock(*versions: str) -> tuple[str, str]:
    return "pylock.toml", 'lock-version = "1.0"\ncreated-by = "t"\n' + "".join(
        _ENTRY.format(table="packages", name="loom-a", version=one, more="")
        for one in versions
    )


def _poetry(*versions: str) -> tuple[str, str]:
    more = 'optional = false\npython-versions = "*"\ngroups = ["main"]\nfiles = []\n'
    return "poetry.lock", "".join(
        _ENTRY.format(table="package", name="loom-a", version=one, more=more)
        for one in versions
    ) + (
        '[metadata]\nlock-version = "2.1"\npython-versions = "*"\ncontent-hash = "0"\n'
    )


def _uv(*versions: str) -> tuple[str, str]:
    """The first for Python before 3.8, so not here; the last for the others."""
    deps = [
        _UV_DEP.format(one, "<" if place == 0 else ">=")
        for place, one in enumerate(versions)
    ]
    return (
        "uv.lock",
        'version = 1\nrequires-python = ">=3.7"\n'
        + "".join(
            _ENTRY.format(table="package", name="loom-a", version=one, more=_UV_SOURCE)
            for one in versions
        )
        + '[[package]]\nname = "demo"\nversion = "1"\nsource = { editable = "." }\n'
        + f"dependencies = [{', '.join(deps)}]\n",
    )


def _pdm(*versions: str) -> tuple[str, str]:
    more = 'groups = ["default"]\n'
    return "pdm.lock", '[metadata]\ngroups = ["default"]\nlock_version = "4.5.0"\n' + (
        "".join(
            _ENTRY.format(table="package", name="loom-a", version=one, more=more)
            for one in versions
        )
    )


_LOCKS = {"pdm": _pdm, "pylock": _pylock, "poetry": _poetry, "uv": _uv}


def _install(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    installed: str,
    folder: str = "loom_a",
) -> None:
    info = tmp_path / "site" / f"{folder}-{installed}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_bytes(
        f"Metadata-Version: 2.1\nName: loom-a\nVersion: {installed}\nAuthor: Ann\n"
        "License-Expression: MIT\nHome-page: https://example.com/x\n"
        "Summary: One\n".encode()
    )
    monkeypatch.syspath_prepend(str(tmp_path / "site"))


def _graph(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    lock: tuple[str, str],
    installed: str | None,
    needs: tuple[str, ...] = ("loom-a",),
    *,
    folder: str = "loom_a",
) -> list[dict[str, Any]]:
    if installed is not None:
        _install(tmp_path, monkeypatch, installed, folder)
    project = tmp_path / "p"
    project.mkdir()
    (project / "demo.py").write_text("", encoding="utf-8")
    (project / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n[project]\nname = "demo"\n'
        f'version = "1"\ndependencies = {json.dumps(needs)}\n',
        encoding="utf-8",
    )
    (project / lock[0]).write_text(lock[1], encoding="utf-8")
    graph: list[dict[str, Any]] = json.loads(
        generate_project_sbom(project, offline=True)
    )["@graph"]
    return graph


def _packages(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        one
        for one in graph
        if one["type"] == "software_Package" and one["name"] == "loom-a"
    ]


def _conflicts(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The conflict records of the version of the dependency."""
    subjects = {one["spdxId"] for one in _packages(graph)}
    found = [
        json.loads(one["statement"])
        for one in graph
        if one["type"] == "Annotation" and one["subject"] in subjects
    ]
    return [one for one in found if one["kind"] == "conflict"]


@pytest.mark.parametrize("lock", _LOCKS)
def test_an_installed_version_that_is_not_locked_is_not_taken(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    lock: str,
) -> None:
    """Nor is anything else of that copy; the record has the three versions."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _graph(tmp_path, monkeypatch, _LOCKS[lock]("1.0", "2.0"), "3.0")
    (package,) = _packages(graph)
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
    (record,) = _conflicts(graph)
    file = _LOCKS[lock]("1")[0]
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
        graph = _graph(tmp_path, monkeypatch, _uv("1.0", "2.0"), installed)
    (package,) = _packages(graph)
    assert package.get("software_packageVersion") == version
    assert ("description" in package) is (version is not None)
    refused = version is None and installed is not None
    assert len(_conflicts(graph)) == refused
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
        (("loom-a===UNKNOWN", "loom-a>=1"), [None], 1),
        (("loom-a===UNKNOWN", "loom-a"), [None], 1),
        (("loom-a==5.0", "loom-a @ https://example.com/a.zip"), ["5.0", None], 1),
        (("loom-a>=1", "Loom_A<9"), [None], 1),
        (("loom-a>=4",), [None], 1),
    ],
    ids=(
        "pin joined two-pins not-met pin-elsewhere pinned-elsewhere placeholder "
        "bare-placeholder url two-strings range"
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
        graph = _graph(tmp_path, monkeypatch, _pylock("1.0", "2.0"), "3.0", needs)
    found = [one.get("software_packageVersion") for one in _packages(graph)]
    assert found == versions
    codes = [code for code, _ in coded(caplog)]
    assert codes.count(_CODE) == lines == len(_conflicts(graph))
    assert not lines or not any("description" in one for one in _packages(graph))
    assert "dependency-pin-conflict" not in codes


def test_one_locked_version_is_the_locks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Two spellings of one release are no several versions."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _graph(tmp_path, monkeypatch, _pylock("1.0", "1.0.0"), "3.0")
    (package,) = _packages(graph)
    assert package["software_packageVersion"] in ("1.0", "1.0.0")
    assert not coded(caplog)


def test_a_folder_of_two_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Its version is held to the lock's too, and its claim names it."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _graph(
            tmp_path, monkeypatch, _pylock("1.0", "2.0"), "3.0", folder="loom_b"
        )
    assert "software_packageVersion" not in _packages(graph)[0]
    (record,) = _conflicts(graph)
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
    _install(tmp_path, monkeypatch, "3.0")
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
    _install(tmp_path, monkeypatch, "3.0")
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
    _install(tmp_path, monkeypatch, "3.0")
    several = [SeveralVersions("loom-a", ("1.0", "2.0"))]
    for needs, versions in (
        (["Loom_A"], ["unknown"]),
        (["Loom_A==5.0", "loom-a"], ["5.0"]),
    ):
        groups = group_dependencies(needs, "demo", several=several).groups
        assert [group.version for group in groups] == versions


_COMMIT = "0" * 40
#: An entry of the lock that pins nothing for the project: another group's, or of
#: a source that has no release on PyPI.
_OTHER_ENTRIES = {
    "pdm-group": ("pdm", 'groups = ["dev"]\n'),
    "pdm-git": (
        "pdm",
        'groups = ["default"]\ngit = "https://example.com/a"\n'
        f'revision = "{_COMMIT}"\n',
    ),
    "poetry-group": (
        "poetry",
        'optional = false\npython-versions = "*"\ngroups = ["dev"]\nfiles = []\n',
    ),
    "poetry-git": (
        "poetry",
        'optional = false\npython-versions = "*"\ngroups = ["main"]\nfiles = []\n'
        '[package.source]\ntype = "git"\nurl = "https://example.com/a"\n'
        f'reference = "main"\nresolved_reference = "{_COMMIT}"\n',
    ),
    "pylock-git": (
        "pylock",
        '[packages.vcs]\ntype = "git"\nurl = "https://example.com/a"\n'
        f'commit-id = "{_COMMIT}"\n',
    ),
    "uv-unreferenced": ("uv", _UV_SOURCE),
}


@pytest.mark.parametrize("installed", ["3.0", "4.0"])
@pytest.mark.parametrize("case", _OTHER_ENTRIES)
def test_every_version_the_lock_holds_counts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    case: str,
    installed: str,
) -> None:
    """The installed version is a locked one whatever it is locked for; one that
    is not is said beside them all. The main package's record keeps the pins."""
    kind, more = _OTHER_ENTRIES[case]
    file, text = _LOCKS[kind]("1.0", "2.0")
    table = "packages" if kind == "pylock" else "package"
    text += _ENTRY.format(table=table, name="Loom_A", version="3.0", more=more)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _graph(tmp_path, monkeypatch, (file, text), installed)
    (package,) = _packages(graph)
    lines = [line for code, line in coded(caplog) if code == _CODE]
    if installed == "3.0":
        assert package["software_packageVersion"] == "3.0"
        assert not lines and not _conflicts(graph)
    else:
        assert "software_packageVersion" not in package
        assert len(lines) == 1 and "'1.0', '2.0', '3.0'; not used" in lines[0]
        (record,) = _conflicts(graph)
        values = [one["value"] for one in record["candidate"]]
        assert values == ["1.0", "2.0", "3.0", "4.0"]
    (main,) = [
        json.loads(one["statement"])
        for one in graph
        if one["type"] == "Annotation"
        and "locked_dependency" in one["statement"]
        and json.loads(one["statement"])["kind"] == "conflict"
    ]
    assert [one["value"] for one in main["candidate"]] == ["1.0", "2.0"]


@pytest.mark.parametrize(("folder", "version"), [("2.0", "2.0"), ("3.0", None)])
def test_a_placeholder_pin_does_not_pin_a_folder_of_two_names(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    folder: str,
    version: str | None,
) -> None:
    needs = ("loom-a>=1", "loom-a===UNKNOWN")
    lock = _pylock("1.0", "2.0")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _graph(tmp_path, monkeypatch, lock, folder, needs, folder="loom_b")
    versions = {one.get("software_packageVersion") for one in _packages(graph)}
    assert version in versions
    assert (_CODE in dict(coded(caplog))) == (version is None)
