# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence claims of a package and its conflict record tell one story: of
one licence, both name the same source and asserter, whoever stated it.

See also: test_license_caller_claims.py (a library caller's claims) and
test_licence_record_written.py (the record).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core import claim as cm
from pitloom.core.legacy_entry import claims_entry
from pitloom.extract.project import read_project
from tests._claim_entries import words_entry
from tests._code_records import coded
from tests._license_graph import project_graph
from tests._root_licence import APACHE_TEXT, MIT_TEXT, main_package
from tests.provenance_helpers import licence_claims

from ._licence_claims_shared import claim_of
from ._licence_conflict_records import licence_records

# Project files.
pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_NOTICE = claim_of("NOTICE.md")
_PINNED = claim_of("pyproject.toml", "project.license", rule=cm.RULE_SOURCE_ORDER)

_GPL_NOTICE = """\
This program is free software; you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation; either version 2 of the License, or
(at your option) any later version.
"""


def _project(tmp: Path, licence: str = 'license = "MIT"') -> Path:
    (tmp / "LICENSE").write_bytes(APACHE_TEXT)
    text = f'[project]\nname = "demo"\nversion = "1"\n{licence}\n'
    (tmp / "pyproject.toml").write_bytes(text.encode())
    return tmp


def _graph(tmp: Path, provenance: dict[str, str], **given: str) -> list[dict[str, Any]]:
    """The project whose licence a library caller changed after it was read."""
    metadata = read_project(_project(tmp))[0]
    for name, value in given.items():
        setattr(metadata, name, value)
    metadata.provenance.update(provenance)
    return project_graph(metadata)


def _said(facets: dict[str, Any]) -> list[Any]:
    keys = ("value", "asserter", "kind", "location", "note")
    return [facets.get(key) for key in keys]


@pytest.mark.parametrize(
    ("entry", "said"),
    [
        (None, ["sbom-author", "caller", "license_name", None]),
        (words_entry("license", "told"), ["sbom-author", "caller", None, "told"]),
        (cm.claim_text(_NOTICE), None),
        (claims_entry(_NOTICE, claim_of("b.txt")), None),
    ],
    ids=["none", "words", "claim-text", "two-claims"],
)
def test_a_licence_the_caller_changed_is_the_callers_in_both(
    entry: str | None, said: list[Any] | None, tmp_path: Path
) -> None:
    given = {} if entry is None else {"license": entry}
    graph = _graph(tmp_path, given, license_name="Zlib")
    claim = licence_claims(graph, main_package(graph))[0]
    ((_, record),) = licence_records(graph, main_package(graph))
    (candidate,) = [c for c in record["candidate"] if c["value"] == "Zlib"]
    assert _said(claim) == _said(candidate)
    if said is None:
        assert claim["source"] == candidate["source"] == "NOTICE.md"
    else:
        assert _said(claim)[1:] == said
    gave_way = [c for c in record["candidate"] if c["status"] == "passed-over"]
    assert [(c["value"], c["source"]) for c in gave_way] == [("MIT", "pyproject.toml")]


def test_the_callers_concluded_licence_is_the_same_in_both(tmp_path: Path) -> None:
    graph = _graph(
        tmp_path,
        {"license_concluded": words_entry("license", "told")},
        license_concluded="Zlib",
    )
    claim = licence_claims(graph, main_package(graph))[-1]
    ((_, record),) = licence_records(graph, main_package(graph))
    (candidate,) = [c for c in record["candidate"] if c["value"] == "Zlib"]
    expected = ["Zlib", "sbom-author", "caller", None, "told"]
    assert _said(claim) == _said(candidate) == expected


def test_a_value_of_the_caller_that_names_none_is_the_callers(tmp_path: Path) -> None:
    graph = _graph(tmp_path, {}, license_name="Dual")
    ((_, record),) = licence_records(graph, main_package(graph))
    (candidate,) = [c for c in record["candidate"] if c["value"] == "Dual"]
    assert (candidate["asserter"], candidate["kind"]) == ("sbom-author", "caller")


def test_the_rule_of_the_concluded_licence_is_none_of_a_declared_one(
    tmp_path: Path,
) -> None:
    entries: dict[str, str] = {"license_concluded": claims_entry(_PINNED)}
    graph = _graph(tmp_path, entries, license_concluded="MIT")
    claims = licence_claims(graph, main_package(graph))
    rules = [(claim["value"], claim.get("rule")) for claim in claims]
    assert rules == [("MIT", None), ("Apache-2.0", None), ("MIT", "source-order")]


def test_a_masked_text_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The package holds the text less its last line break."""
    root = _project(tmp_path, 'license = {file = "LICENSE"}')
    (root / "COPYING").write_bytes(APACHE_TEXT)
    (root / "LICENSE").write_bytes(b"See https://user:s3cret@h.example/x\n")
    with caplog.at_level(logging.WARNING):
        sbom = generate_project_sbom(root, offline=True)
    assert "s3cret" not in sbom
    lines = [c for c, _ in coded(caplog)]
    assert lines.count("credentials-unsafe/conflict-masked") == 1


@pytest.mark.parametrize("cleared", [None, " "], ids=["none", "blank"])
def test_a_licence_the_caller_took_out_leaves_its_classifiers(
    cleared: str | None, tmp_path: Path
) -> None:
    listed = ["License :: OSI Approved :: MIT License"]
    listed += ["License :: OSI Approved :: BSD License"]
    text = f'[project]\nname = "demo"\nversion = "1"\nclassifiers = {listed}\n'
    (tmp_path / "pyproject.toml").write_bytes(text.encode())
    metadata = read_project(tmp_path)[0]
    metadata.license_name = cleared
    graph = project_graph(metadata)
    assert not licence_claims(graph, main_package(graph))


@pytest.mark.parametrize(
    ("name", "stated"),
    [("Zlib", "Zlib"), (MIT_TEXT.decode(), "MIT")],
    ids=["id", "text"],
)
@pytest.mark.parametrize("provenance", ["kept", "dropped"])
def test_the_warning_of_a_changed_licence_names_the_caller(
    name: str,
    stated: str,
    provenance: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Not the file the reader took another licence from."""
    listed = 'classifiers = ["License :: OSI Approved :: BSD License"]'
    metadata = read_project(_project(tmp_path, listed))[0]
    metadata.license_name = name
    if provenance == "dropped":
        metadata.provenance.pop("license")
    project_graph(metadata)
    (line,) = [m for m in caplog.messages if "each is declared" in m]
    assert f"tests/_license_graph.py states '{stated}'" in line
    assert "pyproject.toml" not in line


_ZLIB_AND_MIT = """\
classifiers = [
  "License :: OSI Approved :: zlib/libpng License",
  "License :: OSI Approved :: MIT License",
]"""


@pytest.mark.parametrize(
    ("table", "citation", "reason"),
    [
        ('license = "GPL-2.0-only"', None, cm.NO_CONCLUSION_DIFFERS),
        # stated twice, it is one licence yet
        ('license = "GPL-2.0-only"', "GPL-2.0-only", cm.NO_CONCLUSION_DIFFERS),
        (_ZLIB_AND_MIT, None, cm.NO_CONCLUSION_NOT_COMBINED),
    ],
    ids=["one", "twice", "classifiers"],
)
def test_a_notice_beside_a_licence_is_why_none_is_concluded(
    table: str, citation: str | None, reason: str, tmp_path: Path
) -> None:
    """Under a copyright line it declares none itself; ``not-combined`` is of
    several classifiers."""
    root = _project(tmp_path, table)
    if citation is not None:
        (root / "CITATION.cff").write_bytes(f"license: {citation}\n".encode())
    (root / "LICENSE").unlink()
    notice = "Demo\nCopyright (C) 2020 A\n\n" + _GPL_NOTICE
    (root / "COPYING").write_bytes(notice.encode())
    graph = project_graph(read_project(root)[0])
    ((_, record),) = licence_records(graph, main_package(graph))
    assert record["no_conclusion"] == reason
