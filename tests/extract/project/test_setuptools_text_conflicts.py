# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A description, an author field or a URL that ``setup.py`` and
``setup.cfg`` state differently: what is kept, the conflict record, the
line, and the ``conflict/1`` statements of the SBOM.

See also: tests/extract/project/test_conflict_records.py (the name, version
and licence), :mod:`pitloom.extract.project._setuptools_conflicts`.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.core.field_conflict import conflict_candidates
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project.setuptools import read_setuptools
from tests.assemble.embed_surfaces_shared import run_cli
from tests.extract.project._conflict_record_support import labels, the_record
from tests.extract.project.test_setuptools_merge import write_project

pytestmark = pytest.mark.platform

_NAMED = "[metadata]\nname = p\n"

#: Per row: the ``setup.cfg`` options, the ``setup()`` keywords and, per
#: conflict field, each record's (kept, its file, dropped, its file).
_PY, _CFG = "setup.py", "setup.cfg"
_Sides = list[tuple[str, str, str, str]]


def _py_kept(py: str, cfg: str) -> tuple[str, str, str, str]:
    return (py, _PY, cfg, _CFG)


def _cfg_kept(cfg: str, py: str) -> tuple[str, str, str, str]:
    return (cfg, _CFG, py, _PY)


_URLS = "project_urls =\n    "


def _check_said_and_kept(
    metadata: ProjectMetadata, expected: dict[str, _Sides], messages: list[str]
) -> None:
    """One line per record of *expected*, naming both values, and the kept
    one is what *metadata* holds."""
    lines = [m for m in messages if "setup.py and setup.cfg disagree" in m]
    assert len(lines) == sum(len(sides) for sides in expected.values())
    for field, sides in expected.items():
        for kept_value, kept_file, dropped_value, dropped_file in sides:
            said = (
                f": {field}: setup.py and setup.cfg disagree; kept {kept_file}'s "
                f"'{kept_value}', dropped {dropped_file}'s '{dropped_value}'"
            )
            assert any(said in line for line in lines), (said, lines)
            if field == "description":
                assert metadata.description == kept_value
            elif field.startswith("project_url."):
                assert metadata.urls[field.partition(".")[2]].strip() == kept_value


