# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One licence statement beside many that all differ from it, which leave no
pair to stop at: the answer is that of every pair, and the work grows with the
list.

See also: :mod:`tests.extract.test_license_many` (whether any two conflict).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from functools import partial
from itertools import combinations_with_replacement, product

import pytest

from pitloom.assemble.spdx3._conflict_written import StandingRules
from pitloom.core import claim as cm
from pitloom.core.claim_entry import claims_entry
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract import _license_root_conflict, _license_words
from pitloom.extract._license_apart import Others
from pitloom.extract._license_declared import (
    DeclaredLicences,
    is_name_of,
    tells_another_licence,
)
from pitloom.extract._license_relation import DIFFERS, SAME, SILENT, relate
from pitloom.extract._license_root_conflict import statements_differ
from pitloom.extract._license_statement import (
    MATCHED,
    TIE,
    LicenseStatement,
    read_statement,
)
from pitloom.extract._license_value_beside import names_another_licence
from tests.extract._license_counts import counted
from tests.extract.license_statement_rows import MANIFEST

_EXPRESSIONS = (
    "MIT",
    "Apache-2.0",
    "MIT WITH AdditionRef-a",
    "GPL-2.0",
    "GPL-2.0-only",
    "GPL-2.0-or-later",
    "LicenseRef-a",
    "LicenseRef-a-only",
    "LicenseRef-a-or-later",
    "MIT OR Apache-2.0",
    "GPL-2.0-only OR LicenseRef-a",
    "NONE",
)
_OTHERS = ("BSD License", "Proprietary", "proprietary", "MIT OR Foo", "Dual")


def _value(text: str) -> LicenseStatement:
    found = read_statement(text, MANIFEST)
    assert found is not None
    return found


def test_one_differs_from_each_as_it_does_from_every_one() -> None:
    found = set()
    values = list(map(_value, _EXPRESSIONS + _OTHERS))
    for one in values[: len(_EXPRESSIONS)]:
        for others in combinations_with_replacement(values, 2):
            kinds = [relate(one, other).kind for other in others]
            differ = all(kind == DIFFERS for kind in kinds)
            assert Others(others).all_differ_from(one) is differ
            told = [k for k, o in zip(kinds, others, strict=True) if o.expression]
            agree = any(kind in (SAME, SILENT) for kind in told)
            assert Others(others).agree(one) is agree
            found.add((differ, agree))
    assert found == {(True, False), (False, True), (False, False)}


def _listed(*values: str) -> StatedLicence:
    names = tuple(f"License :: OSI Approved :: {one}" for one in values)
    return StatedLicence(names, cm.SourceRef(label="PKG-INFO"))


_NAMES = (
    "MIT",
    "MIT WITH AdditionRef-a",
    "LGPL-2.1-only",
    "LGPL-2.0-only",
    "BSD License",
    "MIT OR Foo",
    "GPL v9",
    "GNU Lesser GPL v3",
    "MIT, foo",
    "GPL with exception",
    "Dual",
    "Proprietary",
    "LicenseRef-a",
    "NONE",
)


def test_two_lists_differ_as_every_pair_does(monkeypatch: pytest.MonkeyPatch) -> None:
    pairs = list(combinations_with_replacement(_NAMES, 2))
    lists = [(_listed(*a), _listed(*b)) for a, b in product(pairs[::3], pairs[1::3])]
    # pylint: disable-next=protected-access
    differ = _license_root_conflict._two_licences
    by_pair = [differ(*both) for both in lists]
    monkeypatch.setattr(_license_root_conflict, "FEW_PAIRS", 0)
    assert [differ(*both) for both in lists] == by_pair
    assert set(by_pair) == {True, False}


def test_a_text_that_tells_no_licence_is_not_apart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unread = LicenseStatement("LICENSE", MATCHED, TIE, "LICENSE", candidates=("MIT",))
    sides = {"PKG-INFO": [unread], "pyproject.toml": [_value("ISC"), _value("Zlib")]}
    monkeypatch.setattr(_license_root_conflict, "FEW_PAIRS", 0)
    monkeypatch.setattr(
        _license_root_conflict, "each_statement", lambda one: sides[one.source.label]
    )
    ours = _listed()
    theirs = ours._replace(source=cm.SourceRef(label="pyproject.toml"))
    # pylint: disable-next=protected-access
    assert _license_root_conflict._two_licences(ours, theirs) is False


def _lists(form: str, other: str, size: int) -> None:
    ones, others = (
        _listed(*(text.format(i) for i in range(size))) for text in (form, other)
    )
    # pylint: disable-next=protected-access
    assert _license_root_conflict._two_licences(ones, others)


_RESPELLED = "GNU Lesser GPL v3 WITH AdditionRef-a{0}"


def _long_value(size: int) -> None:
    listed = [f"MIT WITH AdditionRef-a{i}" for i in range(size)]
    told = tells_another_licence(
        _value("/".join(listed) + ", foo"), map(_value, listed)
    )
    assert told is False


def _entries(size: int) -> None:
    source = cm.SourceRef(
        label="PKG-INFO", kind=cm.KIND_CORE_METADATA, location="Classifier"
    )
    claims = [
        cm.Claim(
            field="declaredLicense",
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
            source=source,
            value=f"LicenseRef-a{i}",
        )
        for i in range(size)
    ]
    record = cm.ConflictRecord(
        field="declaredLicense",
        candidates=tuple(
            cm.Candidate(claim=replace(one, rule="r1"), status=cm.SELECTED, slot="x")
            for one in claims
        ),
        rules=(),
    )
    rules = StandingRules(record)
    assert all(rules.named_in(claims_entry(one)).count("r1") == 1 for one in claims)


@pytest.mark.parametrize(
    "work",
    [
        partial(_lists, "MIT WITH AdditionRef-a{0}", "LicenseRef-a{0}"),
        partial(
            _lists,
            "MIT WITH AdditionRef-a{0}",
            "GNU Lesser GPL v3 WITH AdditionRef-a{0}",
        ),
        partial(_lists, "GPL foo{0}", "MIT WITH AdditionRef-a{0}"),
        partial(_lists, "GPL v9.{0}", "GPL-2.0-only WITH AdditionRef-a{0}"),
        _long_value,
        _entries,
    ],
    ids=["expressions", "respelled", "words", "versions", "long-value", "entries"],
)
def test_the_work_grows_with_the_list(work: Callable[[int], None]) -> None:
    counts = []
    for size in (40, 80):
        with counted() as found:
            work(size)
        counts.append(found)
    assert counts[1]
    for what in counts[1]:
        assert counts[1][what] <= 2.1 * counts[0][what] + 10, what


def test_with_no_database_the_words_as_written_are_compared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[object] = []
    monkeypatch.setattr(
        _license_words, "ask_detector", lambda *_, **__: asked.append(1)
    )
    # nothing to compare with: nothing to ask, nor to say
    assert DeclaredLicences([]).are_named_by("BSD") is False
    assert not asked
    assert is_name_of("BSD", _value("BSD License"))
    assert not is_name_of("MIT", _value("BSD License"))
    assert not names_another_licence(_value("GPL foo"), [_value("MIT")])
    assert asked


def test_two_lists_of_many_differ() -> None:
    many = [f"MIT WITH AdditionRef-a{i}" for i in range(20)]
    ours, theirs = _listed(*many), _listed(*many[::-1])
    assert statements_differ(ours, theirs) is False
