# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The versions a lock holds for something else than the project's own pins, and
a placeholder pin, against the installed version.

See also: tests/assemble/test_dep_locked_several.py, tests/_forked_locks.py.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.assemble.spdx3._dep_groups import _names_given, project_dependencies
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from tests._code_records import coded
from tests._forked_locks import (
    ENTRY,
    LOCKS,
    UV_SOURCE,
    conflicts,
    locked_graph,
    main_records,
    packages,
    pylock,
)

pytestmark = pytest.mark.platform

_CODE = "dependency-pin-conflict/not-locked"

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
    "uv-unreferenced": ("uv", UV_SOURCE),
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
    file, text = LOCKS[kind]("1.0", "2.0")
    table = "packages" if kind == "pylock" else "package"
    text += ENTRY.format(table=table, name="Loom_A", version="3.0", more=more)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = locked_graph(tmp_path, monkeypatch, (file, text), installed)
    (package,) = packages(graph)
    lines = [line for code, line in coded(caplog) if code == _CODE]
    if installed == "3.0":
        assert package["software_packageVersion"] == "3.0"
        assert not lines and not conflicts(graph)
    else:
        assert "software_packageVersion" not in package
        assert len(lines) == 1 and "'1.0', '2.0', '3.0'; not used" in lines[0]
        (record,) = conflicts(graph)
        values = [one["value"] for one in record["candidate"]]
        assert values == ["1.0", "2.0", "3.0", "4.0"]
    (main,) = main_records(graph)
    assert [one["value"] for one in main["candidate"]] == ["1.0", "2.0"]


@pytest.mark.parametrize("installed", ["2.0", "3.0"])
@pytest.mark.parametrize("case", _OTHER_ENTRIES)
def test_versions_the_lock_pins_none_of_count(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    case: str,
    installed: str,
) -> None:
    """All of another group, or from Git: the same in each format. The main
    package has no record of them, as the project is pinned to none."""
    kind, more = _OTHER_ENTRIES[case]
    file, text = LOCKS[kind]()
    table = "packages" if kind == "pylock" else "package"
    for version in ("1.0", "2.0"):
        text += ENTRY.format(table=table, name="loom-a", version=version, more=more)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = locked_graph(tmp_path, monkeypatch, (file, text), installed)
    (package,) = packages(graph)
    kept = installed == "2.0"
    assert package.get("software_packageVersion") == (installed if kept else None)
    lines = [line for code, line in coded(caplog) if code == _CODE]
    assert len(lines) == len(conflicts(graph)) == (not kept)
    assert kept or "holds, '1.0', '2.0'; not used" in lines[0]
    assert not main_records(graph)


@pytest.mark.parametrize("case", _OTHER_ENTRIES)
def test_one_release_in_two_spellings_is_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """So the lock does not hold several, and the installed version stands."""
    kind, more = _OTHER_ENTRIES[case]
    file, text = LOCKS[kind]()
    table = "packages" if kind == "pylock" else "package"
    for version in ("1.0", "1.0.0"):
        text += ENTRY.format(table=table, name="loom-a", version=version, more=more)
    graph = locked_graph(tmp_path, monkeypatch, (file, text), "9")
    assert packages(graph)[0]["software_packageVersion"] == "9"
    assert not conflicts(graph)


@pytest.mark.parametrize("case", _OTHER_ENTRIES)
def test_a_pinned_package_is_not_noted_for_its_other_versions(
    tmp_path: Path, case: str
) -> None:
    """Nor when the pin spells the name in another way."""
    kind, more = _OTHER_ENTRIES[case]
    file, text = LOCKS[kind]("1.0")
    text = text.replace('"loom-a"', '"Loom_A"')
    table = "packages" if kind == "pylock" else "package"
    for version in ("2.0", "2.5"):
        text += ENTRY.format(table=table, name="loom-a", version=version, more=more)
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\ndependencies = ["loom-a"]\n',
        encoding="utf-8",
    )
    (tmp_path / file).write_text(text, encoding="utf-8")
    metadata = read_project(tmp_path)[0]
    assert metadata.locked_dependencies_origin is not None
    assert metadata.locked_dependencies == ["Loom_A==1.0"]
    assert not metadata.locked_dependencies_origin.several_versions


