# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How two licence statements relate (D3, D4, D6): ``same``; the first
level that parts, ``silent`` or ``differs``; or ``unknown``. Every case is
asked in both directions.

A name of a family is ``silent`` at the member beside a licence of the
family and ``differs`` at the family beside another; two different ids
``differ`` at a level that is the family or the member.

See also: test_license_statement.py, test_license_conclude.py.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from pitloom.extract import _license_relation
from pitloom.extract._license_relation import (
    DIFFERS,
    EXCEPTION,
    FAMILY,
    LEFT,
    MEMBER,
    MEMBER_NOT_TOLD,
    NO_LICENCE_NAMED,
    NOT_ON_THE_LIST,
    RIGHT,
    SAME,
    SEVERAL_TERMS,
    SILENT,
    TWO_FAMILIES,
    UNKNOWN,
    VARIANT,
    Level,
    Relation,
    each_term,
    holds_licence,
    relate,
    statement_family,
)
from pitloom.extract._license_statement import (
    ID,
    MATCHED,
    NO_MATCH,
    READ,
    LicenseStatement,
)

_BOTH: tuple[Level, ...] = (FAMILY, MEMBER)
_MIRROR = {LEFT: RIGHT, RIGHT: LEFT, None: None}


def _named(name: str) -> LicenseStatement:
    """A value the originator wrote that is no SPDX id."""
    return LicenseStatement("License", READ, NO_MATCH, written=name)


def _read(expression: str | None) -> LicenseStatement:
    """A statement the originator wrote: *expression*, or a name that is
    no SPDX id."""
    if expression is None:
        return _named("Public Domain")
    return LicenseStatement("project.license", READ, ID, expression=expression)


def _text(
    expression: str, same_text: tuple[str, ...] = (), stated: bool | None = None
) -> LicenseStatement:
    """A matched text: *expression*, the other ids of its text, and whether
    its words state the variant."""
    return LicenseStatement(
        "LICENSE",
        MATCHED,
        ID,
        path="LICENSE",
        expression=expression,
        same_text=same_text,
        variant_stated=stated,
    )


_GPL2 = ("GPL-2.0-only", "GPL-2.0-or-later")
_BARE_GPL2 = _text("GPL-2.0", _GPL2, False)
_GPL2_LATER = _text("GPL-2.0-or-later", ("GPL-2.0-only",), True)
_LGPL3_BARE = _text("LGPL-3.0", ("LGPL-3.0-only", "LGPL-3.0-or-later"), False)
_LGPL3_LATER = _text("LGPL-3.0-or-later", ("LGPL-3.0-only",), True)
_MPL = _text("MPL-2.0", ("MPL-2.0-no-copyleft-exception",))
_CLASSPATH = "GPL-2.0-only WITH Classpath-exception-2.0"

