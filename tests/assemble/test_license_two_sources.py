# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What two sources of a project's metadata state of its licence, a field and
``License ::`` classifiers each: one answer on every surface, whichever source
comes first. Only a conflict's kept side is the order's.

See also: :mod:`tests.assemble.test_license_one_source` (every surface that
reads one source), :mod:`tests.assemble.test_license_classifiers_sources` and
:mod:`tests.assemble.test_license_three_sources`.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from pitloom.extract.project import read_project
from pitloom.extract.project.sdist import read_sdist
from tests._code_records import coded
from tests._license_graph import project_graph
from tests._root_licence import Said, said
from tests.assemble.conftest import _make_sdist

_OSI = "License :: OSI Approved :: "
_TROVE = {
    "MIT": f"{_OSI}MIT License",
    "MIT-0": f"{_OSI}MIT No Attribution License (MIT-0)",
    "ISC": f"{_OSI}ISC License (ISCL)",
    "Apache": f"{_OSI}Apache Software License",
    "BSD": f"{_OSI}BSD License",
    "GPLv3+": f"{_OSI}GNU General Public License v3 or later (GPLv3+)",
    "GPLv3": f"{_OSI}GNU General Public License v3 (GPLv3)",
    "LGPLv2+": f"{_OSI}GNU Lesser General Public License v2 or later (LGPLv2+)",
    "LGPLv3": f"{_OSI}GNU Lesser General Public License v3 (LGPLv3)",
    "Other": "License :: Other/Proprietary License",
    "Domain": "License :: Public Domain",
}
_HEAD = "Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n"
_TABLE = '[project]\nname = "demo"\nversion = "1.0"\n'


class Source(NamedTuple):
    """The licence field of one source, and its classifiers by short name;
    *spdx*, whether the field is one of SPDX license expressions (PEP 639)."""

    field: str = ""
    listed: str = ""
    spdx: bool = False

    @property
    def classifiers(self) -> list[str]:
        return [_TROVE[name] for name in self.listed.split()]


def _headers(source: Source) -> str:
    name = "License-Expression" if source.spdx else "License"
    field = f"{name}: {source.field}\n" if source.field else ""
    return field + "".join(f"Classifier: {one}\n" for one in source.classifiers)


def _table(source: Source) -> str:
    value = f'"{source.field}"' if source.spdx else f'{{text = "{source.field}"}}'
    field = f"license = {value}\n" if source.field else ""
    return f"{field}classifiers = {json.dumps(source.classifiers)}\n"


def _sdist(tmp: Path, first: Source, second: Source) -> list[dict[str, Any]]:
    members: dict[str, bytes | None] = {
        "PKG-INFO": f"{_HEAD}{_headers(first)}".encode(),
        "pyproject.toml": f"{_TABLE}{_table(second)}".encode(),
    }
    path = _make_sdist(tmp, members=members)
    return project_graph(read_sdist(path, read_config=False).metadata)


def _installed(tmp: Path, first: Source, second: Source) -> list[dict[str, Any]]:
    (tmp / "pyproject.toml").write_text(f"{_TABLE}{_table(first)}", encoding="utf-8")
    (tmp / "demo.egg-info").mkdir()
    pkg_info = f"{_HEAD}{_headers(second)}"
    (tmp / "demo.egg-info" / "PKG-INFO").write_text(pkg_info, encoding="utf-8")
    return project_graph(read_project(tmp)[0])


def _setuptools(tmp: Path, first: Source, second: Source) -> list[dict[str, Any]]:
    keywords = f"license={first.field!r}, " if first.field else ""
    if first.listed:
        keywords += f"classifiers={first.classifiers!r}"
    (tmp / "setup.py").write_text(
        "from setuptools import setup\n"
        f"setup(name='demo', version='1.0', {keywords})\n",
        encoding="utf-8",
    )
    options = f"license = {second.field}\n" if second.field else ""
    if second.listed:
        options += "classifiers =\n" + "".join(
            f"    {one}\n" for one in second.classifiers
        )
    (tmp / "setup.cfg").write_text(f"[metadata]\n{options}", encoding="utf-8")
    return project_graph(read_project(tmp, include_installed_metadata=False)[0])