@pytest.mark.parametrize(
    ("cfg", "py", "expected"),
    [
        pytest.param(
            "description = A\n",
            "description='B'",
            {"description": [_py_kept("B", "A")]},
            id="description",
        ),
        pytest.param(
            "summary = A\n",
            "description='B'",
            {"description": [_py_kept("B", "A")]},
            id="description-as-summary",
        ),
        pytest.param(
            "description = Ab\n",
            "description='ab'",
            {"description": [_py_kept("ab", "Ab")]},
            id="description-case",
        ),
        pytest.param(
            "description = a\n  b   c\n",
            "description=' a b\\tc '",
            {},
            id="description-white-space",
        ),
        pytest.param("description = A\n", "description=''", {}, id="py-empty"),
        pytest.param("description = A\n", "description='  '", {}, id="py-blank"),
        pytest.param("description =\n", "description='B'", {}, id="cfg-empty"),
        pytest.param("description = A\n", "", {}, id="cfg-only"),
        pytest.param("", "description='B'", {}, id="py-only"),
        pytest.param(
            "description = A\n", "description='UNKNOWN'", {}, id="py-placeholder"
        ),
        pytest.param(
            "description = UNKNOWN\n", "description='B'", {}, id="cfg-placeholder"
        ),
        pytest.param(
            "description = unknown\n",
            "description='B'",
            {"description": [_py_kept("B", "unknown")]},
            id="lower-case-unknown-is-real",
        ),
        pytest.param(
            "description = file: S\n", "description='B'", {}, id="cfg-directive"
        ),
        pytest.param(
            "author = Ann\n",
            "author='Bob'",
            {"authors": [_py_kept("Bob", "Ann")]},
            id="author",
        ),
        pytest.param(
            "author_email = a@x.org\n",
            "author_email='b@x.org'",
            {"authors": [_py_kept("b@x.org", "a@x.org")]},
            id="author-email",
        ),
        pytest.param(
            "author = Ann\nauthor_email = a@x.org\n",
            "author='Bob', author_email='b@x.org'",
            {"authors": [_py_kept("Bob", "Ann"), _py_kept("b@x.org", "a@x.org")]},
            id="both-author-options",
        ),
        pytest.param(
            "author_email = a@x.org\n",
            "author_email='A@x.org'",
            {"authors": [_py_kept("A@x.org", "a@x.org")]},
            id="address-case",
        ),
        pytest.param(
            "author = Ann\n",
            "author='Ann <a@x.org>'",
            {"authors": [_py_kept("Ann <a@x.org>", "Ann")]},
            id="address-added",
        ),
        pytest.param(
            "author = Ann\nauthor_email = a@x.org\n",
            "author_email='Ann <a@x.org>'",
            {},
            id="same-author-written-as-one",
        ),
        pytest.param(
            "author_email = a@x.org\n",
            "author_email='nope@'",
            {"authors": [_py_kept("nope@", "a@x.org")]},
            id="invalid-address-hides-one",
        ),
        pytest.param(
            "author = Ann\nauthor_email = a@x.org, b@x.org\n",
            "author='Bob', author_email='b@x.org, a@x.org'",
            {"authors": [_py_kept("Bob", "Ann")]},
            id="one-option-reordered-beside-a-difference",
        ),
        pytest.param(
            "author = Ann\nauthor_email = a@x.org\n",
            "author='Ann <a@x.org>'",
            {"authors": [_py_kept("Ann <a@x.org>", "Ann")]},
            id="cfg-address-kept-beside-py-author",
        ),
        pytest.param(
            f"{_URLS}Source = https://c\n",
            "project_urls={'Source': '  https://c '}",
            {},
            id="project-urls-spaces",
        ),
        pytest.param(
            f"{_URLS}Homepage = https://c\n",
            "url='https://p', project_urls={}",
            {"project_url.Homepage": [_cfg_kept("https://c", "https://p")]},
            id="py-empty-project-urls",
        ),
        pytest.param(
            "author_email = Ann <a@x.org>, b@x.org\n",
            "author_email='b@x.org,   Ann  <a@x.org>'",
            {},
            id="authors-reordered",
        ),
        pytest.param("author = Ann  Lee\n", "author='Ann Lee'", {}, id="name-spaces"),
        pytest.param("author = Ann\n", "author='UNKNOWN'", {}, id="author-py-unknown"),
        pytest.param("author = UNKNOWN\n", "author='Bob'", {}, id="author-cfg-unknown"),
        pytest.param("author = Ann\n", "author=''", {}, id="author-py-empty"),
        pytest.param(
            "author = Ann\n", "author_email='b@x.org'", {}, id="different-options"
        ),
        pytest.param(
            "author_email = a@\n",
            "author_email='b@'",
            {},
            id="no-address-on-either",
        ),
        pytest.param(
            "url = https://c\n",
            "url='https://p'",
            {"project_url.Homepage": [_py_kept("https://p", "https://c")]},
            id="url",
        ),
        pytest.param("url = https://c\n", "url='  https://c '", {}, id="url-spaces"),
        pytest.param("url = https://c\n", "url='UNKNOWN'", {}, id="url-py-unknown"),
        pytest.param("url = UNKNOWN\n", "url='https://p'", {}, id="url-cfg-unknown"),
        pytest.param("url = https://c\n", "url=''", {}, id="url-py-empty"),
        pytest.param(
            f"{_URLS}Source = https://c\n",
            "project_urls={'Source': 'https://p'}",
            {"project_url.Source": [_py_kept("https://p", "https://c")]},
            id="source",
        ),
        pytest.param(
            f"{_URLS}Docs = https://c\n",
            "project_urls={'Docs': 'https://p'}",
            {},
            id="label-no-element-holds",
        ),
        pytest.param(
            f"{_URLS}source = https://c\n",
            "project_urls={'Source': 'https://p'}",
            {},
            id="label-case",
        ),
        pytest.param(
            f"{_URLS}Source = https://c\n",
            "project_urls={'Homepage': 'https://p'}",
            {},
            id="label-in-one-file",
        ),
        pytest.param(
            f"{_URLS}Homepage = https://c\n",
            "url='https://p'",
            {"project_url.Homepage": [_cfg_kept("https://c", "https://p")]},
            id="cfg-label-over-py-url",
        ),
        pytest.param(
            "url = https://c\n",
            "project_urls={'Homepage': 'https://p'}",
            {"project_url.Homepage": [_py_kept("https://p", "https://c")]},
            id="py-label-over-cfg-url",
        ),
    ],
)
def test_two_files_that_differ(
    cfg: str,
    py: str,
    expected: dict[str, _Sides],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One typed record per difference, the kept value first, and one
    ``WARNING:`` per record; the kept value is the one in the metadata."""
    write_project(tmp_path, _NAMED + cfg, py)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        metadata, _ = read_setuptools(tmp_path)

    found: dict[str, _Sides] = {}
    for field, held in metadata.field_conflicts.items():
        for conflict in held:
            record = the_record((conflict,))
            pair = [(value, str(file)) for value, file in labels(record)]
            assert len(pair) == 2
            found.setdefault(field, []).append((*pair[0], *pair[1]))
    assert found == expected
    _check_said_and_kept(metadata, expected, caplog.messages)


def test_quiet_records_without_a_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write_project(
        tmp_path,
        _NAMED + "description = A\nauthor = Ann\nurl = https://c\n",
        "description='B', author='Bob', url='https://p'",
    )
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        metadata, _ = read_setuptools(tmp_path, quiet=True)
    assert list(metadata.field_conflicts) == [
        "description",
        "authors",
        "project_url.Homepage",
    ]
    assert not [m for m in caplog.messages if "disagree" in m]


_ALL_CFG = (
    "[metadata]\nname = c\nversion = 1.0\nlicense = MIT\ndescription = cfg\n"
    "author = Cfg\nauthor_email = c@x.org\nurl = https://c\n"
    f"{_URLS}Source = https://c/src\n"
)
_ALL_PY = (
    "name='p', version='2.0', license='Apache-2.0', description='py',"
    " author='Py', author_email='p@x.org', url='https://p',"
    " project_urls={'Source': 'https://p/src'}"
)
_FIELDS = [
    ("name", ["p", "c"]),
    ("version", ["2.0", "1.0"]),
    ("license", ["Apache-2.0", "MIT"]),
    ("description", ["py", "cfg"]),
    ("authors", ["Py", "Cfg", "p@x.org", "c@x.org"]),
    ("project_url.Homepage", ["https://p", "https://c"]),
    ("project_url.Source", ["https://p/src", "https://c/src"]),
]


def _conflict_values(
    graph: list[dict[str, Any]], package_id: str
) -> list[tuple[str, list[str]]]:
    """``(field, values)`` of each conflict statement of *graph*, each about
    the package *package_id*; a URL label's candidates name their key."""
    found = []
    for element in graph:
        statement = json.loads(element.get("statement", "{}"))
        if statement.get("kind") != "conflict":
            continue
        assert element["subject"] == package_id
        if statement["field"] == "project_url.Source":
            assert [c["location"] for c in statement["candidate"]] == [
                "project_urls.Source",
                "metadata.project_urls.Source",
            ]
        values = [c["value"] for c in statement["candidate"]]
        found.append((statement["field"], values))
    return found


def _build(
    surface: str, project: Path, out: Path, monkeypatch: pytest.MonkeyPatch
) -> str:
    """The SBOM of *project* on *surface* (``cli`` writes it to *out*)."""
    if surface == "library":
        created = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
        return generate_project_sbom(project, creation_metadata=created, offline=True)
    run_cli(["project", str(project), "--offline", "-o", str(out)], monkeypatch)
    return out.read_text(encoding="utf-8")


@pytest.mark.parametrize("surface", ["cli", "library"])
def test_the_sbom_states_each_conflict(
    surface: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One annotation per value kept on the main package, each author option
    its own; the same bytes in a second run."""
    project = tmp_path / "proj"
    (project / "p").mkdir(parents=True)
    (project / "p" / "__init__.py").write_bytes(b"x = 1\n")
    write_project(project, _ALL_CFG, _ALL_PY)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "0")

    sbom = _build(surface, project, tmp_path / "a.json", monkeypatch)
    assert sbom == _build(surface, project, tmp_path / "b.json", monkeypatch)
    graph = json.loads(sbom)["@graph"]
    (package,) = [
        e for e in graph if e["type"] == "software_Package" and e["name"] == "p"
    ]
    assert package["description"] == "py"
    assert package["software_homePage"] == "https://p"
    assert package["software_downloadLocation"] == "https://p/src"
    found = _conflict_values(graph, package["spdxId"])
    want = [row for row in _FIELDS if row[0] != "authors"]
    want += [("author", ["Py", "Cfg"]), ("author", ["p@x.org", "c@x.org"])]
    assert sorted(found) == sorted(want)


def test_the_statements_keep_the_order_of_the_records(tmp_path: Path) -> None:
    write_project(tmp_path, _ALL_CFG, _ALL_PY)
    metadata, _ = read_setuptools(tmp_path, quiet=True)
    assert [
        (field, [c["value"] for c in conflict_candidates(held)])
        for field, held in metadata.field_conflicts.items()
    ] == _FIELDS


@pytest.mark.parametrize("refuse", [False, True], ids=["warn", "refuse"])
def test_a_dropped_url_with_a_password_is_written_masked(
    refuse: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``setup.cfg``'s URL, overridden, is a candidate of the conflict: it
    is written masked, and the line says so."""
    write_project(tmp_path, _NAMED + "url = https://u:pw@h/c\n", "url='https://h/c'")
    monkeypatch.chdir(tmp_path)

    out = tmp_path / "out.spdx3.json"
    argv = ["project", str(tmp_path), "--offline", "-o", str(out)]
    if refuse:
        monkeypatch.setattr(sys, "argv", ["loom", *argv, "--refuse-url-credentials"])
        assert __main__.main() == 1
        assert not out.exists()
        return
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        run_cli(argv, monkeypatch)
    text = out.read_text(encoding="utf-8")
    assert "https://***:***@h/c" in text and "u:pw@" not in text
    assert any(
        "conflict-masked" in str(r.__dict__.get("pitloom_code", ""))
        or "states it masked" in r.getMessage()
        for r in caplog.records
    )
    assert "u:pw@" not in caplog.text