#: (left, right, kind, levels, specific side)
_CASES = [
    # the level and kind table of the page, cell by cell
    (_named("Apache Software License"), _text("MIT"), DIFFERS, (FAMILY,), None),
    (_named("BSD License"), _text("BSD-3-Clause"), SILENT, (MEMBER,), RIGHT),
    (_read("BSD-2-Clause"), _text("BSD-3-Clause"), DIFFERS, _BOTH, None),
    (_read("GPL-2.0"), _GPL2_LATER, SILENT, (VARIANT,), RIGHT),
    (_read("LGPL-3.0-or-later"), _LGPL3_BARE, SILENT, (VARIANT,), LEFT),
    (_read("LGPL-3.0-only"), _LGPL3_LATER, DIFFERS, (VARIANT,), None),
    (
        _named("GNU General Public License (GPL)"),
        _text(_CLASSPATH),
        SILENT,
        (MEMBER,),
        RIGHT,
    ),
    (_read("GPL-2.0-only"), _read(_CLASSPATH), DIFFERS, (EXCEPTION,), None),
    (_read("MIT"), _text("MIT"), SAME, (), None),
    # the variant level
    (_read("GPL-2.0"), _BARE_GPL2, SAME, (), None),
    (_read("GPL-2.0"), _read("GPL-2.0-only"), SILENT, (VARIANT,), RIGHT),
    (_read("GPL-2.0-only"), _read("GPL-2.0-or-later"), DIFFERS, (VARIANT,), None),
    (_read("GPL-2.0"), _read("GPL-3.0"), DIFFERS, _BOTH, None),
    (_read("GPL-2.0"), _read("GPL-3.0-only"), DIFFERS, _BOTH, None),
    (_read("MPL-2.0"), _MPL, SILENT, (VARIANT,), LEFT),
    (_read("MPL-2.0-no-copyleft-exception"), _MPL, SILENT, (VARIANT,), LEFT),
    (
        _read("MPL-2.0"),
        _read("MPL-2.0-no-copyleft-exception"),
        DIFFERS,
        _BOTH,
        None,
    ),
    (
        _read("MPL-2.0-no-copyleft-exception"),
        _text("MPL-2.0", ("MPL-2.0-no-copyleft-exception",), True),
        DIFFERS,
        _BOTH,
        None,
    ),
    (
        _read("GFDL-1.3-invariants-only"),
        _read("GFDL-1.3-invariants-or-later"),
        DIFFERS,
        (VARIANT,),
        None,
    ),
    # the exception level: an SPDX id with no WITH states that there is none
    (_read(_CLASSPATH), _read(_CLASSPATH), SAME, (), None),
    (
        _read(_CLASSPATH),
        _read("GPL-2.0-only WITH GCC-exception-2.0"),
        DIFFERS,
        (EXCEPTION,),
        None,
    ),
    # a differs at a later level outranks a silent at an earlier one
    (_read(_CLASSPATH), _BARE_GPL2, DIFFERS, (EXCEPTION,), None),
    (
        _read("GPL-2.0 WITH Classpath-exception-2.0"),
        _read(_CLASSPATH),
        SILENT,
        (VARIANT,),
        RIGHT,
    ),
    # an earlier differs is the one named
    (_read(_CLASSPATH), _read("GPL-2.0-or-later"), DIFFERS, (VARIANT,), None),
    (_read(_CLASSPATH), _read("MIT"), DIFFERS, _BOTH, None),
    # what is no SPDX licence
    (_read("LicenseRef-a"), _read("LicenseRef-a"), SAME, (), None),
    (_read("LicenseRef-a"), _read("MIT"), UNKNOWN, (), None),
    (_read("LicenseRef-a"), _read("LicenseRef-b"), UNKNOWN, (), None),
    (_read("NONE"), _read("NONE"), SAME, (), None),
    (_read("NONE"), _read("MIT"), UNKNOWN, (), None),
    (_read(None), _read(None), UNKNOWN, (), None),
    (_read(None), _text("MIT"), UNKNOWN, (), None),
    # a name of a family
    (_named("BSD License"), _named("BSD License"), SAME, (), None),
    (_named("BSD License"), _named("Zope Public License"), UNKNOWN, (), None),
    (_named("BSD License"), _read(None), UNKNOWN, (), None),
    (_named("BSD License"), _read("NONE"), DIFFERS, (FAMILY,), None),
    (_named("BSD License"), _read("LicenseRef-a"), UNKNOWN, (), None),
]


@pytest.mark.parametrize(
    ("left", "right", "kind", "levels", "specific"),
    _CASES,
    ids=[f"{i:02d}-{case[2]}" for i, case in enumerate(_CASES)],
)
def test_two_statements_relate_both_ways(
    left: LicenseStatement,
    right: LicenseStatement,
    kind: str,
    levels: tuple[str, ...],
    specific: str | None,
) -> None:
    # pylint: disable-next=arguments-out-of-order
    there, back = relate(left, right), relate(right, left)
    assert (there.kind, there.levels, there.specific) == (kind, levels, specific)
    assert (back.kind, back.levels) == (kind, levels)
    assert back.specific == _MIRROR[specific]
    said = [s.expression or statement_family(s) for s in (left, right)]
    assert [there.left, there.right] == said == [back.right, back.left]
    assert there.term is None and back.term is None
    assert there.conflict is (kind in (DIFFERS, UNKNOWN))
    assert there.level == (levels[0] if len(levels) == 1 else None)


