# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.extract._license_detect`: which root-level
licence file is picked when names differ only in case, the size cap on a
detection input, and the directory adapter against the bytes core it feeds.

See also: tests/assemble/test_license_detection.py and
tests/assemble/test_license_edge_cases.py (the detection suite).
"""

from __future__ import annotations

import contextlib
import itertools
import logging
from pathlib import Path
from typing import IO
from unittest.mock import patch

import pytest

from pitloom.core.path_confine import open_inside
from pitloom.extract import _license_detect
from pitloom.extract._license_detect import (
    LICENSE_FILE_MAX_BYTES,
    LicenseCandidate,
    collect_license_candidates,
    find_license_files,
    license_candidates_from_members,
    read_license_file,
    read_license_members,
)
from pitloom.extract._license_entries import stated_licence_entry
from pitloom.extract._license_file_name import (
    first_license_names,
    pick_license_names,
)
from pitloom.logging_config import configure_logging
from tests._claim_entries import claim_entry
from tests._symlink import CAN_SYMLINK, case_sensitive
from tests._unreadable import deny


def _rows(candidates: list[LicenseCandidate]) -> list[tuple[str, str, str]]:
    """Each candidate as its value, its source entry and its file."""
    return [(c.value, stated_licence_entry(c.origin), c.file) for c in candidates]


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["License", "LICENSE"], ["LICENSE", "License"]),  # exact case first
        (["license", "License"], ["License", "license"]),  # else in str order
        (
            ["LICENSE.TXT", "LICENSE.txt"],
            ["LICENSE.txt", "LICENSE.TXT"],
        ),  # not str order
        (
            ["COPYING", "license.TXT", "License.txt", "LICENSE", "README"],
            ["LICENSE", "License.txt", "license.TXT", "COPYING"],
        ),
        (["README", "NOTICE"], []),
        # the plain ones, then the others by name
        (
            ["LICENSE-MIT", "COPYING.LESSER", "COPYING", "LICENSE-vendored"],
            ["COPYING", "COPYING.LESSER", "LICENSE-MIT"],
        ),
    ],
)
def test_pick_license_names_ignores_listing_order(
    names: list[str], expected: list[str]
) -> None:
    for order in itertools.permutations(names):
        assert pick_license_names(order) == expected


@pytest.mark.parametrize(
    ("limit", "expected"),
    [
        (1, ["license"]),
        (2, ["license", "COPYING.txt"]),
        (3, ["A-LICENSE", "license", "COPYING.txt"]),
        (4, ["A-LICENSE", "license", "B-LICENSE", "COPYING.txt"]),
    ],
)
def test_the_plain_names_are_the_ones_kept(limit: int, expected: list[str]) -> None:
    """A dependency lists its files in its own order, which is kept."""
    listed = ["A-LICENSE", "license", "B-LICENSE", "COPYING.txt"]
    assert first_license_names(listed, limit) == expected


@pytest.mark.parametrize("reverse", [False, True])
def test_find_license_files_ignores_iterdir_order(
    tmp_path: Path, reverse: bool
) -> None:
    """``LICENSE`` and ``License`` side by side: the listing order the file
    system gives never decides (faked here, so it runs on any platform)."""
    listing = ["License", "LICENSE"]
    if reverse:
        listing.reverse()
    with (
        patch("pitloom.extract._license_detect.os.listdir", return_value=listing),
        patch("pitloom.extract._license_detect.os.path.isfile", return_value=True),
    ):
        found = find_license_files(tmp_path)
    # Names, not Paths: WindowsPath compares case-insensitively.
    assert [p.name for p in found] == ["LICENSE", "License"]


def test_find_license_files_on_a_case_sensitive_directory(tmp_path: Path) -> None:
    if not case_sensitive(tmp_path):
        pytest.skip("file system cannot hold LICENSE and License side by side")
    (tmp_path / "License").write_text("other", encoding="utf-8")
    (tmp_path / "LICENSE").write_text("MIT", encoding="utf-8")
    (tmp_path / "license").write_text("other", encoding="utf-8")
    found = [p.name for p in find_license_files(tmp_path)]
    assert found == ["LICENSE", "License", "license"]


def _entry(name: str, location: str | None = None) -> str:
    return claim_entry(f"{name} | Kind: package-file", location)


def test_directory_adapter_matches_the_bytes_core(tmp_path: Path) -> None:
    """Drift guard: a directory and the same files as ``{name: bytes}``
    give identical candidates (CRLF and non-UTF-8 text included)."""
    files = {
        "CITATION.cff": b"cff-version: 1.2.0\r\nlicense: MIT\r\n",
        "codemeta.json": b'\xef\xbb\xbf{"license": "Apache-2.0"}',  # BOM
        "LICENSE": b"MIT License\r\nCopyright \xff 2026\rline\n",
        "LICENCE.txt": b" \n\t",  # whitespace only: no candidate
        "COPYING": b"",  # empty: no candidate
        "COPYRIGHT.md": b"Copyright 2026",
        "README.md": b"# not a license",
    }
    for name, raw in files.items():
        (tmp_path / name).write_bytes(raw)

    from_dir = collect_license_candidates(tmp_path)

    assert from_dir == license_candidates_from_members(files)
    assert _rows(from_dir) == [
        ("MIT", _entry("CITATION.cff", "license"), "CITATION.cff"),
        ("Apache-2.0", _entry("codemeta.json", "license"), "codemeta.json"),
        ("MIT License\nCopyright \ufffd 2026\nline\n", _entry("LICENSE"), "LICENSE"),
        ("Copyright 2026", _entry("COPYRIGHT.md"), "COPYRIGHT.md"),
    ]
    # From an archive, each file is named inside it.
    in_archive = license_candidates_from_members(files, "p-1.0.tar.gz")
    assert [c.file for c in in_archive] == [
        "p-1.0.tar.gz:CITATION.cff",
        "p-1.0.tar.gz:codemeta.json",
        "p-1.0.tar.gz:LICENSE",
        "p-1.0.tar.gz:COPYRIGHT.md",
    ]


@pytest.mark.parametrize(
    ("codemeta", "said"),
    [
        (b"[]", "not a JSON object for license files [json-malformed]"),
        (b'"MIT"', "not a JSON object for license files [json-malformed]"),
        (b"3", "not a JSON object for license files [json-malformed]"),
        (b"null", "not a JSON object for license files [json-malformed]"),
        (b"{", "not valid JSON for license files; "),
        (b'{"license": "\xff"}', "could not read for license files; not UTF-8"),
        (
            b'{"license": "MIT", "n": ' + b"9" * 5000 + b"}",
            "JSON not parsed for license files; an integer of too many digits "
            "[json-malformed]",
        ),
        (
            b"[" * 250_000,
            "JSON not parsed for license files; arrays and objects nested too "
            "deeply [json-malformed]",
        ),
    ],
    ids=["list", "text", "number", "null", "syntax", "latin-1", "digits", "deep"],
)
def test_a_codemeta_json_that_gives_no_object_states_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], codemeta: bytes, said: str
) -> None:
    """Skipped with one ``WARNING:``, however often it is read; the other
    sources are read."""
    configure_logging()
    files = {"codemeta.json": codemeta, "LICENSE": b"MIT\n"}
    for name, raw in files.items():
        (tmp_path / name).write_bytes(raw)
    expected = [("MIT\n", _entry("LICENSE"), "LICENSE")]
    assert _rows(collect_license_candidates(tmp_path)) == expected
    again = license_candidates_from_members(files, project=tmp_path)
    assert _rows(again) == expected
    (line,) = capsys.readouterr().err.splitlines()
    assert line.startswith(f"WARNING: FILE=codemeta.json: {said}")
    license_candidates_from_members(files, "p-1.0.tar.gz")
    assert "FILE=p-1.0.tar.gz:codemeta.json: " in capsys.readouterr().err


def test_each_project_with_a_broken_codemeta_json_is_said_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two projects whose files are alike, each read twice."""
    configure_logging()
    for name in ("p", "q"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "codemeta.json").write_bytes(b"{")
    for name in ("p", "q", "p", "q"):
        collect_license_candidates(tmp_path / name)
    assert len(capsys.readouterr().err.splitlines()) == 2


