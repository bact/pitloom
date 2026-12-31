# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The record of the unclear licence file of a dependency that states no
licence: with another file beside it, and with a later source that names one.

See also: test_licence_source_outcomes.py (beside a stated licence).
"""

from __future__ import annotations

import functools
import logging
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from licenseid import LicenseDetector

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3 import deps_pypi
from pitloom.extract import _license_text_match
from tests._installed_dependency import INFO, demo_project, install, package_id
from tests._licence_outcomes import outcomes_of
from tests._root_licence import MIT_TEXT, graph_of_sbom, said

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

#: Close to the MIT licence, and not its text.
_NEAR = b" ".join(
    b"quux" if n % 14 in (3, 8, 13) else word
    for n, word in enumerate(MIT_TEXT.split(b" "))
)
_EITHER = b"Licensed under either of Apache-2.0 or MIT, at your option.\n"
_SHORT = b"This software is released under the MIT license.\n"
_OWN = (
    b"ACME Software Terms\n\nYou may look at this software on Tuesdays, when the "
    b"office is open. You may not feed it after midnight. Any use on a Wednesday "
    b"needs a letter from the president of ACME, signed twice.\n"
)
_COPYRIGHT = b"Copyright (c) 2020 Jane Doe\n"


def _dependency(
    tmp: Path, headers: str, files: dict[str, bytes], info: dict[str, Any] | None
) -> tuple[list[str], list[str], list[str]]:
    """What is declared and concluded of ``loomdep``, and its outcomes, each
    ``<file or key> <reason>``; *info* is its PyPI record (``None``: offline)."""
    listed = {f"licenses/{name}": data for name, data in files.items()}
    answer = {"info": {"classifiers": [], **(info or {})}, "urls": []}
    with pytest.MonkeyPatch.context() as env:
        env.syspath_prepend(str(install(tmp / "site", headers, listed)))
        with patch.object(
            deps_pypi, "_fetch_pypi_release_info", autospec=True, return_value=answer
        ):
            sbom = generate_project_sbom(demo_project(tmp), offline=info is None)
    graph = graph_of_sbom(sbom)
    package = package_id(graph)
    found = said(graph, package)
    records = [
        dict(part.split(": ", 1) for part in one.split(" | "))
        for one in outcomes_of(graph, package)
    ]
    shown = [
        f"{one['Source'].removeprefix(f'{INFO}/licenses/')} {one['Reason']}"
        for one in records
    ]
    return found.declared, found.concluded, shown


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        ({"LICENSE": _NEAR}, ["LICENSE near-miss"]),
        # a sentence that names licences declares none
        ({"LICENSE": _EITHER}, ["LICENSE no-match"]),
        # a file that names no licence does not hide it, and is not why
        ({"LICENSE": _NEAR, "COPYRIGHT": _COPYRIGHT}, ["LICENSE near-miss"]),
        ({"LICENSE": _NEAR, "COPYING": b"See the web site.\n"}, ["LICENSE near-miss"]),
        ({"LICENSE": _NEAR, "COPYING": b"UNKNOWN\n"}, ["LICENSE near-miss"]),
        ({"LICENSE": _NEAR, "COPYING": b"Dual\n"}, ["LICENSE near-miss"]),
        (
            {"LICENSE": _NEAR, "COPYING": b"%PDF-1.4\n\x00\xff"},
            ["LICENSE near-miss", "COPYING format-unsupported"],
        ),
        ({"COPYRIGHT": _COPYRIGHT}, []),
        # too short to match, it still names a licence
        ({"LICENSE": _SHORT}, ["LICENSE no-match"]),
        # own words are not declared beside a file that is not told
        (
            {"LICENSE": _NEAR, "COPYING": _OWN},
            ["LICENSE near-miss", "COPYING no-match"],
        ),
        # one that names a licence beside the own words that are declared
        ({"LICENSE": _SHORT, "COPYING": _OWN}, ["LICENSE no-match"]),
        # one that states a licence, which cannot be read, is a claim
        ({"LICENSE": _NEAR, "COPYING": b"MIT OR Foo\n"}, []),
        ({"LICENSE": _NEAR, "COPYING": b"LicenseRef-a OR Foo\n"}, []),
    ],
    ids=[
        *("alone", "either", "copyright", "pointer", "placeholder", "value"),
        *("pdf", "copyright-alone", "short", "own-words"),
        *("short-own-words", "broken", "broken-ref"),
    ],
)
def test_the_unclear_file_with_another_beside_it(
    tmp_path: Path, files: dict[str, bytes], expected: list[str]
) -> None:
    _, concluded, outcomes = _dependency(tmp_path, "", files, None)
    assert (concluded, outcomes) == ([], expected)


@pytest.mark.parametrize(
    ("headers", "info", "declared", "outcomes"),
    [
        ("", {"license": "MIT"}, ["MIT"], []),
        # what the installed copy declares stands, and PyPI is not asked
        ("License: Dual\n", {"license": "MIT"}, ["Dual"], ["LICENSE near-miss"]),
        # it is not the file that leaves the licence open
        ("", {"license": "GPL"}, ["GPL"], []),
        ("", {"license": "MIT OR Foo"}, ["MIT OR Foo"], []),
        ("", {"license": "Proprietary"}, ["Proprietary"], []),
        (
            "",
            {"license": "UNKNOWN"},
            ["expandedlicensing_NoAssertionLicense"],
            ["LICENSE near-miss"],
        ),
        ("", {"license": "Dual"}, ["Dual"], ["LICENSE near-miss"]),
        ("", {}, [], ["LICENSE near-miss"]),
    ],
    ids=[
        "licence",
        "value",
        "family",
        "broken",
        "proprietary",
        "placeholder",
        "names-none",
        "silent",
    ],
)
def test_a_licence_of_the_pypi_record_is_no_reason_to_record_the_file(
    tmp_path: Path,
    headers: str,
    info: dict[str, Any],
    declared: list[str],
    outcomes: list[str],
) -> None:
    found = _dependency(tmp_path, headers, {"LICENSE": _NEAR}, info)
    assert (found[0], found[2]) == (declared, outcomes)


def test_a_file_that_was_not_read_is_recorded_whatever_pypi_says(
    tmp_path: Path,
) -> None:
    files = {"LICENSE": _NEAR, "COPYING": b"%PDF-1.4\n\x00\xff"}
    found = _dependency(tmp_path, "", files, {"license": "MIT"})
    assert found == (["MIT"], [], ["COPYING format-unsupported"])


def test_a_file_that_names_a_licence_beside_own_words_gives_way_to_pypi(
    tmp_path: Path,
) -> None:
    files = {"LICENSE": _SHORT, "COPYING": _OWN}
    found = _dependency(tmp_path, "", files, {"license": "MIT"})
    # the words of COPYING may be further terms
    assert found[1:] == ([], ["COPYING no-match"])


@pytest.mark.parametrize(
    ("files", "info"),
    [({"LICENSE": _SHORT}, None), ({}, {"license": "Proprietary"})],
    ids=["short-file", "pypi-value"],
)
def test_no_line_says_that_the_database_is_missing_when_nothing_needs_it(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    files: dict[str, bytes],
    info: dict[str, Any] | None,
) -> None:
    missing = functools.partial(LicenseDetector, db_path=str(tmp_path / "none.db"))
    monkeypatch.setattr(_license_text_match, "LicenseDetector", missing)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _dependency(tmp_path, "", files, info)
    assert "database" not in caplog.text
