# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The files of a model directory on disk: every regular file under it,
sorted, measured; the file-count and depth caps, each said once naming what
was not listed; a link out of the directory, a dangling link, a link to a
directory and an unreadable file listed with no digest and why (no digest is
not no file).

See also: test_model_directory_surfaces.py (where the files end up).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import errno
import hashlib
import logging
import os
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import path_confine
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.file_hash import HexDigests
from pitloom.core.model_member import LINK_OUT_OF_FOLDER
from pitloom.core.path_confine import NotRegularFileError, OutsideRootError
from pitloom.extract import _model_directory_walk as walk_module
from pitloom.extract import _model_link_out
from pitloom.extract._beside import open_regular
from pitloom.extract._model_directory import (
    directory_serialisation_files,
    read_directory_candidate,
)
from pitloom.extract._model_directory_disk import local_directory_candidate
from pitloom.extract._model_directory_walk import (
    DANGLING,
    JUNCTION,
    LINK_IN_CLONE,
    LINK_TO_DIRECTORY,
    ListedFile,
    measure_file,
    walk_directory,
)
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import marked
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform

_NO_SYMLINK = pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")


def _tree(root: Path, files: dict[str, bytes]) -> Path:
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return root


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [getattr(r, CODE_ATTR) for r in caplog.records if hasattr(r, CODE_ATTR)]


def test_every_file_is_listed_sorted_and_measured(tmp_path: Path) -> None:
    root = _tree(tmp_path / "m.mlpackage", {"b": b"2", "a/z": b"1", "a/b/c": b""})
    listed = walk_directory(root, "m.mlpackage")
    assert [f.name for f in listed] == ["a/b/c", "a/z", "b"]
    assert listed[1] == ListedFile(
        "a/z",
        hashlib.sha256(b"1").hexdigest(),
        hashlib.sha512(b"1").hexdigest(),
        1,
    )
    assert listed[0].size == 0 and listed[0].sha256 == hashlib.sha256(b"").hexdigest()


def test_a_digest_the_producer_measured_is_reused(tmp_path: Path) -> None:
    root = _tree(tmp_path / "d", {"x": b"data"})
    known = HexDigests("a" * 64, "b" * 128)
    listed = walk_directory(root, "d", lambda name: known if name == "x" else None)
    assert listed == [ListedFile("x", "a" * 64, "b" * 128, 4)]


def test_the_file_cap_lists_the_first_files_and_says_so_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(walk_module, "MAX_DIRECTORY_FILES", 3)
    root = _tree(tmp_path / "d", {f"{i}": b"" for i in range(5)})
    listed = walk_directory(root, "d")
    assert [f.name for f in listed] == ["0", "1", "2"]
    assert _codes(caplog) == ["over-cap"]
    message = caplog.records[0].getMessage()
    assert "DIR=d:" in message and "the rest not" in message
    caplog.clear()
    exact = _tree(tmp_path / "e", {f"{i}": b"" for i in range(3)})
    assert len(walk_directory(exact, "e")) == 3
    assert not _codes(caplog)  # at the cap: nothing left out


def test_the_depth_cap_names_the_first_directory_not_entered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(walk_module, "MAX_DIRECTORY_DEPTH", 2)
    root = _tree(
        tmp_path / "d",
        {"top": b"", "a/b/at-two": b"", "a/b/c/deep": b"", "a/b/d/deep": b""},
    )
    listed = walk_directory(root, "d")
    assert [f.name for f in listed] == ["a/b/at-two", "top"]
    assert _codes(caplog) == ["over-cap"]
    assert "DIR=d/a/b/c:" in caplog.records[0].getMessage()


