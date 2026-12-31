# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one record of the licence files past the cap on their count, when some
of those files have a record or a claim of their own.

See also: tests/assemble/test_licence_source_outcomes_limits.py (the record on
every route), tests/assemble/test_license_files_cap.py (the warning).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES, LICENSE_FILES_MAX
from tests._installed_dependency import INFO, install, library_graph, package_id
from tests._lfs import lfs_pointer_bytes
from tests._licence_outcomes import outcomes_of
from tests._root_licence import (
    ARCHIVES,
    DIST_INFO,
    MIT_TEXT,
    ROUTES,
    Sources,
    main_package,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_BIG = b"x" * (LICENSE_FILE_MAX_BYTES + 1)
_OVER = "Outcome: refused | Reason: over-license-file-limit | Reason-Class: limit"
_TOO_BIG = f"{_OVER} | Note: license detection, byte limit {LICENSE_FILE_MAX_BYTES}"
_POINTER = "Outcome: refused | Reason: lfs-pointer | Reason-Class: reference"
_FIRST = LICENSE_FILES_MAX


def _files(count: int, others: dict[int, bytes]) -> dict[str, bytes]:
    return {f"LICENSE-{n:02}": others.get(n, MIT_TEXT) for n in range(count)}


def _past(left: int, count: int) -> str:
    note = f"{_OVER} | Note: license files, file limit {LICENSE_FILES_MAX}"
    return f"{note}; {left} of {count} not read for a licence"


def _warned(caplog: pytest.LogCaptureFixture) -> bool:
    return any("licence files not read" in message for message in caplog.messages)


@pytest.mark.parametrize(
    ("count", "data", "past"),
    [
        # read by its name, it is what the package states: a claim
        (_FIRST + 8, MIT_TEXT, (_FIRST + 1, 7)),
        (_FIRST + 8, lfs_pointer_bytes(MIT_TEXT), (_FIRST + 1, 7)),
        # no other is past the cap: a file that was read is not refused
        (_FIRST + 1, MIT_TEXT, None),
        (_FIRST + 1, lfs_pointer_bytes(MIT_TEXT), None),
        (_FIRST + 1, b" \n\n", None),
    ],
    ids=["read", "pointer", "read-alone", "pointer-alone", "blank-alone"],
)
@pytest.mark.parametrize("route", ROUTES)
def test_a_file_past_the_cap_that_a_table_names(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    count: int,
    data: bytes,
    past: tuple[int, int] | None,
) -> None:
    named = f"LICENSE-{_FIRST}"
    sources = Sources(
        f"license = {{file = {json.dumps(named)}}}\n",
        "License: MIT\n",
        _files(count, {_FIRST: data}),
    )
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = ROUTES[route](tmp_path, sources)
    container = f" | Container: {ARCHIVES[route]}" if route in ARCHIVES else ""
    own = data.startswith(b"version")
    folder = f"{DIST_INFO}/licenses/" if route == "wheel" else ""
    # the wheel's metadata names no file, its project a pointer only
    if route == "wheel" or (route == "embed-wheel" and not own):
        own, past = False, (_FIRST, count - _FIRST)
    expected = []
    if past is not None:
        record = f"Source: {folder}LICENSE-{past[0]} | Kind: package-file{container}"
        expected.append(f"{record} | {_past(past[1], count)}")
    if own:
        expected.insert(0, f"Source: {named} | Kind: pointer{container} | {_POINTER}")
    assert outcomes_of(graph, main_package(graph)) == expected
    assert _warned(caplog)


@pytest.mark.parametrize(
    ("count", "others", "past"),
    [
        (_FIRST + 8, {_FIRST: _BIG}, (_FIRST + 1, 7)),
        (_FIRST + 8, {_FIRST + 1: _BIG}, (_FIRST, 7)),
        (_FIRST + 1, {_FIRST: _BIG}, None),
    ],
    ids=["first", "second", "only"],
)
def test_a_file_of_a_dependency_past_the_cap_and_too_big(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    count: int,
    others: dict[int, bytes],
    past: tuple[int, int] | None,
) -> None:
    """Each is opened for its copyright notices, whatever the cap leaves out."""
    files = {
        f"licenses/{name}": b"Copyright 2020 A\n" + data
        for name, data in _files(count, others).items()
    }
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", "", files)))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = library_graph(tmp_path)
    source = f"Source: {INFO}/licenses/LICENSE-{{}} | Kind: package-file | "
    (big,) = others
    records = [(big, _TOO_BIG)]
    if past is not None:
        records.append((past[0], _past(past[1], count)))
    records.sort(key=lambda record: record[0])
    assert outcomes_of(graph, package_id(graph)) == [
        source.format(n) + record for n, record in records
    ]
    assert _warned(caplog)


def test_an_sdist_file_past_the_cap_named_and_too_big(tmp_path: Path) -> None:
    named = f"LICENSE-{_FIRST}"
    files = _files(_FIRST + 8, {_FIRST: _BIG})
    table = f"license = {{file = {json.dumps(named)}}}\n"
    graph = ROUTES["sdist"](tmp_path, Sources(table, files=files))
    source = "Source: LICENSE-{} | Kind: package-file | Container: demo-1.0.tar.gz | "
    assert outcomes_of(graph, main_package(graph)) == [
        source.format(_FIRST) + _TOO_BIG,
        source.format(_FIRST + 1) + _past(7, _FIRST + 8),
    ]
