# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What one source states of a licence, a field beside several
``License ::`` classifiers: one answer on every surface that can hold both,
for a project and for a dependency.

``loom env`` and a wheel to embed read the metadata of an installed copy and
of an archive, as here. A model or dataset card has a list and no field, and a
``CITATION.cff`` or ``codemeta.json`` list is a licence file's: neither can
hold these cases.

See also: :mod:`tests.assemble.test_license_two_sources`.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from licenseid import LicenseDetector

from pitloom.extract import _license_text_match
from pitloom.extract.project import read_project
from tests._code_records import coded
from tests._license_graph import dependency_graph, hook_metadata, project_graph
from tests._root_licence import ROUTES, Said, Sources, said
from tests.assemble._license_readers import (
    EXPRESSION_READERS,
    READERS,
    Reader,
    from_poetry,
)

_OSI = "License :: OSI Approved :: "
_MIT = f"{_OSI}MIT License"
_ISC = f"{_OSI}ISC License (ISCL)"
_PSF = "License :: OSI Approved :: Python Software Foundation License"
_APACHE = f"{_OSI}Apache Software License"
_BSD = f"{_OSI}BSD License"
_ZLIB = f"{_OSI}zlib/libpng License"
_LGPL2_PLUS = f"{_OSI}GNU Lesser General Public License v2 or later (LGPLv2+)"
_GPL3_PLUS = f"{_OSI}GNU General Public License v3 or later (GPLv3+)"
_VAGUE = "License :: Other/Proprietary License"

#: The licence of a graph read from a field and classifiers.
Surface = Callable[[str, list[str], Path], Said]


def _project(reader: Reader, field: str, listed: list[str], tmp: Path) -> Said:
    return said(project_graph(reader(field or None, listed, tmp)))


def _dependency(graph: list[dict[str, Any]]) -> Said:
    (found,) = (e["spdxId"] for e in graph if e.get("name") == "dep")
    return said(graph, found)


def _installed(key: str, field: str, listed: list[str], _: Path) -> Said:
    fields = {key: field} if field else {}
    return _dependency(dependency_graph(fields, classifiers=listed, offline=True))


def _pypi(key: str, field: str, listed: list[str], _: Path) -> Said:
    return _dependency(dependency_graph(None, {key: field, "classifiers": listed}))


#: With a field of free text, whose name is no promise of an expression.
_FREE: dict[str, Surface] = {
    **{
        name: partial(_project, reader)
        for name, reader in {**READERS, "poetry": from_poetry}.items()
        if name != "pyproject-string"
    },
    "dependency-installed": partial(_installed, "License"),
    "dependency-pypi": partial(_pypi, "license"),
}
#: With a field of SPDX license expressions (PEP 639).
_SPDX: dict[str, Surface] = {
    **{name: partial(_project, read) for name, read in EXPRESSION_READERS.items()},
    "dependency-installed": partial(_installed, "License-Expression"),
    "dependency-pypi": partial(_pypi, "license_expression"),
}

_AMBIGUOUS = "license-ambiguous"
_CONFLICT = "metadata-conflict"
_PASSED = "metadata-no-effect/no-license-named"
_REPLACED = "license-conflict"
_CODES = {_AMBIGUOUS, _CONFLICT, _PASSED, _REPLACED}


class Answer(NamedTuple):
    """What the SBOM declares and concludes, and the codes said."""

    declared: list[str]
    concluded: list[str]
    codes: list[str]


_EACH = Answer(["ISC", "MIT"], [], [_AMBIGUOUS])