@_NO_SYMLINK
def test_a_file_link_is_hashed_only_where_it_stays_a_directory_link_never(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A link to a file is hashed where its file is inside the directory;
    one out of it is listed with why and said once
    (``file-unreadable/outside-model``); a link to a directory is never
    followed. The hub cache's own layout: test_model_directory_links.py."""
    elsewhere = _tree(tmp_path / "blobs", {"36a1": b"outside"})
    root = _tree(tmp_path / "snapshots" / "abc" / "d", {"real": b"in", "sub/x": b""})
    (root / "in-link").symlink_to(root / "real")
    (root / "out-link").symlink_to(elsewhere / "36a1")
    (root / "dangling").symlink_to(root / "gone")
    (root / "dir-link").symlink_to(root / "sub", target_is_directory=True)
    (root / "loop").symlink_to(root, target_is_directory=True)
    with caplog.at_level(logging.WARNING):
        listed = {f.name: f for f in walk_directory(root, "d")}
    assert listed["in-link"].sha256 == hashlib.sha256(b"in").hexdigest()
    assert listed["out-link"] == ListedFile(
        "out-link", unmeasured=LINK_OUT_OF_FOLDER
    )  # not under a models--*/snapshots/: no cache of the hub
    assert caplog.messages == [
        "FILE=d/out-link: a link out of the model's directory; not read"
    ]
    assert _codes(caplog) == ["file-unreadable/outside-model"]
    assert listed["dangling"] == ListedFile("dangling", unmeasured=DANGLING)
    assert listed["dir-link"] == ListedFile("dir-link", unmeasured=LINK_TO_DIRECTORY)
    assert listed["loop"] == ListedFile("loop", unmeasured=LINK_TO_DIRECTORY)
    assert "sub/x" in listed  # the real directory, once


@_NO_SYMLINK
def test_no_link_is_followed_in_a_git_urls_clone(tmp_path: Path) -> None:
    """In a Git URL's clone a link out of the clone is never read: no link
    is followed at all."""
    # pylint: disable-next=import-outside-toplevel
    from pitloom.core.clone_mark import reading_remote_clone

    root = _tree(tmp_path / "clone" / "d", {"real": b"in"})
    (root / "in-link").symlink_to(root / "real")
    with reading_remote_clone(str(tmp_path / "clone")):
        listed = {f.name: f for f in walk_directory(root, "d")}
    assert listed["in-link"] == ListedFile("in-link", unmeasured=LINK_IN_CLONE)


@pytest.mark.parametrize("vcs", [".git", ".hg", ".svn"])
def test_a_version_control_directory_is_not_walked(tmp_path: Path, vcs: str) -> None:
    """A clone root holds ``.git``: none of its files is a file of the
    model; a directory of that name below the root is an ordinary one."""
    root = _tree(tmp_path / "d", {f"{vcs}/HEAD": b"x", "m": b"", f"a/{vcs}/y": b""})
    assert [f.name for f in walk_directory(root, "d")] == [f"a/{vcs}/y", "m"]


@pytest.mark.parametrize("probe", ["isjunction", "realpath"])
def test_a_junction_is_listed_not_entered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, probe: str
) -> None:
    """A Windows junction (a directory whose ``is_symlink()`` is false) is
    not entered: found by ``os.path.isjunction`` (Python 3.12), else by its
    real path not being where the walk found it (Windows cannot run here:
    both are emulated)."""
    root = _tree(tmp_path / "d", {"j/inside": b"", "k/kept": b""})
    junction = os.path.join(root, "j")
    # The link module's own names, never the shared os.path's.
    if probe == "isjunction":
        monkeypatch.setattr(
            _model_link_out, "isjunction", lambda path: os.fspath(path) == junction
        )
    else:
        monkeypatch.setattr(_model_link_out, "isjunction", None)
        real = os.path.realpath

        def realpath(path: Any, **kwargs: Any) -> str:
            if os.fspath(path) == junction:
                return str(tmp_path / "elsewhere")
            return str(real(path, **kwargs))

        monkeypatch.setattr(_model_link_out, "realpath", realpath)
    listed = walk_directory(root, "d")
    assert listed == [
        ListedFile("j", unmeasured=JUNCTION),
        ListedFile("k/kept", *_hex(b""), 0),
    ]


