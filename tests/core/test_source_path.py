# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.source_path`: how provenance names a file
read from disk. Below the root: its parts as listed, ``/``-joined; anywhere
else: its name alone; never absolute, never a ``..``, never empty.

Two behaviours are as built, owner to confirm: the root of a file given
alone (the current directory) and ``.`` for a path with no last part.

See also: tests/id_registry/test_keys.py (the same mechanism as a registry
path key, Windows spellings included).
"""

from __future__ import annotations

import ntpath
import os
import sys
import unicodedata
from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath

import pytest

from pitloom._loom_caller import cwd_relative_label
from pitloom.core import file_identity
from pitloom.core import source_path as sp
from pitloom.core.path_below import below, nfc
from pitloom.core.source_path import (
    label_names,
    single_file_names,
    single_file_source,
    source_names,
    source_path,
)
from pitloom.id_registry import path_key
from tests.registry_helpers import make_registry

pytestmark = pytest.mark.platform

_POSIX = sys.platform != "win32"
_needs_symlinks = pytest.mark.skipif(not _POSIX, reason="symlinks: POSIX only")
_NFC = unicodedata.normalize("NFC", "caf\u00e9.py")
_NFD = unicodedata.normalize("NFD", _NFC)


@pytest.fixture(name="root")
def root_fixture(tmp_path: Path) -> Path:
    """A project ``proj`` with ``src/pk/a.py``, beside ``other/a.py``."""
    (tmp_path / "proj" / "src" / "pk").mkdir(parents=True)
    (tmp_path / "proj" / "src" / "pk" / "a.py").write_bytes(b"")
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "a.py").write_bytes(b"")
    return tmp_path / "proj"


def _clean(text: str, *leaks: Path) -> bool:
    """Whether *text* is no machine path: not absolute in either flavour,
    no drive, no ``..`` part, not empty, none of *leaks*."""
    return bool(
        text
        and not os.path.isabs(text)
        and not ntpath.isabs(text)
        and not ntpath.splitdrive(text)[0]
        and ".." not in text.split("/")
        and not any(str(leak) in text or leak.as_posix() in text for leak in leaks)
    )


def test_inside_is_relative_and_outside_is_the_name(root: Path) -> None:
    inside, outside = root / "src" / "pk" / "a.py", root.parent / "other" / "a.py"
    assert source_path(inside, PurePath(root)) == "src/pk/a.py"
    assert source_path(str(inside), PurePath(root)) == "src/pk/a.py"
    assert source_path(outside, PurePath(root)) == "a.py"
    assert source_path(inside, None) == "a.py"
    assert source_path(root, PurePath(root)) == "."
    assert source_path(root / "missing" / "x.json", PurePath(root)) == "missing/x.json"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("src/../../other/a.py", "a.py"),
        ("src/pk/../pk/a.py", "src/pk/a.py"),
    ],
    ids=["leaves", "stays"],
)
def test_a_parent_step_never_reaches_the_text(
    root: Path, typed: str, expected: str
) -> None:
    """``..`` is collapsed before the root is judged: a path leaving the
    root is outside (its name alone, no sibling directory named)."""
    found = source_path(root / typed, PurePath(root))
    assert found == expected
    assert _clean(found, root.parent)
    assert source_path(root / "..", PurePath(root)) == root.parent.name


def test_a_relative_path_is_judged_against_the_root_not_the_cwd(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same file, typed from the root and from a sub-directory, has
    one name."""
    monkeypatch.chdir(root)
    from_root = source_path("src/pk/a.py", PurePath(root))
    monkeypatch.chdir(root / "src")
    assert source_path("pk/a.py", PurePath(root)) == from_root == "src/pk/a.py"
    assert source_path("../../other/a.py", PurePath(root)) == "a.py"


