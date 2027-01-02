# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An installed dependency that is in no folder, or is there twice: in a ZIP
archive on ``sys.path``, given by a finder of its own, or with a later copy.

See also: test_dependency_files_refused.py (one in a folder the system
refuses).
"""

from __future__ import annotations

import errno
import logging
import os
import re
import shutil
import sys
import zipfile
from importlib.metadata import Distribution, DistributionFinder, distribution
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.core_metadata_text import installed_files
from pitloom.core.internal_error import InternalError
from pitloom.extract import env_left_out
from pitloom.extract.env_left_out import refused_record, unread_metadata
from pitloom.messages.metadata import METADATA_REFUSED
from tests._code_records import coded
from tests._installed_dependency import BSD, DEP, INFO, MIT, ROUTES, install
from tests._unreadable import refused
from tests._zip_on_path import zip_on_path

pytestmark = pytest.mark.platform


def _dependency(graph: list[dict[str, Any]]) -> dict[str, Any]:
    (package,) = [
        e for e in graph if e["type"] == "software_Package" and e["name"] == DEP
    ]
    kept = ("name", "comment")
    return {k: v for k, v in package.items() if k in kept or k.startswith("software_")}


@pytest.mark.parametrize("record", [True, False], ids=["record", "no-record"])
@pytest.mark.parametrize("route", ROUTES)
def test_a_zipped_dependency_is_read_as_an_unpacked_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    record: bool,
) -> None:
    site = install(tmp_path / "site", f"Author: Ann\n{MIT}", {"top_level.txt": b"x"})
    if not record:
        (site / INFO / "RECORD").unlink()
    archive = shutil.make_archive(str(tmp_path / "z"), "zip", site)
    with monkeypatch.context() as patch:
        patch.syspath_prepend(str(site))
        (tmp_path / "a").mkdir()
        unpacked = _dependency(ROUTES[route](tmp_path / "a"))
    (tmp_path / "b").mkdir()
    with zip_on_path(monkeypatch, archive):
        listed, _ = installed_files(distribution(DEP))
        assert len(listed) == (3 if record else 0)
        assert _dependency(ROUTES[route](tmp_path / "b")) == unpacked
    assert "author: Source: " in unpacked["comment"] and ": MIT" in unpacked["comment"]
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


@pytest.mark.parametrize("header", [True, False], ids=["header", "no-header"])
@pytest.mark.parametrize("route", ROUTES)
def test_a_licence_file_in_a_zip_is_said_by_every_route(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    header: bool,
) -> None:
    """The rest of what the package states is still read."""
    name = "licenses/LICENSE" if header else "LICENSE"
    site = install(tmp_path / "site", BSD, {name: b"Copyright 2020 Ann\n"})
    archive = shutil.make_archive(str(tmp_path / "z"), "zip", site)
    with zip_on_path(monkeypatch, archive):
        package = _dependency(ROUTES[route](tmp_path))
    assert package["software_packageVersion"] == "1.0"
    assert "BSD" in package["comment"]
    assert package["software_copyrightText"] == "NOASSERTION"
    said = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert said == [
        f"FILE={INFO}/{name}: could not read for license files; not a file on disk"
    ]


@pytest.mark.parametrize("held", [b"", b"\n", None], ids=["empty", "blank", "none"])
@pytest.mark.parametrize("route", ROUTES)
def test_a_zip_without_metadata_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    held: bytes | None,
) -> None:
    site = install(tmp_path / "site", "", {})
    (site / INFO / "METADATA").unlink()
    if held is not None:
        (site / INFO / "METADATA").write_bytes(held)
    archive = shutil.make_archive(str(tmp_path / "z"), "zip", site)
    with zip_on_path(monkeypatch, archive):
        assert _dependency(ROUTES[route](tmp_path))
    assert [code for code, _ in coded(caplog)] == ["text-malformed/no-headers"]


@pytest.mark.parametrize("error", [errno.ELOOP, errno.EIO], ids=["looped", "disk"])
@pytest.mark.parametrize("route", ROUTES)
def test_a_list_of_files_whose_read_ends_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    error: int,
) -> None:
    """``importlib.metadata`` lets these through; it says a refusal is none."""
    site = install(tmp_path / "site", "", {"LICENSE": b"MIT"})
    monkeypatch.syspath_prepend(str(site))
    real = Path.open

    def opened(self: Path, *args: Any, **kwargs: Any) -> Any:
        if self.name == "RECORD":
            raise OSError(error, "no", str(self))
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", opened)
    ROUTES[route](tmp_path)
    ((code, line),) = coded(caplog)
    assert code == "installed-metadata-unusable/package"
    assert line.startswith(f"FILE={site / INFO / 'RECORD'}: list of installed files: ")


class _Placed(Distribution):
    """A distribution of a finder that is not Python's: *place* is what it
    says of where a file is, *texts* its files; an exception is raised."""

    def __init__(self, place: Any, texts: dict[str, Any] | None = None) -> None:
        self._place = place
        self._texts = {"RECORD": "x.py,,\n"} if texts is None else texts

    @staticmethod
    def _given(value: Any) -> Any:
        if isinstance(value, BaseException):
            raise value
        return value

    def read_text(self, filename: str) -> Any:
        return self._given(self._texts.get(filename))

    def locate_file(self, path: Any) -> Any:
        place = self._place(path) if callable(self._place) else self._place
        return self._given(place)


@pytest.mark.parametrize(
    ("place", "there"),
    [
        (None, False),
        (KeyError("x"), False),
        (NotImplementedError(), False),
        (PermissionError(13, "no"), False),
        (__file__, True),
        (Path(__file__), True),
        (os.fsencode(__file__), True),
    ],
    ids=["none", "error", "not-implemented", "refused", "text", "path", "bytes"],
)
def test_a_file_a_finder_cannot_place_is_not_there(place: Any, there: bool) -> None:
    found, partial = installed_files(_Placed(place))
    assert [str(one) for one in found] == (["x.py"] if there else [])
    assert not partial


def test_only_rows_that_may_tell_something_are_looked_for_on_the_disk() -> None:
    """Of the files outside the ``.dist-info``, up to the first that is there.
    A package of 14,593 files took 0.25 s, for the 8 in its ``.dist-info``."""
    asked: list[str] = []

    def place(path: Any) -> str | None:
        asked.append(str(path))
        return None if str(path) in {"gone.py", "x\ufffd.py"} else __file__

    own = [f"x-1.dist-info/{name}" for name in ("LICENSE", "RECORD")]
    rows = ["gone.py", "a.py", "b.py", own[0], "x\ufffd.py", "c.py", "d.py", own[1]]
    record = "".join(f"{row},,\n" for row in rows)
    found, partial = installed_files(_Placed(place, {"RECORD": record}))
    assert [str(one) for one in found] == ["a.py", *own]
    assert asked == ["gone.py", "a.py", own[0], "x\ufffd.py", own[1]]
    assert not partial


@pytest.mark.parametrize(
    "row", ["b,c.py,h,1", '"b\nc.py",,', "\ufffd.py,,"], ids=["comma", "lines", "byte"]
)
def test_a_damaged_row_after_a_file_that_is_there_is_still_seen(row: str) -> None:
    """With no row of a ``.dist-info``, it may be the one of it."""
    placed = _Placed(
        lambda path: __file__ if str(path) == "a.py" else None,
        {"RECORD": f"a.py,,\n{row}\n"},
    )
    found, partial = installed_files(placed)
    assert ([str(one) for one in found], partial) == (["a.py"], True)


def test_a_bug_while_a_file_is_placed_ends_the_run() -> None:
    with pytest.raises(InternalError):
        installed_files(_Placed(InternalError("bug")))


#: What a finder says of where a file is. The last three are no path.
_PLACES: dict[str, Any] = {
    "none": None,
    "bytes": lambda name: os.fsencode(os.path.abspath(name)),
    "text": lambda name: os.path.abspath(name),  # pylint: disable=unnecessary-lambda
    "relative": str,
    "attribute-error": AttributeError("x"),
    "not-implemented": NotImplementedError(),
    "value-error": ValueError("x"),
    "zip": lambda name: zipfile.Path("z.zip", str(name)),
    "number": 1,
}
_METADATA = f"Metadata-Version: 2.4\nName: {DEP}\nVersion: 1.0\n"
#: What a finder gives as the text of a file, and the code said of it.
_TEXTS: dict[str, tuple[Any, bool]] = {
    "good": (None, False),
    "raises": (ValueError("x"), True),
    "attribute-error": (AttributeError("x"), True),
    "disk": (OSError(errno.EIO, "x"), True),
    "bytes": (b"x", True),
    "encrypted": (RuntimeError("password required"), True),
    "compression": (NotImplementedError("compression"), True),
}


@pytest.mark.parametrize("file", ["METADATA", "RECORD"])
@pytest.mark.parametrize("held", _TEXTS)
@pytest.mark.parametrize("place", _PLACES)
@pytest.mark.parametrize("route", ROUTES)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_no_finder_ends_a_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    place: str,
    held: str,
    file: str,
) -> None:
    """The current directory holds a refused package of the same name, which a
    finder that gives no path does not blame."""
    bad, said = _TEXTS[held]
    texts = {"METADATA": _METADATA, "RECORD": f"{INFO}/METADATA,,\n"}
    if said:
        texts[file] = bad
    found = _Placed(_PLACES[place], texts)

    class _Finder(DistributionFinder):
        def find_spec(self, *_args: Any, **_kwargs: Any) -> None:
            """No module is of this finder."""

        def find_distributions(self, context: Any = None) -> list[Distribution]:
            return [found] if context.name == DEP else []

    with zipfile.ZipFile(tmp_path / "z.zip", "w") as archive:
        archive.writestr(f"{INFO}/METADATA", _METADATA)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "meta_path", [_Finder(), *sys.meta_path])
    assert _dependency(ROUTES[route](tmp_path))
    code = "record" if file == "RECORD" else "no-headers"
    assert [c for c, _ in coded(caplog)] == [f"text-malformed/{code}"] * said


@pytest.mark.parametrize("ask", [refused_record, unread_metadata])
def test_the_current_directory_is_of_no_finder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ask: Any
) -> None:
    """``os.listdir(None)`` lists it."""
    install(tmp_path, "", {})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        env_left_out, "installed_distribution", lambda _name: _Placed(None)
    )
    with refused(tmp_path / INFO, monkeypatch):
        assert ask(DEP) is None


def test_a_single_file_egg_info_has_no_list_of_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ``RECORD`` beside it is not its own."""
    (tmp_path / "loomdep-1.0.egg-info").write_bytes(_METADATA.encode())
    (tmp_path / "RECORD").write_bytes(b"")
    monkeypatch.syspath_prepend(str(tmp_path))
    with refused(tmp_path / "RECORD", monkeypatch):
        assert refused_record(DEP) is None


