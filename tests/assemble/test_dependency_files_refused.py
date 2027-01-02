# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed dependency of which the system refuses one folder or file:
its licence file is still read, or the loss is said.

See also: test_installed_metadata_unusable.py (its ``METADATA``) and
test_dependency_licences.py (what its licence files say).
"""

from __future__ import annotations

import contextlib
import errno
import json
import os
import subprocess
import sys
import threading
from collections.abc import Iterator
from contextlib import AbstractContextManager, nullcontext
from importlib.metadata import PathDistribution
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.core_metadata_text import installed_files
from pitloom.extract.env_left_out import refused_record
from tests._installed_dependency import DEP, INFO, LICENSE, demo_project, install
from tests._unreadable import refused
from tests._wheel_fixtures import run_cli

pytestmark = pytest.mark.platform

_NOTICE = "Copyright 2020 Ann"
_FILE = (
    f"WARNING: FILE={INFO}/{LICENSE}: could not read for license files; "
    "Permission denied [file-unreadable]"
)
_RECORD = (
    "WARNING: FILE=%s: list of installed files: could not be opened; the package "
    "is kept without its licence files [installed-metadata-unusable/package]"
)


def _environment(*_args: Any, **_kwargs: Any) -> subprocess.CompletedProcess[bytes]:
    """What ``pipdeptree`` lists: the dependency alone."""
    package = {"key": DEP, "package_name": DEP, "installed_version": "1.0"}
    tree = [{"package": package, "dependencies": []}]
    return subprocess.CompletedProcess([], 0, json.dumps(tree).encode(), b"")


@pytest.mark.parametrize("command", ["project", "env"])
@pytest.mark.parametrize(
    ("target", "line"),
    [
        (None, None),
        (DEP, None),
        (f"{INFO}/licenses", _FILE),
        (f"{INFO}/{LICENSE}", _FILE),
        (f"{INFO}/RECORD", _RECORD),
    ],
    ids=["none", "package", "licenses", "licence", "record"],
)
def test_a_refused_place_costs_what_it_holds_and_says_so(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    target: str | None,
    line: str | None,
    command: str,
) -> None:
    site = install(tmp_path / "site", "", {LICENSE: f"{_NOTICE}\n".encode()})
    (site / DEP).mkdir()
    (site / DEP / "__init__.py").write_bytes(b"")
    with (site / INFO / "RECORD").open("ab") as record:
        record.write(f"{DEP}/__init__.py,,\n".encode())
    monkeypatch.syspath_prepend(str(site))
    out = tmp_path / "out.json"
    argv = [command, *([demo_project(tmp_path)] if command == "project" else [])]
    held: AbstractContextManager[Any] = nullcontext()
    if target is not None:
        held = refused(site / target, monkeypatch)
    listed = patch("pitloom.extract.env.run_timed", _environment)
    with held, listed if command == "env" else nullcontext():
        done = run_cli(monkeypatch, capsys, *argv, "--offline", "-o", out)
    assert done.status == 0
    (package,) = [
        e for e in json.loads(out.read_bytes())["@graph"] if e.get("name") == DEP
    ]
    held_text = _NOTICE if line is None else "NOASSERTION"
    assert package["software_copyrightText"] == held_text
    said = [one for one in done.err if one.startswith("WARNING: FILE=")]
    assert said == (
        [] if line is None else [line.replace("%s", str(site / str(target)))]
    )


@contextlib.contextmanager
def _written_to(place: Path) -> Iterator[list[Path]]:
    """Open the FIFO *place* to write as often as one opens it to read, and
    write nothing: such a read ends, where it would wait for ever, and is in
    the list given."""
    read: list[Path] = []
    done = threading.Event()

    def write() -> None:
        while not done.wait(0.01):
            with contextlib.suppress(OSError):  # none reads it
                os.close(os.open(place, os.O_WRONLY | os.O_NONBLOCK))
                read.append(place)

    writer = threading.Thread(target=write)
    writer.start()
    try:
        yield read
    finally:
        done.set()
        writer.join()


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no FIFO on this OS")
@pytest.mark.parametrize("command", ["project", "env"])
@pytest.mark.parametrize(
    ("name", "before"),
    [
        ("METADATA", {}),
        ("RECORD", {}),
        ("installed-files.txt", {}),
        ("SOURCES.txt", {}),
        ("SOURCES.txt", {"RECORD": ""}),
        ("SOURCES.txt", {"installed-files.txt": ""}),
        ("SOURCES.txt", {"installed-files.txt": "METADATA\n"}),
    ],
    ids=["metadata", "record", "installed", "sources", "empty-record", "empty", "full"],
)
def test_a_fifo_is_not_opened_and_is_said_as_refused(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    name: str,
    before: dict[str, str],
    command: str,
) -> None:
    site = install(tmp_path / "site", "", {LICENSE: f"{_NOTICE}\n".encode()})
    place = site / INFO / name
    if name != "METADATA":
        (site / INFO / "RECORD").unlink()
    place.unlink(missing_ok=True)
    os.mkfifo(place)  # pylint: disable=no-member
    for other, text in before.items():
        (site / INFO / other).write_text(text, encoding="utf-8")
    monkeypatch.syspath_prepend(str(site))
    argv = [command, *([demo_project(tmp_path)] if command == "project" else [])]
    listed = patch("pitloom.extract.env.run_timed", _environment)
    asked = listed if command == "env" else nullcontext()
    with asked, _written_to(place) as read:
        out = tmp_path / "out.json"
        ran = run_cli(monkeypatch, capsys, *argv, "--offline", "-o", out)
    assert ran.status == 0
    assert not read
    said = [one for one in ran.err if one.startswith(f"WARNING: FILE={place}: ")]
    assert len(said) == 1 and "could not be opened" in said[0]


@pytest.mark.parametrize(
    ("texts", "deny", "said"),
    [
        ({"installed-files.txt": "METADATA\n", "SOURCES.txt": "x"}, 1, False),
        ({"installed-files.txt": "", "SOURCES.txt": "x"}, 1, True),
        ({"RECORD": "METADATA,,\n", "SOURCES.txt": "x"}, 1, False),
        (
            {"RECORD": "METADATA,,\n", "installed-files.txt": "", "SOURCES.txt": "x"},
            2,
            False,
        ),
        ({"RECORD": "", "SOURCES.txt": "x"}, 1, True),
        ({"installed-files.txt": "x", "SOURCES.txt": ""}, 0, True),
        ({"SOURCES.txt": "x"}, None, False),
    ],
    ids=[
        "listed",
        "none-listed",
        "record",
        "record-empty-list",
        "empty-record",
        "first",
        "read",
    ],
)
def test_a_refused_list_is_said_when_none_before_it_has_text(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    texts: dict[str, str],
    deny: int | None,
    said: bool,
) -> None:
    site = install(tmp_path / "site", "", {})
    (site / INFO / "RECORD").unlink()
    for name, text in texts.items():
        (site / INFO / name).write_text(text, encoding="utf-8")
    monkeypatch.syspath_prepend(str(site))
    place = None if deny is None else site / INFO / list(texts)[deny]
    held = nullcontext() if place is None else refused(place, monkeypatch)
    with held:
        assert refused_record(DEP) == (place if said else None)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no FIFO on this OS")
def test_a_fifo_beside_a_record_with_text_is_not_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = install(tmp_path / "site", "", {})
    os.mkfifo(site / INFO / "SOURCES.txt")  # pylint: disable=no-member
    monkeypatch.syspath_prepend(str(site))
    assert refused_record(DEP) is None


class _WithoutFiles(PathDistribution):
    """As Python 3.10 has it beside a ``SOURCES.txt`` it cannot open: it does not
    look at ``installed-files.txt``."""

    @property
    def files(self) -> None:
        """None."""


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("METADATA\n../loomdep/a,b.py\ngone.txt\n", ["METADATA", "loomdep/a,b.py"]),
        ("gone.txt\n", []),
        ("", []),
    ],
    ids=["listed", "none-there", "empty"],
)
def test_an_installed_files_list_is_read_on_every_python(
    tmp_path: Path, text: str, expected: list[str]
) -> None:
    """With the files it names from its own folder, as later ones read it."""
    site = install(tmp_path / "site", "", {})
    (site / INFO / "RECORD").unlink()
    (site / "loomdep").mkdir(exist_ok=True)
    (site / "loomdep" / "a,b.py").write_bytes(b"")
    (site / INFO / "installed-files.txt").write_text(text, encoding="utf-8")
    found, partial = installed_files(_WithoutFiles(site / INFO))
    paths = [f"{INFO}/{one}" if one == "METADATA" else one for one in expected]
    assert [str(one) for one in found] == paths
    assert all(one.locate() == site / str(one) for one in found)
    assert not partial
    if sys.version_info >= (3, 12):
        listed = PathDistribution(site / INFO).files or []
        assert [str(one) for one in listed] == paths


def test_a_list_of_files_that_ends_in_an_error_is_partial(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``importlib.metadata`` raises what is neither missing nor refused, such
    as a loop of links."""

    def fails(_self: PathDistribution, _name: str) -> str:
        raise OSError(errno.ELOOP, "loop")

    monkeypatch.setattr(PathDistribution, "read_text", fails)
    assert installed_files(PathDistribution(Path("x-1.dist-info"))) == ([], True)


@pytest.mark.parametrize(
    "fields", ["", f"License-File: {LICENSE}\n"], ids=["bare", "listed"]
)
def test_each_project_of_a_process_is_told_of_a_refused_record(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    fields: str,
) -> None:
    site = install(tmp_path / "site", fields, {LICENSE: f"{_NOTICE}\n".encode()})
    monkeypatch.syspath_prepend(site)
    counts = []
    for name in ("one", "two"):
        project = demo_project(tmp_path / name)
        caplog.clear()
        with refused(site / INFO / "RECORD", monkeypatch):
            generate_project_sbom(project, offline=True)
        counts.append(caplog.text.count("list of installed files: could not"))
    assert counts == [1, 1]
