# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence text longer than LicenseID matches: declared as it is written where
nothing else is stated, with none concluded and one warning, on every route.

See also: tests/assemble/test_licence_file_unread.py (a file not read at all).
"""

from __future__ import annotations

import json
import logging
import re
import sys
import threading
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from licenseid import LicenseDetector, textlocate

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3 import deps_pypi
from pitloom.core.discovery_limit import file_list_limit
from pitloom.core.warning_capture import WARNINGS_LOCK
from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES
from pitloom.extract._license_text_length import (
    LONGEST_MATCHED,
    MATCH_CAPS,
    MOST_WORDS_MATCHED,
    matching_cap,
)
from tests._installed_dependency import (
    demo_project,
    install,
    library_graph,
    package_id,
)
from tests._root_licence import (
    MIT_TEXT,
    ROUTES,
    Sources,
    graph_of_sbom,
    said,
    write_project,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_MIT = Sources('license = "MIT"\n', "License-Expression: MIT\n")
_NONE = "so Pitloom concludes no licence"
_CHARACTERS, _WORDS = MATCH_CAPS
#: The texts of what a package bundles: LicenseID reads one tag of it.
_LONG = b"SPDX-License-Identifier: ISC\n" + MIT_TEXT * (LONGEST_MATCHED // 1000)
#: The same, of more words than characters allow.
_WORDY = b"SPDX-License-Identifier: ISC\n" + b"MIT or a b c d e f\n" * 7_000
_TEXTS = {"characters": (_LONG, _CHARACTERS), "words": (_WORDY, _WORDS)}


def _lines(caplog: pytest.LogCaptureFixture) -> list[tuple[int, str]]:
    found = [(r.levelno, r.getMessage()) for r in caplog.records]
    return [one for one in found if "license-matching cap" in one[1]]


def _refused(graph: list[dict[str, Any]]) -> list[str]:
    """The source outcomes of the texts that were not matched."""
    said_of = [json.loads(e["statement"]) for e in graph if "statement" in e]
    outcomes = [one for each in said_of for one in each.get("source_outcome", ())]
    return [one for one in outcomes if "license matching" in one]


def test_the_length_that_licenseid_compares() -> None:
    limits = (textlocate.MAX_INPUT_CHARS, textlocate.MAX_INPUT_TOKENS)
    assert limits == (LONGEST_MATCHED, MOST_WORDS_MATCHED)
    detector = LicenseDetector()
    for text, cap in (
        ("x" * LONGEST_MATCHED, None),
        ("x" * (LONGEST_MATCHED + 1), _CHARACTERS),
        ("x" + " " * LONGEST_MATCHED, _CHARACTERS),
        ("ab " * MOST_WORDS_MATCHED, None),
        ("ab " * MOST_WORDS_MATCHED + "ab", _WORDS),
        # LicenseID parts a word at a hyphen, and Han letters
        ("ab-cd " * (MOST_WORDS_MATCHED // 2 + 1), _WORDS),
        ("\u6587" * MOST_WORDS_MATCHED, None),
        ("\u6587" * (MOST_WORDS_MATCHED + 1), _WORDS),
    ):
        assert matching_cap(text) == cap
        is_too_long = detector.compare(text, "MIT")["status"] == "too long"
        assert is_too_long == (cap is not None)


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("stated", [True, False], ids=["stated", "silent"])
@pytest.mark.parametrize("over", _TEXTS)
def test_a_text_too_long_to_match(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    stated: bool,
    over: str,
) -> None:
    text, cap = _TEXTS[over]
    assert len(text) < LICENSE_FILE_MAX_BYTES
    sources = (_MIT if stated else Sources())._replace(files={"LICENSE": text})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = ROUTES[route](tmp_path, sources)
    found = said(graph)
    if stated:
        assert found.declared == ["MIT"]
    else:
        ((written,),) = [found.declared]
        assert written.split() == text.decode().split()
    assert (found.concluded, found.conflicts) == ([], [])
    ((level, line),) = _lines(caplog)
    assert level == logging.WARNING
    assert line.endswith(
        f"LICENSE: larger than the {cap.limit}-{cap.unit} license-matching cap; "
        f"not compared with any licence, {_NONE}"
    )
    (refused,) = _refused(graph) if stated else [""]
    assert not stated or f"{cap.unit} limit {cap.limit}" in refused


@pytest.mark.parametrize("name", ["docs/T", "LICENSE"])
@pytest.mark.parametrize("route", ["directory", "hook", "sdist", "embed-wheel"])
def test_a_named_text_too_long_to_match(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, name: str
) -> None:
    """The one statement of a project is not lost; nor is the file of a wheel whose
    metadata states a licence without it."""
    table = f'license = {{file = "{name}"}}\n'
    held = {name: _LONG}
    if route == "embed-wheel":
        sources = Sources(table + _TABLE, _HEADER, held)
    else:
        sources = Sources(table, "", held)
    found = said(ROUTES[route](tmp_path, sources))
    assert "ISC" not in found.declared
    assert (len(found.declared), found.concluded) == (1, [])
    assert len(_lines(caplog)) == 1


def _quoted(text: bytes) -> str:
    return f"'''{text.decode()}'''"


def _header(text: bytes) -> str:
    return "License: " + text.decode().replace("\n", "\n        ") + "\n"


_CLASSIFIER = "License :: OSI Approved :: MIT License"
_TABLE = f'classifiers = ["{_CLASSIFIER}"]\n'
_HEADER = f"Classifier: {_CLASSIFIER}\n"
#: A text of the metadata that is not matched, beside what states ``MIT``.
_BESIDE_MIT = {
    "text-classifier": Sources(
        f"license = {{text = {_quoted(_LONG)}}}\n{_TABLE}", _header(_LONG) + _HEADER
    ),
    "words-classifier": Sources(
        f"license = {{text = {_quoted(_WORDY)}}}\n{_TABLE}", _header(_WORDY) + _HEADER
    ),
    "text-file": Sources(
        f"license = {{text = {_quoted(_LONG)}}}\n",
        _header(_LONG),
        {"LICENSE": MIT_TEXT},
    ),
    "file-classifier": Sources(
        'license = {file = "LICENSE"}\n' + _TABLE,
        _header(_LONG) + _HEADER,
        {"LICENSE": _LONG},
    ),
    "file-file": Sources(
        'license = {file = "LICENSE"}\n',
        _header(_LONG),
        {"LICENSE": _LONG, "COPYING": MIT_TEXT},
    ),
}


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("case", _BESIDE_MIT)
def test_a_metadata_text_too_long_to_match(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, case: str
) -> None:
    """It is in no conflict with the licence beside it, for none was told of it."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = ROUTES[route](tmp_path, _BESIDE_MIT[case])
    found = said(graph)
    assert (found.declared, found.concluded, found.conflicts) == (["MIT"], [], [])
    warned = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warned) == 1
    assert "license-matching cap" in warned[0] and warned[0].endswith(_NONE)
    assert _refused(graph)