@_needs_symlinks
def test_the_root_is_found_by_identity(root: Path) -> None:
    """A root reached through a symbolic link is the root, whichever of
    the two spells the file (macOS ``/tmp`` is ``/private/tmp``)."""
    link = root.parent / "link"
    link.symlink_to(root, target_is_directory=True)
    real = Path(os.path.realpath(root))
    assert source_path(link / "src" / "pk" / "a.py", PurePath(real)) == "src/pk/a.py"
    assert source_path(real / "src" / "pk" / "a.py", PurePath(link)) == "src/pk/a.py"


def test_a_part_is_spelt_as_its_directory_lists_it(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``SRC/pk/a.py`` typed for the listed ``src``: by the file system on
    a case-insensitive one; on a case-sensitive one, through a hard link
    the listing hides. The typed case never reaches the text."""
    typed = root / "src" / "pk" / "A.py"
    try:
        os.link(root / "src" / "pk" / "a.py", typed)
    except FileExistsError:  # case-insensitive: already the same name
        pass
    except OSError:
        pytest.skip("hard links unavailable on this file system")
    real = os.listdir
    monkeypatch.setattr(
        file_identity, "_listdir", lambda d: [n for n in real(d) if n != "A.py"]
    )
    assert source_path(typed, PurePath(root)) == "src/pk/a.py"


def _backslash_file(directory: Path) -> Path:
    """A file really named ``c\\d.py`` in *directory*; skips where the file
    system has no such name (Windows reads the backslash as a separator)."""
    path = Path(os.path.join(directory, "c\\d.py"))
    try:
        path.write_bytes(b"")
    except OSError:
        pytest.skip("no backslash in a file name on this file system")
    if "c\\d.py" not in os.listdir(directory):
        pytest.skip("a backslash is a separator on this file system")
    return path


def test_a_backslash_in_a_posix_file_name_stays(root: Path) -> None:
    """A backslash is a name character on POSIX: neither split nor turned
    into ``/``, inside the root and outside it."""
    inside = _backslash_file(root / "src")
    outside = _backslash_file(root.parent / "other")
    assert source_path(inside, PurePath(root)) == "src/c\\d.py"
    assert source_path(outside, PurePath(root)) == "c\\d.py"


def test_the_text_is_nfc_and_agrees_with_the_registry_key(root: Path) -> None:
    """A name stored decomposed is written composed, inside the root and
    outside it, and is the path an ID registry keys the same file by (two
    builders of one path: they must not drift)."""
    (root / _NFD).write_bytes(b"")
    (root.parent / "other" / _NFD).write_bytes(b"")
    listed = next(n for n in os.listdir(root) if n != "src")
    if listed != _NFD:  # the file system stored another form: text level
        assert nfc(_NFD) == _NFC
    assert _NFD != _NFC
    registry = make_registry(project_root=root)
    for typed in (_NFD, _NFC, listed):
        found = source_path(root / typed, PurePath(root))
        assert found == _NFC
        assert found == path_key(registry, root / typed, on_disk=True)
    assert source_path(root.parent / "other" / _NFD, PurePath(root)) == _NFC
    assert source_path(root / "src" / _NFD, PurePath(root)) == f"src/{_NFC}"


@pytest.mark.parametrize(
    "name", ["\udcff.py", "a\udce9b", "\ud800"], ids=["byte", "inside", "lone"]
)
def test_a_lone_surrogate_is_unchanged_and_does_not_raise(
    root: Path, name: str
) -> None:
    """An undecodable byte of a file name (a lone surrogate in the text)
    has no composed form: it stays, inside the root and outside it."""
    assert source_path(root / "src" / name, PurePath(root)) == f"src/{name}"
    assert source_path(root.parent / "other" / name, PurePath(root)) == name


@pytest.mark.parametrize(
    ("path", "name"),
    [
        (PureWindowsPath(r"C:\Users\me\Downloads\ds.json"), "ds.json"),
        (PureWindowsPath(r"\\server\share\models\m.gguf"), "m.gguf"),
        (PureWindowsPath("C:\\"), "."),
        (PureWindowsPath(r"\\server\share"), "."),
        (PureWindowsPath("\\\\server\\share\\"), "."),
        (PureWindowsPath(r"C:\dir\file.txt:stream"), "file.txt:stream"),
        (PurePosixPath("/"), "."),
        (PurePosixPath(".."), "."),
        (PurePosixPath("/home/me/ds.json"), "ds.json"),
        (PurePosixPath("a\\b.json"), "a\\b.json"),
    ],
    ids=[
        "drive",
        "unc",
        "drive-root",
        "share-root",
        "share-root-slash",
        "stream",
        "posix-root",
        "parent",
        "posix",
        "posix-backslash",
    ],
)
def test_the_name_of_a_file_outside(path: PurePath, name: str) -> None:
    """The last part in the path's own flavour (a Windows path dry-run as
    Windows splits it; a POSIX name holding a backslash is one name). As
    built, owner to confirm: ``.`` for a path with no last part."""
    # pylint: disable-next=protected-access
    found = sp._last_part(path)
    assert found == name
    assert found and not ntpath.isabs(found) and not ntpath.splitdrive(found)[0]


@pytest.mark.parametrize(
    ("path", "root", "parts"),
    [
        (r"D:\work\myproj\src\pk\a.py", r"D:\work\myproj", ("src", "pk", "a.py")),
        (r"d:\WORK\myproj\data\ds.json", r"D:\work\myproj", ("data", "ds.json")),
        (r"C:\Users\me\Downloads\ds.json", r"D:\work\myproj", None),
        (r"\\server\share\models\m.gguf", r"D:\work\myproj", None),
        (r"D:\work\myproj-2\a.py", r"D:\work\myproj", None),
    ],
    ids=["inside", "other-case", "other-drive", "unc", "sibling"],
)
def test_windows_paths_below_the_root(
    path: str, root: str, parts: tuple[str, ...] | None
) -> None:
    """Dry-run of the documented examples as Windows spells them: the
    parts below the root join with ``/``; another drive or a share is
    outside."""
    found = below(PureWindowsPath(path), PureWindowsPath(root))
    assert (None if found is None else found[1]) == parts


def test_a_file_given_alone_is_named_from_the_current_directory(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As built, owner to confirm: the root of a single file is the
    current directory."""
    monkeypatch.chdir(root)
    assert single_file_source(root / "src" / "pk" / "a.py") == "src/pk/a.py"
    assert single_file_source("src/pk/a.py") == "src/pk/a.py"
    assert single_file_source(root.parent / "other" / "a.py") == "a.py"
    assert single_file_source("../other/a.py") == "a.py"