@pytest.mark.parametrize("bug", [False, True], ids=["finder", "bug"])
def test_an_error_while_a_finder_lists_its_files(bug: bool) -> None:
    """Python asks the finder's own text again without a ``RECORD``."""

    class _Files(_Placed):
        @property
        def files(self) -> Any:
            """Not Python's."""
            raise InternalError("bug") if bug else LookupError("x")

    if bug:
        with pytest.raises(InternalError):
            installed_files(_Files(None, {}))
    else:
        assert installed_files(_Files(None, {})) == ([], False)


@pytest.mark.parametrize("refuse_first", [False, True], ids=["later", "in-use"])
@pytest.mark.parametrize(
    "first", ["folder", "folder-older", "zip"], ids=lambda one: f"first-{one}"
)
def test_only_the_copy_in_use_is_blamed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, first: str, refuse_first: bool
) -> None:
    """Two copies on ``sys.path``, one refused: ``importlib.metadata`` reads
    the first and no other."""
    info = "loomdep-0.9.dist-info" if first == "folder-older" else INFO
    used, later = (install(tmp_path / name, "", {}) for name in ("used", "later"))
    (used / INFO).rename(used / info)
    (used / info / "RECORD").unlink()
    if refuse_first:
        (used / info / "RECORD").write_bytes(b"")
    monkeypatch.syspath_prepend(str(later))
    place = used
    if first == "zip":
        place = Path(shutil.make_archive(str(tmp_path / "z"), "zip", used))
    with zip_on_path(monkeypatch, str(place)):
        for file, ask in (("RECORD", refused_record), ("METADATA", unread_metadata)):
            target = used / info / file if refuse_first else later / INFO / file
            with refused(target, monkeypatch):
                found: Any = ask(DEP)
            if first == "zip" or not refuse_first:
                assert found is None
            elif file == "RECORD":
                assert found == target
            else:
                assert found == (target, METADATA_REFUSED)


