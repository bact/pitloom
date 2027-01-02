# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A value that names no licence (``GPL version 3 for foo``) beside each one
of many: the answer is that of comparing them one by one, and the work grows
with the list.

See also: :mod:`tests.extract.test_license_apart` (one licence beside many)
and :mod:`tests.extract.test_license_words` (the words).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import replace
from itertools import combinations

import pytest

from pitloom.extract import _license_each, _license_words
from pitloom.extract._license_declared import DeclaredLicences
from pitloom.extract._license_each import EachLicence
from pitloom.extract._license_relation import DIFFERS, names_no_licence, relate
from pitloom.extract._license_statement import (
    MATCHED,
    LicenseStatement,
    read_statement,
)
from pitloom.extract._license_value_beside import names_another_licence
from tests.extract._license_counts import counted
from tests.extract.license_statement_rows import MANIFEST

#: Told apart by word, by version, by exception and by the licences listed.
_VALUES = (
    "GPL",
    "GPL version 3 for foo",
    "GPL version 2 and version 9",
    "GPL with exception",
    "GNU Lesser GPL v3",
    "GNU Lesser GPL v3 WITH AdditionRef-e",
    "MIT GPL foo",
    "MIT/X11",
    "foo, MIT",
    "MIT, ISC, foo",
    "foo, GPL-2.0-only",
    "GPL-2.0-or-later, foo",
    "foo, NONE",
    "foo v3",
)
_NAMED = (
    "MIT",
    "MIT WITH AdditionRef-e",
    "MIT OR ISC",
    "MIT OR LicenseRef-a",
    "GPL-2.0",
    "GPL-2.0-only",
    "GPL-3.0-or-later",
    "GPL-2.0-only WITH AdditionRef-e",
    "LGPL-3.0-only",
    "LicenseRef-a",
    "NONE",
    "BSD License",
    "GNU General Public License (GPL)",
    "Proprietary",
    "proprietary",
    "MIT OR Foo",
    "GPL OR Foo",
)


def _value(text: str) -> LicenseStatement:
    found = read_statement(text, MANIFEST)
    assert found is not None
    return found


def test_a_value_names_another_than_each_as_than_every_one() -> None:
    named = list(map(_value, _NAMED))
    found = set()
    assert all(names_no_licence(_value(text)) for text in _VALUES)
    for value in map(_value, _VALUES):
        alone = [names_another_licence(value, [one]) for one in named]
        assert [EachLicence([one]).is_none_of(value) for one in named] == alone
        assert EachLicence(named).is_none_of(value) is all(alone)
        for pair in combinations(range(len(named)), 2):
            each = EachLicence([named[i] for i in pair])
            assert each.is_none_of(value) is all(alone[i] for i in pair)
        found.update(alone)
    assert found == {True, False}


def test_a_licence_listed_differs_from_each_as_two_relate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whatever licence LicenseID reads a part of the value as."""
    named = list(map(_value, _NAMED))
    found = set()
    for text in (*_NAMED[:11], "GPL-2.0-or-later", "MIT OR GPL-2.0-only", "ISC"):
        licence = _value(text)
        monkeypatch.setattr(
            _license_each, "listed_in", lambda _, one=licence: iter([one])
        )
        differ = [relate(licence, one).kind == DIFFERS for one in named]
        for one, alone in zip(named, differ, strict=True):
            assert EachLicence([one]).is_none_of(_value("foo, x")) is alone
        both = [one for one, alone in zip(named, differ, strict=True) if alone]
        assert EachLicence(both).is_none_of(_value("foo, x"))
        found.update(differ)
    assert found == {True, False}


def test_a_licence_that_may_be_one_stated_still_differs_from_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``GPL-2.0`` may be the ``GPL-2.0-only`` of a text that is ``MIT``
    too, and may be its ``-or-later`` form: neither says less."""
    stated = replace(
        _value("GPL-2.0-only"),
        method=MATCHED,
        variant_stated=None,
        same_text=("MIT",),
    )
    listed = _value("GPL-2.0")
    assert relate(listed, stated).kind == DIFFERS
    monkeypatch.setattr(_license_each, "listed_in", lambda _: iter([listed]))
    assert EachLicence([stated]).is_none_of(_value("foo, x"))


