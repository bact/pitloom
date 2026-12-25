# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Packages ``pipdeptree`` passes over, and those that state no version."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.assemble import generate_env_sbom
from pitloom.core.wheel_dist_info import MAX_METADATA_HEADERS
from pitloom.extract import env_left_out
from pitloom.extract.env import read_environment
from pitloom.extract.env_left_out import packages_left_out, search_path

pytestmark = pytest.mark.platform

CODE = "installed-metadata-unusable/package"
GOOD = b"Metadata-Version: 2.1\nName: acme\nVersion: 1.0\n"


LATIN = GOOD + b"Summary: caf\xe9\n"
INFO = "acme-1.0.dist-info"


def _install(site: Path, folder: str, data: bytes | None, file: str = "") -> Path:
    egg = folder.endswith(".egg-info")
    path = site / folder / (file or ("PKG-INFO" if egg else "METADATA"))
    path.parent.mkdir(parents=True, exist_ok=True)
    if data is not None:
        path.write_bytes(data)
    return path


@pytest.fixture(name="site")
def _site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A directory of packages, on the path behind one that is not there and
    before itself again."""
    site = tmp_path / "site"
    site.mkdir()
    path = [str(tmp_path / "gone"), str(site), str(site / ".." / "site")]
    monkeypatch.setattr(env_left_out, "search_path", lambda _python: path)
    return site


def _left_out(*listed: str) -> list[tuple[str, str]]:
    """The source and note of each outcome, *listed* being the keys of
    ``pipdeptree``'s list."""
    tree = [{"package": {"key": key}} for key in listed]
    return [
        (str(one.source.label), str(one.note))
        for one in packages_left_out(tree, sys.executable)
    ]


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == CODE
    ]


@pytest.mark.parametrize(
    ("folder", "data", "problem", "reason"),
    [
        (INFO, GOOD, None, None),
        ("acme-1.0.egg-info", GOOD, None, None),
        (INFO, GOOD + b"\ncaf\xe9\n", None, None),
        ("~cme-1.0.dist-info", LATIN, None, None),
        (INFO, LATIN, "not UTF-8", "source-malformed"),
        ("acme-1.0.egg-info", b"\xff\xfe", "not UTF-8", "source-malformed"),
        (INFO, b"Version: 1.0\n", "names no package", "source-malformed"),
        (INFO, b"Name:  \n", "names no package", "source-malformed"),
        (INFO, b"Name: a\xef\xbf\xbd\n", "names no package", "source-malformed"),
        (INFO, b"", "names no package", "source-malformed"),
        (INFO, None, "no such file", "file-unreadable"),
    ],
    ids=(
        "good good-egg body leftover latin egg no-name blank replaced empty absent"
    ).split(),
)
def test_a_package_left_out_has_a_line_and_an_outcome(
    site: Path,
    caplog: pytest.LogCaptureFixture,
    folder: str,
    data: bytes | None,
    problem: str | None,
    reason: str | None,
) -> None:
    path = _install(site, folder, data)
    outcomes = packages_left_out([], sys.executable)
    if problem is None:
        assert not outcomes and not _said(caplog)
        return
    assert len(outcomes) == 1
    outcome = next(iter(outcomes))
    assert outcome.source.label == f"{folder}/{path.name}"
    assert outcome.source.kind == "environment"
    assert (outcome.outcome, outcome.reason) == ("failed", reason)
    assert outcome.note == problem
    (line,) = _said(caplog)
    assert path.name in line and folder in line and problem in line


@pytest.mark.parametrize("name", ["acme-1.0.egg-info", INFO])
def test_an_entry_that_is_a_file_names_itself(site: Path, name: str) -> None:
    (site / name).write_bytes(b"\xff")
    assert _left_out() == [(name, "not UTF-8")]


def test_a_file_the_system_refuses_is_said(site: Path) -> None:
    _install(site, INFO, GOOD)
    with patch.object(Path, "open", side_effect=PermissionError(13, "no")):
        outcomes = packages_left_out([], sys.executable)
    assert len(outcomes) == 1
    outcome = next(iter(outcomes))
    assert (outcome.reason, outcome.note) == ("file-unreadable", "could not be opened")


