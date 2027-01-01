# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file in words of its own beside what else states a licence, and
the file a ``license.file`` table names.

See also: tests/assemble/test_license_files_said.py (such a file alone) and
tests/assemble/test_dependency_own_licence_text.py (a dependency's).
"""

from __future__ import annotations

import logging
import posixpath
from pathlib import Path

import pytest

from pitloom.core.license_text_ref import text_ref
from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES
from pitloom.extract._license_root import RootLicences, read_root_licences
from pitloom.extract._license_words import names_a_licence
from pitloom.extract.project import read_project
from pitloom.logging_config import CODE_ATTR
from tests._lfs import lfs_pointer_bytes
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    ROUTES,
    Said,
    Sources,
    said,
    write_project,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_OWN = (
    b"ACME Software Terms\n\nYou may look at this software on Tuesdays, when the "
    b"office is open. You may not feed it after midnight. Any use on a Wednesday "
    b"needs a letter from the president of ACME, signed twice.\n"
)
_OWN_TEXT = _OWN.decode().strip()
_REF = text_ref(_OWN_TEXT)
#: The usual file beside ``LICENSE-MIT`` and ``LICENSE-APACHE``.
_EITHER = (
    b"Licensed under either of\n\n"
    b" * Apache License, Version 2.0 (LICENSE-APACHE)\n"
    b" * MIT license (LICENSE-MIT)\n\n"
    b"at your option.\n\n"
    b"Unless you explicitly state otherwise, any contribution intentionally\n"
    b"submitted for inclusion in the work by you shall be dual licensed as\n"
    b"above, without any additional terms or conditions.\n"
)
_BOTH = {"LICENSE-APACHE": APACHE_TEXT, "LICENSE-MIT": MIT_TEXT}
#: Two licences hold this wording of the Apache grant.
_GRANT = (
    b'Licensed under the Apache License, Version 2.0 (the "License");\n'
    b"you may not use this file except in compliance with the License.\n"
    b"You may obtain a copy of the License at the usual place.\n"
)
_TIE = "matches several licences alike (SHL-0.5, SHL-0.51); none read from it"
_READ = "licence file read as {}"
_NONE = "licence file names no licence; none read from it"
_NAMES = "licence file names licences but holds the text of none; none read from it"
_OPEN = "no known licence's text; none read from it, and none concluded beside {}"
_BLOCKS = _OPEN.format("MIT")
_DECLARED = f"no known licence's text; declared as {_REF}"
_CUSTOM = f"{_DECLARED}, none concluded"
_NOT_TEXT = (
    "licence file is not plain UTF-8 text; no licence read from it, "
    "so Pitloom concludes no licence"
)
_POINTER = (
    "Git LFS pointer, not the licence text; no licence read from it, "
    "so Pitloom concludes no licence; "
    "run 'git lfs pull' and generate again"
)


def _folded(text: bytes) -> str:
    """The ``License`` header a build backend writes of the file *text*."""
    return "License: " + text.decode().strip().replace("\n", "\n        ") + "\n"


def _text(value: str) -> tuple[str, str]:
    return f'license = {{text = "{value}"}}\n', f"License: {value}\n"


def _table(file: str) -> str:
    return f'license = {{file = "{file}"}}\n'


def _lines(caplog: pytest.LogCaptureFixture) -> dict[str, str]:
    """By file, the line on it, which is one."""
    found: dict[str, str] = {}
    for record in caplog.records:
        shown, _, text = record.getMessage().partition(": ")
        code = str(getattr(record, CODE_ATTR, ""))
        other = code.startswith(("license-conflict", "lfs-pointer"))
        if record.levelno >= logging.INFO and shown.startswith("FILE=") and not other:
            name = shown.removeprefix("FILE=").rpartition(":")[2]
            assert name not in found
            found[name] = text
    return found


@pytest.mark.parametrize("route", ["directory", "hook", "sdist"])
@pytest.mark.parametrize(
    ("stated", "files", "declared", "concluded", "lines"),
    [
        (
            ("", ""),
            {"LICENSE": _OWN, "LICENSE-APACHE": APACHE_TEXT},
            ["Apache-2.0"],
            [],
            {
                "LICENSE": _OPEN.format("Apache-2.0"),
                "LICENSE-APACHE": _READ.format("Apache-2.0"),
            },
        ),
        # it may be further terms of the licence stated
        (
            _text("Apache-2.0"),
            {"LICENSE": _OWN, "LICENSE-APACHE": APACHE_TEXT},
            ["Apache-2.0"],
            [],
            {
                "LICENSE": _OPEN.format("Apache-2.0"),
                "LICENSE-APACHE": _READ.format("Apache-2.0"),
            },
        ),
        (
            ("", ""),
            {"LICENSE": _EITHER, **_BOTH},
            ["Apache-2.0", "MIT"],
            [],
            {
                "LICENSE": f"{_NAMES}, and none concluded",
                "LICENSE-APACHE": _READ.format("Apache-2.0"),
                "LICENSE-MIT": _READ.format("MIT"),
            },
        ),
        (
            _text("MIT OR Apache-2.0"),
            {"LICENSE": _EITHER},
            ["Apache-2.0 OR MIT"],
            ["Apache-2.0 OR MIT"],
            {"LICENSE": _NAMES},
        ),
        # a sidecar is of one other file
        (
            _text("MIT"),
            {
                "LICENSE": MIT_TEXT,
                "uv.lock.license": b"SPDX-License-Identifier: CC0-1.0\n",
            },
            ["MIT"],
            ["MIT"],
            {"LICENSE": _READ.format("MIT")},
        ),
        (
            ("", ""),
            {"logo.png.license": b"SPDX-License-Identifier: CC0-1.0\n"},
            [],
            [],
            {},
        ),
    ],
    ids=["own", "own-stated", "either", "either-stated", "sidecar", "sidecar-alone"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_own_words_beside_other_files(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    stated: tuple[str, str],
    files: dict[str, bytes],
    declared: list[str],
    concluded: list[str],
    lines: dict[str, str],
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, Sources(*stated, files)))
    assert (found.declared, found.concluded) == (declared, concluded)
    assert _lines(caplog) == lines


@pytest.mark.parametrize(
    ("stated", "text", "line"),
    [
        ("AGPL-3.0-only", b"Released under the AGPLv3.\n", _NAMES),
        ("CC-BY-SA-4.0", b"Under CC BY-SA 4.0. Ask Ann.\n", _NAMES),
        ("MIT", b"Copyright (c) 2020 Ann Example\n", _NONE),
    ],
)
def test_the_line_of_a_file_that_names_the_licence_concluded(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    stated: str,
    text: bytes,
    line: str,
) -> None:
    sources = Sources(f'license = "{stated}"\n', "", {"LICENSE": text})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES["directory"](tmp_path, sources))
    assert found.concluded == [stated]
    assert _lines(caplog) == {"LICENSE": line}


@pytest.mark.parametrize("route", ["directory", "hook", "sdist"])
@pytest.mark.parametrize(
    ("value", "stays"),
    [
        *((one, True) for one in ("GPL", "LGPL", "GNU GPL", "BSD", "Apache")),
        ("GPL or commercial", True),
        ("Dual", False),
        ("See LICENSE", False),
        ("UNKNOWN", False),
    ],
)
def test_a_value_that_tells_of_a_licence_stays(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    value: str,
    stays: bool,
) -> None:
    sources = Sources(*_text(value), {"LICENSE": _OWN})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert found == Said([value if stays else _OWN_TEXT], [], None, [])
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert ("metadata-no-effect/placeholder" in codes) is (value == "UNKNOWN")
    assert ("metadata-no-effect/no-license-named" in codes) is (
        value in ("Dual", "See LICENSE")
    )


@pytest.mark.parametrize("route", ["directory", "hook", "sdist"])
@pytest.mark.parametrize(
    ("name", "text", "beside", "lines"),
    [
        ("LICENSE", _OWN, {"FONT-LICENSE.txt": MIT_TEXT}, {"LICENSE": _CUSTOM}),
        ("LICENSE", b"All rights reserved.\n", {"LICENSE-MIT": MIT_TEXT}, {}),
        ("EULA.txt", _OWN, {"LICENSE": MIT_TEXT}, {"EULA.txt": _CUSTOM}),
        ("LICENSE", _OWN, {"COPYING": _OWN + b"And no more.\n"}, {"LICENSE": _CUSTOM}),
        ("EULA.txt", _OWN, {"LICENSE": _OWN + b"And no more.\n"}, {}),
    ],
    ids=["font", "short", "other-name", "two-own", "two-own-other-name"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_text_of_the_named_file_is_declared(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    name: str,
    text: bytes,
    beside: dict[str, bytes],
    lines: dict[str, str],
) -> None:
    ((other, held),) = beside.items()
    sources = Sources(_table(name), _folded(text), {name: text, **beside})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    second = "MIT" if held == MIT_TEXT else held.decode().strip()
    assert found.declared == sorted([text.decode().strip(), second])
    assert not found.concluded
    messages = " ".join(r.getMessage() for r in caplog.records)
    assert "passed over" not in messages
    said_of = _lines(caplog)
    assert other in said_of
    assert lines.items() <= said_of.items()


@pytest.mark.parametrize("route", ["directory", "hook", "sdist"])
@pytest.mark.parametrize(
    ("name", "data", "declared", "line"),
    [
        ("EULA.rtf", b"{\\rtf1\\ansi " + _OWN + b"}", [], _NOT_TEXT),
        ("LICENSE.rtf", b"{\\rtf1\\ansi " + _OWN + b"}", [], _NOT_TEXT),
        ("EULA", _OWN + b"\x07\n", [], _NOT_TEXT),
        ("LICENSE", _OWN + b"\x07\n", [], _NOT_TEXT),
        ("TERMS", lfs_pointer_bytes(MIT_TEXT, eol="\n"), [], _POINTER),
        ("LICENSE", lfs_pointer_bytes(MIT_TEXT, eol="\n"), [], _POINTER),
        ("EULA.txt", _OWN, [_OWN_TEXT], _CUSTOM),
        ("TERMS.txt", MIT_TEXT, ["MIT"], _READ.format("MIT")),
        # a control character in a known licence's words
        ("TERMS", MIT_TEXT + b"\x07\n", ["MIT"], _READ.format("MIT")),
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_named_file_has_its_line_whatever_its_name(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    name: str,
    data: bytes,
    declared: list[str],
    line: str,
) -> None:
    sources = Sources(_table(name), "", {name: data})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert found.declared == declared
    if route == "sdist":  # nobody can pull it
        line = line.partition("; run 'git lfs")[0]
    assert _lines(caplog) == {name: line}


def test_each_project_has_the_line_of_its_own_outcome(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """One file name and text in two projects of one process: a second line
    only where what it gave differs."""
    for number, table in enumerate(["", *_text("MIT")[:1], "", *_text("MIT")[:1]]):
        sources = Sources(table, "", {"LICENSE": _OWN})
        with caplog.at_level(logging.INFO, logger="pitloom"):
            ROUTES["directory"](tmp_path / str(number), sources)
    messages = [r.getMessage() for r in caplog.records]
    of_file = [m for m in messages if m.startswith("FILE=LICENSE: ")]
    assert of_file == [f"FILE=LICENSE: {_CUSTOM}", f"FILE=LICENSE: {_BLOCKS}"]


def _licences(
    root: Path, sources: Sources, *, installed: str = "", concluded: str | None = None
) -> RootLicences:
    """The licences of the project of *sources* at *root*, with *installed*,
    the licence of an ``.egg-info`` beside it, and one a caller *concluded*."""
    write_project(root, sources)
    if installed:
        (root / "demo.egg-info").mkdir()
        (root / "demo.egg-info" / "PKG-INFO").write_bytes(
            b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
            + f"License: {installed}\n".encode()
        )
    metadata = read_project(root)[0]
    metadata.license_concluded = concluded
    return read_root_licences(metadata)


_CLASSIFIERS = 'classifiers = ["License :: Freely Distributable", "License :: {}"]\n'


@pytest.mark.parametrize(
    ("table", "options", "declared", "line"),
    [
        ("", {"concluded": "MIT"}, [], _NONE),
        (_table("LICENSE"), {"concluded": "MIT"}, [_OWN_TEXT], _DECLARED),
        (
            _CLASSIFIERS.format("Free for non-commercial use"),
            {},
            ["Free for non-commercial use", "Freely Distributable"],
            _NONE,
        ),
        (_text("Dual")[0], {"installed": "Terms of ACME"}, ["Dual"], _NONE),
    ],
    ids=["caller", "caller-and-table", "classifiers", "metadata-differs"],
)
def test_own_words_are_not_the_licence(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    table: str,
    options: dict[str, str],
    declared: list[str],
    line: str,
) -> None:
    """Where a caller concludes one, several classifiers are each declared,
    or two statements of the metadata differ."""
    sources = Sources(table, "", {"LICENSE": _OWN})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = _licences(tmp_path / "d", sources, **options)
    assert [one.value.strip() for one in found.declared] == declared
    assert _lines(caplog)["LICENSE"] == line


@pytest.mark.parametrize(
    ("table", "installed"),
    [
        (_text("MIT")[0], "ISC"),
        (_CLASSIFIERS.format("OSI Approved :: MIT License"), ""),
    ],
    ids=["metadata-differs", "classifiers"],
)
def test_a_file_is_not_why_none_is_concluded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, table: str, installed: str
) -> None:
    """The metadata alone leaves the licence open: the line names no licence
    beside the file's."""
    sources = Sources(table, "", {"LICENSE": _GRANT})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = _licences(tmp_path / "d", sources, installed=installed)
    assert found.concluded is None
    assert _lines(caplog)["LICENSE"] == _TIE


@pytest.mark.parametrize(
    ("file", "data", "declared"),
    [
        ("legal/TERMS.txt", MIT_TEXT, ["MIT"]),
        ("./legal/../TERMS", MIT_TEXT, ["MIT"]),
        ("../TERMS", MIT_TEXT, []),
        ("absent.txt", None, []),
        ("legal/BIG.txt", MIT_TEXT + b" " * LICENSE_FILE_MAX_BYTES, []),
    ],
)
def test_the_file_an_sdist_names_is_read_from_it(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    file: str,
    data: bytes | None,
    declared: list[str],
) -> None:
    files = {} if data is None else {posixpath.normpath(file): data}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES["sdist"](tmp_path, Sources(_table(file), "", files)))
    assert found.declared == declared
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert ("over-cap" in codes) is ("BIG" in file)