def test_an_absent_codemeta_json_is_silent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging()
    (tmp_path / "LICENSE").write_bytes(b"MIT\n")
    assert len(collect_license_candidates(tmp_path)) == 1
    assert not capsys.readouterr().err


_OUTSIDE = "could not read for license files; outside the project directory"


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
@pytest.mark.parametrize(
    "target",
    ["project/docs", "outside", "PROJECT/docs"],
    ids=["inside", "outside", "inside-other-case"],
)
def test_a_licence_symlink_is_read_only_inside_the_project(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, target: str
) -> None:
    """A licence source is read through a symlink only when it resolves
    inside the project (by identity too: a case-insensitive file system
    spells the project two ways); one out of it is not read -- its notice
    is no one's in this project -- with one ``WARNING:``. A dangling one has
    its own."""
    project = tmp_path / "project"
    (project / "docs").mkdir(parents=True)
    (tmp_path / "outside").mkdir()
    folded = target.startswith("PROJECT")
    if folded and case_sensitive(tmp_path):
        pytest.skip("file system is case-sensitive")
    real = tmp_path / target.lower() / "LICENSE.txt"
    real.write_text("Copyright (c) 2026 Somebody Else\n", encoding="utf-8")
    (project / "LICENSE").symlink_to(tmp_path / target / "LICENSE.txt")
    (project / "CITATION.cff").symlink_to(tmp_path / "outside" / "missing")
    with caplog.at_level(logging.WARNING):
        members = read_license_members(project)
        assert read_license_members(project) == members  # warned once
    inside = target != "outside"
    assert list(members) == (["LICENSE"] if inside else [])
    dangling = "could not read for license files; dangling link"
    said = [] if inside else [f"FILE=LICENSE: {_OUTSIDE}"]
    assert caplog.messages == [f"FILE=CITATION.cff: {dangling}", *said]