def test_headers_over_the_cap_are_said_when_the_package_is_not_listed(
    site: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The cap bounds what is read: the package is named all the same. A
    byte in the part read that does not decode is the cause; one after it is
    not seen. Its ``Name`` says whether another folder's is listed."""
    rest = b"X: y\n" * MAX_METADATA_HEADERS + b"Z: \xe9\n"
    _install(site, INFO, b"Name: Other\n" + rest)
    outcome = next(iter(packages_left_out([], sys.executable)))
    assert (outcome.outcome, outcome.reason) == ("failed", "over-reader-field-limit")
    cap = f"larger than the {MAX_METADATA_HEADERS}-header header-block cap"
    assert outcome.note == f"cause not known, {cap}"
    (line,) = _said(caplog)
    assert "cause not known, headers read up to the cap only" in line
    _install(site, INFO, b"Name: Other\nY: \xe9\n" + rest)
    outcome = next(iter(packages_left_out([], sys.executable)))
    assert (outcome.reason, outcome.note) == ("source-malformed", "not UTF-8")
    assert not _left_out("other")
    assert not _left_out("acme")


def test_a_byte_order_mark_is_no_problem(site: Path) -> None:
    _install(site, INFO, b"\xef\xbb\xbf" + GOOD)
    assert not _left_out()


@pytest.mark.parametrize(
    ("folder", "data", "key"),
    [
        ("Acme_Two-1.0.dist-info", b"\xff", "acme-two"),
        ("zope.interface-1.0.dist-info", b"\xff", "zope-interface"),
        ("foo-bar-1.0-py3.8.egg-info", b"\xff", "foo-bar"),
        ("foo-bar.egg-info", b"\xff", "foo-bar"),
        ("other-1.0.dist-info", LATIN, "Acme"),
    ],
    ids=["normalised", "dot", "hyphen", "no-version", "by-its-name"],
)
def test_a_package_listed_from_elsewhere_is_not_left_out(
    site: Path, folder: str, data: bytes, key: str
) -> None:
    """Its ``Name`` says which package it is, else its directory; the
    first word of a name is another package."""
    _install(site, folder, data)
    assert _left_out(key.split("-")[0] + "x")
    assert not _left_out(key)


def test_each_is_said_once_in_order(
    site: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A good and a listed package before a bad one end nothing, and a site
    that is on the path twice is read once."""
    first = tmp_path / "z-first"
    for name in ("d", "b"):
        _install(site, f"{name}-1.0.dist-info", b"\xff")
    _install(site, "a-1.0.dist-info", GOOD)
    _install(site, "c-1.0.dist-info", b"\xff")
    _install(first, "e-1.0.dist-info", b"\xff")
    path = [str(first), str(site), str(site)]
    monkeypatch.setattr(env_left_out, "search_path", lambda _python: path)
    listdir = os.listdir
    with patch(
        "pitloom.extract.env_left_out.os.listdir",
        lambda name: sorted(listdir(name), reverse=True),
    ):
        said = [label[0] for label, _ in _left_out("b")]
    assert said == ["e", "c", "d"]


def test_the_path_is_the_interpreters_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not that of the running process, and not the current directory:
    ``pipdeptree`` looks in neither."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "given"))
    monkeypatch.setattr(sys, "path", [str(tmp_path / "mine"), *sys.path])
    found = search_path(sys.executable)
    assert str(tmp_path / "given") in found
    assert str(tmp_path / "mine") not in found
    assert not {"", str(tmp_path)} & set(found)
    assert search_path(str(tmp_path / "no-python")) == []


def _env_graph(
    nodes: list[dict[str, Any]], stderr: bytes = b""
) -> list[dict[str, Any]]:
    result = subprocess.CompletedProcess(["x"], 0, json.dumps(nodes).encode(), stderr)
    with patch("pitloom.extract.env.subprocess.run", return_value=result):
        graph: list[dict[str, Any]] = json.loads(generate_env_sbom(offline=True))[
            "@graph"
        ]
    return graph


def test_the_root_package_records_what_is_left_out(
    site: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    _install(site, INFO, b"\xff")
    graph = _env_graph([])
    (root,) = [e for e in graph if e["type"] == "software_Package"]
    assert f"Source outcome/1: Source: {INFO}/METADATA" in root["comment"]
    assert len(_said(caplog)) == 1
    assert site.name not in root["comment"]


@pytest.mark.parametrize("name", ["", "a\ufffd"], ids=["blank", "replaced"])
def test_a_name_that_is_none_is_left_out_and_said(
    site: Path, caplog: pytest.LogCaptureFixture, name: str
) -> None:
    """pipdeptree lists it, a blank one with an empty key, which used to end
    the run."""
    _install(site, INFO, f"Name: {name}\nVersion: 1\n".encode())
    blank = {"key": name, "package_name": name, "installed_version": "1"}
    graph = _env_graph([{"package": blank}])
    assert len([e for e in graph if e["type"] == "software_Package"]) == 1
    assert len(_said(caplog)) == 1


@pytest.mark.parametrize(
    ("stderr", "python"),
    [
        (b"", sys.executable),
        (b"a\n(resolved python: /v/bin/python)\nb\n", "/v/bin/python"),
        (b"(resolved python: C:\\v (1)\\python.exe)\r\n", "C:\\v (1)\\python.exe"),
    ],
    ids=["own", "other", "windows"],
)
def test_the_environment_is_the_one_pipdeptree_names(
    stderr: bytes, python: str
) -> None:
    """``VIRTUAL_ENV`` makes it describe another interpreter's."""
    result = subprocess.CompletedProcess(["x"], 0, b"[]", stderr)
    with patch("pitloom.extract.env.subprocess.run", return_value=result):
        assert read_environment().python == python


@pytest.mark.parametrize("stated", ["", " ", "UNKNOWN", "1.\ufffd", None], ids=ascii)
@pytest.mark.usefixtures("site")
def test_a_package_that_states_no_version_gets_none(stated: str | None) -> None:
    package = {"key": "acme", "package_name": "acme", "installed_version": stated}
    graph = _env_graph([{"package": package}])
    (acme,) = [e for e in graph if e.get("name") == "acme"]
    assert "software_packageVersion" not in acme
    assert acme["software_packageUrl"] == "pkg:pypi/acme"
    assert "version:" not in acme["comment"]
