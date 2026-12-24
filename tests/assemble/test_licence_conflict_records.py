# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One ``conflict/2`` record for the licence of a package, whoever differs:
two statements of its metadata, its metadata and a licence file, a library
caller. The records are written by hand and not built yet, so each case is
a strict ``xfail``; what is declared and concluded holds today.

See also: _licence_conflict_records.py (the comparison),
_licence_conflict_cases.py (the inputs),
test_licence_conflict_records_lists.py (the cases of the rules for a licence
field beside classifiers) and test_metadata_conflict_licences.py (what is
written today).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from tests import _installed_dependency as dep
from tests._root_licence import (
    APACHE_TEXT,
    LGPL3_TEXT,
    MIT_TEXT,
    main_package,
    said,
)
from tests.assemble._licence_conflict_cases import (
    APACHE,
    LABELS,
    SOLE,
    TROVE,
    Build,
    Case,
    Graph,
    built,
    by_caller,
    caller_gives_both,
    expression,
    installed,
    licence_text,
    on_route,
    with_setup_py,
)
from tests.assemble._licence_conflict_records import (
    CONCLUDED,
    DECLARED,
    Side,
    Wanted,
    concluded,
    differ,
    graded,
    kept,
    missing,
    passed,
    stands,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_UNKNOWN = cm.NO_CONCLUSION_RELATION_UNKNOWN
_SEVERAL = cm.NO_CLAIM_SEVERAL_TEXTS


def _by_caller(**more: Any) -> Side:
    return Side("MIT", cm.SELECTED, CONCLUDED, "caller", cm.SBOM_AUTHOR, **more)


def _named_in(value: str) -> Side:
    """A licence a text of several names, which declares none."""
    return passed(value, "LICENSE", asserter=cm.SBOM_TOOL, why=_SEVERAL, matched=True)


_MIT_APACHE = graded("MIT", "Apache-2.0")
_TWO = differ(
    kept("MIT", "setup.py"),
    passed("GPL-2.0-only", "setup.cfg"),
)
_PY_CFG = "license='MIT'", "license = GPL-2.0-only"
_DEP_FILE = f"{dep.INFO}/{dep.LICENSE}"
_NO_LICENCE = "expandedlicensing_NoneLicense"

CASES: dict[str, Case] = {
    **{
        f"a-file-differs-{route}": Case(
            on_route(
                route,
                expression("MIT"),
                "License-Expression: MIT\n",
                LICENSE=b"Apache-2.0\n",
            ),
            ["Apache-2.0", "MIT"],
            [],
            differ(
                stands("MIT", label),
                stands("Apache-2.0", "LICENSE"),
                grades=_MIT_APACHE,
            ),
        )
        for route, label in LABELS.items()
    },
    "a-file-text-differs": Case(
        on_route("directory", expression("MIT"), LICENSE=APACHE_TEXT),
        ["Apache-2.0", "MIT"],
        [],
        differ(
            stands("MIT", "pyproject.toml"),
            stands("Apache-2.0", "LICENSE", matched=True),
            grades=_MIT_APACHE,
        ),
    ),
    "a-family-and-another": Case(
        on_route(
            "directory", f'classifiers = ["{TROVE}BSD License"]\n', LICENSE=b"MIT\n"
        ),
        ["BSD License", "MIT"],
        [],
        differ(
            stands("BSD License", "pyproject.toml"),
            stands("MIT", "LICENSE"),
            grades=graded("BSD License", "MIT"),
        ),
    ),
    "two-variants-spelt-out": Case(
        on_route(
            "directory", expression("GPL-3.0-only"), LICENSE=b"GPL-3.0-or-later\n"
        ),
        ["GPL-3.0-only", "GPL-3.0-or-later"],
        [],
        differ(
            stands("GPL-3.0-only", "pyproject.toml"),
            stands("GPL-3.0-or-later", "LICENSE"),
            grades=graded("GPL-3.0-only", "GPL-3.0-or-later", grade=cm.INCOMPATIBLE),
        ),
    ),
    "no-licence-and-a-licence": Case(
        on_route("directory", expression("NONE"), LICENSE=b"MIT\n"),
        ["MIT", _NO_LICENCE],
        [],
        differ(
            stands("NONE", "pyproject.toml"),
            stands("MIT", "LICENSE"),
            grades=graded("NONE", "MIT", grade=cm.INCOMPATIBLE),
        ),
    ),
    "one-file-agrees": Case(
        on_route(
            "directory", expression("MIT"), LICENSE=b"MIT\n", COPYING=b"Apache-2.0\n"
        ),
        ["Apache-2.0", "MIT"],
        [],
        differ(
            stands("MIT", "pyproject.toml", agrees=("LICENSE",)),
            stands("Apache-2.0", "COPYING"),
            grades=_MIT_APACHE,
        ),
    ),
    "two-files-alone": Case(
        on_route("directory", "", LICENSE=b"MIT\n", COPYING=b"Apache-2.0\n"),
        ["Apache-2.0", "MIT"],
        [],
        differ(
            stands("MIT", "LICENSE"),
            stands("Apache-2.0", "COPYING"),
            grades=_MIT_APACHE,
        ),
    ),
    "a-value-that-names-none": Case(
        on_route("directory", licence_text("Dual"), LICENSE=b"MIT\n"),
        ["MIT"],
        ["MIT"],
        Wanted(
            (
                concluded("MIT", SOLE),
                stands("MIT", "LICENSE"),
                passed("Dual", "pyproject.toml", why=cm.ELIGIBILITY_NOT_COMPARABLE),
            ),
            {CONCLUDED: SOLE},
            {},
            None,
        ),
    ),
    "a-broken-expression": Case(
        on_route("directory", licence_text("MIT OR Foo-1.0"), LICENSE=b"MIT\n"),
        ["MIT", "MIT OR Foo-1.0"],
        [],
        differ(
            stands("MIT OR Foo-1.0", "pyproject.toml"),
            stands("MIT", "LICENSE"),
            reason=_UNKNOWN,
        ),
    ),
    "a-word-of-several-licences": Case(
        on_route("directory", licence_text("GPL"), LICENSE=b"MIT\n"),
        ["GPL", "MIT"],
        [],
        differ(
            stands("GPL", "pyproject.toml"), stands("MIT", "LICENSE"), reason=_UNKNOWN
        ),
    ),
    "a-file-of-several-texts": Case(
        on_route(
            "directory",
            expression("MIT"),
            LICENSE=APACHE_TEXT + b"\n\n" + LGPL3_TEXT,
        ),
        ["MIT"],
        [],
        differ(
            stands("MIT", "pyproject.toml"),
            _named_in("Apache-2.0"),
            _named_in("LGPL-3.0-only"),
            reason=_SEVERAL,
        ),
    ),
    "a-field-and-a-classifier": Case(
        on_route(
            "directory", licence_text("MIT") + f'classifiers = ["{TROVE}{APACHE}"]\n'
        ),
        ["MIT"],
        [],
        differ(
            kept("MIT", "pyproject.toml"),
            passed(APACHE, "pyproject.toml"),
        ),
    ),
    "a-header-text-and-a-classifier": Case(
        on_route(
            "sdist",
            "",
            f"{dep.header_text(MIT_TEXT)}Classifier: {TROVE}{APACHE}\n",
        ),
        ["MIT"],
        [],
        differ(
            kept("MIT", "PKG-INFO", matched=True),
            passed(APACHE, "PKG-INFO"),
        ),
    ),
    "two-manifests": Case(with_setup_py(*_PY_CFG), ["MIT"], [], _TWO),
    # the example of the ruling (steps 8 and 9, question 13)
    "two-manifests-and-a-file": Case(
        with_setup_py(*_PY_CFG, LICENSE="Apache-2.0\n"),
        ["Apache-2.0", "MIT"],
        [],
        differ(
            stands("MIT", "setup.py", rule=cm.RULE_SOURCE_ORDER),
            stands("Apache-2.0", "LICENSE"),
            passed("GPL-2.0-only", "setup.cfg"),
            grades=_MIT_APACHE,
        ),
    ),
    "a-file-agrees-with-the-one-kept": Case(
        with_setup_py(*_PY_CFG, LICENSE="MIT\n"),
        ["MIT"],
        [],
        _TWO._replace(
            sides=(kept("MIT", "setup.py", agrees=("LICENSE",)), _TWO.sides[1])
        ),
    ),
    # the plan's open question 1, its default
    "a-file-agrees-with-the-one-passed-over": Case(
        with_setup_py(*_PY_CFG, LICENSE="GPL-2.0-only\n"),
        ["GPL-2.0-only", "MIT"],
        [],
        differ(
            stands("MIT", "setup.py"),
            stands("GPL-2.0-only", "LICENSE", agrees=("setup.cfg",)),
            grades=graded("MIT", "GPL-2.0-only"),
        ),
    ),
    "an-sdists-manifest-and-a-file": Case(
        on_route(
            "sdist",
            licence_text("GPL-2.0-only"),
            "License: MIT\n",
            LICENSE=b"Apache-2.0\n",
        ),
        ["Apache-2.0", "MIT"],
        [],
        differ(
            stands("MIT", "PKG-INFO", rule=cm.RULE_SOURCE_ORDER),
            stands("Apache-2.0", "LICENSE"),
            passed("GPL-2.0-only", "pyproject.toml"),
            grades=_MIT_APACHE,
        ),
    ),
    "a-licence-text-in-setup-py": Case(
        with_setup_py(f"license={APACHE_TEXT.decode()!r}", "license = MIT"),
        ["Apache-2.0"],
        [],
        differ(
            kept("Apache-2.0", "setup.py", matched=True),
            passed("MIT", "setup.cfg"),
        ),
    ),
    "every-statement-of-the-metadata": Case(
        with_setup_py(
            f"license='MIT', classifiers=['{TROVE}{APACHE}']",
            "license = GPL-2.0-only",
            **{"p.egg-info/PKG-INFO": "Name: p\nVersion: 1\nLicense: ISC\n"},
        ),
        ["MIT"],
        [],
        differ(
            kept("MIT", "setup.py"),
            passed(APACHE, "setup.py"),
            passed("GPL-2.0-only", "setup.cfg"),
            passed("ISC", "PKG-INFO"),
        ),
    ),
    "a-caller-concludes": Case(
        by_caller(None),
        ["Apache-2.0"],
        ["MIT"],
        Wanted((_by_caller(), stands("Apache-2.0", "pyproject.toml")), {}, {}, None),
    ),
    "a-caller-concludes-in-words": Case(
        by_caller("Source: my review"),
        ["Apache-2.0"],
        ["MIT"],
        Wanted(
            (
                _by_caller(note="Source: my review"),
                stands("Apache-2.0", "pyproject.toml"),
            ),
            {},
            {},
            None,
        ),
    ),
    "a-caller-gives-both": Case(
        caller_gives_both,
        ["Apache-2.0"],
        ["MIT"],
        Wanted(
            (
                _by_caller(),
                stands("Apache-2.0", "caller", asserter=cm.SBOM_AUTHOR),
            ),
            {},
            {},
            None,
        ),
    ),
    **{
        f"a-dependencys-headers-{route}": Case(
            installed(route, f"License: MIT\n{dep.OSI}{APACHE}\n"),
            ["MIT"],
            [],
            differ(
                kept("MIT", label),
                passed(APACHE, label),
            ),
            dep.DEP,
        )
        for route, label in (
            ("library", "installed metadata"),
            ("hook", "installed metadata"),
            ("env", "deployed package metadata"),
        )
    },
    "a-dependencys-file": Case(
        installed("library", dep.BSD, LICENSE=MIT_TEXT),
        ["BSD License", "MIT"],
        [],
        differ(
            stands("BSD License", "installed metadata"),
            stands("MIT", _DEP_FILE, matched=True),
            grades=graded("BSD License", "MIT"),
        ),
        dep.DEP,
    ),
    "a-dependencys-headers-and-file": Case(
        installed(
            "library", f"License: BSD License\n{dep.OSI}{APACHE}\n", LICENSE=MIT_TEXT
        ),
        ["BSD License", "MIT"],
        [],
        differ(
            stands("BSD License", "installed metadata", rule=cm.RULE_SOURCE_ORDER),
            stands("MIT", _DEP_FILE, matched=True),
            passed(APACHE, "installed metadata"),
            grades=graded("BSD License", "MIT"),
        ),
        dep.DEP,
    ),
    "a-dependencys-header-text-and-file": Case(
        installed("library", dep.header_text(MIT_TEXT), LICENSE=APACHE_TEXT),
        ["Apache-2.0", "MIT"],
        [],
        differ(
            stands("MIT", "installed metadata", matched=True),
            stands("Apache-2.0", _DEP_FILE, matched=True),
            grades=_MIT_APACHE,
        ),
        dep.DEP,
    ),
}


@pytest.mark.parametrize("name", CASES)
def test_what_is_declared_and_concluded(name: str, tmp_path: Path) -> None:
    """The relationships each record wanted has to agree with, today."""
    case = CASES[name]
    found = said(*built(case, tmp_path))
    assert (found.declared, found.concluded) == (case.declared, case.concluded)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="slice 10: a licence conflict is not one conflict/2 record yet",
)
@pytest.mark.parametrize("name", CASES)
def test_one_record_says_it(name: str, tmp_path: Path) -> None:
    case = CASES[name]
    lacks = missing(*built(case, tmp_path), case.wanted)
    assert not lacks, "\n".join(lacks)