@pytest.mark.parametrize(
    ("fault", "where", "expected"),
    [
        ("unreadable", "no-root", "LICENSE"),
        ("over-cap", "no-root", "LICENSE"),
        # Outside a root the read itself is refused, so never over the cap.
        ("unreadable", "outside-root", "LICENSE"),
        ("unreadable", "shown", "pkg-1.0.dist-info/LICENSE"),
        ("over-cap", "shown", "pkg-1.0.dist-info/LICENSE"),
    ],
)
def test_a_licence_file_not_below_a_root_is_named_without_its_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    fault: str,
    where: str,
    expected: str,
) -> None:
    """A file unreadable or over the cap with no project to be relative to
    (no *root*, or one outside it) is named by its file name, or by *shown*:
    never by the absolute directory of this machine."""
    (tmp_path / "project").mkdir()
    licence = tmp_path / "elsewhere" / "LICENSE"
    licence.parent.mkdir()
    licence.write_bytes(b"x" * (LICENSE_FILE_MAX_BYTES + 1))
    root = tmp_path / "project" if where == "outside-root" else None
    shown = expected if where == "shown" else None
    refused = fault == "unreadable"
    if refused:
        licence.write_text("MIT\n", encoding="utf-8")
    # Outside a root, the read itself refuses the file.
    denied = deny(licence, "open", monkeypatch) if refused and root is None else None
    with caplog.at_level(logging.WARNING), denied or contextlib.nullcontext():
        assert read_license_file(licence, root, shown=shown) is None
    (message,) = caplog.messages
    assert message.startswith(f"FILE={expected}: ")
    assert str(tmp_path) not in message
    assert ("larger than" in message) == (fault == "over-cap")