#: Id -> the field, the classifiers, the answer.
_WITH_FREE: dict[str, tuple[str, list[str], Answer]] = {
    "none": ("", [_MIT, _ISC], _EACH),
    "one-of-them": ("MIT", [_MIT, _ISC], _EACH),
    "some-of-them": (
        "MIT OR ISC",
        [_MIT, _ISC, _APACHE],
        Answer(["Apache Software License", "ISC OR MIT"], [], [_AMBIGUOUS]),
    ),
    "all-of-them": (
        "ISC AND MIT",
        [_MIT, _ISC],
        Answer(["ISC AND MIT"], ["ISC AND MIT"], []),
    ),
    "more-than-they": (
        "ISC AND MIT AND Zlib",
        [_MIT, _ISC],
        Answer(["ISC AND MIT AND Zlib"], ["ISC AND MIT AND Zlib"], []),
    ),
    "a-family-and-a-name-not-told": (
        "",
        ["License :: Public Domain", _PSF],
        Answer(
            ["Public Domain", "Python Software Foundation License"], [], [_AMBIGUOUS]
        ),
    ),
    "none-of-them": ("Zlib", [_MIT, _ISC], Answer(["Zlib"], [], [_CONFLICT])),
    "no-licence": (
        "Dual",
        [_MIT, _ISC],
        Answer(["ISC", "MIT"], [], [_AMBIGUOUS, _PASSED]),
    ),
    "proprietary": (
        "Proprietary",
        [_MIT, _ISC],
        Answer(["Proprietary"], [], [_CONFLICT]),
    ),
    # what LicenseID cannot tell of a licence it does not know is declared
    "an-own-licence": (
        "LicenseRef-Foo",
        [_MIT, _APACHE],
        Answer(["Apache Software License", "LicenseRef-Foo", "MIT"], [], [_AMBIGUOUS]),
    ),
    # a broken expression: all of the list, or an operand nothing names
    "broken-of-the-list": (
        "Dual license: MIT or BSD",
        [_MIT, _BSD],
        Answer(["Dual license: MIT or BSD"], [], []),
    ),
    "broken-and-more-than-it": (
        "MIT or BSD",
        [_MIT, _BSD, _APACHE],
        Answer(["Apache Software License", "MIT or BSD"], [], [_AMBIGUOUS]),
    ),
    # each version of a licence is another, though the names are alike
    "broken-and-another-version": (
        "GPL-2.0 or BSD",
        [f"{_OSI}GNU General Public License v2 (GPLv2)", _BSD, _GPL3_PLUS],
        Answer(["GPL-2.0 or BSD", "GPL-3.0-or-later"], [], [_AMBIGUOUS]),
    ),
    # an id whose name has no words of a licence, and the trove's LGPL 2
    "broken-with-a-plain-id": (
        "BSD or Zlib",
        [_BSD, _ZLIB],
        Answer(["BSD or Zlib"], [], []),
    ),
    "broken-with-lgpl-2.1": (
        "LGPL-2.1 or BSD",
        [_BSD, _LGPL2_PLUS],
        Answer(["LGPL-2.1 or BSD"], [], []),
    ),
    "broken-of-another": (
        "MIT or BSD",
        [_GPL3_PLUS],
        Answer(["MIT or BSD"], [], [_CONFLICT]),
    ),
    # an operand is missing: what else it names is not known
    "unfinished-in-brackets": (
        "(MIT OR )",
        [_MIT],
        Answer(["(MIT OR )"], [], [_CONFLICT]),
    ),
    "unfinished-twice": (
        "MIT OR OR BSD",
        [_MIT, _BSD],
        Answer(["MIT OR OR BSD"], [], [_CONFLICT]),
    ),
    "unfinished-at-the-start": (
        "OR MIT",
        [_MIT],
        Answer(["OR MIT"], [], [_CONFLICT]),
    ),
    "an-own-licence-and-a-family": (
        "LicenseRef-Foo",
        [_APACHE],
        Answer(["LicenseRef-Foo"], ["LicenseRef-Foo"], [_REPLACED]),
    ),
    "unfinished-and-one": (
        "MIT OR",
        [_MIT],
        Answer(["MIT OR"], [], [_CONFLICT]),
    ),
    "broken-and-one": (
        "Public domain and MIT",
        [_MIT],
        Answer(["Public domain and MIT"], [], [_CONFLICT]),
    ),
    "broken-and-several": (
        "Public domain and MIT",
        [_MIT, _APACHE],
        Answer(["Public domain and MIT"], [], [_CONFLICT]),
    ),
    "beside-a-vague-one": ("MIT", [_MIT, _VAGUE], Answer(["MIT"], ["MIT"], [_PASSED])),
}
#: The same, and the classifiers the provenance names as left out.
_WITH_SPDX: dict[str, tuple[str, list[str], Answer, str | None]] = {
    "an-own-licence-and-a-family": (
        "LicenseRef-Foo",
        [_APACHE],
        Answer(["LicenseRef-Foo"], ["LicenseRef-Foo"], [_REPLACED]),
        "Apache Software License",
    ),
    "an-own-licence-and-several": (
        "LicenseRef-Foo",
        [_MIT, _APACHE],
        Answer(["LicenseRef-Foo"], ["LicenseRef-Foo"], [_REPLACED]),
        "Apache Software License, MIT License",
    ),
    "one-of-them": (
        "MIT",
        [_MIT, _ISC],
        Answer(["MIT"], ["MIT"], [_REPLACED]),
        "ISC License (ISCL)",
    ),
    "some-of-them": (
        "MIT OR ISC",
        [_MIT, _ISC, _APACHE],
        Answer(["ISC OR MIT"], ["ISC OR MIT"], [_REPLACED]),
        "Apache Software License",
    ),
    "all-of-them": (
        "MIT OR ISC",
        [_MIT, _ISC],
        Answer(["ISC OR MIT"], ["ISC OR MIT"], []),
        None,
    ),
    "none-of-them": (
        "MIT",
        [_APACHE],
        Answer(["MIT"], ["MIT"], [_REPLACED]),
        "Apache Software License",
    ),
    "part-each": (
        "MIT OR Zlib",
        [_MIT, _ISC],
        Answer(["MIT OR Zlib"], ["MIT OR Zlib"], [_REPLACED]),
        "ISC License (ISCL)",
    ),
}


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return sorted({str(code) for code, _ in coded(caplog)} & _CODES)