_SURFACES: dict[str, Callable[[Path, Source, Source], list[dict[str, Any]]]] = {
    "sdist": _sdist,
    "installed": _installed,
    "setuptools": _setuptools,
}

_AMBIGUOUS = "license-ambiguous"
_CONFLICT = "metadata-conflict"
_PASSED = "metadata-no-effect/no-license-named"
_REPLACED = "license-conflict"
_CODES = {_AMBIGUOUS, _CONFLICT, _PASSED, _REPLACED}


class Answer(NamedTuple):
    """What the SBOM declares and concludes, and the codes said."""

    declared: list[str]
    concluded: str | None
    codes: list[str]


class Case(NamedTuple):
    """Two sources, and the one answer of both orders; *kept_second* that of
    a conflict which keeps the second's licence, *answer* the first's."""

    first: Source
    second: Source
    answer: Answer
    kept_second: Answer | None = None


_MIT = Source("MIT")
_MIT_ISC = Source("", "MIT ISC")
_EACH = Answer(["ISC", "MIT"], None, [_AMBIGUOUS])
_EACH_KEPT = Answer(["ISC", "MIT"], None, [_AMBIGUOUS, _CONFLICT])
_EACH_KEPT_PASSED = Answer(["ISC", "MIT"], None, [_AMBIGUOUS, _CONFLICT, _PASSED])


def _kept(licence: str, *codes: str) -> Answer:
    return Answer([licence], None, sorted([_CONFLICT, *codes]))


