# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One licence conflict record for a licence field beside classifiers, and
for sources of which one names no licence: a list of classifiers is a
candidate each, and an SPDX license expression that replaces a classifier is
concluded and still names it.

See also: test_licence_conflict_records.py (every other case) and
_licence_conflict_cases.py (the inputs).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core import claim as cm
from tests import _installed_dependency as dep
from tests.assemble._licence_conflict_cases import (
    APACHE,
    LABELS,
    SOLE,
    TROVE,
    Build,
    Case,
    expression,
    in_directory,
    installed,
    lacking,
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
    passed,
    stands,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_AGREE = cm.CONCLUSION_STATEMENTS_AGREE
_LIST = f'classifiers = ["{TROVE}MIT License", "{TROVE}ISC License (ISCL)"]\n'
_ONE = f'classifiers = ["{TROVE}{APACHE}"]\n'
_HEADERS = f"License-Expression: MIT\nClassifier: {TROVE}{APACHE}\n"
_NOT_COMPARABLE = cm.ELIGIBILITY_NOT_COMPARABLE
#: A licence in words of its own.
_OWN = (
    "Acme Terms\n\nYou may use this software inside your company, and nowhere else "
    "at all, under the conditions of the contract signed by both sides.\n"
)


def _with_table(more: str) -> Build:
    """A manifest whose ``license.file`` is :data:`_OWN`, and the lines *more*,
    with an MIT ``LICENSE``."""
    head = '[project]\nname = "p"\nversion = "1"\nlicense = {file = "A.txt"}\n'
    return in_directory(
        {"pyproject.toml": head + more, "A.txt": _OWN, "LICENSE": "MIT\n"}
    )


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
        if route != "sdist"
    },
    # an expression replaces the classifiers of its own source, no other's
    "an-expression-and-a-classifier-sdist": Case(
        on_route("sdist", expression("MIT") + _ONE, _HEADERS),
        ["MIT"],
        [],
        differ(
            kept("MIT", "PKG-INFO", agrees=("pyproject.toml",)),
            passed(APACHE, "PKG-INFO", agrees=("pyproject.toml",)),
        ),
    ),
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
    # one value stated twice is one candidate, whatever it names
    "a-name-stated-twice-and-another-file": Case(
        with_setup_py("license='BSD'", "", LICENSE="BSD\n", COPYING="MIT\n"),
        ["BSD", "MIT"],
        [],
        differ(
            stands("BSD", "setup.py", agrees=("LICENSE",)),
            stands("MIT", "COPYING"),
            reason=cm.NO_CONCLUSION_RELATION_UNKNOWN,
        ),
    ),
    # each names one licence, whichever that is
    "two-names-of-a-family": Case(
        with_setup_py("license='GPL'", "license = GPL+"),
        ["GPL"],
        [],
        differ(kept("GPL", "setup.py"), passed("GPL+", "setup.cfg")),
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
    # a licence file in words of its own (_OWN), as the text declared
    "own-text-over-a-value-that-names-none": Case(
        with_setup_py("license='Dual'", "", LICENSE=_OWN), [_OWN.strip()], [], None
    ),
    "a-named-own-text-and-a-file": Case(
        _with_table(""),
        [_OWN.strip(), "MIT"],
        [],
        differ(
            stands(_OWN.strip(), "pyproject.toml"),
            stands("MIT", "LICENSE"),
            reason=cm.NO_CONCLUSION_RELATION_UNKNOWN,
        ),
    ),
    "a-named-own-text-a-classifier-and-a-file": Case(
        _with_table(_ONE),
        [APACHE, "MIT"],
        [],
        differ(
            stands(APACHE, "pyproject.toml"),
            stands("MIT", "LICENSE"),
            passed(_OWN.strip(), "pyproject.toml", why=_NOT_COMPARABLE),
            grades=graded(APACHE, "MIT"),
        ),
    ),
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
}


@pytest.mark.parametrize("name", CASES)
def test_one_record_says_it(name: str, tmp_path: Path) -> None:
    lacks = lacking(CASES[name], tmp_path)
    assert not lacks, "\n".join(lacks)