def test_no_licence_listed_is_read_once_none_is_left(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read: list[int] = []
    licence = _value("ISC")

    def listing(_: str) -> Iterator[LicenseStatement]:
        for place in range(9):
            read.append(place)
            yield licence

    monkeypatch.setattr(_license_each, "listed_in", listing)
    assert EachLicence([_value("MIT")]).is_none_of(_value("foo, x"))
    assert read == [0]


def test_each_licence_listed_is_compared_while_some_are_left() -> None:
    each = EachLicence(map(_value, ["GPL-2.0-only", "GPL-3.0-only"]))
    assert each.is_none_of(_value("foo, GPL-2.0-only, GPL-3.0-only"))


def test_the_answers_kept_are_few_and_the_same(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    values = list(map(_value, _VALUES))
    each = EachLicence(map(_value, _NAMED[:3]))
    answers = [each.is_none_of(value) for value in values]
    monkeypatch.setattr(_license_each, "_MAX_KEPT", 1)
    each = EachLicence(map(_value, _NAMED[:3]))
    assert [each.is_none_of(value) for value in values * 2] == answers * 2


def test_with_no_database_no_value_names_another(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    each = EachLicence([_value("MIT")])
    assert each.is_none_of(_value("GPL"))
    monkeypatch.setattr(_license_words, "ask_detector", lambda *_, **__: None)
    assert not each.is_none_of(_value("GPL"))


def test_of_many_the_last_one_is_told_too() -> None:
    """In a list too long for one word of bits, and at its ends."""
    many = [f"GPL-2.0-only WITH AdditionRef-e{i}" for i in range(70)]
    value = _value("GPL version 3, see the website")
    each = EachLicence(map(_value, many))
    # the second answer is of the places kept from the first
    for _ in range(2):
        assert not each.is_none_of(_value("GPL version 2 for foo"))
    assert EachLicence(map(_value, many)).is_none_of(value)
    assert not EachLicence(map(_value, [*many, "GPL-3.0-only"])).is_none_of(value)
    assert not EachLicence(map(_value, ["GPL-3.0-only", *many])).is_none_of(value)
    # a few that are left are asked for the words beside the name too
    for few, more in ((16, True), (17, False)):
        each = EachLicence(map(_value, many[:few]))
        assert each.is_none_of(_value("GPL version 2 for foo")) is more


@pytest.mark.parametrize("database", [True, False], ids=["database", "none"])
def test_many_values_that_are_not_read_name_a_licence_as_one_does(
    monkeypatch: pytest.MonkeyPatch, database: bool
) -> None:
    if not database:
        monkeypatch.setattr(_license_words, "ask_detector", lambda *_, **__: None)
    foreign = [_value(f"MIT OR Foo{i}") for i in range(20)]
    found = set()
    family = "GNU General Public License (GPL)"
    for text in ("LGPL OR Foo", "MIT AND x", "BSD License", "Proprietary", family):
        for value in ("GNU Lesser GPL v3", "GNU GPL v2", "GPL"):
            given = _value(value)
            alone = [names_another_licence(given, [one]) for one in foreign]
            alone.append(names_another_licence(given, [_value(text)]))
            many = DeclaredLicences([*foreign, _value(text)])
            if all(alone):
                assert many.has_not(given)
            if value != "GPL":  # respelled: each is told of alone
                assert many.has_not(given) is all(alone)
            found.add(all(alone))
    assert found == {True, False}


_LISTS: dict[str, tuple[Callable[[int], str], Callable[[int], str]]] = {
    "word": (lambda i: f"LicenseRef-n{i}", lambda i: f"GPL version 3 for {i}"),
    "version": (
        lambda i: f"GPL-2.0-only WITH AdditionRef-e{i}",
        lambda i: f"GNU GPL version 3 for {i}",
    ),
    "listed": (lambda i: f"MIT WITH AdditionRef-e{i}", lambda i: f"MIT, ISC, x{i}"),
    "not-read": (
        lambda i: f"MIT OR Foo{i}",
        lambda i: f"GNU Lesser GPL v3 WITH AdditionRef-a{i}",
    ),
}


@pytest.mark.parametrize("form", _LISTS)
def test_the_work_grows_with_the_list(form: str) -> None:
    licence, value = _LISTS[form]
    counts = []
    for size in (40, 80):
        # one of another form, so that no one rule tells of all
        named = [_value("GPL-2.0-only"), *(_value(licence(i)) for i in range(size))]
        with counted() as found:
            each = EachLicence(named)
            assert all(each.is_none_of(_value(value(i))) for i in range(size))
        counts.append(found)
    assert counts[1]["read"]
    for what in counts[1]:
        assert counts[1][what] <= 2.1 * counts[0][what] + 10, what


def test_a_licence_read_is_told_among_many_that_are_not() -> None:
    foreign = [_value(f"MIT OR Foo{i}") for i in range(20)]
    value = _value("GNU Lesser GPL v3")
    assert DeclaredLicences(foreign).has_not(value)
    assert not DeclaredLicences([*foreign, _value("LGPL-3.0-only")]).has_not(value)
    assert DeclaredLicences([*foreign, _value("ISC")]).has_not(value)


def test_the_words_are_read_again_with_other_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declared = DeclaredLicences([_value("PSF-2.0")])
    with monkeypatch.context() as patched:
        patched.setattr(_license_words, "ask_detector", lambda *_, **__: None)
        assert not declared.are_named_by("Python")
    assert declared.are_named_by("Python")
