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
from pathlib import Path
from typing import Any

import pytest

from pitloom import generate_project_sbom
from tests._code_records import coded

pytestmark = pytest.mark.platform

_CODE = "dependency-pin-conflict/not-locked"
_INSTALLED = "installed metadata"

_ENTRY = '[[{table}]]\nname = "{name}"\nversion = "{version}"\n{more}\n'
_UV_FORK = 'source = {{ registry = "https://pypi.org/simple" }}\n'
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
            _ENTRY.format(
                table="package", name="loom-a", version=one, more=_UV_FORK.format()
            )
            for one in versions
        )
        + '[[package]]\nname = "demo"\nversion = "1"\nsource = { editable = "." }\n'
        + f"dependencies = [{', '.join(deps)}]\n",
    )


_LOCKS = {"pylock": _pylock, "poetry": _poetry, "uv": _uv}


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
        info = tmp_path / "site" / f"{folder}-{installed}.dist-info"
        info.mkdir(parents=True)
        (info / "METADATA").write_bytes(
            f"Metadata-Version: 2.1\nName: loom-a\nVersion: {installed}\nAuthor: Ann\n"
            "License-Expression: MIT\nHome-page: https://example.com/x\n"
            "Summary: One\n".encode()
        )
        monkeypatch.syspath_prepend(str(tmp_path / "site"))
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
        "'1.0', '2.0'; no version recorded, dropped the installed '3.0'"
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
        (("loom-a>=1", "Loom_A<9"), [None], 1),
        (("loom-a>=4",), [None], 1),
    ],
    ids=["pin", "two-strings", "range"],
)
def test_the_strings_of_one_package(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    needs: tuple[str, ...],
    versions: list[str | None],
    lines: int,
) -> None:
    """A pin stands; several strings are one package, said once; a range the
    dropped version does not meet is not said too."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _graph(tmp_path, monkeypatch, _pylock("1.0", "2.0"), "3.0", needs)
    found = [one.get("software_packageVersion") for one in _packages(graph)]
    assert found == versions
    codes = [code for code, _ in coded(caplog)]
    assert codes.count(_CODE) == lines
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
    lines = dict(coded(caplog))
    assert _CODE in lines
    assert lines["installed-metadata-unusable/name"].endswith(
        "nothing is taken for loom-a"
    )