@pytest.mark.parametrize("version", ["1.0", "garbage x", None])
def test_one_uv_version_that_is_no_pin_counts_with_the_others(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    version: str | None,
) -> None:
    """The project refers to one entry, from Git, malformed or with no version;
    the lock has others for something else."""
    source = 'source = { git = "https://example.com/a" }\n'
    more = source if version == "1.0" else UV_SOURCE
    dep = (
        '{ name = "loom-a" }'
        if version is None
        else (f'{{ name = "loom-a", version = "{version}", {more.strip()} }}')
    )
    text = ENTRY.format(table="package", name="loom-a", version=version, more=more)
    if version is None:
        text = text.replace('version = "None"\n', "")
    for other in ("2.0", "2.5"):
        text += ENTRY.format(
            table="package", name="loom-a", version=other, more=UV_SOURCE
        )
    text += '[[package]]\nname = "demo"\nversion = "1"\nsource = { editable = "." }\n'
    lock = "uv.lock", f"version = 1\n{text}dependencies = [{dep}]\n"
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = locked_graph(tmp_path, monkeypatch, lock, "3.0")
    assert "software_packageVersion" not in packages(graph)[0]
    assert _CODE in dict(coded(caplog))


def test_versions_that_are_no_pin_name_no_package_and_claim_nothing() -> None:
    others = SeveralVersions("loom-a", (), ("1", "2"))
    pinned = SeveralVersions("loom-c", ("1", "2"))
    metadata = ProjectMetadata(name="demo", version="1", dependencies=["loom-b"])
    assert list(_names_given(metadata, [], [others, pinned])) == [
        "demo",
        "loom-b",
        "loom-c",
    ]
    assert not project_dependencies(metadata, [], {}, [others]).locked_provenance
    assert project_dependencies(metadata, [], {}, [pinned]).locked_provenance


@pytest.mark.parametrize("version", ["", "garbage x", " 9.0", "UNKNOWN"])
@pytest.mark.parametrize("lock", ["pdm", "pylock", "poetry"])
def test_a_version_the_reader_skips_is_not_said_as_locked(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    lock: str,
    version: str,
) -> None:
    """uv's reader skips none of the several versions the project refers to."""
    file, text = LOCKS[lock]("1.0", "2.0", version)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        locked_graph(tmp_path, monkeypatch, (file, text), "3.0")
    (line,) = [line for code, line in coded(caplog) if code == _CODE]
    assert "holds, '1.0', '2.0'; not used" in line


def test_a_placeholder_pin_beside_a_locked_installed_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The package has no version, as the pin says, and what else is known of the
    installed copy, a locked one, stays; nor is one that is not installed said."""
    lock, needs = pylock("1.0", "2.0"), ("loom-a===UNKNOWN",)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = locked_graph(tmp_path, monkeypatch, lock, "2.0", needs)
        (tmp_path / "other").mkdir()
        other = locked_graph(
            tmp_path / "other", monkeypatch, lock, None, ("loom-c===UNKNOWN",)
        )
    (package,) = packages(graph)
    assert "software_packageVersion" not in package
    assert package["description"] == "One"
    assert not conflicts(graph) and not packages(other)
    assert _CODE not in dict(coded(caplog))


@pytest.mark.parametrize(("folder", "version"), [("2.0", "2.0"), ("3.0", None)])
def test_a_placeholder_pin_does_not_pin_a_folder_of_two_names(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    folder: str,
    version: str | None,
) -> None:
    needs = ("loom-a>=1", "loom-a===UNKNOWN")
    lock = pylock("1.0", "2.0")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = locked_graph(
            tmp_path, monkeypatch, lock, folder, needs, folder="loom_b"
        )
    versions = {one.get("software_packageVersion") for one in packages(graph)}
    assert version in versions
    assert (_CODE in dict(coded(caplog))) == (version is None)