def _hex(data: bytes) -> tuple[str, str]:
    return hashlib.sha256(data).hexdigest(), hashlib.sha512(data).hexdigest()


def test_an_unreadable_file_is_a_path_with_no_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    root = _tree(tmp_path / "d", {"bad": b"x", "good": b"y"})
    real = open_regular

    def denied(path: Path, **kwargs: Any) -> Any:
        if path.name == "bad":
            raise PermissionError(errno.EACCES, os.strerror(errno.EACCES))
        return real(path, **kwargs)

    monkeypatch.setattr(walk_module, "open_regular", denied)
    listed = walk_directory(root, "d")
    assert [(f.name, f.sha256 is None, f.unmeasured) for f in listed] == [
        ("bad", True, walk_module.UNREADABLE),
        ("good", False, None),
    ]
    assert _codes(caplog) == ["file-unreadable"]
    assert "FILE=d/bad:" in caplog.records[0].getMessage()


def test_an_unlistable_subdirectory_is_said_and_passed_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    root = _tree(tmp_path / "d", {"a/x": b"", "b": b""})
    real = os.scandir
    denied = os.path.abspath(root / "a")

    def scandir(path: Any = ".") -> Any:
        if os.path.abspath(path) == denied:
            raise PermissionError(errno.EACCES, os.strerror(errno.EACCES))
        return real(path)

    monkeypatch.setattr(walk_module, "scandir", scandir)  # never the shared os's
    assert [f.name for f in walk_directory(root, "d")] == ["b"]
    assert _codes(caplog) == ["dir-unlistable"]


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no FIFO here")
def test_a_fifo_is_listed_not_opened(tmp_path: Path) -> None:
    root = _tree(tmp_path / "d", {"x": b""})
    os.mkfifo(root / "pipe")  # an open would wait for a writer
    listed = {f.name: f for f in walk_directory(root, "d")}
    assert listed["pipe"] == ListedFile("pipe", unmeasured=walk_module.NOT_REGULAR)