@pytest.mark.parametrize(
    ("left", "right", "reason"),
    [
        (_read(None), _read("MIT"), NO_LICENCE_NAMED),
        (_read("NONE"), _read("MIT"), NO_LICENCE_NAMED),
        (_read("LicenseRef-a"), _read("MIT"), NOT_ON_THE_LIST),
        (_read("MIT"), _read("LicenseRef-a"), NOT_ON_THE_LIST),
        (_read("MIT OR ISC"), _read("MIT AND ISC"), SEVERAL_TERMS),
        (_read("MIT OR ISC"), _read("MIT OR ISC OR Zlib"), SEVERAL_TERMS),
        (_read("MIT OR ISC"), _read("MIT OR Zlib"), SEVERAL_TERMS),
        # each states a variant the other leaves open
        (
            _read("GPL-2.0 OR GPL-3.0-only"),
            _read("GPL-2.0-only OR GPL-3.0"),
            SEVERAL_TERMS,
        ),
        (
            _read("GPL-3.0 AND MIT"),
            _read("GPL-3.0-or-later OR MIT"),
            SEVERAL_TERMS,
        ),
        (_named("BSD License"), _named("Artistic License"), TWO_FAMILIES),
        (_named("BSD License"), _read(None), NO_LICENCE_NAMED),
        (_named("BSD License"), _read("LicenseRef-a"), NOT_ON_THE_LIST),
    ],
    ids=[
        "name",
        "none",
        "ref-left",
        "ref-right",
        "expressions",
        "one-more-term",
        "another-term",
        "variants-of-both",
        "another-operator",
        "families",
        "family-and-name",
        "family-and-ref",
    ],
)
def test_an_unknown_relation_says_why(
    left: LicenseStatement, right: LicenseStatement, reason: str
) -> None:
    found = relate(left, right)
    assert (found.kind, found.reason) == (UNKNOWN, reason)
    # pylint: disable-next=arguments-out-of-order
    assert relate(right, left).reason == reason


#: (stated expression, the other statement, kind, levels, term, the
#: expression is the side to conclude)
_TERM_CASES = [
    ("Apache-2.0 OR MIT", _text("MIT"), SAME, (), "MIT", True),
    ("Apache-2.0 AND MIT", _text("Apache-2.0"), SAME, (), "Apache-2.0", True),
    ("GPL-2.0-only OR MIT", _BARE_GPL2, SILENT, (VARIANT,), "GPL-2.0-only", True),
    ("GPL-2.0 OR MIT", _GPL2_LATER, SILENT, (VARIANT,), "GPL-2.0", False),
    ("GPL-2.0-only OR MIT", _GPL2_LATER, DIFFERS, (VARIANT,), "GPL-2.0-only", None),
    (
        f"{_CLASSPATH} OR MIT",
        _read("GPL-2.0-only"),
        DIFFERS,
        (EXCEPTION,),
        _CLASSPATH,
        None,
    ),
    ("Apache-2.0 OR MIT", _text("BSD-3-Clause"), DIFFERS, _BOTH, "Apache-2.0", None),
    ("LicenseRef-a OR MIT", _text("BSD-3-Clause"), DIFFERS, _BOTH, "MIT", None),
    ("LicenseRef-a OR LicenseRef-b", _text("MIT"), UNKNOWN, (), "LicenseRef-a", None),
]


@pytest.mark.parametrize(
    ("expression", "other", "kind", "levels", "term", "whole"),
    _TERM_CASES,
    ids=[
        "or-term",
        "and-term",
        "term-says-more",
        "file-says-more",
        "variant-differs",
        "exception-nearer",
        "no-term",
        "ref-and-other",
        "all-unknown",
    ],
)
def test_a_term_of_an_expression_is_compared_alone(
    expression: str,
    other: LicenseStatement,
    kind: str,
    levels: tuple[str, ...],
    term: str,
    whole: bool | None,
) -> None:
    """A file whose id is one term corroborates it and is no conflict
    (D6); the expression is the side to conclude, unless the file says
    more than the term, when neither is; the nearest term names a
    conflict."""
    stated = _read(expression)
    there, back = relate(stated, other), relate(other, stated)
    assert (there.kind, there.levels, there.term) == (kind, levels, term)
    assert (back.kind, back.levels, back.term) == (kind, levels, term)
    assert there.specific == (LEFT if whole else None)
    assert back.specific == (RIGHT if whole else None)


def test_two_expressions_are_the_same_or_not_compared() -> None:
    one = _read("Apache-2.0 OR MIT")
    assert relate(one, _read("Apache-2.0 OR MIT")).kind == SAME
    assert relate(one, _read("Apache-2.0 AND MIT")).kind == UNKNOWN
    assert relate(one, _read("Apache-2.0 OR ISC")).kind == UNKNOWN


