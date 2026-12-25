# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict record of one package's licence from its statements: the
candidates and their statuses, the grades, the rule of each slot, and why
nothing is concluded.

See also: tests/assemble/test_licence_conflict_records.py (the records of
whole builds), test_license_claims.py (one statement).
"""

from __future__ import annotations

from dataclasses import replace
from itertools import permutations
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.extract import _license_conclude as conclude
from pitloom.extract import _license_root_record, _license_words
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_root_read import RootLicence
from pitloom.extract._license_root_record import Group
from pitloom.extract._license_statement import LicenseStatement, StatementSource
from tests.extract._license_records import MANIFEST, caller_read, record_of, root_read
from tests.extract.license_statement_rows import stated

_DECLARED = cm.LICENSE_DECLARED_SLOT
_CONCLUDED = cm.LICENSE_CONCLUDED_SLOT
_FILE = cm.SourceRef(label="LICENSE", kind=cm.KIND_PACKAGE_FILE)
_SETUP = cm.SourceRef(label="setup.py", kind=cm.KIND_MANIFEST, location="license")
_THIRD = cm.SourceRef(label="more.cfg", kind=cm.KIND_MANIFEST)


def _made(
    outcome: typed.Outcome, path: str = "LICENSE", **fields: Any
) -> LicenseStatement:
    """A matched statement of the file *path* with *outcome*, made up."""
    found = LicenseStatement(path, typed.MATCHED, outcome, path=path)
    return replace(found, **fields)


def _value(text: str) -> LicenseStatement:
    found = typed.read_statement(text, StatementSource("License"))
    if found is None:
        raise AssertionError("no statement")
    return found


_NEAR = _made(typed.NEAR_MISS, candidates=("Apache-2.0",))
_TIE = _made(typed.TIE, "COPYING", candidates=("JSON", "MIT"))
_NAMELESS = _value("Public Domain")
_FAMILY = _value("BSD License")


def _facets(record: cm.ConflictRecord | None, names: str) -> list[tuple[Any, ...]]:
    """The facets *names* of each candidate: its own, else its claim's."""
    assert record is not None
    assert not cm.conflict_problems(record)
    return [
        tuple(getattr(c if hasattr(c, n) else c.claim, n) for n in names.split())
        for c in record.candidates
    ]


def test_statements_that_differ_are_coexisting_and_graded() -> None:
    record = record_of(stated("MIT"), stated("BSD-3-Clause"))
    assert _facets(record, "value status slot") == [
        ("BSD-3-Clause", cm.COEXISTING, _DECLARED),
        ("MIT", cm.COEXISTING, _DECLARED),
    ]
    assert record is not None
    assert (record.grades, record.rules) == ((cm.Grade((0, 1), cm.COMPATIBLE),), ())
    assert record.no_conclusion == cm.NO_CONCLUSION_DIFFERS


@pytest.mark.parametrize("tool", [None, "hatchling 1"], ids=["read", "by-a-tool"])
def test_a_candidate_has_what_changed_it_from_the_form_written(
    tool: str | None,
) -> None:
    """But for one that a tool read: a claim names one tool."""
    one, other = root_read(stated("GPLv2"), tool=tool), root_read(stated("MIT"))
    record = record_of(stated("GPLv2"), stated("MIT"), declared=[one, other])
    assert record is not None and not cm.conflict_problems(record)
    first = record.candidates[0].claim
    assert (first.value, first.asserter) == ("GPL-2.0", cm.ORIGINATOR)
    assert first.tool == tool
    written = None if first.change is None else first.change.written
    assert written == ("GPLv2" if tool is None else None)


@pytest.mark.parametrize(
    ("left", "right", "grade"),
    [
        ("GPL-2.0-only", "GPL-2.0-or-later", cm.INCOMPATIBLE),
        ("GPL-2.0-only", "LGPL-3.0-only", cm.COMPATIBLE),
        ("NONE", "MIT", cm.INCOMPATIBLE),
        ("MIT", "NONE", cm.INCOMPATIBLE),
        ("LicenseRef-a", "MIT", None),
    ],
    ids=["variants-spelt", "family", "none-left", "none-right", "unknown"],
)
def test_the_grade_of_two_declared_licences(
    left: str, right: str, grade: cm.ConflictGrade | None
) -> None:
    record = record_of(stated(left), stated(right))
    assert record is not None
    assert record.grades == (() if grade is None else (cm.Grade((0, 1), grade),))
    differs, unknown = cm.NO_CONCLUSION_DIFFERS, cm.NO_CONCLUSION_RELATION_UNKNOWN
    assert record.no_conclusion == (unknown if grade is None else differs)