def test_a_file_that_opens_as_a_pipe_after_the_look_is_refused_and_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A regular file by its path that is a pipe once opened (replaced in
    between) is refused before any read, and what was opened is closed."""
    path = tmp_path / "f"
    path.write_bytes(b"x")
    read_end, write_end = os.pipe()
    monkeypatch.setattr(path_confine, "open_nonblocking", lambda _path, _f: read_end)
    try:
        with pytest.raises(NotRegularFileError):
            open_regular(path)
        with pytest.raises(OSError):
            os.write(write_end, b"x")  # no reader is left: the pipe was closed
    finally:
        os.close(write_end)


def test_the_file_cap_reached_in_a_subdirectory_stops_the_parent_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(walk_module, "MAX_DIRECTORY_FILES", 2)
    root = _tree(tmp_path / "d", {"a/x": b"", "a/y": b"", "a/z": b"", "b": b""})
    assert [f.name for f in walk_directory(root, "d")] == ["a/x", "a/y"]
    assert _codes(caplog) == ["over-cap"]  # said once, nothing after the cap


def test_a_directory_gone_since_it_was_found_is_absent_not_unlistable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    root = _tree(tmp_path / "d", {"a/x": b"", "b": b""})
    real = os.scandir
    gone = os.path.abspath(root / "a")

    def scandir(path: Any = ".") -> Any:
        if os.path.abspath(path) == gone:
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT))
        return real(path)

    monkeypatch.setattr(walk_module, "scandir", scandir)
    assert [f.name for f in walk_directory(root, "d")] == ["b"]
    assert not caplog.records


@pytest.mark.parametrize(
    ("raised", "unmeasured", "code"),
    [
        (NotRegularFileError(), walk_module.NOT_REGULAR, None),
        (
            OutsideRootError(),
            walk_module.OUTSIDE_CLONE,
            "file-unreadable/outside-repository",
        ),
        (
            FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT)),
            walk_module.DANGLING,
            None,
        ),
        (
            PermissionError(errno.EACCES, os.strerror(errno.EACCES)),
            walk_module.UNREADABLE,
            "file-unreadable",
        ),
    ],
    ids=["not-regular", "outside-root", "gone", "denied"],
)
def test_a_file_the_open_refuses_is_listed_with_why(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    raised: OSError,
    unmeasured: str,
    code: str | None,
) -> None:
    root = _tree(tmp_path / "d", {"f": b"x"})

    def refused(_path: Path, **_kwargs: Any) -> Any:
        raise raised

    monkeypatch.setattr(walk_module, "open_regular", refused)
    assert walk_directory(root, "d") == [ListedFile("f", unmeasured=unmeasured)]
    assert _codes(caplog) == ([code] if code else [])
    caplog.clear()
    # Asked quietly, the record says why and no line does.
    logger = logging.getLogger("pitloom")
    quiet = measure_file(root / "f", "f", "d/f", logger, quiet=True)
    assert quiet == ListedFile("f", unmeasured=unmeasured)
    assert not caplog.records


def test_a_file_that_vanishes_after_its_digest_is_known_has_no_size(
    tmp_path: Path,
) -> None:
    root = _tree(tmp_path / "d", {"x": b"data"})

    def measured(name: str) -> HexDigests:
        (root / name).unlink()  # between the digest and the size
        return HexDigests("a" * 64, "b" * 128)

    assert walk_directory(root, "d", measured) == [ListedFile("x", "a" * 64, "b" * 128)]


def _warnings(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    """The code and text of each ``WARNING:`` said, then forgotten."""
    said = [
        (getattr(r, CODE_ATTR, ""), r.getMessage())
        for r in caplog.records
        if r.levelno == logging.WARNING
    ]
    caplog.clear()
    return said


@pytest.mark.parametrize("problem", ["cap", "unreadable"])
def test_a_directory_is_listed_alike_on_its_own_and_under_a_read_model(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    problem: str,
) -> None:
    """A model directory on its own and one listed as another serialisation
    of a model Pitloom reads: the same files (what a cap let through, a
    file that could not be read with why) and the same ``WARNING:`` lines."""
    root = _tree(tmp_path / "m.mlmodelc", {"a": b"1", "b": b"2", "c": b"3"})
    candidate = local_directory_candidate(
        root, "m.mlmodelc", marked(AiModelFormat.COREML_COMPILED)
    )
    whole = directory_serialisation_files(candidate)
    assert [f.name for f in whole] == [f"m.mlmodelc/{name}" for name in "abc"]
    assert not _warnings(caplog)

    def denied(_path: Path, **_kwargs: Any) -> Any:
        raise PermissionError(errno.EACCES, os.strerror(errno.EACCES))

    expected: list[tuple[str, str | None, str | None]]
    if problem == "cap":
        monkeypatch.setattr(walk_module, "MAX_DIRECTORY_FILES", 2)
        expected = [(f.name, f.sha256, None) for f in whole[:2]]
        codes = ["over-cap"]
    else:
        monkeypatch.setattr(walk_module, "open_regular", denied)
        expected = [(f.name, None, walk_module.UNREADABLE) for f in whole]
        codes = ["file-unreadable"] * 3
    alone = read_directory_candidate(candidate).member_files
    said_alone = _warnings(caplog)
    beside = directory_serialisation_files(candidate)
    said_beside = _warnings(caplog)
    assert [(f.name, f.sha256, f.unmeasured) for f in beside] == expected
    assert [(f.name, f.sha256, f.unmeasured) for f in alone] == expected
    assert said_beside == said_alone
    assert [code for code, _ in said_beside] == codes