@pytest.mark.parametrize("route", ["directory", "sdist"])
@pytest.mark.parametrize("file", ["LICENSE", "TERMS.txt"])
def test_a_named_file_in_its_own_words_beside_a_classifier(
    tmp_path: Path, route: str, file: str
) -> None:
    """The licence that the metadata names itself is declared, the file's text
    not beside it; none is concluded, as it may be further terms."""
    trove = 'classifiers = ["License :: OSI Approved :: MIT License"]\n'
    table = _table(file) + trove
    found = said(ROUTES[route](tmp_path, Sources(table, "", {file: _OWN})))
    assert found == Said(["MIT"], [], None, [])


def test_a_named_file_of_a_placeholder_gives_way(tmp_path: Path) -> None:
    files = {"LICENSE": b"UNKNOWN\n", "COPYING": _OWN}
    found = said(ROUTES["directory"](tmp_path, Sources(_table("LICENSE"), "", files)))
    assert found == Said([_OWN_TEXT], [], None, [])


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Under the terms of the Mozilla Public Licence.", True),
        ("Choose Apache-2.0, or (MIT).", True),
        ("Written in Python by the Apache tribe.", False),
        (_OWN_TEXT, False),
    ],
)
def test_a_text_names_a_licence_by_its_name_or_id(text: str, expected: bool) -> None:
    assert names_a_licence(text) is expected