@pytest.mark.parametrize("side", [0, 1], ids=["left", "right"])
def test_a_variant_one_side_does_not_spell_out_is_compatible(side: int) -> None:
    pair = [stated("GPL-2.0-only"), stated("GPL-2.0-or-later")]
    pair[side] = replace(pair[side], variant_stated=None)
    record = record_of(*pair)
    assert record is not None
    assert record.grades == (cm.Grade((0, 1), cm.COMPATIBLE),)


def test_a_value_that_names_no_licence_is_passed_over_as_not_comparable() -> None:
    """In a record there is for another reason; alone it makes none."""
    assert record_of(_NAMELESS, stated("MIT")) is None
    record = record_of(_NAMELESS, stated("MIT"), stated("ISC"))
    assert _facets(record, "value status slot eligibility_rule reason note") == [
        ("ISC", cm.COEXISTING, _DECLARED, None, None, None),
        ("MIT", cm.COEXISTING, _DECLARED, None, None, None),
        ("Public Domain", cm.PASSED_OVER, None)
        + (cm.ELIGIBILITY_NOT_COMPARABLE, None, None),
    ]
    # The rule is the candidate's, not a slot's.
    assert record is not None and not record.rules


def test_another_spelling_of_a_value_that_stands_is_not_listed() -> None:
    shut = [root_read(_value(text)) for text in ("dual", "Internal")]
    record = record_of(
        _value("Dual"),
        declared=[root_read(_value("Dual"))],
        metadata=[Group(shut, True)],
        nameless=(),
    )
    assert _facets(record, "value") == [("Dual",), ("Internal",)]


def test_a_source_that_repeats_one_passed_over_agrees_with_it() -> None:
    kept, other = root_read(stated("MIT"), _SETUP), root_read(stated("ISC"))
    record = record_of(
        stated("MIT"),
        conclusion=conclude.Conclusion(None, reason=conclude.STATEMENTS_DIFFER),
        declared=[kept],
        kept=kept,
        metadata=[
            Group([other], True),
            Group([root_read(stated("ISC"), _THIRD)], False),
        ],
        conflict=True,
    )
    assert record is not None
    (side,) = (c.claim for c in record.candidates if c.status == cm.PASSED_OVER)
    assert [one.source for one in side.agrees] == [_THIRD.label]


def test_a_value_spelt_twice_is_one_candidate_as_first_written() -> None:
    texts = ("Public Domain", "public  domain", "PUBLIC DOMAIN", "Dual")
    nameless = [root_read(_value(text)) for text in texts]
    record = record_of(stated("MIT"), stated("ISC"), nameless=nameless)
    assert _facets(record, "value status")[2:] == [
        ("Dual", cm.PASSED_OVER),
        ("Public Domain", cm.PASSED_OVER),
    ]


@pytest.mark.parametrize(
    ("text", "beside", "recorded"),
    [
        ("BSD", "BSD-3-Clause", False),
        ("BSD", "BSD License", False),
        ("GNU LGPL", "LGPL-3.0-or-later", False),
        ("The LGPL license", "LGPL-3.0-or-later", False),
        ("MIT/X11", "MIT", False),
        ("MIT, but not for evil", "MIT", True),
        ("Expat license", "MIT", True),
        ("see LICENSE", "MIT", True),
    ],
)
def test_a_name_less_exact_of_the_licence_does_not_differ(
    text: str, beside: str, recorded: bool
) -> None:
    record = record_of(
        _value(beside), stated("Zlib"), nameless=[root_read(_value(text))]
    )
    assert ((text,) in _facets(record, "value")) == recorded


@pytest.mark.parametrize(
    "statements",
    [
        (stated("MIT"),),
        (_FAMILY, stated("BSD-3-Clause")),
        (_FAMILY, stated("BSD-3-Clause OR MIT")),
        (stated("MIT"), _made(typed.ID, expression="MIT")),
        (_NAMELESS,),
        (_TIE,),
        (_value("NOASSERTION"), stated("MIT")),
    ],
    ids=["one", "member", "of-an-expression", "agree", "names-none", "tie"]
    + ["no-claim"],
)
def test_no_record_where_nothing_differs_or_nothing_is_declared(
    statements: tuple[LicenseStatement, ...],
) -> None:
    assert record_of(*statements) is None


def test_no_record_of_one_candidate() -> None:
    """Though the statements are said to disagree."""
    found = conclude.Conclusion(None, reason=conclude.STATEMENTS_DIFFER)
    assert record_of(stated("MIT"), conclusion=found, disagree=True) is None