@pytest.mark.parametrize(
    "build",
    [
        on_route("directory", expression("MIT"), LICENSE=b"MIT\n"),
        on_route(
            "directory",
            f'classifiers = ["{TROVE}BSD License"]\n',
            LICENSE=b"BSD-3-Clause\n",
        ),
        on_route("directory", expression("GPL-3.0-or-later"), LICENSE=b"GPL-3.0\n"),
    ],
    ids=["one-licence", "a-family-and-its-member", "a-variant-not-stated"],
)
def test_no_record_where_nothing_differs(build: Build, tmp_path: Path) -> None:
    graph = build(tmp_path)
    assert not missing(graph, main_package(graph), None)


def _record(**changes: Any) -> dict[str, Any]:
    """A record as wanted of ``two-manifests``, but for *changes*."""
    claim = {"asserter": cm.ORIGINATOR, "basis": cm.DECLARED, "kind": cm.KIND_MANIFEST}
    kept_side = {**claim, "value": "MIT", "source": "setup.py", "status": cm.SELECTED}
    kept_side |= {"slot": DECLARED, "rule": cm.RULE_SOURCE_ORDER, "ref": "#L"}
    other = {**claim, "value": "GPL-2.0-only", "source": "setup.cfg"}
    record: dict[str, Any] = {
        "schema": cm.CONFLICT_SCHEMA,
        "kind": cm.CONFLICT_KIND,
        "field": cm.LICENSE_FIELD,
        "candidate": [kept_side, {**other, "status": cm.PASSED_OVER}],
        "rule": {DECLARED: cm.RULE_SOURCE_ORDER},
        "no_conclusion": cm.NO_CONCLUSION_DIFFERS,
    }
    return {**record, **changes}


