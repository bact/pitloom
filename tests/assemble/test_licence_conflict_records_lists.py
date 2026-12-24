# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The cases of one licence conflict record that rest on the rules for a
licence field beside classifiers (pull request 867): which licences are
declared differs without them, so each case is held whole, and fails, until
both are in.

See also: test_licence_conflict_records.py (every other case) and
_licence_conflict_cases.py (the inputs).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core import claim as cm
from tests import _installed_dependency as dep
from tests._root_licence import said
from tests.assemble._licence_conflict_cases import (
    APACHE,
    LABELS,
    SOLE,
    TROVE,
    Case,
    built,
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

_AGREE = cm.CONCLUSION_STATEMENTS_AGREE
_LIST = f'classifiers = ["{TROVE}MIT License", "{TROVE}ISC License (ISCL)"]\n'
_ONE = f'classifiers = ["{TROVE}{APACHE}"]\n'
_HEADERS = f"License-Expression: MIT\nClassifier: {TROVE}{APACHE}\n"
_NOT_COMPARABLE = cm.ELIGIBILITY_NOT_COMPARABLE


def _over_classifiers(label: str) -> Wanted:
    """An SPDX license expression that replaces the classifier beside it:
    it is concluded, and the record still names what gave way."""
    sides: tuple[Side, ...] = (
        concluded("MIT", SOLE),
        kept("MIT", label),
        passed(APACHE, label),
    )
    rules = {DECLARED: cm.RULE_SOURCE_ORDER, CONCLUDED: SOLE}
    return Wanted(sides, rules, {}, None)


CASES: dict[str, Case] = {
    "proprietary-and-a-file": Case(
        on_route("directory", licence_text("Proprietary"), LICENSE=b"MIT\n"),
        ["MIT", "Proprietary"],
        [],
        differ(
            stands("Proprietary", "pyproject.toml"),
            stands("MIT", "LICENSE"),
            grades=graded("Proprietary", "MIT"),
        ),
    ),
    **{
        f"an-expression-and-a-classifier-{route}": Case(
            on_route(route, expression("MIT") + _ONE, _HEADERS),
            ["MIT"],
            ["MIT"],
            _over_classifiers(label),
        )
        for route, label in LABELS.items()
    },
    "an-expression-and-a-classifier-of-a-dependency": Case(
        installed("library", _HEADERS),
        ["MIT"],
        ["MIT"],
        _over_classifiers("installed metadata"),
        dep.DEP,
    ),
    "an-expression-a-classifier-and-a-file": Case(
        on_route("directory", expression("MIT") + _ONE, LICENSE=b"BSD-3-Clause\n"),
        ["BSD-3-Clause", "MIT"],
        [],
        differ(
            stands("MIT", "pyproject.toml", rule=cm.RULE_SOURCE_ORDER),
            stands("BSD-3-Clause", "LICENSE"),
            passed(APACHE, "pyproject.toml"),
            grades=graded("MIT", "BSD-3-Clause"),
        ),
    ),
    "a-list-and-a-file": Case(
        on_route("directory", _LIST, LICENSE=b"Apache-2.0\n"),
        ["Apache-2.0", "ISC", "MIT"],
        [],
        differ(
            stands("MIT", "pyproject.toml"),
            stands("ISC", "pyproject.toml"),
            stands("Apache-2.0", "LICENSE"),
            grades=graded("MIT", "ISC", "Apache-2.0"),
        ),
    ),
    "a-field-and-a-list": Case(
        on_route("directory", licence_text("Zlib") + _LIST),
        ["Zlib"],
        [],
        differ(
            kept("Zlib", "pyproject.toml"),
            passed("MIT", "pyproject.toml"),
            passed("ISC", "pyproject.toml"),
        ),
    ),
    # metadata-conflicts-as-built.md, item 8, its two examples
    "proprietary-and-internal-and-a-file": Case(
        with_setup_py(
            "license='Proprietary'", "license = Internal", LICENSE="BSD-3-Clause\n"
        ),
        ["BSD-3-Clause", "Proprietary"],
        [],
        differ(
            stands("Proprietary", "setup.py"),
            stands("BSD-3-Clause", "LICENSE"),
            passed("Internal", "setup.cfg", why=_NOT_COMPARABLE),
            grades=graded("Proprietary", "BSD-3-Clause"),
        ),
    ),
    "a-choice-a-classifier-and-an-installed-copy": Case(
        with_setup_py(
            f"license='BSD-3-Clause OR MIT', classifiers=['{TROVE}{APACHE}']",
            "",
            **{"p.egg-info/PKG-INFO": "Name: p\nVersion: 1\nLicense: MIT License\n"},
        ),
        ["BSD-3-Clause OR MIT"],
        [],
        differ(
            kept("BSD-3-Clause OR MIT", "setup.py"),
            passed(APACHE, "setup.py"),
            passed("MIT", "PKG-INFO"),
        ),
    ),
    # item 9, and the plan's open question 1, its default
    "proprietary-over-the-licence-of-the-file": Case(
        with_setup_py(
            "license='Proprietary'", "license = Apache-2.0", LICENSE="Apache-2.0\n"
        ),
        ["Apache-2.0", "Proprietary"],
        [],
        differ(
            stands("Proprietary", "setup.py"),
            stands("Apache-2.0", "LICENSE", agrees=("setup.cfg",)),
            grades=graded("Proprietary", "Apache-2.0"),
        ),
    ),
    "a-value-that-names-none-over-a-licence": Case(
        with_setup_py("license='Dual'", "license = Apache-2.0", LICENSE="Apache-2.0\n"),
        ["Apache-2.0"],
        ["Apache-2.0"],
        Wanted(
            (
                concluded("Apache-2.0", _AGREE),
                stands("Apache-2.0", "setup.cfg", agrees=("LICENSE",)),
                passed("Dual", "setup.py", why=_NOT_COMPARABLE),
            ),
            {CONCLUDED: _AGREE},
            {},
            None,
        ),
    ),
}


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="slice 10, on the rules of pull request 867: no such record yet",
)
@pytest.mark.parametrize("name", CASES)
def test_one_record_says_it(name: str, tmp_path: Path) -> None:
    case = CASES[name]
    graph, package = built(case, tmp_path)
    found = said(graph, package)
    lacks = missing(graph, package, case.wanted)
    if (found.declared, found.concluded) != (case.declared, case.concluded):
        lacks.append(f"declared {found.declared}, concluded {found.concluded}")
    assert not lacks, "\n".join(lacks)