@pytest.mark.parametrize("route", ROUTES)
def test_a_metadata_text_alone(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str
) -> None:
    table = f"license = {{text = {_quoted(_LONG)}}}\n"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, Sources(table, _header(_LONG))))
    assert (len(found.declared), found.concluded) == (1, [])
    assert [level for level, _ in _lines(caplog)] == [logging.WARNING]


def test_two_projects_with_one_text(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Each has its warning."""
    for version in ("1.0", "2.0"):
        root = tmp_path / version
        root.mkdir()
        sources = _MIT._replace(files={"LICENSE": _LONG})
        if version == "2.0":
            write_project(root, sources)
            manifest = root / "pyproject.toml"
            text = manifest.read_text(encoding="utf-8")
            assert 'version = "1.0"' in text
            manifest.write_text(text.replace("1.0", "2.0"), encoding="utf-8")
            generate_project_sbom(root)
        else:
            ROUTES["directory"](root, sources)
    assert len(_lines(caplog)) == 2


@pytest.mark.parametrize("states", ["header", "pypi"])
def test_a_text_of_a_dependency(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    states: str,
) -> None:
    """Said without ``-v``, as a file over the size cap is."""
    header = "License: MIT\n" if states == "header" else ""
    site = install(tmp_path / "s", header, {"licenses/LICENSE": _LONG})
    monkeypatch.syspath_prepend(str(site))
    answer = {"info": {"classifiers": [], "license": "MIT"}, "urls": []}
    asked = patch.object(
        deps_pypi, "_fetch_pypi_release_info", autospec=True, return_value=answer
    )
    with asked, caplog.at_level(logging.INFO, logger="pitloom"):
        if states == "header":
            graph = library_graph(tmp_path, read_files=True)
        else:
            graph = graph_of_sbom(generate_project_sbom(demo_project(tmp_path)))
    found = said(graph, package_id(graph))
    assert (found.declared, found.concluded) == (["MIT"], [])
    ((level, line),) = _lines(caplog)
    assert level == logging.WARNING
    assert line.endswith(f"cap; not compared with any licence, {_NONE}")
    assert len(_refused(graph)) == 1


def test_a_header_of_a_dependency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Its line names the package: there is no file to look for."""
    site = install(tmp_path / "s", _header(_LONG) + _HEADER, {})
    monkeypatch.syspath_prepend(str(site))
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = library_graph(tmp_path, read_files=True)
    found = said(graph, package_id(graph))
    assert (found.declared, found.concluded) == (["MIT"], [])
    ((level, line),) = _lines(caplog)
    assert level == logging.WARNING and line.endswith(_NONE)
    assert re.match(r"PACKAGE=\S+ FIELD=license: larger than the ", line)


def _lock_is_free() -> bool:
    """Asked from another thread: the lock is one that a thread may retake."""
    free: list[bool] = []

    def ask() -> None:
        # pylint: disable-next=consider-using-with
        free.append(WARNINGS_LOCK.acquire(timeout=5))
        if free[0]:
            WARNINGS_LOCK.release()

    thread = threading.Thread(target=ask)
    thread.start()
    thread.join()
    return free[0]


@pytest.mark.own_process
def test_matching_a_long_text_is_outside_the_file_discovery_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Near the word cap, under a limit that stops the file list at once: the
    text is still matched, no time check watches it, and no lock stays held.
    Its caps on size alone bound it."""
    text = b"MIT or a b c d e f\n" * 6_000
    assert matching_cap(text.decode()) is None
    root = write_project(tmp_path, _MIT._replace(files={"LICENSE": text}))
    watched: list[object] = []
    matched = LicenseDetector.detect

    def detect(detector: LicenseDetector, given: str, **kwargs: Any) -> Any:
        if len(given) > len(text) // 2:
            watched.append(sys.getprofile())
        return matched(detector, given, **kwargs)

    monkeypatch.setattr(LicenseDetector, "detect", detect)
    out = tmp_path / "out.spdx3.json"
    with file_list_limit(0.001):
        generate_project_sbom(root, output_path=out, offline=True)
    assert "file list not read" in caplog.text
    assert watched and set(watched) == {None}
    assert _lock_is_free()