def test_with_no_licence_names_to_read_a_name_is_one_of_the_licence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No LicenseID database: ``BSD`` is told by its word alone."""
    beside, name = _value("BSD-3-Clause"), root_read(_value("BSD"))
    monkeypatch.setattr(_license_words, "ask_detector", lambda *_, **__: None)
    record = record_of(beside, stated("MIT"), nameless=[name])
    assert ("BSD",) not in _facets(record, "value")


def test_a_text_read_twice_is_one_candidate() -> None:
    names = "value reason"
    assert _facets(record_of(stated("MIT"), _NEAR, _NEAR), names) == _facets(
        record_of(stated("MIT"), _NEAR), names
    )


def test_a_licence_outside_the_family_is_a_conflict() -> None:
    record = record_of(_FAMILY, stated("MIT"))
    assert _facets(record, "value status eligibility_rule") == [
        ("BSD License", cm.COEXISTING, None),
        ("MIT", cm.COEXISTING, None),
    ]
    assert record is not None and record.no_conclusion == cm.NO_CONCLUSION_DIFFERS


def test_a_file_that_blocks_has_the_licence_it_names_passed_over() -> None:
    """The file declared nothing: the licence it is near is Pitloom's
    reading. The tie's own ``MIT`` lost nothing."""
    record = record_of(stated("MIT"), _NEAR, _TIE)
    names = "value status slot asserter basis method technique source reason"
    assert _facets(record, names)[1] == (
        *("Apache-2.0", cm.PASSED_OVER, None, cm.SBOM_TOOL, cm.DETECTED),
        *(cm.MATCHED, cm.TECHNIQUE_LICENSE_TEXT, _FILE, cm.NO_CLAIM_NEAR_MISS),
    )
    assert record is not None and len(record.candidates) == 2
    assert record.no_conclusion == cm.NO_CONCLUSION_STATEMENT_BLOCKS


def test_each_statement_that_blocks_has_its_licences_passed_over() -> None:
    """Two block: neither's licences are lost, whichever is read first."""
    near = _made(typed.NEAR_MISS, "NOTICE", candidates=("Apache-2.0",))
    tie = _made(typed.TIE, candidates=("ISC", "JSON"))
    found = [record_of(*o) for o in permutations([stated("MIT"), near, tie])]
    assert all(record == found[0] for record in found)
    passed = [v for v, status in _facets(found[0], "value status") if status != "x"]
    assert set(passed) == {"MIT", "Apache-2.0", "ISC", "JSON"}


def test_a_text_that_agrees_lists_no_other_licence_of_its_tie() -> None:
    """Of two texts one blocks: the other, first or last, says no more."""
    tie = _made(typed.TIE, "COPYING", candidates=("JSON", "MIT"))
    for texts in permutations([tie, _NEAR]):
        record = record_of(stated("MIT"), *texts)
        assert _facets(record, "value") == [("MIT",), ("Apache-2.0",)]


def test_several_texts_beside_a_value_list_the_other_licence() -> None:
    several = _made(typed.SEVERAL_TEXTS, candidates=("Apache-2.0", "MIT"))
    record = record_of(stated("MIT"), several)
    assert _facets(record, "value status reason") == [
        ("MIT", cm.COEXISTING, None),
        ("Apache-2.0", cm.PASSED_OVER, cm.NO_CLAIM_SEVERAL_TEXTS),
    ]
    assert record is not None and record.no_conclusion == cm.NO_CLAIM_SEVERAL_TEXTS


def test_a_tie_a_stated_id_settles_lists_the_tied_licence_that_lost() -> None:
    """The file's own reading names both and declares neither; the one the
    stated id settles on is concluded, so only the other is passed over
    (ruled 2026-12-08)."""
    record = record_of(stated("MIT"), _TIE, _NAMELESS)
    assert _facets(record, "value status eligibility_rule reason") == [
        ("MIT", cm.SELECTED, None, None),
        ("MIT", cm.COEXISTING, None, None),
        ("JSON", cm.PASSED_OVER, None, cm.NO_CLAIM_TIE_UNBROKEN),
        ("Public Domain", cm.PASSED_OVER, cm.ELIGIBILITY_NOT_COMPARABLE, None),
    ]
    assert record is not None
    assert record.rules == ((_CONCLUDED, cm.CONCLUSION_STATED_TIE),)


