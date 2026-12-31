# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence concluded from the statements of one element, beyond the
case table: nothing declared, a name that is no id, a notice that declares
nothing alone, a tie, three statements, and the rule of each relation.

See also: test_license_conclude.py (the case table, the owner's example
and the convention), license_statement_rows.py (the rows).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

import pytest
from licenseid import Detection

from pitloom.extract import _license_conclude as conclude_module
from pitloom.extract._license_conclude import (
    CONCLUSION_RULES,
    NARROWED,
    NO_STATEMENT,
    NOT_COMBINED,
    NOTICE_NOT_AGREED,
    SOLE_STATEMENT,
    STATEMENT_BLOCKS,
    STATEMENTS_AGREE,
    STATEMENTS_DIFFER,
    TIE_UNBROKEN,
    Conclusion,
    conclude,
)
from pitloom.extract._license_relation import (
    EXCEPTION,
    FAMILY,
    LEFT,
    MEMBER,
    SAME,
    SILENT,
    VARIANT,
    Relation,
)
from pitloom.extract._license_rules import (
    LICENSE_RULES,
    STATED_AGREES,
    STATED_TIE,
    STATED_TWIN,
    TEXT_VARIANT,
    VARIANT_DEFAULT,
)
from pitloom.extract._license_statement import (
    ID,
    MATCHED,
    NOTICE,
    READ,
    LicenseStatement,
    Method,
    Outcome,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_thresholds import ReadingThresholds
from tests.extract.license_statement_rows import (
    APACHE_NOTICE,
    APACHE_WHOLE,
    BSD3_TEXT,
    GPL2_LATER_NOTICE,
    GPL2_LATER_TEXT,
    GPL2_TEXT,
    GRANT,
    MANIFEST,
    MIT_JSON_TIE,
    MIT_TEXT,
    MPL_TEXT,
    read_rows,
    row,
    stated,
)

#: No notice is the whole file: the cases of a notice that declares none.
_NEVER = ReadingThresholds(notice_similarity=2.0)
_Rows = Sequence[Detection]


@pytest.mark.parametrize(
    "statements",
    [
        [],
        [LicenseStatement("project.license", READ, "not-read", written="")],
        [LicenseStatement("project.license", READ, "not-read", written="UNKNOWN")],
        [LicenseStatement("License", READ, "no-match", written="Public Domain")],
        [
            LicenseStatement("License", READ, "no-match", written="Public Domain"),
            LicenseStatement("Classifier", READ, "no-match", written="Public Domain"),
        ],
        [LicenseStatement("LICENSE", MATCHED, "no-match", path="LICENSE")],
        [LicenseStatement("LICENSE", MATCHED, "near-miss", candidates=("MIT",))],
    ],
    ids=["absent", "blank", "placeholder", "name", "names", "no-match", "near-miss"],
)
def test_nothing_declared_concludes_nothing(
    statements: list[LicenseStatement],
) -> None:
    """Absent, empty and unread are each no conclusion, with one reason;
    a value that names no licence is said to be left out."""
    names = tuple(s.label for s in statements if s.written == "Public Domain")
    assert conclude(statements) == Conclusion(None, reason=NO_STATEMENT, left_out=names)
    assert conclude(tuple(statements)) == conclude(statements)


def test_a_name_that_is_no_id_is_left_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``Public Domain`` beside the BSD-3-Clause text (ruled 2026-12-08):
    the name is of no family, so it cannot be compared and takes no
    part; the text concludes, and the conclusion says what was left out,
    whatever the others conclude. A placeholder is no claim and is not
    named."""
    name = read_statement("Public Domain", StatementSource("License"))
    placeholder = read_statement("UNKNOWN", StatementSource("License"))
    text = read_rows(monkeypatch, BSD3_TEXT)
    assert name is not None and placeholder is not None
    for statements in ([name, text], [text, name]):
        assert conclude(statements) == Conclusion(
            "BSD-3-Clause", SOLE_STATEMENT, left_out=("License",)
        )
    differ = [stated("MIT"), stated("Apache-2.0")]
    assert conclude([name, *differ]) == replace(conclude(differ), left_out=("License",))
    assert conclude(differ).reason == STATEMENTS_DIFFER
    assert conclude([placeholder, text]) == Conclusion("BSD-3-Clause", SOLE_STATEMENT)


def test_a_family_is_narrowed_to_its_member(monkeypatch: pytest.MonkeyPatch) -> None:
    """``BSD License`` beside the BSD-3-Clause text concludes the text's
    licence as ``narrowed``; beside another licence nothing; and alone, or
    beside a notice, it declares no licence."""
    family = read_statement("BSD License", StatementSource("License"))
    text = read_rows(monkeypatch, BSD3_TEXT)
    assert family is not None
    for statements in ([family, text], [text, family]):
        found = conclude(statements)
        assert (found.expression, found.rule) == ("BSD-3-Clause", NARROWED)
        assert (found.reason, found.left_out) == (None, ())
        assert [r.levels for r in found.relations] == [(MEMBER,)]
    assert conclude([family, stated("MIT")]).reason == STATEMENTS_DIFFER
    assert conclude([family]) == Conclusion(None, reason=NO_STATEMENT)
    notice = LicenseStatement(
        "LICENSE", MATCHED, "notice", path="LICENSE", candidates=("BSD-3-Clause",)
    )
    assert conclude([family, notice]) == Conclusion(None, reason=NOTICE_NOT_AGREED)


@pytest.mark.parametrize(
    ("other", "expression"),
    [("BSD-3-Clause", "BSD-3-Clause"), ("MIT", None)],
    ids=["member", "outside"],
)
def test_two_spellings_of_a_family_are_one(other: str, expression: str | None) -> None:
    names = [
        read_statement(name, StatementSource("License"))
        for name in ("BSD License", "License :: OSI Approved :: BSD License")
    ]
    found = conclude([*(n for n in names if n is not None), stated(other)])
    assert found.expression == expression


@pytest.mark.parametrize(
    ("families", "others", "rule", "left_out"),
    [
        (["BSD License"], [], SOLE_STATEMENT, ("License",)),
        (["BSD License"], ["BSD-3-Clause"], STATEMENTS_AGREE, ()),
        (
            ["BSD License", "Apache Software License"],
            [],
            SOLE_STATEMENT,
            ("License", "License"),
        ),
        (["BSD License"], ["Apache-2.0"], STATEMENTS_AGREE, ("License",)),
        (["BSD License"], ["Apache-2.0", "BSD-3-Clause"], STATEMENTS_AGREE, ()),
        (["BSD License"], ["Apache-2.0", "MIT"], None, ()),
    ],
    ids=["alone", "member", "two-families", "other-term", "both-terms", "outside"],
)
def test_what_is_not_told_of_a_family_ends_no_conclusion(
    families: list[str], others: list[str], rule: str | None, left_out: tuple[str, ...]
) -> None:
    """LicenseID cannot tell whether an expression of several licences is
    of a family: that neither agrees nor conflicts."""
    whole = "Apache-2.0 OR BSD-3-Clause"
    names = [read_statement(name, StatementSource("License")) for name in families]
    told = [n for n in names if n is not None]
    found = conclude([*told, *(stated(o) for o in others), stated(whole)])
    assert found.expression == (whole if rule else None)
    assert (found.rule, found.left_out) == (rule, left_out)


@pytest.mark.parametrize(
    ("stated_value", "rows", "expression", "why"),
    [
        ("Apache-2.0", APACHE_WHOLE, "Apache-2.0", STATED_AGREES),
        ("MIT", APACHE_WHOLE, None, STATEMENTS_DIFFER),
        (
            "MPL-2.0-no-copyleft-exception",
            MPL_TEXT,
            "MPL-2.0-no-copyleft-exception",
            STATED_TWIN,
        ),
        ("MPL-2.0", MPL_TEXT, "MPL-2.0", STATED_TWIN),
        (None, MPL_TEXT, "MPL-2.0", SOLE_STATEMENT),
        ("GPL-2.0-or-later", GPL2_LATER_TEXT, "GPL-2.0-or-later", STATEMENTS_AGREE),
        ("GPL-2.0", GPL2_LATER_TEXT, "GPL-2.0-or-later", TEXT_VARIANT),
        ("GPL-2.0-only", GPL2_LATER_TEXT, None, STATEMENTS_DIFFER),
        ("MIT", GRANT, "MIT", SOLE_STATEMENT),
        ("GPL-2.0", [*GPL2_TEXT, row("JSON")], "GPL-2.0-only", VARIANT_DEFAULT),
    ],
    ids=[
        "whole-notice-agrees",
        "whole-notice-differs",
        "twin-stated",
        "first-twin-stated",
        "twins-alone",
        "variant-agrees",
        "variant-narrows",
        "variant-differs",
        "tie-of-fragments",
        "tie-bare",
    ],
)
def test_a_stated_licence_beside_a_file(
    stated_value: str | None,
    rows: _Rows,
    expression: str | None,
    why: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With the thresholds as ruled: a notice that declares is a claim
    like any other; a stated id picks among the ids of one text; a tie is
    settled only by an id the input is more than a fragment of."""
    statements = [read_statement(stated_value, MANIFEST), read_rows(monkeypatch, rows)]
    found = conclude([s for s in statements if s is not None])
    assert found.expression == expression
    assert (found.rule, found.reason) == ((why, None) if expression else (None, why))


@pytest.mark.parametrize(
    ("stated_value", "rows", "expression", "why"),
    [
        ("Apache-2.0", APACHE_NOTICE, "Apache-2.0", STATED_AGREES),
        ("MIT", APACHE_NOTICE, None, STATEMENT_BLOCKS),
        ("LicenseRef-a", APACHE_NOTICE, None, STATEMENT_BLOCKS),
        ("GPL-2.0-or-later", GPL2_LATER_NOTICE, "GPL-2.0-or-later", STATED_AGREES),
        ("GPL-2.0-only", GPL2_LATER_NOTICE, None, STATEMENTS_DIFFER),
        (
            "GPL-2.0-or-later WITH Classpath-exception-2.0",
            GPL2_LATER_NOTICE,
            None,
            STATEMENTS_DIFFER,
        ),
        ("GPL-3.0-only", GPL2_LATER_NOTICE, None, STATEMENT_BLOCKS),
    ],
    ids=[
        "agrees",
        "other",
        "unknown",
        "variant-same",
        "variant",
        "exception",
        "member",
    ],
)
def test_a_notice_that_declares_nothing_alone(
    stated_value: str,
    rows: _Rows,
    expression: str | None,
    why: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """It joins the statements it agrees with; of another licence, or of an
    unknown relation, it blocks (ruled 2026-12-07); of the stated licence
    with another variant or exception, each spelled out, nothing is
    concluded."""
    notice = read_rows(monkeypatch, rows, thresholds=_NEVER)
    assert notice.expression is None
    for statements in ([stated(stated_value), notice], [notice, stated(stated_value)]):
        found = conclude(statements)
        assert found.expression == expression
        assert (found.rule, found.reason) == (
            (why, None) if expression else (None, why)
        )


def test_a_notice_that_narrows_a_term_is_not_dropped_beside_a_third(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regression: the notice agrees with the expression (it narrows one
    term), so the file of the other term does not make it nothing: the
    convention never guesses against words that state the variant."""
    both = stated("MIT OR GPL-2.0")
    notice = read_rows(monkeypatch, GPL2_LATER_NOTICE, thresholds=_NEVER)
    assert conclude([both, notice]).reason == NOT_COMBINED
    for statements in ([both, stated("MIT"), notice], [notice, stated("MIT"), both]):
        found = conclude(statements)
        assert found.expression is None
        assert found.reason in (NOT_COMBINED, STATEMENTS_DIFFER)


def test_a_long_value_that_names_nothing_is_left_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The terms of a proprietary licence, stated at length, are left out
    like a short name, and said; a file that matches nothing is not
    named."""
    text = read_rows(monkeypatch, MIT_TEXT)
    terms = read_rows(monkeypatch, [], source=MANIFEST)
    unmatched = read_rows(monkeypatch, [])
    assert (terms.outcome, terms.path) == (unmatched.outcome, None)
    assert conclude([terms, text]) == Conclusion(
        "MIT", SOLE_STATEMENT, left_out=("project.license",)
    )
    assert conclude([unmatched, text]) == Conclusion("MIT", SOLE_STATEMENT)


def test_the_reason_does_not_follow_the_order() -> None:
    """A ``differs`` is the reason before an ``unknown``, in any order."""
    three = [stated("MIT"), stated("Apache-2.0"), stated("LicenseRef-a")]
    for statements in (three, three[::-1], [three[2], three[0], three[1]]):
        assert conclude(statements).reason == STATEMENTS_DIFFER


def test_a_notice_that_names_nothing_is_passed_over() -> None:
    empty = LicenseStatement("NOTICE", MATCHED, NOTICE, path="NOTICE")
    assert conclude([stated("MIT"), empty]) == Conclusion("MIT", SOLE_STATEMENT)


def test_two_notices_are_not_a_statement(monkeypatch: pytest.MonkeyPatch) -> None:
    """Notices that declare nothing conclude nothing, however many; two
    that join a statement and differ from each other conclude nothing."""
    later = read_rows(monkeypatch, GPL2_LATER_NOTICE, thresholds=_NEVER)
    only = replace(later, candidates=("GPL-2.0-only",), label="COPYING")
    assert conclude([later, later]) == Conclusion(None, reason=NOTICE_NOT_AGREED)
    found = conclude([stated("GPL-2.0"), later, only])
    assert (found.expression, found.reason) == (None, STATEMENTS_DIFFER)


def test_a_tie_gives_nothing_unless_settled(monkeypatch: pytest.MonkeyPatch) -> None:
    """A tie beside a notice: the tie is the reason; a tie the stated id
    is not one of blocks, and names its file."""
    tie = read_rows(monkeypatch, MIT_JSON_TIE)
    notice = read_rows(monkeypatch, APACHE_NOTICE, thresholds=_NEVER)
    assert conclude([notice, tie]) == Conclusion(None, reason=TIE_UNBROKEN)
    assert conclude([stated("ISC"), tie]) == Conclusion(
        None, reason=STATEMENT_BLOCKS, blocked_by=("LICENSE",)
    )
    settled = conclude([tie, stated("JSON")])
    assert (settled.expression, settled.rule) == ("JSON", STATED_TIE)
    # a fragment among the candidates is passed over, not the end of them
    mixed = replace(tie, fragments=("JSON",))
    assert conclude([stated("MIT"), mixed]).rule == STATED_TIE
    assert conclude([stated("JSON"), mixed]).rule == SOLE_STATEMENT


def test_a_notice_of_one_term_joins_a_stated_expression(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D6 for a notice: beside the file of the other term it is not a
    conflict, and it is compared with the expression."""
    both = stated("MIT OR Apache-2.0")
    mit = read_rows(monkeypatch, MIT_TEXT)
    notice = read_rows(monkeypatch, APACHE_NOTICE, thresholds=_NEVER)
    found = conclude([both, mit, notice])
    assert (found.expression, found.rule) == ("Apache-2.0 OR MIT", STATED_AGREES)
    assert sorted(str(r.term) for r in found.relations) == ["Apache-2.0", "MIT"]


def test_three_statements_take_the_one_that_says_most(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """In any order; and no statement holds all when a file says more than
    one term of a stated expression."""
    bare, text = stated("GPL-2.0"), read_rows(monkeypatch, GPL2_TEXT)
    later = replace(stated("GPL-2.0-or-later"), label="CITATION.cff")
    for statements in ([bare, text, later], [later, text, bare], [text, later, bare]):
        found = conclude(statements)
        assert (found.expression, found.rule) == ("GPL-2.0-or-later", STATED_TWIN)
        assert len(found.relations) == 3
    apart = conclude([stated("GPL-2.0 OR MIT"), later])
    assert (apart.expression, apart.rule, apart.reason) == (None, None, NOT_COMBINED)
    assert [(r.kind, r.specific) for r in apart.relations] == [(SILENT, None)]


def _claim(method: Method, outcome: Outcome = ID) -> LicenseStatement:
    return LicenseStatement("a source", method, outcome, expression="MIT")


@pytest.mark.parametrize(
    ("relation", "winner", "other", "rule"),
    [
        (Relation(SAME), _claim(READ), _claim(MATCHED), STATEMENTS_AGREE),
        (Relation(SAME), _claim(READ), _claim(MATCHED, NOTICE), STATED_AGREES),
        (Relation(SAME), _claim(MATCHED, NOTICE), _claim(READ), STATED_AGREES),
        (Relation(SAME), _claim(MATCHED), _claim(MATCHED, NOTICE), STATEMENTS_AGREE),
        (
            Relation(SILENT, (VARIANT,), LEFT),
            _claim(MATCHED),
            _claim(READ),
            TEXT_VARIANT,
        ),
        (
            Relation(SILENT, (VARIANT,), LEFT),
            _claim(READ),
            _claim(MATCHED),
            STATED_TWIN,
        ),
        (
            Relation(SILENT, (VARIANT,), LEFT),
            _claim(READ),
            _claim(MATCHED, NOTICE),
            STATED_AGREES,
        ),
        (Relation(SILENT, (MEMBER,), LEFT), _claim(MATCHED), _claim(READ), NARROWED),
        (Relation(SILENT, (FAMILY,), LEFT), _claim(MATCHED), _claim(READ), NARROWED),
        (Relation(SILENT, (EXCEPTION,), LEFT), _claim(READ), _claim(READ), NARROWED),
    ],
    ids=[
        "same",
        "same-notice",
        "notice-same",
        "text-and-notice",
        "text-states",
        "stated-picks",
        "stated-over-notice",
        "member",
        "family",
        "exception",
    ],
)
def test_the_rule_of_a_relation(
    relation: Relation, winner: LicenseStatement, other: LicenseStatement, rule: str
) -> None:
    """``narrowed`` (the member, family and exception ``silent`` cells)
    waits for LicenseID's families: no real pair of statements gives it
    yet, so the rule is asked of the relation itself."""
    # pylint: disable-next=protected-access
    assert conclude_module._rule_of(relation, winner, other) == rule


def test_the_rules_of_a_conclusion() -> None:
    """Five ids of the file rules are rules of a conclusion (D2); ``single-text``
    and ``stated-in-file`` are none; each id is listed once."""
    kept = {STATED_AGREES, STATED_TIE, STATED_TWIN, TEXT_VARIANT, VARIANT_DEFAULT}
    assert set(CONCLUSION_RULES) & set(LICENSE_RULES) == kept
    assert set(CONCLUSION_RULES) - kept == {SOLE_STATEMENT, STATEMENTS_AGREE, NARROWED}
    assert len(set(CONCLUSION_RULES)) == len(CONCLUSION_RULES)
