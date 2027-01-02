# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a folder named for another package than its metadata states is read: in an
archive or an ``.egg``, behind a byte-order mark, over the cap, and once.

See also: tests/assemble/test_dep_misnamed.py (what a dependency takes).
"""

from __future__ import annotations

import logging
import os
import threading
import zipfile
from importlib.metadata import version as installed_version
from pathlib import Path
from unittest import mock

import pytest

from pitloom.core import installed_folders, wheel_dist_info
from pitloom.core.installed_folders import metadata_files
from pitloom.extract.installed_headers import HeaderProblem, header_block
from pitloom.extract.installed_misnamed import misnamed_in, say_misnamed
from pitloom.messages.metadata import METADATA_REFUSED
from tests._code_records import coded
from tests._installed_dependencies import (
    Copy,
    elements,
    install,
    notes_of,
    records_of,
    version_claim,
    versions_of,
)
from tests._zip_on_path import as_backport

pytestmark = pytest.mark.platform

_CODE = "installed-metadata-unusable/name"
_FOLDER = "loom_a-1.0.dist-info"
_BOM = b"\xef\xbb\xbf"
_HAS_FIFO = hasattr(os, "mkfifo")


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [text for code, text in coded(caplog) if code == _CODE]


def _site(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, metadata: bytes, folder: str
) -> Path:
    file = tmp_path / "site" / folder
    file.parent.mkdir(parents=True)
    file.write_bytes(metadata)
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    return file


@pytest.mark.parametrize("backport", [False, True], ids=["python", "backport"])
def test_a_folder_in_an_archive_is_named_in_the_outcome(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    backport: bool,
) -> None:
    """The one of the name, in the line by its path; no version of it is read."""
    as_backport(monkeypatch, on=backport)
    archive = tmp_path / "site.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        for folder, name in ((_FOLDER, "loom-b"), ("loom_c-1.0.dist-info", "loom-b")):
            zf.writestr(f"{folder}/METADATA", f"Name: {name}\nVersion: 1.0\n")
        zf.writestr("loom_a/__init__.py", "")
    monkeypatch.syspath_prepend(str(archive))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, ["loom-a"])
    (outcome,) = [
        one for r in records_of(graph, "loom-a") for one in r.get("source_outcome", ())
    ]
    assert outcome.startswith(f"Source: {_FOLDER} | Kind: environment | ")
    assert outcome.endswith(
        "| Note: directory named for loom-a, metadata states loom-b; it is in no "
        "directory, so no version of it is read"
    )
    assert versions_of(graph) == {"loom-a": None}
    assert _said(caplog) == [
        f"DIR={archive}/{_FOLDER}: named for loom-a, its metadata states loom-b; "
        "nothing is taken for loom-a"
    ]


@pytest.mark.skipif(not _HAS_FIFO, reason="needs a FIFO")
def test_metadata_that_is_no_regular_file_is_not_waited_for(tmp_path: Path) -> None:
    """Every installed package is read. It is as one that cannot be opened."""
    fifo = tmp_path / "METADATA"
    if _HAS_FIFO:
        os.mkfifo(fifo)
    found: list[object] = []
    reader = threading.Thread(
        target=lambda: found.append(header_block(fifo)), daemon=True
    )
    reader.start()
    reader.join(30)
    assert found == [(b"", HeaderProblem(METADATA_REFUSED, METADATA_REFUSED))]


def test_a_directory_is_listed_once_for_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """However many dependencies have a folder of two names and a right copy."""
    counts = []
    for many in (2, 6):
        run = tmp_path / str(many)
        run.mkdir()
        copies = [
            copy
            for one in range(many)
            for copy in (
                Copy(f"loom_{one}-1.0.dist-info", "other", "1.0"),
                Copy(f"loom_{one}-2.dist-info", f"loom-{one}", "2", "later"),
            )
        ]
        with monkeypatch.context() as patch:
            files = mock.Mock(wraps=metadata_files)
            patch.setattr(installed_folders, "metadata_files", files)
            graph = elements(
                run, patch, [f"loom-{one}" for one in range(many)], *copies
            )
        assert set(versions_of(graph).values()) == {"2"}
        counts.append(files.call_count)
    assert counts[0] == counts[1] > 0


@pytest.mark.parametrize("name", ["loom-a", "loom-b"])
def test_a_byte_order_mark_hides_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    name: str,
) -> None:
    text = _BOM + b"Name: loom-b\nVersion: 1.0\n"
    _site(tmp_path, monkeypatch, text, f"{_FOLDER}/METADATA")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, [name])
    assert versions_of(graph) == {name: "1.0"}
    assert len(_said(caplog)) == 1


@pytest.mark.parametrize(
    ("first", "lines"), [(b"", 0), (b"Metadata-Version: 2.1\n", 1)]
)
def test_loom_env_says_only_what_pipdeptree_lists(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, first: bytes, lines: int
) -> None:
    """A name behind a byte-order mark is none to it."""
    install(tmp_path, Copy(_FOLDER, "x", "1"))
    file = tmp_path / "site" / _FOLDER / "METADATA"
    file.write_bytes(_BOM + first + b"Name: loom-b\nVersion: 1.0\n")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        say_misnamed([str(tmp_path / "site")])
    said = _said(caplog)
    assert len(said) == lines
    assert all("states loom-b 1.0;" in one for one in said)


@pytest.mark.parametrize("other", [b"x", b"\xe9"], ids=["utf-8", "latin-1"])
@pytest.mark.parametrize("name", ["loom-a", "loom-b"])
def test_a_version_after_the_cap_is_not_called_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    name: str,
    other: bytes,
) -> None:
    text = b"Name: loom-b\nSummary: %s\nVersion: 1.0\n" % other
    _site(tmp_path, monkeypatch, text, f"{_FOLDER}/METADATA")
    monkeypatch.setattr(wheel_dist_info, "MAX_METADATA_HEADERS", 2)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, [name])
    assert versions_of(graph) == {name: None}
    (note,) = notes_of(graph, name)
    (line,) = _said(caplog)
    for text_of in (note, line):
        assert "no version" not in text_of and "not known" not in text_of
        assert "loom-b (version not read: " in text_of and "2-header" in text_of
    assert note.endswith("; the version in its metadata is not read")


def test_a_version_before_the_cap_stands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = b"Name: loom-b\nVersion: 1.0\nSummary: x\n"
    _site(tmp_path, monkeypatch, text, f"{_FOLDER}/METADATA")
    monkeypatch.setattr(wheel_dist_info, "MAX_METADATA_HEADERS", 2)
    (one,) = misnamed_in([str(tmp_path / "site")])
    assert str(one.version) == "1.0" and one.in_metadata == "loom-b 1.0"


def test_a_folder_a_pin_for_elsewhere_passes_over_is_in_the_outcome(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The second string has a package of its own, with no version."""
    needs = ["loom-b==3; python_version<'3'", "loom-b>=0"]
    graph = elements(tmp_path, monkeypatch, needs, Copy(_FOLDER, "loom-b", "1.0"))
    notes = [
        outcome.rpartition("; ")[2]
        for one in graph
        if one["type"] == "Annotation" and "source_outcome" in one["statement"]
        for outcome in [one["statement"].partition("source_outcome")[2]]
    ]
    assert len(notes) == 1 and notes[0].startswith("the project pins it")