def test_no_current_directory_gives_the_name(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A current directory that is gone: the name alone, relative or
    absolute, and no error."""

    def gone() -> str:
        raise FileNotFoundError("cwd")

    monkeypatch.setattr(os, "getcwd", gone)
    assert sp.single_file_root() is None
    assert single_file_source("sub/../data/ds.json") == "ds.json"
    assert single_file_source("..") == "."
    assert single_file_source(root / "src" / "pk" / "a.py") == "a.py"
    assert source_path("sub/x.json", PurePath(root)) == "x.json"


def test_a_name_no_file_can_have_is_still_named(root: Path) -> None:
    """A NUL in the path cannot be resolved: outside, by its name."""
    assert source_path(root.parent / "x" / "a\0b", PurePath(root)) == "a\0b"


@pytest.fixture(name="witness")
def witness_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The current directory with ``dsroot/ds.json``, ``in/ds.json`` (two
    files) and ``in/lnk``, a link to ``dsroot/elsewhere``: the OS opens
    ``in/lnk/../ds.json`` as ``dsroot/ds.json``. Skips with no symlinks."""
    (tmp_path / "dsroot" / "elsewhere").mkdir(parents=True)
    (tmp_path / "in").mkdir()
    (tmp_path / "dsroot" / "ds.json").write_bytes(b"read")
    (tmp_path / "in" / "ds.json").write_bytes(b"other")
    try:
        (tmp_path / "in" / "lnk").symlink_to(
            tmp_path / "dsroot" / "elsewhere", target_is_directory=True
        )
    except OSError:
        pytest.skip("symbolic links unavailable")
    monkeypatch.chdir(tmp_path)
    return tmp_path


_READ = {b"read": "dsroot/ds.json", b"other": "in/ds.json"}


def test_a_parent_step_after_a_link_names_the_file_read(witness: Path) -> None:
    """The name is of the file the OS opens: after a symbolic link a
    ``..`` leaves the link's target on POSIX, the link's own directory on
    Windows. The file is opened here, and its content says which."""
    typed = os.path.join("in", "lnk", "..", "ds.json")
    name = _READ[Path(typed).read_bytes()]
    assert name == ("in/ds.json" if os.name == "nt" else "dsroot/ds.json")
    root = PurePath(os.path.realpath(witness))
    assert source_path(typed, root) == name
    assert source_path(witness / typed, root) == name
    assert single_file_source(typed) == name
    inside = PurePath(root, name).parent
    assert source_path(typed, inside) == "ds.json"
    other = PurePath(root, "dsroot" if inside.name == "in" else "in")
    assert source_path(typed, other) == "ds.json"  # outside: the name alone


@pytest.mark.parametrize("lexical", [True, False], ids=["text", "walked"])
def test_both_ways_of_taking_a_parent_step(
    witness: Path, monkeypatch: pytest.MonkeyPatch, lexical: bool
) -> None:
    """Each branch of the platform switch, on any OS."""
    monkeypatch.setattr(sp, "_LEXICAL_PARENT", lexical)
    typed = os.path.join("in", "lnk", "..", "ds.json")
    plain = os.path.join("in", "ds.json")
    opened = sp._opened  # pylint: disable=protected-access
    assert opened(plain) == plain  # no parent step: as given
    if lexical:
        assert opened(typed) == plain
        assert opened(Path(typed)) == plain
        assert source_path(typed, PurePath(os.path.realpath(witness))) == "in/ds.json"
    else:
        assert opened(typed) == os.path.realpath(typed)
    # A verbatim Win32 path is never collapsed in the text.
    verbatim = os.path.join("\\\\?\\", "..", "ds.json")
    if ".." in PurePath(verbatim).parts:  # as this OS splits it
        assert opened(verbatim) == os.path.realpath(verbatim)
        if os.name != "nt":  # here the two differ for certain
            assert opened(verbatim) != os.path.normpath(verbatim)


def test_the_loom_label_agrees_on_a_parent_step_after_a_link(witness: Path) -> None:
    """Two builders of one name, where both walk the path: the ``loom``
    label and this helper."""
    if os.name == "nt":
        pytest.skip("POSIX: the two helpers take a parent step one way")
    for typed in (
        os.path.join("in", "lnk", "..", "ds.json"),
        str(witness / "in" / "lnk" / ".." / "ds.json"),
        os.path.join("in", "..", "dsroot", "ds.json"),
    ):
        assert single_file_source(typed) == cwd_relative_label(typed)


def _exact_names_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make a name open only under the bytes its directory lists, as a
    Linux file system does: a path whose last part is not listed so has
    no identity, so it is another, absent file."""
    real = file_identity.file_id

    def exact(path: PurePath | str | int) -> file_identity.FileId | None:
        if not isinstance(path, int):
            parent, name = os.path.split(os.fspath(path))
            if name and name not in os.listdir(parent or os.curdir):
                return None
        return real(path)

    monkeypatch.setattr(file_identity, "file_id", exact)


@pytest.fixture(name="one_file_both_forms", params=["as-is", "exact-names"])
def one_file_both_forms_fixture(
    request: pytest.FixtureRequest, root: Path, monkeypatch: pytest.MonkeyPatch
) -> bool:
    """A file stored decomposed in ``src``, beside the root and in the
    root; whether its composed name finds the same file (macOS) or is the
    name of another, absent file (Linux, and here ``exact-names`` on any
    file system)."""
    for directory in (root / "src", root.parent / "other", root):
        (directory / _NFD).write_bytes(b"")
    if _NFD not in os.listdir(root / "src"):
        pytest.skip("the file system does not keep a decomposed name")
    if request.param == "exact-names":
        _exact_names_only(monkeypatch)
        return False
    return (root / "src" / _NFC).is_file()


def test_the_listed_name_is_given_only_when_it_differs(
    root: Path, one_file_both_forms: bool
) -> None:
    """A file stored decomposed, named as it is stored: ``Source``
    composed, ``Listed`` as the directory lists it, inside the root and
    outside it. Typed composed: the same where that opens the file; where
    it is another file, absent, the name as typed and no ``Listed``. A
    file stored composed, a lone surrogate and a root: no ``Listed``."""
    base = PurePath(root)
    inside, outside = root / "src", root.parent / "other"
    stored = source_names(inside / _NFD, base)
    assert unicodedata.normalize("NFC", stored.listed or "") == stored.label
    assert stored == (f"src/{_NFC}", f"src/{_NFD}")
    assert source_names(outside / _NFD, base) == (_NFC, _NFD)
    listed = _NFD if one_file_both_forms else None
    assert source_names(inside / _NFC, base) == (
        f"src/{_NFC}",
        listed and f"src/{listed}",
    )
    assert source_names(outside / _NFC, base) == (_NFC, listed)
    assert source_names(root / "src" / "pk" / "a.py", base) == ("src/pk/a.py", None)
    assert source_names(root.parent / "other" / "a.py", base) == ("a.py", None)
    assert source_names(root / "src" / "\udcff.py", base) == ("src/\udcff.py", None)
    assert source_names(root, base) == (".", None)
    assert source_names(root.anchor, base) == (".", None)


def test_the_listed_name_of_a_file_given_alone(
    root: Path, monkeypatch: pytest.MonkeyPatch, one_file_both_forms: bool
) -> None:
    monkeypatch.chdir(root)
    assert single_file_names(_NFD) == (_NFC, _NFD)
    assert single_file_names(_NFC) == (_NFC, _NFD if one_file_both_forms else None)
    assert single_file_names("src/pk/a.py") == ("src/pk/a.py", None)
    # Never an empty Source, in either form, on either kind of file system.
    assert all(single_file_names(typed).label for typed in (_NFD, _NFC))


def test_a_file_outside_is_named_as_its_directory_lists_it(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The typed case of a file outside the root does not reach the text:
    by the file system on a case-insensitive one, else through a hard link
    the listing hides."""
    typed = root.parent / "other" / "A.py"
    try:
        os.link(root.parent / "other" / "a.py", typed)
    except FileExistsError:  # case-insensitive: already the same name
        pass
    except OSError:
        pytest.skip("hard links unavailable on this file system")
    real = os.listdir
    monkeypatch.setattr(
        file_identity, "_listdir", lambda d: [n for n in real(d) if n != "A.py"]
    )
    assert source_path(typed, PurePath(root)) == "a.py"


def test_a_writer_s_own_label_in_nfc_with_its_listed_form(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``label_names``: the label a writer already has, composed; the
    listed form only of that very label. An ASCII label never asks the
    disk; a label that names the file another way has no listed form."""
    (root / "src" / _NFD).write_bytes(b"")
    if _NFD not in os.listdir(root / "src"):
        pytest.skip("the file system does not keep a decomposed name")
    base = PurePath(root)
    for typed in (_NFD, _NFC):
        if not (root / "src" / typed).is_file():
            continue  # a file system that opens only the stored form
        found = label_names(f"src/{typed}", root / "src" / typed, base)
        assert found == (f"src/{_NFC}", f"src/{_NFD}")
    # Named by its name alone though it is below the root: not its listed form.
    assert label_names(_NFD, root / "src" / _NFD, base) == (_NFC, None)
    assert label_names(_NFD, root / "src" / _NFD, None) == (_NFC, _NFD)
    monkeypatch.setattr(sp, "source_names", None)  # never called
    assert label_names("src/pk/a.py", root / "src" / _NFD, base) == (
        "src/pk/a.py",
        None,
    )