@pytest.mark.parametrize("surface", _FREE)
@pytest.mark.parametrize("case", _WITH_FREE)
def test_a_free_text_field_beside_classifiers(
    case: str, surface: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    field, listed, answer = _WITH_FREE[case]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = _FREE[surface](field, listed, tmp_path)
    assert Answer(found.declared, found.concluded, _codes(caplog)) == answer
    assert bool(found.conflicts) == bool({_CONFLICT, _REPLACED} & set(answer.codes))


@pytest.mark.parametrize(
    "case",
    [
        "broken-and-more-than-it",
        "broken-and-another-version",
        "broken-with-a-plain-id",
        "broken-of-another",
        "unfinished-and-one",
        "unfinished-in-brackets",
        "unfinished-twice",
    ],
)
def test_a_broken_field_loses_no_classifier_with_no_database(
    case: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """As in an isolated build: the same answer as with the database."""
    real = partial(LicenseDetector, db_path=str(tmp_path / "none.db"))
    monkeypatch.setattr(_license_text_match, "LicenseDetector", real)
    field, listed, answer = _WITH_FREE[case]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = _FREE["sdist"](field, listed, tmp_path)
    assert _license_text_match.ask_detector(lambda one: one, declared=True) is None
    assert Answer(found.declared, found.concluded, _codes(caplog)) == answer


@pytest.mark.parametrize("broken", ["MIT or BSD", "MIT or Apache License"])
@pytest.mark.parametrize("turned", [False, True], ids=["as-given", "turned"])
def test_a_broken_field_is_a_conflict_with_no_database(
    broken: str, turned: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The licence that only the broken one of two sources names."""
    real = partial(LicenseDetector, db_path=str(tmp_path / "none.db"))
    monkeypatch.setattr(_license_text_match, "LicenseDetector", real)
    first, second = ("MIT", broken) if turned else (broken, "MIT")
    table = f'license = {{text = "{second}"}}\n'
    found = said(ROUTES["sdist"](tmp_path, Sources(table, f"License: {first}\n", {})))
    assert (found.declared, found.concluded) == ([first], [])
    assert found.conflicts == [sorted(("MIT", broken))]


@pytest.mark.parametrize("surface", _SPDX)
@pytest.mark.parametrize("case", _WITH_SPDX)
def test_an_expression_field_beside_classifiers(
    case: str, surface: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The expression replaces the classifiers (PEP 639)."""
    field, listed, answer, _ = _WITH_SPDX[case]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = _SPDX[surface](field, listed, tmp_path)
    # pyproject-metadata refuses the two keys whatever they say
    codes = [_REPLACED] if surface == "pyproject-string" else answer.codes
    # a record exactly when the expression does not say all the list does
    assert bool(found.conflicts) == (_REPLACED in answer.codes)
    assert Answer(found.declared, found.concluded, _codes(caplog)) == answer._replace(
        codes=codes
    )
    assert [c for c, _ in coded(caplog)].count(_REPLACED) == len(codes)


@pytest.mark.parametrize("surface", EXPRESSION_READERS)
@pytest.mark.parametrize("case", _WITH_SPDX)
def test_the_provenance_names_the_classifiers_left_out(
    case: str, surface: str, tmp_path: Path
) -> None:
    field, listed, _, left_out = _WITH_SPDX[case]
    graph = project_graph(EXPRESSION_READERS[surface](field, listed, tmp_path))
    statements = [json.loads(e["statement"]) for e in graph if "statement" in e]
    entries = [one.get("field", {}) for one in statements if one["kind"] == "fields"]
    noted = [
        one["license_concluded"].get("note")
        for one in entries
        if "license_concluded" in one
    ]
    assert noted == [left_out and f"classifiers left out: {left_out}"]


@pytest.mark.parametrize(
    ("field", "listed", "codes"),
    [
        ("Dual", [_MIT], [_PASSED]),
        ("Proprietary", [_MIT, _ISC], [_CONFLICT]),
        ("GPL-3.0", [_GPL3_PLUS], []),
        ("MIT", [_MIT], [_REPLACED]),
        ("MIT", [_MIT, _ISC], [_REPLACED]),
    ],
)
def test_a_string_says_that_the_classifiers_are_dropped_only_when_they_are(
    field: str,
    listed: list[str],
    codes: list[str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _SPDX["pyproject-string"](field, listed, tmp_path)
    assert _codes(caplog) == codes


@pytest.mark.parametrize("name", ["read_project", "hook_metadata"])
def test_a_poetry_classifier_beside_an_expression_is_another_source(
    name: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\nlicense = "MIT"\n'
        f'[tool.poetry]\nclassifiers = ["{_APACHE}"]\n',
        encoding="utf-8",
    )
    read = {
        "read_project": lambda: read_project(tmp_path)[0],
        "hook_metadata": lambda: hook_metadata(tmp_path),
    }
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(project_graph(read[name]()))
    assert (found.declared, found.concluded) == (["MIT"], [])
    assert _codes(caplog) == [_CONFLICT]


@pytest.mark.parametrize(
    ("field", "listed", "codes"),
    [
        ("MIT OR", [_MIT, _ISC], [_AMBIGUOUS]),
        ("MIT OR", [_BSD, _ISC], [_CONFLICT]),
        ("UNKNOWN", [_MIT, _ISC], [_AMBIGUOUS]),
    ],
)
def test_poetry_classifiers_beside_free_text(
    field: str,
    listed: list[str],
    codes: list[str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        f'[project]\nname = "demo"\nversion = "1.0"\nlicense.text = "{field}"\n'
        f"[tool.poetry]\nclassifiers = {json.dumps(listed)}\n",
        encoding="utf-8",
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(project_graph(read_project(tmp_path)[0]))
    assert found.concluded == []
    assert _codes(caplog) == codes


def test_each_project_of_a_process_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for number, field in enumerate(("MIT", "Zlib")):
            (tmp_path / str(number)).mkdir()
            _SPDX["wheel"](field, [_APACHE], tmp_path / str(number))
    assert [c for c, _ in coded(caplog)].count(_REPLACED) == 2


def test_the_names_left_out_are_kept_beside_a_callers_conclusion(
    tmp_path: Path,
) -> None:
    metadata = EXPRESSION_READERS["wheel"]("MIT", [_MIT, _ISC], tmp_path)
    metadata.license_concluded = "Apache-2.0"
    text = json.dumps(project_graph(metadata))
    assert "classifiers left out: ISC License (ISCL)" in text


@pytest.mark.parametrize("second", ["MIT", "Zlib"], ids=["agree", "differ"])
def test_two_licence_fields_and_a_classifier(second: str) -> None:
    """The two fields of one source are compared, then the classifier."""
    fields = {"License-Expression": "MIT", "License": second}
    found = _dependency(dependency_graph(fields, classifiers=[_MIT], offline=True))
    assert found.declared == ["MIT"]
    assert found.concluded == (["MIT"] if second == "MIT" else [])
    assert bool(found.conflicts) == (second != "MIT")
