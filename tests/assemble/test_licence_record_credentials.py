# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A credential in a licence text: the conflict record of the licence states
it masked, and changes no licence of the SBOM for it. A text that two sources
state differently, or that is one of several licences that disagree, is masked
everywhere, whether or not a record is written.

See also: test_licence_record_written.py (how a record is written) and
tests/export/test_spdx3_credentials_limits.py (the masking alone).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3 import _license_conclusion
from pitloom.core.claim.conflict import parse_conflict_statement
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.extract._license_root_statements import disputed_texts
from tests._code_records import coded
from tests._license_graph import LICENSE_TYPES, license_value, text_behind
from tests._root_licence import (
    APACHE_TEXT,
    LGPL_TEXT,
    MIT_TEXT,
    graph_of_sbom,
    main_package,
)
from tests.assemble._licence_conflict_cases import (
    TROVE,
    Build,
    in_directory,
    installed,
    licence_text,
    on_route,
    with_setup_py,
)
from tests.assemble._licence_conflict_records import licence_records
from tests.assemble.fragment_licences_shared import concluding as _concluding
from tests.assemble.fragment_licences_shared import merge_files as _merge

pytestmark = pytest.mark.platform

_SECRET = "s3cret"
_TEXT = f"see https://user:{_SECRET}@h.example/x"
_MASKED = "see https://***:***@h.example/x"
_CODE = "credentials-unsafe/conflict-masked"
_WRITTEN = "credentials-unsafe/written"
#: The project whose licence text is of several lines, which has no line of its own.
_LONG = "in-a-part-of-a-text"
_PART = MIT_TEXT[:700]
_TABLE = licence_text(_TEXT)
_HEADER = f"License: {_TEXT}\n"


def _classifiers(*names: str) -> str:
    return f"classifiers = {json.dumps([TROVE + name for name in names])}\n"


_ISC, _BSD = "ISC License (ISCL)", "BSD License"
_HEADERS = f"{_HEADER}Classifier: {TROVE}{_ISC}\n"
_SPELT = _TABLE + _classifiers(_ISC, "Apache Software License")

#: Projects whose licence text a record holds, and nothing else masks.
_KEPT: dict[str, Build] = {
    "part-of-a-text": on_route("directory", _TABLE, LICENSE=_PART),
    # two licences that Pitloom cannot compare do not disagree
    _LONG: on_route(
        "directory", licence_text(f"{_PART.decode()}\n{_TEXT}"), LICENSE=APACHE_TEXT
    ),
    "setup-py": with_setup_py(f"license={_TEXT!r}", "", LICENSE=_PART.decode()),
    "part-hook": on_route("hook", _TABLE, LICENSE=_PART),
    "part-sdist": on_route("sdist", _TABLE, _HEADER, LICENSE=_PART),
    "part-wheel": on_route("embed-wheel", _TABLE, _HEADER, LICENSE=_PART),
    **{
        f"dependency-{route}": installed(route, _HEADER, LICENSE=_PART)
        for route in ("library", "hook", "env")
    },
}
#: Projects whose record alone holds the text: it gave way.
_GAVE_WAY: dict[str, Build] = {
    "classifiers": on_route("directory", _SPELT, LICENSE=LGPL_TEXT),
    "two-files-hook": on_route("hook", _TABLE, LICENSE=LGPL_TEXT, COPYING=_PART),
    "classifier-hook": on_route(
        "hook", _TABLE + _classifiers(_ISC), LICENSE=APACHE_TEXT
    ),
    "classifier-sdist": on_route(
        "sdist", _TABLE + _classifiers(_ISC), _HEADERS, LICENSE=APACHE_TEXT
    ),
    "classifier-wheel": on_route(
        "embed-wheel", _TABLE + _classifiers(_ISC), _HEADERS, LICENSE=APACHE_TEXT
    ),
    "classifier-dependency": installed("hook", _HEADERS, LICENSE=APACHE_TEXT),
}
#: Projects whose text is masked wherever it stands.
_MASKED_EVERYWHERE: dict[str, Build] = {
    "beside-a-licence": on_route("directory", _TABLE, LICENSE=b"MIT OR Foo\n"),
    "dependency": installed("library", _HEADER, LICENSE=b"MIT OR Foo\n"),
    "two-sources": with_setup_py(f"license={_TEXT!r}", f"license = {_TEXT}2"),
}