_CASES = {
    "field-and-unfinished": Case(_MIT, Source("MIT OR"), _kept("MIT"), _kept("MIT OR")),
    "field-and-unfinished-in-brackets": Case(
        _MIT, Source("(MIT OR)"), _kept("MIT"), _kept("(MIT OR)")
    ),
    "field-and-one-with-a-placeholder": Case(
        _MIT, Source("MIT OR UNKNOWN"), _kept("MIT"), _kept("MIT OR UNKNOWN")
    ),
    "broken-in-another-case": Case(
        Source("MIT or BSD"),
        Source("(mit OR BSD)"),
        Answer(["MIT or BSD"], None, []),
        Answer(["(mit OR BSD)"], None, []),
    ),
    # the field that can be read is declared
    "field-and-a-broken-one-that-agrees": Case(
        Source("MIT OR BSD-3-Clause", "MIT BSD"),
        Source("Dual license: MIT or BSD", "MIT BSD"),
        Answer(["BSD-3-Clause OR MIT"], "BSD-3-Clause OR MIT", []),
    ),
    # a licence that only its respelt name tells is one the other lacks
    "field-respelt-and-a-broken-one": Case(
        Source("GNU Lesser GPL v3"),
        Source("MIT or BSD"),
        _kept("GNU Lesser GPL v3"),
        _kept("MIT or BSD"),
    ),
    "field-and-a-broken-one-that-names-more": Case(
        Source("MIT"),
        Source("MIT or Apache License"),
        _kept("MIT"),
        _kept("MIT or Apache License"),
    ),
    # names too long together to be a name are no licence text
    "field-and-three-long-names": Case(
        Source("MIT/X11"),
        Source("Dual", "MIT-0 GPLv3 LGPLv3"),
        _kept("MIT/X11"),
        Answer(
            ["GPL-3.0", "LGPL-3.0", "MIT-0"], None, [_AMBIGUOUS, _CONFLICT, _PASSED]
        ),
    ),
    "unfinished-with-its-classifier": Case(
        Source("MIT", "MIT"),
        Source("MIT and", "MIT"),
        _kept("MIT"),
        _kept("MIT and"),
    ),
    "second-differs-in-itself": Case(
        Source("", "BSD"), Source("BSD-3-Clause", "GPLv3+"), _kept("BSD-3-Clause")
    ),
    "second-names-two": Case(
        Source("Dual"), Source("MIT", "ISC"), _kept("MIT", _PASSED)
    ),
    # a name of no licence gives way unless each source lists it
    "one-of-a-vague-list": Case(
        Source("", "MIT"), Source("", "MIT Other"), Answer(["MIT"], "MIT", [_PASSED])
    ),
    "vague-lists": Case(
        Source("", "MIT Other"),
        Source("", "MIT Domain"),
        Answer(["MIT"], "MIT", [_PASSED]),
    ),
    "same-vague-list": Case(
        Source("", "MIT Other"),
        Source("", "MIT Other"),
        Answer(["MIT", "Other/Proprietary License"], None, [_AMBIGUOUS]),
    ),
    "field-of-the-list": Case(_MIT, _MIT_ISC, _EACH),
    "field-with-its-list": Case(Source("MIT", "MIT ISC"), _MIT, _EACH),
    "same-list": Case(_MIT_ISC, _MIT_ISC, _EACH),
    "wider-list": Case(
        _MIT_ISC,
        Source("", "MIT ISC Apache"),
        Answer(["Apache Software License", "ISC", "MIT"], None, [_AMBIGUOUS]),
    ),
    "one-of-the-list": Case(Source("", "MIT"), _MIT_ISC, _EACH),
    "lists-apart": Case(
        _MIT_ISC,
        Source("", "MIT Apache"),
        _EACH_KEPT,
        Answer(["Apache Software License", "MIT"], None, [_AMBIGUOUS, _CONFLICT]),
    ),
    "lists-apart-dual": Case(
        Source("Dual", "MIT ISC"),
        Source("Dual", "MIT Apache"),
        _EACH_KEPT_PASSED,
        Answer(
            ["Apache Software License", "MIT"], None, [_AMBIGUOUS, _CONFLICT, _PASSED]
        ),
    ),
    "dual-list-and-licence": Case(
        Source("Dual", "MIT ISC"),
        Source("Zlib"),
        _EACH_KEPT_PASSED,
        _kept("Zlib", _PASSED),
    ),
    "dual-one-and-licence": Case(
        Source("Dual", "MIT"),
        Source("Zlib"),
        _kept("MIT", _PASSED),
        _kept("Zlib", _PASSED),
    ),
    "dual-list-and-one-of-it": Case(
        Source("Dual", "MIT ISC"),
        Source("", "MIT"),
        Answer(["ISC", "MIT"], None, [_AMBIGUOUS, _PASSED]),
    ),
    "list-and-licence": Case(_MIT_ISC, Source("Zlib"), _EACH_KEPT, _kept("Zlib")),
    "list-and-no-licence": Case(
        _MIT_ISC, Source("Dual"), Answer(["ISC", "MIT"], None, [_AMBIGUOUS, _PASSED])
    ),
    "comma-of-another": Case(
        Source("MIT, Zlib"), _MIT_ISC, _kept("MIT, Zlib"), _EACH_KEPT
    ),
    "comma-of-the-list": Case(
        Source("MIT, ISC"),
        _MIT_ISC,
        Answer(["ISC", "MIT"], None, [_AMBIGUOUS, _PASSED]),
    ),
    "old-name": Case(
        Source("MIT/X11"),
        Source("", "MIT MIT-0"),
        Answer(["MIT", "MIT-0"], None, [_AMBIGUOUS, _PASSED]),
    ),
    "expression-of-one-more": Case(
        Source("MIT OR Zlib"),
        Source("", "MIT"),
        Answer(["MIT OR Zlib"], "MIT OR Zlib", []),
    ),
    "expression-partly-of-the-list": Case(
        Source("MIT OR Zlib"), _MIT_ISC, _kept("MIT OR Zlib"), _EACH_KEPT
    ),
    "expression-of-the-list": Case(
        Source("ISC OR MIT"), _MIT_ISC, Answer(["ISC OR MIT"], "ISC OR MIT", [])
    ),
    "variant-in-a-list": Case(
        Source("GPL-3.0"),
        Source("", "MIT GPLv3+"),
        Answer(["GPL-3.0", "GPL-3.0-or-later", "MIT"], None, [_AMBIGUOUS]),
    ),
    "variant-of-one": Case(
        Source("GPL-3.0"),
        Source("", "GPLv3+"),
        Answer(["GPL-3.0"], "GPL-3.0-or-later", []),
    ),
    "variant-lgpl": Case(
        Source("LGPL-2.1"),
        Source("", "LGPLv2+"),
        Answer(["LGPL-2.1"], "LGPL-2.1-or-later", []),
    ),
    "variant-of-a-term": Case(
        Source("MIT OR GPL-3.0"),
        Source("", "MIT GPLv3+"),
        Answer(["GPL-3.0 OR MIT"], "GPL-3.0-or-later OR MIT", []),
    ),
    "variant-of-an-expression": Case(
        Source("MIT OR GPL-3.0-or-later"),
        Source("MIT OR GPL-3.0"),
        Answer(["GPL-3.0-or-later OR MIT"], "GPL-3.0-or-later OR MIT", []),
        Answer(["GPL-3.0 OR MIT"], "GPL-3.0-or-later OR MIT", []),
    ),
    "variants-that-differ": Case(
        Source("GPL-3.0", "GPLv3+"),
        Source("GPL-3.0-only"),
        _kept("GPL-3.0"),
        _kept("GPL-3.0-only"),
    ),
    "part-kept": Case(
        Source("MIT", "MIT ISC"), Source("Zlib"), _EACH_KEPT, _kept("Zlib")
    ),
    "part-of-lists-apart": Case(
        Source("MIT", "MIT ISC"),
        Source("", "MIT Apache"),
        _EACH_KEPT,
        Answer(["Apache Software License", "MIT"], None, [_AMBIGUOUS, _CONFLICT]),
    ),
    "part-and-another-of-it": Case(Source("MIT", "MIT ISC"), Source("", "ISC"), _EACH),
    "part-of-three": Case(
        Source("MIT OR ISC"),
        Source("", "MIT ISC Apache"),
        Answer(["Apache Software License", "ISC OR MIT"], None, [_AMBIGUOUS]),
    ),
    "expression-of-more": Case(
        Source("ISC AND MIT AND Zlib"),
        _MIT_ISC,
        Answer(["ISC AND MIT AND Zlib"], "ISC AND MIT AND Zlib", []),
    ),
    "spdx-part": Case(
        Source("MIT", spdx=True), _MIT_ISC, Answer(["MIT"], "MIT", [_REPLACED])
    ),
    "spdx-part-of-three": Case(
        Source("MIT OR ISC", spdx=True),
        Source("MIT OR ISC", "MIT ISC Apache"),
        Answer(["ISC OR MIT"], "ISC OR MIT", [_REPLACED]),
    ),
    "spdx-all": Case(
        Source("ISC OR MIT", spdx=True),
        _MIT_ISC,
        Answer(["ISC OR MIT"], "ISC OR MIT", []),
    ),
    "spdx-and-another": Case(
        Source("MIT", spdx=True),
        Source("", "Apache"),
        Answer(["MIT"], "MIT", [_REPLACED]),
    ),
    "spdx-and-another-nameless": Case(
        Source("MIT OR Zlib", spdx=True),
        Source("Dual", "MIT ISC"),
        Answer(["MIT OR Zlib"], "MIT OR Zlib", [_REPLACED, _PASSED]),
    ),
    # the exception is for classifiers alone
    "spdx-and-another-field": Case(
        Source("MIT", spdx=True),
        Source("Apache-2.0", "Apache"),
        _kept("MIT"),
        _kept("Apache-2.0"),
    ),
    "spdx-field-that-is-none": Case(
        Source("Proprietary", spdx=True),
        _MIT_ISC,
        _kept("Proprietary"),
        _EACH_KEPT,
    ),
    "spdx-open-variant": Case(
        Source("GPL-3.0", spdx=True),
        Source("", "GPLv3+"),
        Answer(["GPL-3.0"], "GPL-3.0-or-later", []),
    ),
    "proprietary-and-list": Case(
        Source("Proprietary"), _MIT_ISC, _kept("Proprietary"), _EACH_KEPT
    ),
    "proprietary-and-licence": Case(
        Source("Proprietary"), _MIT, _kept("Proprietary"), _kept("MIT")
    ),
    "proprietary-and-family": Case(
        Source("Proprietary"),
        Source("", "BSD"),
        _kept("Proprietary"),
        _kept("BSD License"),
    ),
    "proprietary-twice": Case(
        Source("Proprietary", "Other"),
        Source("Proprietary", "Other"),
        Answer(["Proprietary"], None, [_PASSED]),
    ),
    "one-field-says-more": Case(
        _MIT, Source("MIT OR Zlib"), _kept("MIT"), _kept("MIT OR Zlib")
    ),
    "no-licence-and-one": Case(
        Source("Dual"), Source("MIT", "Other"), Answer(["MIT"], "MIT", [_PASSED])
    ),
    "no-licence-twice": Case(
        Source("Dual", "Other"), Source("Dual", "Other"), Answer(["Dual"], None, [])
    ),
    "own-conflict-first": Case(
        Source("ISC OR MIT", "GPLv3+"),
        _MIT,
        _kept("ISC OR MIT"),
        _kept("MIT"),
    ),
    "family-of-no-term": Case(
        Source("MIT OR Zlib"),
        Source("", "BSD"),
        _kept("MIT OR Zlib"),
        _kept("BSD License"),
    ),
    "lists-of-a-variant": Case(
        Source("", "MIT GPLv3"),
        Source("", "MIT GPLv3+"),
        Answer(["GPL-3.0-or-later", "MIT"], None, [_AMBIGUOUS]),
    ),
    "classifiers-of-a-variant": Case(
        Source("", "GPLv3"),
        Source("", "GPLv3+"),
        Answer(["GPL-3.0-or-later"], "GPL-3.0-or-later", []),
    ),
    # the list of more names says less: every licence is declared
    "variants-hide-no-licence": Case(
        Source("", "GPLv3 GPLv3+"),
        Source("", "MIT GPLv3+"),
        Answer(["GPL-3.0-or-later", "MIT"], None, [_AMBIGUOUS]),
    ),
    "longer-list-hides-no-licence": Case(
        Source("", "MIT GPLv3 GPLv3+"),
        Source("", "MIT ISC GPLv3+"),
        Answer(["GPL-3.0-or-later", "ISC", "MIT"], None, [_AMBIGUOUS]),
    ),
    "variants-in-one-list": Case(
        Source("", "GPLv3 GPLv3+"),
        Source("", "GPLv3+"),
        Answer(["GPL-3.0", "GPL-3.0-or-later"], None, [_AMBIGUOUS]),
    ),
    "list-and-nameless-list": Case(
        _MIT_ISC,
        Source("", "Other"),
        Answer(["ISC", "MIT"], None, [_AMBIGUOUS, _PASSED]),
    ),
    "no-licence-field-and-classifier": Case(
        Source("BSD style"), Source("", "Other"), Answer(["BSD style"], None, [])
    ),
    "second-field-speaks": Case(
        Source("Dual", "MIT"), _MIT, Answer(["MIT"], "MIT", [_PASSED])
    ),
    "broken-and-nameless": Case(
        Source("MIT OR Foo"),
        Source("", "Other"),
        Answer(["MIT OR Foo"], None, [_PASSED]),
    ),
    "nameless-in-the-list": Case(
        _MIT, Source("", "MIT Other"), Answer(["MIT"], "MIT", [_PASSED])
    ),
}


def _keeps_second(surface: str, first: Source, second: Source) -> bool:
    """Whether a conflict keeps the *second* source's licence: setuptools
    reads the field of either file before the classifiers of either."""
    return surface == "setuptools" and not first.field and bool(second.field)


@pytest.mark.parametrize("turned", [False, True], ids=["as-given", "turned"])
@pytest.mark.parametrize("surface", _SURFACES)
@pytest.mark.parametrize("name", _CASES)
def test_two_sources_have_one_answer(
    surface: str,
    name: str,
    turned: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    case = _CASES[name]
    if surface == "setuptools" and (case.first.spdx or case.second.spdx):
        pytest.skip("setup.cfg and setup.py have no field of SPDX expressions here")
    first, second = case.first, case.second
    if turned:
        first, second = second, first
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found: Said = said(_SURFACES[surface](tmp_path, first, second))
    codes = sorted({str(code) for code, _ in coded(caplog)} & _CODES)
    wanted = case.answer
    if turned != _keeps_second(surface, first, second):
        wanted = case.kept_second or wanted
    got = Answer(found.declared, next(iter(found.concluded), None), codes)
    assert got == wanted
    assert bool(found.conflicts) == (_CONFLICT in codes)