def test_two_projects_licence_files_over_the_cap_are_each_warned_about(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The once-per-file memory keys the file, not the name shown: two
    projects each with a ``LICENSE`` over the cap get a warning each."""
    for name in ("one", "two"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "LICENSE").write_bytes(b"x" * (LICENSE_FILE_MAX_BYTES + 1))
    with caplog.at_level(logging.WARNING):
        for name in ("one", "two"):
            assert not read_license_members(tmp_path / name)
    assert caplog.messages == 2 * [
        "FILE=LICENSE: larger than the 1048576-byte license-detection cap; not read, "
        "so Pitloom concludes no licence"
    ]


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
def test_a_licence_symlink_loop_is_left_to_the_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A symlink loop does not resolve: not called outside the project,
    and not read."""
    (tmp_path / "CITATION.cff").symlink_to(tmp_path / "CITATION.cff")
    with caplog.at_level(logging.WARNING):
        assert not read_license_members(tmp_path)
    assert not [m for m in caplog.messages if _OUTSIDE in m]


class _ReadSpy:
    """A file handle recording the size of every ``read()``."""

    def __init__(self, fh: IO[bytes], sizes: list[int]) -> None:
        self._fh = fh
        self._sizes = sizes

    def __enter__(self) -> _ReadSpy:
        return self

    def __exit__(self, *exc: object) -> None:
        self._fh.close()

    def read(self, size: int = -1) -> bytes:
        self._sizes.append(size)
        return self._fh.read(size)


@pytest.mark.parametrize(
    ("name", "head", "candidate"),
    [
        ("LICENSE", b"MIT License\n", None),
        (
            "CITATION.cff",
            b"license: MIT\n",
            ("MIT", _entry("CITATION.cff", "license"), "CITATION.cff"),
        ),
    ],
    ids=["license", "citation-cff"],
)
@pytest.mark.parametrize("over", [0, 1], ids=["at-cap", "cap+1"])
def test_detection_input_over_cap_is_skipped_with_one_warning(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    name: str,
    head: bytes,
    candidate: tuple[str, str] | None,
    over: int,
) -> None:
    """Over the cap, a detection input is skipped with one ``WARNING:``
    naming it (not one per read), read no further than one byte past the
    cap; the next licence file is still used. Exactly at the cap is
    read."""
    assert LICENSE_FILE_MAX_BYTES == 1024 * 1024
    raw = head + b"#" * (LICENSE_FILE_MAX_BYTES + over - len(head))
    (tmp_path / name).write_bytes(raw)
    (tmp_path / "COPYING").write_text("GPL", encoding="utf-8")
    sizes: list[int] = []

    def spy_open(path: Path, root: Path) -> _ReadSpy:
        return _ReadSpy(open_inside(path, root), sizes)

    with (
        caplog.at_level(logging.WARNING),
        patch.object(
            _license_detect, "open_inside", autospec=True, side_effect=spy_open
        ),
    ):
        found = collect_license_candidates(tmp_path)
        # One run reads a project more than once: still one WARNING:.
        assert collect_license_candidates(tmp_path) == found

    assert sizes and all(0 <= size <= LICENSE_FILE_MAX_BYTES + 1 for size in sizes)
    kept = candidate or (raw.decode(), _entry(name), name)
    assert _rows(found) == ([] if over else [kept]) + [
        ("GPL", _entry("COPYING"), "COPYING")
    ]
    warnings = [r.getMessage() for r in caplog.records]
    if not over:
        assert not warnings
        return
    assert len(warnings) == 1
    assert warnings[0].startswith(f"FILE={name}: ")  # below its project
    assert str(tmp_path) not in warnings[0]
    assert f"larger than the {LICENSE_FILE_MAX_BYTES}-byte" in warnings[0]
