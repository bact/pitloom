# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence concluded from the statements of one element: the sixteen
rows of the case table of
``working-docs/design/provenance-taxonomy/reconcile-0-25-2.md``, the
owner's example (rows 10 and 11), the convention (D1) and the boundaries.

A file's statement is read from LicenseID's rows (license_statement_rows.py)
by the reader under test, with no stated hint.

See also: test_license_conclude_statements.py (the boundaries),
test_license_statement.py, test_license_relation.py.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

import pytest
from licenseid import Detection

from pitloom.core.internal_error import InternalError
from pitloom.extract import _license_conclude as conclude_module
from pitloom.extract._license_conclude import (
    CONVENTIONS,
    NO_STATEMENT,
    NOTICE_NOT_AGREED,
    SEVERAL,
    SOLE_STATEMENT,
    STATEMENT_BLOCKS,
    STATEMENTS_AGREE,
    STATEMENTS_DIFFER,
    TIE_UNBROKEN,
    Conclusion,
    conclude,
    with_variant,
)
from pitloom.extract._license_relation import (
    DIFFERS,
    EXCEPTION,
    FAMILY,
    MEMBER,
    SAME,
    SILENT,
    VARIANT,
)
from pitloom.extract._license_rules import (
    STATED_AGREES,
    STATED_TIE,
    STATED_TWIN,
    TEXT_VARIANT,
    VARIANT_DEFAULT,
)
from pitloom.extract._license_statement import (
    ID,
    NOTICE,
    READ,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_thresholds import ReadingThresholds
from tests.extract.license_statement_rows import (
    APACHE_NOTICE,
    APACHE_NOTICE_BESIDE,
    APACHE_WHOLE,
    BSD3_TEXT,
    GPL2_LATER_NOTICE,
    GPL2_LATER_TEXT,
    GPL2_TEXT,
    LGPL3_TEXT,
    MANIFEST,
    MIT_JSON_TIE,
    MIT_TEXT,
    NEAR_MIT,
    read_rows,
    row,
    stated,
)

_CLASSPATH = "GPL-2.0-only WITH Classpath-exception-2.0"
_SEVERAL = [row("Apache-2.0", texts=["Apache-2.0", "MIT"])]
#: No notice is the whole file: the cases of a notice that declares none.
_NEVER = ReadingThresholds(notice_similarity=2.0)
_Rows = Sequence[Detection]

#: (row of the table, stated, the file's rows, concluded, rule or reason,
#: the kind and levels of the relation found)
_TABLE: list[tuple[str, str | None, _Rows, str | None, str, tuple[object, ...]]] = [
    ("01", None, MIT_TEXT, "MIT", SOLE_STATEMENT, ()),
    ("02", None, GPL2_TEXT, "GPL-2.0-only", VARIANT_DEFAULT, ()),
    ("03", None, GPL2_LATER_TEXT, "GPL-2.0-or-later", SOLE_STATEMENT, ()),
    ("05-none", None, APACHE_NOTICE_BESIDE, None, NOTICE_NOT_AGREED, ()),
    ("05-stated", "MIT", APACHE_NOTICE_BESIDE, None, STATEMENT_BLOCKS, ()),
    ("06-tie", None, MIT_JSON_TIE, None, TIE_UNBROKEN, ()),
    ("06-tie-stated", "ISC", MIT_JSON_TIE, None, STATEMENT_BLOCKS, ()),
    ("06-gate", None, NEAR_MIT, None, NO_STATEMENT, ()),
    ("06-gate-stated", "ISC", NEAR_MIT, "ISC", SOLE_STATEMENT, ()),
    ("07-none", None, _SEVERAL, None, SEVERAL, ()),
    ("07-stated", "MIT", _SEVERAL, None, SEVERAL, ()),
    ("08", "MIT", MIT_TEXT, "MIT", STATEMENTS_AGREE, (SAME, ())),
    (
        "09-twins",
        "GPL-2.0-or-later",
        GPL2_TEXT,
        "GPL-2.0-or-later",
        STATED_TWIN,
        (SILENT, (VARIANT,)),
    ),
    (
        "09-notice",
        "Apache-2.0",
        APACHE_NOTICE_BESIDE,
        "Apache-2.0",
        STATED_AGREES,
        (SAME, ()),
    ),
    ("09-tie", "MIT", MIT_JSON_TIE, "MIT", STATED_TIE, (SAME, ())),
    ("10", "GPLv2", GPL2_TEXT, "GPL-2.0-only", VARIANT_DEFAULT, (SAME, ())),
    (
        "11",
        "GPL-2.0",
        GPL2_LATER_NOTICE,
        "GPL-2.0-or-later",
        TEXT_VARIANT,
        (SILENT, (VARIANT,)),
    ),
    (
        "12",
        "Apache-2.0",
        MIT_TEXT,
        None,
        STATEMENTS_DIFFER,
        (DIFFERS, (FAMILY, MEMBER)),
    ),
    ("13", "MIT", GPL2_TEXT, None, STATEMENTS_DIFFER, (DIFFERS, (FAMILY, MEMBER))),
    (
        "14",
        "GPL-2.0-only",
        GPL2_LATER_NOTICE,
        None,
        STATEMENTS_DIFFER,
        (DIFFERS, (VARIANT,)),
    ),
    ("15", _CLASSPATH, GPL2_TEXT, None, STATEMENTS_DIFFER, (DIFFERS, (EXCEPTION,))),
    (
        "16",
        "MIT OR Apache-2.0",
        MIT_TEXT,
        "Apache-2.0 OR MIT",
        STATEMENTS_AGREE,
        (SAME, ()),
    ),
]


@pytest.mark.parametrize(
    ("stated_value", "rows", "expression", "why", "relation"),
    [case[1:] for case in _TABLE],
    ids=[case[0] for case in _TABLE],
)
def test_the_case_table(
    stated_value: str | None,
    rows: _Rows,
    expression: str | None,
    why: str,
    relation: tuple[object, ...],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every row but 4 (below): what is declared is read alone, and the
    conclusion names its rule, or the reason there is none."""
    statements = [
        read_statement(stated_value, MANIFEST),
        read_rows(monkeypatch, rows, thresholds=_NEVER),
    ]
    found = conclude([s for s in statements if s is not None])
    assert found.expression == expression
    assert (found.rule, found.reason) == ((why, None) if expression else (None, why))
    assert tuple((r.kind, r.levels) for r in found.relations) == (
        (relation,) if relation else ()
    )


@pytest.mark.parametrize(
    ("text", "label"),
    [("MIT\n", "LICENSE"), ("MIT", "CITATION.cff"), ("MIT", "codemeta.json")],
    ids=["id-line", "citation", "codemeta"],
)
def test_row_4_a_file_that_states_an_id(text: str, label: str) -> None:
    found = read_statement(text, StatementSource(label, label))
    assert found is not None and (found.method, found.outcome) == (READ, ID)
    assert conclude([found]) == Conclusion("MIT", SOLE_STATEMENT)


def test_row_3_a_whole_file_notice_declares(monkeypatch: pytest.MonkeyPatch) -> None:
    """D8a: a notice that is the whole file declares its id, so it
    concludes alone; one that declares nothing does not (row 5)."""
    whole = read_rows(monkeypatch, APACHE_WHOLE)
    weak = read_rows(monkeypatch, APACHE_NOTICE)
    assert (whole.outcome, weak.outcome) == (NOTICE, NOTICE)
    assert conclude([whole]) == Conclusion("Apache-2.0", SOLE_STATEMENT)
    assert conclude([weak]) == Conclusion(None, reason=NOTICE_NOT_AGREED)


def test_row_15_the_exception_differs_both_ways() -> None:
    """A full SPDX id with no ``WITH`` states that there is none (D4)."""
    plain, excepted = stated("GPL-2.0-only"), stated(_CLASSPATH)
    for statements in ([plain, excepted], [excepted, plain]):
        found = conclude(statements)
        assert (found.expression, found.reason) == (None, STATEMENTS_DIFFER)
        assert [r.levels for r in found.relations] == [(EXCEPTION,)]


def test_row_16_every_file_corroborates_a_term(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The stated expression stands with a file for one term, for each, and
    for none (D6); a file of no term is a conflict."""
    both = stated("MIT OR BSD-3-Clause")
    mit = read_rows(monkeypatch, MIT_TEXT)
    bsd = replace(read_rows(monkeypatch, BSD3_TEXT), label="LICENSE.BSD")
    expected = "BSD-3-Clause OR MIT"
    assert conclude([both]) == Conclusion(expected, SOLE_STATEMENT)
    assert conclude([mit, both]).rule == STATEMENTS_AGREE
    for statements in ([mit, both, bsd], [both, bsd, mit], [bsd, mit, both]):
        found = conclude(statements)
        assert (found.expression, found.rule) == (expected, STATEMENTS_AGREE)
        assert [(r.kind, r.term) for r in found.relations] in (
            [(SAME, "MIT"), (SAME, "BSD-3-Clause")],
            [(SAME, "BSD-3-Clause"), (SAME, "MIT")],
        )
    assert conclude([mit, bsd]).reason == STATEMENTS_DIFFER
    apart = conclude([both, read_rows(monkeypatch, GPL2_TEXT)])
    assert (apart.expression, apart.reason) == (None, STATEMENTS_DIFFER)


def test_the_owners_example(monkeypatch: pytest.MonkeyPatch) -> None:
    """``GPLv2`` declares ``GPL-2.0``; the bare GPL 2 text beside it
    concludes ``GPL-2.0-only`` by the convention, an "or later" notice
    ``GPL-2.0-or-later`` by its own words."""
    declared = read_statement("GPLv2", MANIFEST)
    assert declared is not None and declared.expression == "GPL-2.0"
    text = read_rows(monkeypatch, GPL2_TEXT)
    notice = read_rows(monkeypatch, GPL2_LATER_NOTICE, thresholds=_NEVER)
    assert text.expression == "GPL-2.0" and notice.expression is None
    by_default = conclude([declared, text])
    assert (by_default.expression, by_default.rule) == ("GPL-2.0-only", VARIANT_DEFAULT)
    by_words = conclude([declared, notice])
    assert (by_words.expression, by_words.rule) == ("GPL-2.0-or-later", TEXT_VARIANT)
    # and with all three: the text's own words, not the convention
    all_three = conclude([declared, text, notice])
    assert (all_three.expression, all_three.rule) == ("GPL-2.0-or-later", TEXT_VARIANT)


@pytest.mark.parametrize(
    ("convention", "expression", "rule"),
    [
        ("only", "GPL-2.0-only", VARIANT_DEFAULT),
        ("or-later", "GPL-2.0-or-later", VARIANT_DEFAULT),
        ("none", "GPL-2.0", STATEMENTS_AGREE),
    ],
)
def test_the_convention_changes_the_conclusion_only(
    convention: str, expression: str, rule: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D1: the three values; the declared licence stays bare."""
    statements = [stated("GPL-2.0"), read_rows(monkeypatch, GPL2_TEXT)]
    found = conclude(statements, convention=convention)  # type: ignore[arg-type]
    assert (found.expression, found.rule) == (expression, rule)
    assert [s.expression for s in statements] == ["GPL-2.0", "GPL-2.0"]
    assert conclude(statements[:1]).expression == "GPL-2.0-only"  # the default


@pytest.mark.parametrize("convention", ["", "ONLY", "later", None])
def test_an_unknown_convention_is_a_programming_error(convention: object) -> None:
    with pytest.raises(InternalError):
        conclude([stated("MIT")], convention=convention)  # type: ignore[arg-type]


def test_a_stated_variant_is_left_by_the_convention(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Row 9 for each convention: a variant a statement states stands."""
    statements = [stated("LGPL-3.0-or-later"), read_rows(monkeypatch, LGPL3_TEXT)]
    for convention in CONVENTIONS:
        found = conclude(statements, convention=convention)
        assert (found.expression, found.rule) == ("LGPL-3.0-or-later", STATED_TWIN)


@pytest.mark.parametrize(
    ("expression", "convention", "expected"),
    [
        ("GPL-2.0", "only", "GPL-2.0-only"),
        ("GPL-2.0", "none", "GPL-2.0"),
        ("GPL-2.0 OR MIT", "or-later", "GPL-2.0-or-later OR MIT"),
        (
            "GPL-2.0 WITH Classpath-exception-2.0",
            "only",
            "GPL-2.0-only WITH Classpath-exception-2.0",
        ),
        ("GPL-2.0 OR LGPL-2.0", "only", "GPL-2.0-only OR LGPL-2.0-only"),
        ("GPL-2.0 OR GPL-2.0-or-later", "only", "GPL-2.0-only OR GPL-2.0-or-later"),
        ("MIT", "only", "MIT"),
        ("BSD License", "only", "BSD License"),
    ],
    ids=[
        "bare",
        "none",
        "term",
        "with",
        "inside-id",
        "beside-twin",
        "no-variant",
        "unread",
    ],
)
def test_a_bare_id_takes_the_variant_of_the_convention(
    expression: str, convention: str, expected: str
) -> None:
    assert with_variant(expression, convention) == expected  # type: ignore[arg-type]


def test_a_convention_no_candidate_has_changes_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only an id LicenseID names as a candidate is written."""
    monkeypatch.setattr(
        conclude_module, "variant_candidates", lambda e: {"GPL-2.0": ("GPL-2.0-only",)}
    )
    assert with_variant("GPL-2.0", "or-later") == "GPL-2.0"
    assert with_variant("GPL-2.0", "only") == "GPL-2.0-only"