def test_equal_expressions_are_the_same_only_when_as_open() -> None:
    """Each condition of "the same statement" alone: no expression, another
    expression, the same id with other ids open."""
    assert relate(_read(None), _read(None)).kind == UNKNOWN
    assert relate(_read("NONE"), _read("NOASSERTION")).kind == UNKNOWN
    assert relate(_MPL, _MPL).kind == SAME
    assert relate(_MPL, replace(_MPL, variant_stated=True)).kind == SILENT


def test_the_ids_of_a_text_do_not_open_an_expression() -> None:
    """Only a statement of one term takes the ids its text shares."""
    several = replace(_MPL, expression="MIT OR MPL-2.0")
    found = relate(_read("MPL-2.0-no-copyleft-exception"), several)
    assert (found.kind, found.levels) == (DIFFERS, _BOTH)


def test_a_relation_names_one_level_or_none() -> None:
    assert Relation(SAME).level is None
    assert Relation(DIFFERS, (VARIANT,)).level == VARIANT
    assert Relation(DIFFERS, _BOTH).level is None
    assert not Relation(SILENT, (VARIANT,), LEFT).conflict


@pytest.mark.parametrize("expression", ["BSD-3-Clause OR MIT", "Apache-2.0 OR MIT"])
def test_no_family_is_told_of_an_expression_of_several(expression: str) -> None:
    """LicenseID answers ``None``: neither a member nor a licence outside."""
    name, stated = _named("BSD License"), _read(expression)
    for found in (relate(name, stated), relate(stated, name)):
        assert (found.kind, found.reason) == (UNKNOWN, MEMBER_NOT_TOLD)


def test_a_familys_two_spellings_are_the_same() -> None:
    short, whole = "BSD License", "License :: OSI Approved :: BSD License"
    assert relate(_named(short), _named(whole)).kind == SAME


def test_a_member_licenseid_cannot_tell_is_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``None`` of ``in_family`` is never a member, nor a licence outside."""
    monkeypatch.setattr(_license_relation, "in_named_family", lambda *_: None)
    found = relate(_named("BSD License"), _read("BSD-3-Clause"))
    assert (found.kind, found.reason) == (UNKNOWN, MEMBER_NOT_TOLD)


@pytest.mark.parametrize(
    "statement",
    [
        _read("BSD-3-Clause"),
        replace(_named("BSD License"), path="LICENSE"),
        replace(_named("BSD License"), written=None),
        _named("MIT License"),
    ],
    ids=["id", "file", "no-value", "one-licence"],
)
def test_only_a_value_names_a_family(statement: LicenseStatement) -> None:
    assert statement_family(statement) is None


@pytest.mark.parametrize(
    ("expression", "licence", "held"),
    [
        ("MIT", "MIT", True),
        ("MIT OR Apache-2.0", "Apache-2.0", True),
        ("MIT OR Apache-2.0", "MIT OR Apache-2.0", True),
        ("MIT OR Apache-2.0", "Apache-2.0 AND MIT", False),
        ("GPL-2.0-only", "GPL-2.0", True),
        ("GPL-2.0", "GPL-2.0-only", False),
        ("GPL-2.0-only", "GPL-2.0-or-later", False),
        ("Apache-2.0 WITH LLVM-exception", "Apache-2.0", False),
        ("MIT", "not a licence", False),
        ("NONE", "MIT", False),
    ],
)
def test_the_licences_an_expression_holds(
    expression: str, licence: str, held: bool
) -> None:
    assert holds_licence(expression, licence) is held


def test_an_expression_that_only_adds_a_variant_says_more() -> None:
    bare, stated = _read("GPL-3.0 OR MIT"), _read("GPL-3.0-or-later OR MIT")
    there, back = relate(bare, stated), relate(stated, bare)
    assert (there.kind, there.levels, there.specific) == (SILENT, (VARIANT,), RIGHT)
    assert (back.kind, back.levels, back.specific) == (SILENT, (VARIANT,), LEFT)


def test_a_term_has_none_of_the_candidates_of_its_expression() -> None:
    whole = replace(_read("ISC OR MIT"), candidates=("ISC", "MIT"))
    terms = each_term(whole)
    assert [(t.expression, t.candidates) for t in terms] == [("ISC", ()), ("MIT", ())]