def test_a_near_miss_beside_a_concluded_licence_is_passed_over() -> None:
    """A bare ``GPL-2.0`` concludes ``GPL-2.0-only`` by ``variant-default``;
    the licence file's near miss of ``GPL-2.0-or-later`` is still listed,
    passed over with its reason (ruled 2026-12-08)."""
    near = _made(typed.NEAR_MISS, candidates=("GPL-2.0-or-later",))
    record = record_of(stated("GPL-2.0"), near)
    assert _facets(record, "value status slot asserter basis method reason") == [
        ("GPL-2.0-only", cm.SELECTED, _CONCLUDED, cm.SBOM_TOOL, cm.INFERRED)
        + (cm.SYNTHESIZED, None),
        ("GPL-2.0", cm.COEXISTING, _DECLARED, cm.ORIGINATOR, cm.DECLARED, None, None),
        ("GPL-2.0-or-later", cm.PASSED_OVER, None, cm.SBOM_TOOL, cm.DETECTED)
        + (cm.MATCHED, cm.NO_CLAIM_NEAR_MISS),
    ]
    assert record is not None
    assert record.rules == ((_CONCLUDED, cm.CONCLUSION_VARIANT_DEFAULT),)
    assert record.candidates[0].claim.rule == cm.CONCLUSION_VARIANT_DEFAULT


def test_the_record_has_one_order_whatever_the_statements_have() -> None:
    """The grades name the places of the ordered candidates."""
    given = [stated("MIT"), stated("GPL-2.0-only"), stated("GPL-2.0-or-later"), _TIE]
    found = [record_of(*order) for order in permutations(given)]
    assert all(record == found[0] for record in found)
    values = [value for (value,) in _facets(found[0], "value")]
    assert values == ["GPL-2.0-only", "GPL-2.0-or-later", "MIT", "JSON"]
    assert found[0] is not None
    assert cm.Grade((0, 1), cm.INCOMPATIBLE) in found[0].grades


@pytest.mark.parametrize(
    ("expression", "named", "passed"),
    [
        ("MIT OR Apache-2.0", ("JSON", "MIT"), ["JSON"]),
        ("GPL-2.0", ("GPL-2.0", "MIT"), ["MIT"]),
        ("GPL-2.0-only", ("GPL-2.0-only", "GPL-2.0-or-later"), ["GPL-2.0-or-later"]),
    ],
    ids=["term", "bare-id", "other-variant"],
)
def test_a_licence_the_concluded_one_holds_is_not_passed_over(
    expression: str, named: tuple[str, ...], passed: list[str]
) -> None:
    record = record_of(stated(expression), _made(typed.TIE, candidates=named))
    statuses = _facets(record, "value status")
    assert [value for value, one in statuses if one == cm.PASSED_OVER] == passed


#: Each reason of :mod:`~pitloom.extract._license_conclude`, and the word the
#: record has: a source's no-claim reason carried up keeps its constant.
_WHY = {
    conclude.NO_STATEMENT: cm.NO_CONCLUSION_NO_STATEMENT,
    conclude.SEVERAL: cm.NO_CLAIM_SEVERAL_TEXTS,
    conclude.STATEMENTS_DIFFER: cm.NO_CONCLUSION_DIFFERS,
    conclude.RELATION_UNKNOWN: cm.NO_CONCLUSION_RELATION_UNKNOWN,
    conclude.NOTICE_NOT_AGREED: cm.NO_CONCLUSION_NOTICE_NOT_AGREED,
    conclude.TIE_UNBROKEN: cm.NO_CLAIM_TIE_UNBROKEN,
    conclude.NOT_COMBINED: cm.NO_CONCLUSION_NOT_COMBINED,
    conclude.STATEMENT_BLOCKS: cm.NO_CONCLUSION_STATEMENT_BLOCKS,
}