def _with(record: dict[str, Any], target: str = "#L", count: int = 1) -> Graph:
    """The graph of a package *P* that declares *target* and has *record*."""
    note = {"type": "Annotation", "subject": "P", "statement": json.dumps(record)}
    kind = "hasDeclaredLicense"
    link = {"type": "Relationship", "from": "P", "to": [target]}
    return [
        {**link, "relationshipType": kind},
        *({**note, "spdxId": f"x#Annotation-conflict-{n}"} for n in range(count)),
    ]


def test_the_comparison_tells_each_part() -> None:
    """What the cases above rest on: a record as wanted is, and one with a
    part changed is not, whatever part it is."""
    record = _record()
    assert not missing(_with(record), "P", _TWO)
    first, second = record["candidate"]
    stands_too = {**second, "status": cm.COEXISTING, "slot": DECLARED, "ref": "#M"}
    changed: list[Graph] = [
        _with(record, count=0),
        _with(record, count=2),
        _with(record, target="#M"),
        _with(_record(rule={})),
        _with(_record(grade=[{"pair": [0, 1], "grade": cm.COMPATIBLE}])),
        _with(_record(no_conclusion=cm.NO_CONCLUSION_RELATION_UNKNOWN)),
        _with(_record(candidate=[first, stands_too])),
        _with(_record(candidate=[{**first, "value": "ISC"}, second])),
        _with(_record(candidate=[first, {**second, "ref": "#M"}])),
    ]
    assert all(missing(graph, "P", _TWO) for graph in changed)
