# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The lines about a licence that a library caller set on metadata a reader
filled, with the provenance of what the reader read kept or not."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.extract.project import read_project
from pitloom.extract.project.sdist import read_sdist
from pitloom.logging_config import CODE_ATTR
from tests._license_graph import project_graph
from tests._raw_archive import write_raw_tar
from tests._root_licence import APACHE_TEXT, LGPL3_TEXT, MIT_TEXT, main_package
from tests.provenance_helpers import licence_claims

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_SCRIPT = "tests/_license_graph.py"
_UNUSED = "metadata-no-effect/caller-license"
_OSI = "License :: OSI Approved :: "
_MIT = f'classifiers = ["{_OSI}MIT License"]\n'
_DUAL = 'license = {text = "Dual"}\n'
_OWN = b"ACME terms. You may look at this software on Tuesdays only.\n" * 3
_TWO = f'classifiers = ["{_OSI}MIT License", "{_OSI}ISC License (ISCL)"]\n'


# pylint: disable-next=too-many-arguments
def _run(
    tmp_path: Path,
    table: str,
    files: dict[str, bytes],
    name: str,
    *,
    kept: bool = True,
    project: str = "demo",
    concluded: str | None = None,
) -> list[str]:
    """The licences declared for a project whose licence a caller set."""
    for file, data in files.items():
        (tmp_path / file).write_bytes(data)
    text = f'[project]\nname = "{project}"\nversion = "1.0"\n{table}'
    (tmp_path / "pyproject.toml").write_text(text, encoding="utf-8")
    metadata = read_project(tmp_path)[0]
    metadata.license_name = name
    metadata.license_concluded = concluded
    if not kept:
        metadata.provenance.pop("license", None)
    graph = project_graph(metadata)
    claims = licence_claims(graph, main_package(graph))
    return [one["value"] for one in claims if one["basis"] == "declared"]


def _of(caplog: pytest.LogCaptureFixture, code: str) -> list[logging.LogRecord]:
    return [r for r in caplog.records if getattr(r, CODE_ATTR, None) == code]


@pytest.mark.parametrize(
    ("table", "files", "name", "kept_and_used"),
    [
        (_TWO, {}, "Zlib", ("pyproject.toml", "ISC, MIT")),
        # one of them is not both, and a value that names none is not used
        (_TWO, {}, "MIT", ("pyproject.toml", "ISC, MIT")),
        (_TWO, {}, "Dual", ("pyproject.toml", "ISC, MIT")),
        # a licence that two sources state is named once
        (_TWO, {"LICENSE": MIT_TEXT}, "Zlib", ("pyproject.toml", "ISC, MIT")),
        ("", {"LICENSE": MIT_TEXT}, "Zlib", ("LICENSE", "MIT")),
        ("", {"LICENSE": MIT_TEXT}, "Dual", ("LICENSE", "MIT")),
        # the text is of -only and of -or-later: the first is concluded
        ("", {"LICENSE": LGPL3_TEXT}, "LGPL-3.0-or-later", ("LICENSE", "LGPL-3.0")),
        # the value it is set over names no licence: the classifiers are used
        (_DUAL + _TWO, {}, "Zlib", ("pyproject.toml", "ISC, MIT")),
        # a value that names a family, or an expression that is not read
        (_DUAL + _TWO, {}, "GPL", ("pyproject.toml", "ISC, MIT")),
        ("", {"LICENSE": b"Dual\n"}, "GPL", ("LICENSE", "Dual")),
        ("", {"LICENSE": MIT_TEXT}, "MIT OR Foo", ("LICENSE", "MIT")),
        # a file that says the same word is no line about the caller's
        ("", {"LICENSE": MIT_TEXT, "COPYING": b"Dual\n"}, "Dual", ("LICENSE", "MIT")),
    ],
    ids=[
        *("classifiers", "one-of-them", "no-licence", "and-a-file", "file"),
        *(
            "file-no-licence",
            "variant",
            "value",
            "value-family",
            "family",
            "broken",
            "word-of-a-file",
        ),
    ],
)
def test_a_callers_licence_that_is_not_used_is_said(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    table: str,
    files: dict[str, bytes],
    name: str,
    kept_and_used: tuple[str, str],
) -> None:
    source, used = kept_and_used
    with caplog.at_level(logging.INFO, logger="pitloom"):
        declared = _run(tmp_path, table, files, name)
    assert set(declared) == set(used.split(", "))
    (record,) = _of(caplog, _UNUSED)
    assert record.levelno == logging.WARNING
    assert record.getMessage() == (
        f"FILE={_SCRIPT}: license: '{name}', set on metadata whose provenance "
        f"still names {source}, does not replace the licence read; used {used}"
    )