@pytest.mark.parametrize(
    ("reason", "declared", "why"),
    [
        *((reason, "MIT", why) for reason, why in _WHY.items()),
        # a list of classifiers that would conclude if it were one licence
        (None, "MIT", cm.NO_CONCLUSION_NOT_COMBINED),
        (None, "Dual", cm.NO_CONCLUSION_RELATION_UNKNOWN),
    ],
)
def test_why_nothing_is_concluded(
    reason: str | None, declared: str, why: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    given = conclude.Conclusion(None, reason=reason, blocked_by=(_NEAR.path or "",))
    monkeypatch.setattr(conclude, "conclude", lambda _statements: given)
    record = record_of(
        _value(declared),
        _NEAR,
        conclusion=given,
        declared=[root_read(_value(declared))],
    )
    assert record is not None and record.no_conclusion == why
    assert not cm.conflict_problems(record)


@pytest.mark.parametrize(
    ("names", "disagree", "why"),
    [
        (["BSD License"], False, cm.NO_CONCLUSION_NO_STATEMENT),
        (
            ["BSD License", "Apache Software License"],
            False,
            cm.NO_CONCLUSION_NOT_COMBINED,
        ),
        (
            ["BSD License", "Apache Software License"],
            True,
            cm.NO_CONCLUSION_RELATION_UNKNOWN,
        ),
    ],
    ids=["one", "a-list", "two-sources"],
)
def test_a_family_is_a_statement_that_gives_no_conclusion(
    names: list[str], disagree: bool, why: str
) -> None:
    """``no-statement``: none that a licence can be concluded from."""
    said = [_value(name) for name in names]
    declared = [root_read(one) for one in said]
    record = record_of(*said, _NEAR, declared=declared, disagree=disagree)
    assert record is not None and record.no_conclusion == why


def test_every_reason_of_no_conclusion_has_its_word() -> None:
    names = [
        *("NO_STATEMENT", "SEVERAL", "STATEMENTS_DIFFER", "RELATION_UNKNOWN"),
        *("NOTICE_NOT_AGREED", "TIE_UNBROKEN", "NOT_COMBINED", "STATEMENT_BLOCKS"),
    ]
    assert set(_WHY) == {getattr(conclude, name) for name in names}
    # pylint: disable-next=protected-access
    assert dict(_license_root_record._NO_CONCLUSION) == _WHY


# ---------------------------------------------------------------------------
# The order of sources


def test_the_licence_the_order_chose_is_selected_by_its_rule() -> None:
    kept, other = root_read(stated("MIT"), _SETUP), root_read(stated("ISC"))
    record = record_of(
        stated("MIT"),
        conclusion=conclude.Conclusion(None, reason=conclude.STATEMENTS_DIFFER),
        declared=[kept],
        kept=kept,
        metadata=[Group([other], True)],
        conflict=True,
    )
    assert _facets(record, "value status rule source") == [
        ("MIT", cm.SELECTED, cm.RULE_SOURCE_ORDER, _SETUP),
        ("ISC", cm.PASSED_OVER, None, MANIFEST),
    ]
    assert record is not None and not record.grades
    assert record.rules == ((_DECLARED, cm.RULE_SOURCE_ORDER),)


def test_one_that_gave_way_and_that_a_file_declares_stands() -> None:
    """Ruled 2026-12-24: the metadata's source agrees with the file's
    licence, and the order chose none."""
    kept = root_read(stated("MIT"), _SETUP)
    other, file = root_read(stated("ISC")), root_read(stated("ISC"), _FILE)
    record = record_of(
        stated("MIT"),
        stated("ISC"),
        declared=[kept, file],
        kept=kept,
        metadata=[Group([other], True)],
        conflict=True,
    )
    assert _facets(record, "value status rule source") == [
        ("ISC", cm.COEXISTING, None, _FILE),
        ("MIT", cm.COEXISTING, None, _SETUP),
    ]
    assert record is not None and not record.rules
    agrees = record.candidates[0].claim.agrees
    assert [one.source for one in agrees] == [MANIFEST.label]


def test_a_source_that_agrees_is_named_once_and_not_its_own_file() -> None:
    first, again = root_read(stated("MIT"), _SETUP), root_read(stated("MIT"))
    record = record_of(
        stated("MIT"),
        declared=[first, first, again, again],
        metadata=[Group([again], False), Group([first], False)],
    )
    assert record is None  # nothing differs
    record = record_of(
        stated("MIT"),
        _NEAR,
        declared=[first, first, again, again],
        metadata=[Group([again], False), Group([first], False)],
    )
    assert record is not None
    (side,) = (c.claim for c in record.candidates if c.slot == _DECLARED)
    assert [one.source for one in side.agrees] == [MANIFEST.label]


# ---------------------------------------------------------------------------
# A library caller


def test_a_callers_licences_may_fill_either_slot() -> None:
    """Ruled 2026-12-24: kind ``caller`` in the declared slot too."""
    read = caller_read("MIT", "as our lawyers say")
    record = record_of(
        stated("MIT"),
        declared=[read],
        concluded=caller_read("ISC").licence,
        disagree=True,
    )
    assert _facets(record, "value status slot asserter note") == [
        ("ISC", cm.SELECTED, _CONCLUDED, cm.SBOM_AUTHOR, None),
        ("MIT", cm.COEXISTING, _DECLARED, cm.SBOM_AUTHOR, "as our lawyers say"),
    ]
    blank = replace(read, licence=RootLicence("MIT", " "))
    assert ("MIT", None) in _facets(
        record_of(
            declared=[blank], disagree=True, concluded=caller_read("ISC").licence
        ),
        "value note",
    )
    assert record is not None and (record.rules, record.no_conclusion) == ((), None)