def _licences(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each licence element of *graph*, and each relationship to one."""
    return [
        e
        for e in graph
        if e["type"] in LICENSE_TYPES or "License" in str(e.get("relationshipType", ""))
    ]


def _records(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    subjects = {e["subject"] for e in graph if e["type"] == "Annotation"}
    return [r for s in sorted(subjects) for _, r in licence_records(graph, s)]


def _both(
    build: Build, tmp: Path, patch: pytest.MonkeyPatch
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The graph of *build*, and that of a run that writes no record."""
    (tmp / "a").mkdir()
    (tmp / "b").mkdir()
    graph = build(tmp / "a")
    with patch.context() as without:
        without.setattr(_license_conclusion, "add_licence_record", lambda *_: None)
        plain = build(tmp / "b")
    assert not _records(plain)
    return graph, plain


def _lines(caplog: pytest.LogCaptureFixture, wanted: str = _CODE) -> set[str]:
    """The lines with the code *wanted*, and none with the other of the two."""
    said = list(coded(caplog))
    found = {message for code, message in said if code == wanted}
    assert not {code for code, _ in said} & ({_CODE, _WRITTEN} - {wanted})
    assert _SECRET not in caplog.text
    caplog.clear()
    return found


@pytest.mark.parametrize("name", [*_KEPT, *_GAVE_WAY])
def test_a_record_changes_no_licence(
    name: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The licence elements are those the same project has without a record;
    the record itself holds the text masked, points at the element that
    states it, and breaks no rule. A licence of one line has the line of any
    value with a credential, one of several lines that of the record."""
    caplog.set_level(logging.INFO, logger="pitloom")
    build = {**_KEPT, **_GAVE_WAY}[name]
    graph, plain = _both(build, tmp_path, monkeypatch)
    assert _licences(graph) == _licences(plain)
    (record,) = _records(graph)
    assert _SECRET not in json.dumps(record)
    assert not parse_conflict_statement(record).problems
    (side,) = [c for c in record["candidate"] if _MASKED in c["value"]]
    written = name in _KEPT and name != _LONG
    (line,) = _lines(caplog, _WRITTEN if written else _CODE)
    if name in _KEPT:
        by_id = {str(e.get("spdxId")): e for e in graph}
        assert _TEXT in str(license_value(text_behind(by_id, by_id[side["ref"]])))
        if not written:
            assert "the record states it masked, another field of the SBOM as" in line
    else:
        assert "ref" not in side
        assert _SECRET not in json.dumps(graph)
        assert "the SBOM states it masked" in line


@pytest.mark.parametrize("name", _MASKED_EVERYWHERE)
def test_a_text_in_dispute_is_masked_everywhere(
    name: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    graph, plain = _both(_MASKED_EVERYWHERE[name], tmp_path, monkeypatch)
    assert _licences(graph) == _licences(plain)
    assert _MASKED in json.dumps(_licences(graph))
    assert _SECRET not in json.dumps([graph, plain])
    assert all("the SBOM states it masked" in line for line in _lines(caplog))


def test_a_text_no_licence_states_is_not_told_of(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``setup.py`` and ``setup.cfg`` differ, but one names no licence: no
    record, no credential, and no line that a record holds one."""
    caplog.set_level(logging.INFO, logger="pitloom")
    build = with_setup_py("license='MIT'", f"license = {_TEXT}", LICENSE="MIT\n")
    graph = build(tmp_path)
    assert not _records(graph)
    assert _SECRET not in json.dumps(graph)
    assert not _lines(caplog)


def test_one_licence_is_in_no_dispute() -> None:
    assert not disputed_texts((), [_TEXT, _TEXT])
    assert disputed_texts((), [_TEXT, "MIT"]) == (_TEXT, "MIT")


@pytest.mark.parametrize("lines", [1, 2])
def test_the_refuse_mode_refuses_nothing_for_the_record(
    tmp_path: Path, lines: int
) -> None:
    """A licence of several lines that states a URL is text; so is it in the
    record, masked. One of one line is refused for itself."""
    text = "\n".join([_TEXT, "A second line."][:lines])
    files = {
        "pyproject.toml": '[project]\nname = "demo"\nversion = "1"\n'
        + licence_text(text),
        "LICENSE": _PART.decode(),
    }
    in_directory(files)(tmp_path)
    policy = CredentialPolicy(refuse=True)
    if lines == 1:
        with pytest.raises(ValueError, match="hold credentials; the SBOM is refused"):
            generate_project_sbom(tmp_path, offline=True, credentials=policy)
        return
    graph = graph_of_sbom(
        generate_project_sbom(tmp_path, offline=True, credentials=policy)
    )
    (record,) = _records(graph)
    assert any(_MASKED in c["value"] for c in record["candidate"])
    assert _TEXT in json.dumps(_licences(graph))


@pytest.mark.parametrize("concluding", [False, True])
def test_a_merge_changes_no_licence_either(tmp_path: Path, concluding: bool) -> None:
    """The record of a merged SBOM stays masked, with its ``ref`` to the
    licence, which stays as written."""
    build = _KEPT["part-of-a-text"]
    (tmp_path / "a").mkdir()
    graph = build(tmp_path / "a")
    files = []
    for name in ("one", "two"):
        file = tmp_path / f"{name}.spdx3.json"
        document = {"@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"}
        file.write_text(json.dumps({**document, "@graph": graph}), encoding="utf-8")
        files.append(file)
    if concluding:
        files.append(_concluding(tmp_path, main_package(graph), "ISC"))
    merged = _merge(tmp_path, files)
    stated = [e for e in _licences(graph) if e["type"] in LICENSE_TYPES]
    assert _TEXT in json.dumps(stated)
    assert all(one in merged for one in stated)
    (record,) = _records(merged)
    assert _SECRET not in json.dumps(record)
    assert not parse_conflict_statement(record).problems
    (before,) = _records(graph)
    assert record["candidate"] == before["candidate"]