@pytest.mark.parametrize(
    ("table", "files", "name", "kept"),
    [
        # a value set over one statement is used
        (_MIT, {}, "Zlib", True),
        ('license = "MIT"\n', {"LICENSE": MIT_TEXT}, "Zlib", True),
        # it takes the place of the text that the metadata names
        ('license = {file = "LICENSE"}\n', {"LICENSE": MIT_TEXT}, "Zlib", True),
        # it is the file's own, or another file's
        ("", {"LICENSE": MIT_TEXT}, "MIT", True),
        ("", {"LICENSE": MIT_TEXT, "COPYING": APACHE_TEXT}, "Apache-2.0", True),
        # with no provenance kept, it is the caller's
        (_TWO, {}, "Zlib", False),
        ("", {"LICENSE": MIT_TEXT}, "Zlib", False),
    ],
    ids=[
        "classifier",
        "stated",
        "named-file",
        "same",
        "other-file",
        "own-list",
        "own-file",
    ],
)
def test_a_callers_licence_that_is_used_has_no_line(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    table: str,
    files: dict[str, bytes],
    name: str,
    kept: bool,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert name in _run(tmp_path, table, files, name, kept=kept)
    assert not _of(caplog, _UNUSED)


@pytest.mark.parametrize(
    ("table", "files", "name", "code"),
    [
        (_MIT, {"LICENSE": MIT_TEXT}, "Dual", "metadata-no-effect/no-license-named"),
        (f'license = "ISC"\n{_MIT}', {}, "Zlib", "license-conflict"),
        (f'license = {{text = "ISC"}}\n{_MIT}', {}, "Zlib", "metadata-conflict"),
    ],
    ids=["passed-over", "expression", "statements"],
)
def test_a_line_about_a_callers_licence_names_the_script(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    table: str,
    files: dict[str, bytes],
    name: str,
    code: str,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _run(tmp_path, table, files, name)
    (record,) = _of(caplog, code)
    message = record.getMessage()
    assert message.startswith(f"FILE={_SCRIPT}: ")
    assert name in message


def test_the_line_of_a_file_that_differs_has_the_callers_licence(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Not that of the file whose text the caller's licence replaced."""
    files = {"LICENSE": MIT_TEXT, "COPYING": APACHE_TEXT}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _run(tmp_path, 'license = {file = "LICENSE"}\n', files, "ISC")
    (record,) = _of(caplog, "license-conflict/license-file")
    assert record.getMessage() == (
        "FILE=COPYING: license: the file states 'Apache-2.0', "
        f"{_SCRIPT} states 'ISC'; each is declared"
    )


@pytest.mark.parametrize(
    ("table", "text", "name"),
    [
        # what is declared or concluded, in another spelling
        ("", MIT_TEXT, "MIT License"),
        ("", LGPL3_TEXT, "LGPL-3.0-only"),
        # a blank value is none
        ("", MIT_TEXT, " "),
        (_TWO, MIT_TEXT, ""),
    ],
    ids=["spelling", "concluded", "blank", "blank-classifiers"],
)
def test_a_callers_licence_that_changes_nothing_has_no_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, table: str, text: bytes, name: str
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _run(tmp_path, table, {"LICENSE": text}, name)
    assert not _of(caplog, _UNUSED)


@pytest.mark.parametrize("name", ["MIT License", "GPLv2"])
def test_a_licence_a_caller_also_concludes_has_no_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str
) -> None:
    """However the caller spells it."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _run(tmp_path, "", {"LICENSE": APACHE_TEXT}, name, concluded=name)
    assert not _of(caplog, _UNUSED)


@pytest.mark.parametrize(
    ("table", "files", "name", "code"),
    [
        ('license = "MIT"\n', {"LICENSE": _OWN}, "UNKNOWN", "placeholder"),
        ('license = "MIT"\n', {"LICENSE": _OWN}, "Dual", "no-license-named"),
        ("", {"LICENSE": _OWN}, "NOASSERTION", "placeholder"),
        (_DUAL + _TWO, {}, "ISC, MIT", "no-license-named"),
    ],
    ids=["placeholder", "no-licence", "file", "classifiers"],
)
def test_a_callers_value_that_is_passed_over_has_that_line_alone(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    table: str,
    files: dict[str, bytes],
    name: str,
    code: str,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert name not in _run(tmp_path, table, files, name)
    (record,) = [r for r in caplog.records if f"'{name}'" in r.getMessage()]
    assert getattr(record, CODE_ATTR) == f"metadata-no-effect/{code}"


def test_each_licence_a_caller_sets_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for name, project in (("Zlib", "a"), ("Zlib", "a"), ("ISC", "a"), ("ISC", "b")):
            _run(tmp_path, "", {"LICENSE": MIT_TEXT}, name, project=project)
    assert [r.getMessage().split("'")[1] for r in _of(caplog, _UNUSED)] == [
        "Zlib",
        "ISC",
        "ISC",
    ]


def test_a_licence_a_caller_sets_is_said_again_for_another_licence_used(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for text in (MIT_TEXT, APACHE_TEXT):
            _run(tmp_path, "", {"LICENSE": text}, "Zlib")
    used = [r.getMessage().rsplit(" ", 1)[1] for r in _of(caplog, _UNUSED)]
    assert used == ["MIT", "Apache-2.0"]


def test_the_line_names_the_archive_of_the_licence_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    info = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
    members = {"demo-1.0/PKG-INFO": info, "demo-1.0/LICENSE": MIT_TEXT}
    sdist = write_raw_tar(tmp_path / "demo-1.0.tar.gz", members)
    metadata = read_sdist(sdist)[0]
    metadata.license_name = "Zlib"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        project_graph(metadata)
    (record,) = _of(caplog, _UNUSED)
    assert "demo-1.0.tar.gz" in record.getMessage()