@pytest.mark.parametrize("backwards", [False, True])
def test_of_two_versions_in_one_folder_the_one_in_use_is_blamed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, backwards: bool
) -> None:
    """An upgrade that left the old ``.dist-info``: the first listed is used."""
    old = "loomdep-0.9.dist-info"
    site = install(tmp_path, "", {})
    (site / INFO).rename(site / old)
    text = (site / old / "METADATA").read_bytes()
    (site / old / "METADATA").write_bytes(text.replace(b"1.0", b"0.9"))
    install(tmp_path, "", {})
    real = os.listdir

    def listed(path: Any = ".") -> list[str]:
        return sorted(real(path), reverse=backwards)

    monkeypatch.setattr(os, "listdir", listed)
    monkeypatch.syspath_prepend(str(site))
    used, other = (INFO, old) if backwards else (old, INFO)
    assert used == f"{DEP}-{distribution(DEP).version}.dist-info"
    for info, blamed in ((used, site / used / "RECORD"), (other, None)):
        with refused(site / info / "RECORD", monkeypatch):
            assert refused_record(DEP) == blamed


def test_a_folder_of_another_package_is_not_blamed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Though it is listed before the one in use."""
    misnamed = "loomdep-0.9.dist-info"
    site = install(tmp_path, "", {})
    (site / INFO).rename(site / misnamed)
    file = site / misnamed / "METADATA"
    file.write_bytes(re.sub(rb"(?m)^Name: .*$", b"Name: other", file.read_bytes()))
    install(tmp_path, "", {})
    real = os.listdir
    monkeypatch.setattr(os, "listdir", lambda path=".": sorted(real(path)))
    monkeypatch.syspath_prepend(str(site))
    assert sorted((misnamed, INFO)) == [misnamed, INFO]
    with refused(site / INFO / "RECORD", monkeypatch):
        assert refused_record(DEP) == site / INFO / "RECORD"
