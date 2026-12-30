# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcome of each licence file, read or refused, that gave no
licence claim, and of each stated value passed over, beside its stderr line:
one per reason, on every route of a project and of a dependency.

See also: tests/assemble/test_licence_source_outcomes_limits.py (the caps,
the files a manifest names, how the records are written) and
tests/assemble/test_license_files_said.py (the lines).
"""

from __future__ import annotations

import functools
import json
import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NamedTuple
from unittest.mock import patch

import pytest
from licenseid import LicenseDetector

from pitloom.extract import _license_text_match
from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES
from pitloom.logging_config import detail_lines
from tests._installed_dependency import INFO, install, library_graph, package_id
from tests._installed_dependency import ROUTES as DEPENDENCY_ROUTES
from tests._lfs import lfs_pointer_bytes
from tests._licence_outcomes import outcomes_of
from tests._root_licence import (
    APACHE_TEXT,
    ARCHIVES,
    DIST_INFO,
    MIT_TEXT,
    ROUTES,
    Sources,
    main_package,
    said,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_OWN = (
    b"ACME Software Terms\n\nYou may look at this software on Tuesdays, when the "
    b"office is open. You may not feed it after midnight. Any use on a Wednesday "
    b"needs a letter from the president of ACME, signed twice.\n"
)
#: Two licences hold this wording of the Apache grant.
_GRANT = (
    b'Licensed under the Apache License, Version 2.0 (the "License");\n'
    b"you may not use this file except in compliance with the License.\n"
    b"You may obtain a copy of the License at the usual place.\n"
)
#: The Apache 2.0 notice, a part of the file only.
_NOTICE = (
    b'Licensed under the Apache License, Version 2.0 (the "License");\n'
    b"you may not use this file except in compliance with the License.\n"
    b"You may obtain a copy of the License at\n\n"
    b"    http://www.apache.org/licenses/LICENSE-2.0\n\n"
    b"Unless required by applicable law or agreed to in writing, software\n"
    b'distributed under the License is distributed on an "AS IS" BASIS,\n'
    b"WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.\n"
    b"See the License for the specific language governing permissions and\n"
    b"limitations under the License.\n"
    b"\nThe bundled fonts are the work of others and keep their own terms,\n"
    b"which are written beside each of them.\n"
)
#: The MIT text with one word in five changed.
_NEAR = b" ".join(
    b"quux" if n % 14 in (3, 8, 13) else word
    for n, word in enumerate(MIT_TEXT.split(b" "))
)
_PDF = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n" + bytes(range(256)) * 4
_READ = "Kind: package-file | Outcome: inconclusive | Reason: "
_MIT = Sources('license = {text = "MIT"}\n', "License: MIT\n")


class _Case(NamedTuple):
    """The one licence file of a package that states ``MIT``: its bytes, its
    record but for its ``Source``, and the text of its line."""

    data: bytes
    record: str
    line: str


_CASES = {
    "several-texts": _Case(
        MIT_TEXT + b"\n\n" + APACHE_TEXT,
        f"{_READ}several-texts | Reason-Class: inconclusive",
        "holds several licences",
    ),
    "partial-notice": _Case(
        _NOTICE,
        f"{_READ}partial-notice | Reason-Class: inconclusive",
        "only a notice or fragment of Apache-2.0",
    ),
    "near-miss": _Case(
        _NEAR,
        f"{_READ}near-miss | Reason-Class: inconclusive",
        "closest to MIT, whose whole text was not found in it",
    ),
    "tie-unbroken": _Case(
        _GRANT,
        f"{_READ}tie-unbroken | Reason-Class: inconclusive",
        "matches several licences alike",
    ),
    "no-match": _Case(
        _OWN,
        f"{_READ}no-match | Reason-Class: inconclusive",
        "licence file names no licence",
    ),
    # it names two and is the text of none
    "no-match-short": _Case(
        b"Terms\n\nLicensed under either of Apache-2.0 or MIT, at your option.\n"
        b"\nEach file says which.\n",
        f"{_READ}no-match | Reason-Class: inconclusive",
        "names licences",
    ),
    "names-no-license": _Case(
        b"See the web site.\n",
        f"{_READ}names-no-license | Reason-Class: inconclusive",
        "licence file names no licence",
    ),
    "a-value": _Case(
        b"Dual\n",
        f"{_READ}names-no-license | Reason-Class: inconclusive",
        "licence file names no licence",
    ),
    "a-placeholder": _Case(
        b"UNKNOWN\n",
        f"{_READ}names-no-license | Reason-Class: inconclusive",
        "licence file holds the placeholder 'UNKNOWN'",
    ),
    "format-unsupported": _Case(
        _PDF,
        "Kind: package-file | Outcome: failed | Reason: format-unsupported "
        "| Reason-Class: unable",
        "licence file is not plain UTF-8 text",
    ),
    "over-limit": _Case(
        b"x" * (LICENSE_FILE_MAX_BYTES + 1),
        "Kind: package-file | Outcome: refused | Reason: over-license-file-limit "
        "| Reason-Class: limit | Note: license detection, byte limit 262144",
        "larger than the 262144-byte license-detection cap",
    ),
    "lfs-pointer": _Case(
        lfs_pointer_bytes(MIT_TEXT),
        "Kind: pointer | Outcome: refused | Reason: lfs-pointer "
        "| Reason-Class: reference",
        "Git LFS pointer, not the licence text",
    ),
}
_CONTAINER = {route: f" | Container: {name}" for route, name in ARCHIVES.items()}


def _in(record: str, route: str) -> str:
    """*record* with the ``Container`` of a file read on *route*."""
    kind, rest = record.split(" | ", 1)
    return f"{kind}{_CONTAINER.get(route, '')} | {rest}"


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("case", _CASES)
def test_a_file_of_the_project_that_gave_no_claim(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, case: str
) -> None:
    data, record, line = _CASES[case]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = ROUTES[route](tmp_path, _MIT._replace(files={"LICENSE": data}))
    # one not read is named by its place in the wheel
    unread = route == "wheel" and "refused" in record
    folder = f"{DIST_INFO}/licenses/" if unread else ""
    assert outcomes_of(graph, main_package(graph)) == [
        f"Source: {folder}LICENSE | {_in(record, route)}"
    ]
    assert len([m for m in caplog.messages if line in m]) == 1
    # the stated licence is the one declared, whatever the file is
    assert said(graph).declared == ["MIT"]


#: The files read that leave the licence open beside ``MIT``; the others read
#: agree with it or name none, and stop nothing.
_BLOCKING = {"partial-notice", "near-miss", "tie-unbroken"}


@pytest.mark.parametrize("case", _CASES)
def test_a_file_of_a_dependency_that_gave_no_claim(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    case: str,
) -> None:
    """One read has a record only when it stopped a conclusion; one refused
    or that cannot be read has one always. The line is said of each."""
    data, record, line = _CASES[case]
    site = install(tmp_path / "site", _MIT.headers, {"licenses/LICENSE": data})
    monkeypatch.syspath_prepend(str(site))
    with caplog.at_level(logging.INFO, logger="pitloom"), detail_lines(True):
        graph = library_graph(tmp_path, read_files=True)
    subject = package_id(graph)
    recorded = case in _BLOCKING or "Outcome: inconclusive" not in record
    assert (
        outcomes_of(graph, subject)
        == [f"Source: {INFO}/licenses/LICENSE | {record}"] * recorded
    )
    assert len([m for m in caplog.messages if line in m]) == 1
    concluded = [] if case in _BLOCKING else ["MIT"]
    found = said(graph, subject)
    assert (found.declared, found.concluded) == (["MIT"], concluded)
    # nothing of the dependency is said of the project
    assert not outcomes_of(graph, main_package(graph))


@pytest.mark.parametrize(
    ("stated", "names", "blocking"),
    [
        # the same file, beside another licence and beside its own
        ("ISC", ["near-miss"], ["near-miss"]),
        ("MIT", ["near-miss"], ["near-miss"]),
        ("Apache-2.0", ["partial-notice"], []),
        ("GPL-2.0", ["near-miss"], ["near-miss"]),
        # nothing else is stated, by terms or a family either: each is why
        (None, ["several-texts"], ["several-texts"]),
        (None, ["near-miss", "tie-unbroken"], ["near-miss", "tie-unbroken"]),
        ("Dual", ["near-miss"], ["near-miss"]),
        ("Proprietary", ["near-miss"], []),
        ("BSD", ["near-miss"], []),
        # only the one that is why, or each that is enough alone
        ("Apache-2.0", ["partial-notice", "tie-unbroken"], ["tie-unbroken"]),
        ("ISC", ["several-texts", "tie-unbroken"], ["several-texts", "tie-unbroken"]),
        # the several hold the text of the one stated
        ("MIT", ["several-texts", "tie-unbroken"], ["tie-unbroken"]),
        # a second licence stops it: that file is a claim, this one is not why
        ("MIT", ["apache", "near-miss"], []),
    ],
    ids=[
        *("other", "own", "notice-agrees", "family", "alone"),
        *("two-alone", "value-of-none", "proprietary", "bsd"),
        *("one-of-two", "both", "several-agree", "second-licence"),
    ],
)
def test_a_dependency_records_the_files_that_stop_a_conclusion(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stated: str | None,
    names: list[str],
    blocking: list[str],
) -> None:
    """A project with the same files records each that gave no claim."""
    texts = {name: case.data for name, case in _CASES.items()}
    texts["apache"] = APACHE_TEXT
    files = {f"LICENSE-{name}": texts[name] for name in names}
    headers = f"License: {stated}\n" if stated else ""
    listed = {f"licenses/{name}": data for name, data in files.items()}
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", headers, listed)))
    graph = library_graph(tmp_path, read_files=True)
    assert outcomes_of(graph, package_id(graph)) == [
        f"Source: {INFO}/licenses/LICENSE-{name} | {_CASES[name].record}"
        for name in blocking
    ]
    table = f'license = {{text = "{stated}"}}\n' if stated else ""
    graph = ROUTES["directory"](tmp_path, Sources(table, files=files))
    assert outcomes_of(graph, main_package(graph)) == [
        f"Source: LICENSE-{name} | {_CASES[name].record}"
        for name in names
        if name in _CASES
    ]


@pytest.mark.parametrize("stated", ["MIT", "ISC", "Dual"])
@pytest.mark.parametrize("case", ["several-texts", "partial-notice", "tie-unbroken"])
def test_the_conflict_record_gives_the_same_reason(
    tmp_path: Path, case: str, stated: str
) -> None:
    """Each licence of the file the record passes over, and the file."""
    table = f'license = {{text = "{stated}"}}\n'
    sources = Sources(table, files={"LICENSE": _CASES[case].data})
    graph = ROUTES["directory"](tmp_path, sources)
    passed = [
        candidate["reason"]
        for note in graph
        if note["type"] == "Annotation" and '"conflict"' in note["statement"]
        for candidate in json.loads(note["statement"])["candidate"]
        if (candidate.get("source"), candidate["status"]) == ("LICENSE", "passed-over")
    ]
    assert set(passed) == {case}
    of_file = [
        o for o in outcomes_of(graph, main_package(graph)) if o.startswith("Source: L")
    ]
    assert of_file == [f"Source: LICENSE | {_CASES[case].record}"]


@pytest.mark.parametrize("route", DEPENDENCY_ROUTES)
def test_a_dependency_on_every_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, route: str
) -> None:
    several = _CASES["several-texts"]
    files = {"licenses/LICENSE": several.data, "licenses/LICENSE-MIT": MIT_TEXT}
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", "", files)))
    graph = DEPENDENCY_ROUTES[route](tmp_path)
    assert outcomes_of(graph, package_id(graph)) == [
        f"Source: {INFO}/licenses/LICENSE | {several.record}"
    ]


@pytest.mark.parametrize(
    ("sources", "expected"),
    [
        (Sources(files={"LICENSE": MIT_TEXT}), []),
        # its own words are declared: a claim
        (Sources(files={"LICENSE": _OWN}), []),
        (Sources(files={"LICENSE": b"Dual\n"}), []),
        (Sources(files={"LICENSE": b"UNKNOWN\n"}), []),
        (_MIT._replace(files={"LICENSE": b" \n"}), []),
        (_MIT, []),
        (
            Sources(files={"LICENSE": _OWN, "COPYING": MIT_TEXT}),
            [f"Source: LICENSE | {_READ}no-match | Reason-Class: inconclusive"],
        ),
        # the record is one for each file, in the order they are read
        (
            Sources(files={"LICENSE-B": _NEAR, "COPYING": _NOTICE, "LICENSE-A": _PDF}),
            [
                f"Source: COPYING | {_CASES['partial-notice'].record}",
                f"Source: LICENSE-A | {_CASES['format-unsupported'].record}",
                f"Source: LICENSE-B | {_CASES['near-miss'].record}",
            ],
        ),
        # a refused one stands where it was tried
        (
            _MIT._replace(
                files={
                    "LICENSE": _GRANT,
                    "LICENSE-A": _CASES["lfs-pointer"].data,
                    "LICENSE-B": _NEAR,
                }
            ),
            [
                f"Source: LICENSE | {_CASES['tie-unbroken'].record}",
                f"Source: LICENSE-A | {_CASES['lfs-pointer'].record}",
                f"Source: LICENSE-B | {_CASES['near-miss'].record}",
            ],
        ),
    ],
    ids=[
        *(
            "read",
            "own-words",
            "value",
            "placeholder",
            "blank",
            "none",
            "beside-a-file",
        ),
        *("order", "order-refused"),
    ],
)
@pytest.mark.parametrize("route", ["directory", "hook"])
def test_only_a_file_with_no_claim_has_one(
    tmp_path: Path, route: str, sources: Sources, expected: list[str]
) -> None:
    graph = ROUTES[route](tmp_path, sources)
    assert outcomes_of(graph, main_package(graph)) == expected


_TOML = "Source: pyproject.toml | Kind: manifest | Location: project.license.text"
_HEADER = "Source: installed metadata | Kind: environment | Location: License"
_NONE = "Outcome: inconclusive | Reason: names-no-license | Reason-Class: inconclusive"
_MIT_CLASSIFIER = 'classifiers = ["License :: OSI Approved :: MIT License"]\n'


@pytest.mark.parametrize(
    ("sources", "expected", "line"),
    [
        (
            Sources('license = {text = "Dual"}\n' + _MIT_CLASSIFIER),
            [f"{_TOML} | {_NONE}"],
            "names no SPDX licence",
        ),
        (
            Sources('license = {text = "See LICENSE"}\n', files={"LICENSE": MIT_TEXT}),
            [f"{_TOML} | {_NONE}"],
            "names no SPDX licence",
        ),
        # it gives way to a file's own words, which are declared
        (
            Sources('license = {text = "See LICENSE"}\n', files={"LICENSE": _OWN}),
            [f"{_TOML} | {_NONE}"],
            "names no SPDX licence",
        ),
        (
            _MIT._replace(files={"CITATION.cff": b"license: Dual\n"}),
            [
                "Source: CITATION.cff | Kind: package-file | Location: license "
                f"| {_NONE}"
            ],
            "names no SPDX licence",
        ),
        # with nothing better it is what is declared
        (Sources('license = {text = "Dual"}\n'), [], None),
        # a placeholder states nothing
        (
            Sources('license = {text = "UNKNOWN"}\n', files={"LICENSE": MIT_TEXT}),
            [],
            "placeholder",
        ),
        # one file, named by the table and read by its name: one record
        (
            Sources(
                'license = {file = "LICENSE"}\n' + _MIT_CLASSIFIER,
                files={"LICENSE": b"Dual\n"},
            ),
            [f"Source: LICENSE | Kind: package-file | {_NONE}"],
            "names no SPDX licence",
        ),
    ],
    ids=["dual", "see", "own", "cff", "declared", "placeholder", "table"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_stated_value_passed_over(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    sources: Sources,
    expected: list[str],
    line: str | None,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = ROUTES["directory"](tmp_path, sources)
    assert outcomes_of(graph, main_package(graph)) == expected
    assert line is None or any(line in message for message in caplog.messages)


@pytest.mark.parametrize(
    ("headers", "files", "expected"),
    [
        (
            "License: Dual\nClassifier: License :: OSI Approved :: MIT License\n",
            {},
            [f"{_HEADER} | {_NONE}"],
        ),
        # one that leads to the folder of licences, which gives the licence
        (
            "",
            {
                "licenses/LICENSE": b"See LICENSES.",
                "licenses/LICENSES/MIT.txt": MIT_TEXT,
            },
            [],
        ),
        # the placeholder of a file alone is the claim
        ("", {"licenses/LICENSE": b"UNKNOWN\n"}, []),
        # own words, held until each source was asked, are the claim
        ("", {"licenses/LICENSE": _OWN}, []),
        (
            "License: See LICENSE\n",
            {"licenses/LICENSE": _OWN},
            [f"{_HEADER} | {_NONE}"],
        ),
    ],
    ids=["value", "leads-to-a-folder", "placeholder", "own-words", "value-own-words"],
)
def test_what_a_dependency_states(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    headers: str,
    files: Mapping[str, bytes],
    expected: list[str],
) -> None:
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", headers, files)))
    graph = library_graph(tmp_path)
    assert outcomes_of(graph, package_id(graph)) == expected


@pytest.mark.parametrize("of", ["project", "dependency"])
def test_a_text_not_matched_for_want_of_the_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    of: str,
) -> None:
    missing = functools.partial(LicenseDetector, db_path=str(tmp_path / "none.db"))
    files: dict[str, bytes] = {"LICENSE": MIT_TEXT}
    record = (
        "Kind: package-file | Outcome: failed | Reason: tool-missing "
        "| Reason-Class: unable | Note: LicenseID database"
    )
    graph: list[dict[str, Any]]
    with patch.object(_license_text_match, "LicenseDetector", missing):
        with caplog.at_level(logging.INFO, logger="pitloom"):
            if of == "project":
                graph = ROUTES["directory"](tmp_path, _MIT._replace(files=files))
                subject, label = main_package(graph), "LICENSE"
            else:
                listed = {f"licenses/{name}": data for name, data in files.items()}
                site = install(tmp_path / "site", _MIT.headers, listed)
                monkeypatch.syspath_prepend(str(site))
                graph = library_graph(tmp_path, read_files=True)
                subject, label = package_id(graph), f"{INFO}/licenses/LICENSE"
    assert outcomes_of(graph, subject) == [f"Source: {label} | {record}"]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count("license-db-missing") == 1
