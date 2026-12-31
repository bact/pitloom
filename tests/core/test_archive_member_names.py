# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Archive member name normalisation
(:mod:`pitloom.core.archive_member_names`).

See also: tests/extract/test_wheel_member_names.py (``read_wheel`` and the
SBOM), tests/extract/project/test_sdist_member_names.py (sdist archives),
tests/test_archive_member_name_surfaces.py (every wheel and sdist surface).
"""

from __future__ import annotations

import logging
import time
import tracemalloc
import warnings
import zipfile
from pathlib import Path

import pytest

from pitloom.core import archive_member_names
from pitloom.core.archive_member_names import (
    MemberName,
    archive_members,
    is_directory_name,
    normalize_member_name,
    zip_file_members,
)
from pitloom.messages import CodedValueError
from pitloom.messages.wheels import WheelRefused
from tests._raw_archive import write_raw_member

_LOG = logging.getLogger("test.archive_member_names")
_P = "ARCHIVE='a.zip' ENTRY="


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("pkg/mod.py", MemberName("pkg/mod.py", "ok")),
        ("mod.py", MemberName("mod.py", "ok")),
        ("pkg\\mod.py", MemberName("pkg/mod.py", "normalized")),
        ("./pkg/mod.py", MemberName("pkg/mod.py", "normalized")),
        ("././pkg/mod.py", MemberName("pkg/mod.py", "normalized")),
        (".\\pkg\\mod.py", MemberName("pkg/mod.py", "normalized")),
        ("pkg//mod.py", MemberName("pkg/mod.py", "normalized")),
        ("pkg/./mod.py", MemberName("pkg/mod.py", "normalized")),
        ("pkg/...py", MemberName("pkg/...py", "ok")),
        ("pkg/..a/b", MemberName("pkg/..a/b", "ok")),
        ("../evil.py", MemberName("../evil.py", "unsafe")),
        ("pkg/../evil.py", MemberName("pkg/../evil.py", "unsafe")),
        ("pkg/..", MemberName("pkg/..", "unsafe")),
        ("..\\evil.py", MemberName("../evil.py", "unsafe")),
        ("/etc/evil", MemberName("/etc/evil", "unsafe")),
        ("C:/evil.py", MemberName("C:/evil.py", "unsafe")),
        ("C:\\evil.py", MemberName("C:/evil.py", "unsafe")),
        ("./C:/evil.py", MemberName("./C:/evil.py", "unsafe")),
        (".\\C:\\evil.py", MemberName("./C:/evil.py", "unsafe")),
        ("pkg/c:x.py", MemberName("pkg/c:x.py", "ok")),
        ("c:evil.py", MemberName("c:evil.py", "unsafe")),
        ("a:b.py", MemberName("a:b.py", "unsafe")),
        ("\\\\host\\share\\x", MemberName("//host/share/x", "unsafe")),
        ("pkg/mod.py\0.txt", MemberName("pkg/mod.py\0.txt", "unsafe")),
        (".", MemberName(".", "unsafe")),
        ("", MemberName("", "unsafe")),
    ],
)
def test_normalize_member_name(raw: str, expected: MemberName) -> None:
    """One case per boundary: conforming, each non-conforming shape, each
    shape with no install location (never rewritten into a legal path)."""
    assert normalize_member_name(raw) == expected


@pytest.mark.parametrize(
    ("raw", "is_dir"),
    [
        ("pkg/", True),
        ("pkg\\", True),
        ("pkg/.", True),
        ("pkg\\.", True),
        (".", True),
        ("pkg", False),
        ("pkg/x", False),
        ("pkg/.x", False),
    ],
)
def test_is_directory_name(raw: str, is_dir: bool) -> None:
    """``pkg\\`` is a directory on every OS and in every archive kind."""
    assert is_directory_name(raw) is is_dir


@pytest.mark.parametrize(
    ("raws", "names", "messages"),
    [
        (["pkg/mod.py"], ["pkg/mod.py"], []),
        (
            ["pkg\\mod.py"],
            ["pkg/mod.py"],
            [_P + "'pkg\\mod.py': non-conforming name; listed as 'pkg/mod.py'"],
        ),
        (
            ["../evil.py", "pkg/a"],
            ["pkg/a"],
            [_P + "'../evil.py': no safe install location; not listed"],
        ),
        (
            ["pkg/a", "./pkg/a", "pkg\\a"],
            ["pkg/a"],
            [
                _P + "'pkg/a': overwritten by later entry 'pkg\\a'; not listed",
                _P + "'./pkg/a': overwritten by later entry 'pkg\\a'; not listed",
                _P + "'pkg\\a': non-conforming name; listed as 'pkg/a'",
            ],
        ),
        (
            ["pkg/a", "pkg/a"],
            ["pkg/a"],
            [_P + "'pkg/a': overwritten by later entry 'pkg/a'; not listed"],
        ),
        (
            ["pkg", "pkg/sub/mod.py", "pkg/sub"],
            ["pkg/sub/mod.py"],
            [
                _P + "'pkg': also a directory of other entries; not listed",
                _P + "'pkg/sub': also a directory of other entries; not listed",
            ],
        ),
        (["pkg", "pkgx/mod.py"], ["pkg", "pkgx/mod.py"], []),
    ],
)
def test_archive_members_warns_once_per_member(
    caplog: pytest.LogCaptureFixture,
    raws: list[str],
    names: list[str],
    messages: list[str],
) -> None:
    """Exactly one ``WARNING:`` per non-conforming, unsafe, overwritten or
    directory-shadowed member, quoting the raw name; none for a conforming
    one. Of members sharing one install location, the last one in the
    archive (the one an installer leaves behind) is kept."""
    with caplog.at_level(logging.WARNING):
        members = archive_members(
            [(raw, index) for index, raw in enumerate(raws)], "a.zip", _LOG
        )
    assert [name for name, _ in members] == names
    for name, index in members:
        assert index == max(
            i for i, raw in enumerate(raws) if normalize_member_name(raw).name == name
        )
    assert [r.getMessage() for r in caplog.records] == messages


@pytest.mark.parametrize(
    ("raw", "warned"),
    [
        ("./pkg/a", False),
        ("././pkg/a", True),
        (".//pkg/a", True),
        (".\\pkg/a", True),
        ("pkg\\a", True),
    ],
)
def test_archive_members_dot_prefix_ok(
    caplog: pytest.LogCaptureFixture, raw: str, warned: bool
) -> None:
    """With *dot_prefix_ok* (tar), exactly one leading ``./`` is conforming;
    anything else non-conforming still warns."""
    with caplog.at_level(logging.WARNING):
        members = archive_members([(raw, 0)], "a.tar", _LOG, dot_prefix_ok=True)
    assert members == [("pkg/a", 0)]
    assert len(caplog.records) == int(warned)


def test_archive_members_without_logger_is_silent(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``logger=None`` normalises the same way and logs nothing."""
    with caplog.at_level(logging.WARNING):
        members = archive_members([("./a", 0), ("../b", 1)], "a.zip", None)
    assert members == [("a", 0)]
    assert not caplog.records