@pytest.mark.parametrize(
    ("stated", "version"), [("1.0", "1.0"), ("2.0", None)], ids=["same", "differ"]
)
def test_an_egg_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    stated: str,
    version: str | None,
) -> None:
    """One on the search path itself, as ``easy_install`` put it there."""
    egg = tmp_path / "loom_a-1.0-py3.13.egg"
    (egg / "EGG-INFO").mkdir(parents=True)
    (egg / "EGG-INFO" / "PKG-INFO").write_bytes(
        f"Name: loom-b\nVersion: {stated}\n".encode()
    )
    monkeypatch.syspath_prepend(str(egg))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, ["loom-a"])
    assert versions_of(graph) == {"loom-a": version}
    (line,) = _said(caplog)
    assert line.startswith(
        f"DIR={egg}: named for loom_a 1.0, its metadata states loom-b {stated}; "
    )
    if version is None:
        assert len(notes_of(graph, "loom-a")) == 1
    else:
        source = version_claim(graph, "loom-a")["source"]
        assert source == f"{egg.name}/EGG-INFO/PKG-INFO"


@pytest.mark.parametrize("backport", [False, True], ids=["python", "backport"])
@pytest.mark.parametrize("kind", ["archive", "egg", "archived-egg"])
def test_a_right_copy_of_a_longer_name_is_not_said(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    kind: str,
    backport: bool,
) -> None:
    """Python finds it for ``loom``, the text before the first hyphen."""
    as_backport(monkeypatch, on=backport)
    text = "Name: loom-kit\nVersion: 1.0\n"
    place = tmp_path / ("s.zip" if kind == "archive" else "loom-kit-1.0-py3.13.egg")
    if kind == "egg":
        (place / "EGG-INFO").mkdir(parents=True)
        (place / "EGG-INFO" / "PKG-INFO").write_bytes(text.encode())
    else:
        folder = "EGG-INFO/PKG-INFO"
        if kind == "archive":
            folder = "loom-kit-1.0.dist-info/METADATA"
        with zipfile.ZipFile(place, "w") as zf:
            zf.writestr(folder, text)
    monkeypatch.syspath_prepend(str(place))
    assert installed_version("loom") == "1.0"
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, ["loom"])
    assert versions_of(graph) == {"loom": None}
    assert not _said(caplog) and not notes_of(graph, "loom")


@pytest.mark.parametrize("backport", [False, True], ids=["python", "backport"])
def test_an_archived_egg_is_named(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    backport: bool,
) -> None:
    as_backport(monkeypatch, on=backport)
    egg = tmp_path / "loom_a-1.0-py3.13.egg"
    with zipfile.ZipFile(egg, "w") as zf:
        zf.writestr("EGG-INFO/PKG-INFO", "Name: loom-b\nVersion: 1.0\n")
    monkeypatch.syspath_prepend(str(egg))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = elements(tmp_path, monkeypatch, ["loom-a"])
    assert versions_of(graph) == {"loom-a": None}
    (line,) = _said(caplog)
    assert line.startswith(f"DIR={egg}: named for ")
