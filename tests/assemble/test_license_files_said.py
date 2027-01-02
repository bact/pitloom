# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What each licence file of a package gave: its ``INFO:`` line, and the text
declared when nothing names a licence.

See also: tests/assemble/test_root_licences.py (what is concluded) and
tests/assemble/test_license_file_conflict.py (a file that differs).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.license_text_ref import text_ref
from pitloom.logging_config import CODE_ATTR, detail_lines
from tests._installed_dependency import ROUTES as DEPENDENCY_ROUTES
from tests._installed_dependency import demo_project, install, package_id
from tests._lfs import lfs_pointer_bytes
from tests._root_licence import APACHE_TEXT, MIT_TEXT, ROUTES, Sources, said

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_OWN = (
    b"ACME Software Terms\n\nYou may look at this software on Tuesdays, when the "
    b"office is open. You may not feed it after midnight. Any use on a Wednesday "
    b"needs a letter from the president of ACME, signed twice.\n"
)
_OWN_TEXT = _OWN.decode().strip()
_REF = text_ref(_OWN_TEXT)
_READ = "licence file read as {}"
_BLOCKS = "no known licence's text; none read from it, and none concluded beside MIT"
_NONE = "licence file names no licence; none read from it"
_CUSTOM = f"no known licence's text; declared as {_REF}, none concluded"
_COPYRIGHTS = b"".join(
    b"Copyright 20%d Jane Doe Corporation\n" % n for n in range(10, 16)
)
_NO_TABLE = ("", "")


def _text(value: str) -> tuple[str, str]:
    return f'license = {{text = "{value}"}}\n', f"License: {value}\n"


#: By case: the metadata, the files, what is declared and concluded, and the
#: line said of each file.
_CASES: dict[
    str,
    tuple[tuple[str, str], dict[str, bytes], list[str], list[str], dict[str, str]],
] = {
    "read": (
        _NO_TABLE,
        {"LICENSE": MIT_TEXT},
        ["MIT"],
        ["MIT"],
        {"LICENSE": _READ.format("MIT")},
    ),
    "one-for-each-licence": (
        _NO_TABLE,
        {"LICENSE-MIT": MIT_TEXT, "LICENSE-APACHE": APACHE_TEXT},
        ["Apache-2.0", "MIT"],
        [],
        {
            "LICENSE-APACHE": _READ.format("Apache-2.0"),
            "LICENSE-MIT": _READ.format("MIT"),
        },
    ),
    "own-text": (
        _NO_TABLE,
        {"LICENSE": _OWN},
        [_OWN_TEXT],
        [],
        {"LICENSE": _CUSTOM},
    ),
    "own-text-in-two-files": (
        _NO_TABLE,
        {"LICENSE": _OWN, "COPYING": _OWN},
        [_OWN_TEXT],
        [],
        {"LICENSE": _CUSTOM, "COPYING": _CUSTOM},
    ),
    "own-text-beside-a-licence": (
        _text("MIT"),
        {"LICENSE": _OWN},
        ["MIT"],
        [],
        {"LICENSE": _BLOCKS},
    ),
    "own-text-beside-a-read-file": (
        _NO_TABLE,
        {"LICENSE": _OWN, "COPYING": MIT_TEXT},
        ["MIT"],
        [],
        {
            "LICENSE": _BLOCKS,
            "COPYING": _READ.format("MIT"),
        },
    ),
    "own-text-beside-a-broken-expression": (
        _text("MIT OR"),
        {"LICENSE": _OWN},
        ["MIT OR"],
        [],
        {"LICENSE": _NONE},
    ),
    "own-text-beside-a-vague-value": (
        _text("Dual"),
        {"LICENSE": _OWN},
        [_OWN_TEXT],
        [],
        {
            "LICENSE": _CUSTOM,
            "metadata": "license: 'Dual' names no SPDX licence; "
            f"passed over for {_REF}",
        },
    ),
    "a-notice-is-no-licence-file": (
        _NO_TABLE,
        {"NOTICE": _OWN},
        [],
        [],
        {},
    ),
    "authors-are-no-licence-file": (_NO_TABLE, {"AUTHORS": _OWN}, [], [], {}),
    "copyright-lines-only": (
        _NO_TABLE,
        {"LICENSE": _COPYRIGHTS},
        [],
        [],
        {"LICENSE": _NONE},
    ),
    "short": (
        _NO_TABLE,
        {"LICENSE": b"All rights reserved."},
        [],
        [],
        {"LICENSE": _NONE},
    ),
}


def _lines(caplog: pytest.LogCaptureFixture) -> dict[str, str]:
    """By file, what is said of it; each file has one line."""
    found: dict[str, str] = {}
    for record in caplog.records:
        shown, _, text = record.getMessage().partition(": ")
        code = str(getattr(record, CODE_ATTR, ""))
        other = code.startswith(("license-conflict", "lfs-pointer"))
        if record.levelno >= logging.INFO and shown.startswith("FILE=") and not other:
            name = shown[len("FILE=") :].rpartition(":")[2]
            if name in ("pyproject.toml", "PKG-INFO"):
                name = "metadata"
            assert name not in found
            found[name] = text
    return found


@pytest.mark.parametrize("route", ["directory", "hook", "sdist"])
@pytest.mark.parametrize("case", _CASES)
def test_what_each_file_gave(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, case: str
) -> None:
    (table, headers), files, declared, concluded, lines = _CASES[case]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, Sources(table, headers, files)))
    assert (found.declared, found.concluded) == (declared, concluded)
    assert _lines(caplog) == lines


@pytest.mark.parametrize("detailed", [False, True])
@pytest.mark.parametrize(
    ("data", "declared", "line"),
    [
        (MIT_TEXT, ["MIT"], _READ.format("MIT")),
        (_OWN, [_OWN_TEXT], _CUSTOM),
    ],
    ids=["read", "own-text"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_dependency_file_is_said_with_details_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    data: bytes,
    declared: list[str],
    line: str,
    detailed: bool,
) -> None:
    monkeypatch.syspath_prepend(
        str(install(tmp_path / "site", "", {"licenses/LICENSE": data}))
    )
    with caplog.at_level(logging.INFO, logger="pitloom"), detail_lines(detailed):
        graph = DEPENDENCY_ROUTES["library"](tmp_path)
    assert said(graph, package_id(graph)).declared == declared
    assert [r.getMessage() for r in caplog.records if line in r.getMessage()] == [
        f"FILE=loomdep-1.0.dist-info/licenses/LICENSE: {line}"
    ] * detailed


def test_a_folder_named_as_a_licence_file_is_silent(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = demo_project(tmp_path)
    (project / "LICENSE").mkdir()
    (project / "LICENSE" / "readme.txt").write_bytes(_OWN)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        sbom = generate_project_sbom(project, offline=True)
    assert "LicenseRef-" not in sbom
    assert not _lines(caplog)


def test_a_pointer_is_said_and_leaves_none_concluded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    pointer = lfs_pointer_bytes(MIT_TEXT, eol="\n")
    sources = Sources(*_text("MIT"), {"LICENSE": pointer})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES["directory"](tmp_path, sources))
    assert (found.declared, found.concluded) == (["MIT"], [])
    assert _lines(caplog) == {
        "LICENSE": "Git LFS pointer, not the licence text; no licence read from "
        "it, so Pitloom concludes no licence; run 'git lfs pull' and generate again"
    }