def test_archive_members_on_duplicate_refuses_before_logging(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """With *on_duplicate*, the first member a later one repeats and the last
    such one (by their raw names) are handed over and its exception raised;
    nothing is logged first, not even for the non-conforming member that
    precedes it. Without a duplicate, it changes nothing."""
    seen: list[tuple[str, str]] = []

    def refuse(raw: str, later: str) -> Exception:
        seen.append((raw, later))
        return LookupError(raw)

    with caplog.at_level(logging.WARNING):
        with pytest.raises(LookupError):
            archive_members(
                [("./x", 0), ("pkg/a", 1), ("pkg\\a", 2)],
                "a.zip",
                _LOG,
                on_duplicate=refuse,
            )
        assert seen == [("pkg/a", "pkg\\a")] and not caplog.records
        kept = archive_members(
            [("./x", 0), ("pkg/a", 1)], "a.zip", _LOG, on_duplicate=refuse
        )
    assert kept == [("x", 0), ("pkg/a", 1)] and len(caplog.records) == 1


def _zip(tmp_path: Path, raws: list[tuple[str, bytes]]) -> Path:
    path = tmp_path / "a.zip"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # zipfile: duplicate name
        with zipfile.ZipFile(path, "w") as zf:
            for raw, data in raws:
                write_raw_member(zf, raw, data)
    return path


def test_zip_file_members_keeps_last_and_reads_its_bytes(tmp_path: Path) -> None:
    """The kept ``ZipInfo`` is the later member's, so hashing it reads the
    bytes an installer leaves behind."""
    path = _zip(tmp_path, [("pkg/a", b"first"), ("pkg\\a", b"second")])
    with zipfile.ZipFile(path) as zf:
        # pylint: disable-next=unbalanced-tuple-unpacking
        ((name, info),) = zip_file_members(zf, "a.zip", _LOG)
        assert (name, zf.read(info)) == ("pkg/a", b"second")


@pytest.mark.parametrize(
    ("data", "logger", "warned"),
    [(b"", _LOG, False), (b"x", _LOG, True), (b"x", None, False)],
)
def test_zip_file_members_directory_entries(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    data: bytes,
    logger: logging.Logger | None,
    warned: bool,
) -> None:
    """A directory entry is skipped; one carrying data warns, since its
    bytes are dropped -- unless no logger is given."""
    path = _zip(tmp_path, [("pkg\\", data), ("pkg/a", b"")])
    with zipfile.ZipFile(path) as zf, caplog.at_level(logging.WARNING):
        members = zip_file_members(zf, "a.zip", logger)
    assert [name for name, _ in members] == ["pkg/a"]
    expected = [_P + "'pkg\\': directory entry carries data; not listed"]
    assert [r.getMessage() for r in caplog.records] == (expected if warned else [])


def test_zip_file_members_ignores_os_converted_filename(tmp_path: Path) -> None:
    """Names come from ``orig_filename``, never the OS-dependent
    ``filename``."""
    path = _zip(tmp_path, [("pkg/mod.py", b"")])
    with zipfile.ZipFile(path) as zf:
        zf.filelist[0].filename = "decoy/from-filename.py"
        members = zip_file_members(zf, "a.zip", _LOG)
    assert [name for name, _ in members] == ["pkg/mod.py"]


def test_a_deep_directory_chain_costs_time_linear_in_its_names() -> None:
    """2000 files, the ``i``-th ``i`` directories deep: every directory is
    listed once, not once per name that passes through it (20 s that way)."""
    names = [("d/" * depth) + f"f{depth}" for depth in range(1, 2001)]
    entries = [(name, None) for name in names]

    start = time.monotonic()
    members = archive_members(entries, "a.zip", None)
    elapsed = time.monotonic() - start

    assert [name for name, _ in members] == names
    assert elapsed < 5  # generous: well under a second when linear


def test_a_name_is_a_directory_of_another_at_any_place_in_the_order(
    caplog: pytest.LogCaptureFixture,
) -> None:
    names = ["a/b", "a", "a-b", "a.b/c", "d/e/f", "d/e", "d", "d/ef", "\U0001f600"]
    kept = archive_members([(name, 0) for name in names], "x.whl", _LOG)
    assert [name for name, _ in kept] == [
        name for name in names if name not in {"a", "d", "d/e"}
    ]
    assert len(caplog.records) == 3


@pytest.mark.parametrize(
    ("cap", "fits", "over", "reason"),
    [
        (
            ("MAX_NAME_CHARS", 4),
            ["a/bc", "a/b"],
            ["a/b", "a/bcd"],
            "4-character archive-member-name",
        ),
        (
            ("MAX_DIRECTORIES", 3),
            ["a/b/c", "a/b/d", "a/e", "f/g"],
            ["a/b/c", "f/g/h"],
            "3-directory archive-directories",
        ),
        (
            ("MAX_DIRECTORY_CHARS", 5),
            ["a/b/c", "a/b/d", "f/g"],
            ["a/b/c", "fg/h"],
            "5-character archive-directory-names",
        ),
    ],
    ids=["name", "directories", "characters"],
)
@pytest.mark.parametrize("archive", ["X.WHL", "x.zip"])
def test_names_over_a_cap_refuse_the_archive(
    monkeypatch: pytest.MonkeyPatch,
    cap: tuple[str, int],
    fits: list[str],
    over: list[str],
    reason: str,
    archive: str,
) -> None:
    monkeypatch.setattr(archive_member_names, *cap)
    kept = archive_members([(name, 0) for name in fits], archive, None)
    assert [name for name, _ in kept] == fits
    with pytest.raises(CodedValueError) as raised:
        archive_members([(name, 0) for name in over], archive, None)
    assert str(raised.value) == (
        f"ARCHIVE='{archive}': larger than the {reason} cap; archive refused"
    )
    assert raised.value.pitloom_code == "over-cap"
    assert isinstance(raised.value, WheelRefused) == (archive == "X.WHL")


def test_a_name_left_out_as_unsafe_is_capped_too() -> None:
    name = "../" + "x" * archive_member_names.MAX_NAME_CHARS
    with pytest.raises(CodedValueError, match="archive-member-name cap"):
        archive_members([(name, 0)], "x.zip", None)


def test_directories_over_a_cap_stop_the_count(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(archive_member_names, "MAX_DIRECTORY_CHARS", 1000)
    names = [f"{i}/" + "a/" * 1000 + "f" for i in range(50)]
    tracemalloc.start()
    try:
        with pytest.raises(CodedValueError):
            archive_member_names.checked_directories(names, "x.zip")
        assert tracemalloc.get_traced_memory()[1] < 5_000_000  # one name's, not all
    finally:
        tracemalloc.stop()
