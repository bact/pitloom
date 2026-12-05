# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One licence statement read alone: no stated hint, a bare id for a text
that states no variant, and a closed set of outcomes for what the
statement alone cannot settle.

See also: license_statement_rows.py (the rows), test_license_relation.py,
test_license_conclude.py, test_license_statement_licenseid.py (the same
reading by the real LicenseID).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast
from unittest.mock import Mock

import pytest
from licenseid import Detection

from pitloom.extract import _license_statement as statement_module
from pitloom.extract._license_statement import (
    ID,
    MATCHED,
    NEAR_MISS,
    NO_MATCH,
    NOT_READ,
    NOTICE,
    READ,
    SEVERAL_TEXTS,
    TIE,
    ReadingThresholds,
    StatementSource,
    bare_id,
    read_statement,
    variant_candidates,
    variant_twins,
)
from tests.extract.license_statement_rows import (
    APACHE_NOTICE,
    APACHE_NOTICE_BESIDE,
    FILE,
    GPL2_LATER_NOTICE,
    GPL2_LATER_TEXT,
    GPL2_TEXT,
    GRANT,
    MANIFEST,
    MIT_JSON_TIE,
    MIT_TEXT,
    MPL_TEXT,
    NEAR_MIT,
    TEXT,
    detector_of,
    read_rows,
    row,
)

_DETECTOR = "pitloom.extract._license_text_match._detector"
_GFDL = ["GFDL-1.3-invariants-or-later", "GFDL-1.3-only", "GFDL-1.3-or-later"]
_GFDL_TEXT = [
    row("GFDL-1.3-invariants-only", variant_stated=False, same_text=_GFDL),
    row(
        "GFDL-1.3-only",
        variant_stated=False,
        same_text=["GFDL-1.3-invariants-only", *_GFDL[:1], *_GFDL[2:]],
    ),
]


def test_no_text_is_no_statement() -> None:
    """Absent is not blank: ``None`` gives none, a blank value one that
    was not read."""
    assert read_statement(None, MANIFEST) is None
    blank = read_statement("", MANIFEST)
    assert blank is not None and blank.outcome == NOT_READ


@pytest.mark.parametrize(
    ("value", "outcome", "expression", "variant_stated"),
    [
        ("", NOT_READ, None, None),
        (" \n\t", NOT_READ, None, None),
        ("UNKNOWN", NOT_READ, None, None),
        ("noassertion", NOT_READ, None, None),
        ("NONE", ID, "NONE", None),
        ("MIT", ID, "MIT", None),
        ("GPLv2", ID, "GPL-2.0", False),
        ("GPL-2.0", ID, "GPL-2.0", False),
        ("GPL-2.0-only", ID, "GPL-2.0-only", True),
        ("GPL-2.0+", ID, "GPL-2.0-or-later", True),
        ("mit or GPL-2.0", ID, "GPL-2.0 OR MIT", False),
        ("MIT OR GPL-2.0-only", ID, "GPL-2.0-only OR MIT", True),
        (
            "GPL-2.0-only WITH Classpath-exception-2.0",
            ID,
            "GPL-2.0-only WITH Classpath-exception-2.0",
            True,
        ),
        (
            "GPL-2.0 WITH Classpath-exception-2.0",
            ID,
            "GPL-2.0 WITH Classpath-exception-2.0",
            False,
        ),
        ("BSD License", NO_MATCH, None, None),
    ],
    ids=[
        "empty",
        "blank",
        "unknown",
        "noassertion",
        "none",
        "id",
        "respelt-bare",
        "bare",
        "only",
        "plus",
        "expression-bare",
        "expression-only",
        "with-only",
        "with-bare",
        "name",
    ],
)
def test_a_value_is_read_as_written(
    value: str, outcome: str, expression: str | None, variant_stated: bool | None
) -> None:
    """A value is what LicenseID reads in it, canonical, with no variant
    it does not state (D1): ``GPLv2`` is ``GPL-2.0``."""
    found = read_statement(value, MANIFEST)
    assert found is not None
    assert (found.method, found.outcome) == (READ, outcome)
    assert found.expression == expression
    assert found.variant_stated is variant_stated
    assert found.written == value.strip()
    assert (found.label, found.path) == ("project.license", None)
    assert not found.open_ids


@pytest.mark.parametrize(
    ("text", "source", "outcome"),
    [
        ("BSD License", MANIFEST, NO_MATCH),
        ("BSD License", FILE, NOT_READ),
        ("See the file COPYING.", FILE, NOT_READ),
    ],
    ids=["value", "file", "file-pointer"],
)
def test_a_short_text_that_names_nothing(
    text: str, source: StatementSource, outcome: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A value is a claim LicenseID does not read; a file's text too short
    for a licence body is not read. Neither asks the detector."""
    asked = Mock(spec=[])
    monkeypatch.setattr(_DETECTOR, asked)
    found = read_statement(text, source)
    assert found is not None
    assert (found.outcome, found.expression, found.path) == (outcome, None, source.path)
    asked.assert_not_called()


@pytest.mark.parametrize(("length", "asked"), [(99, 0), (100, 1)], ids=["under", "at"])
def test_a_file_text_is_matched_from_the_length_of_a_licence_body(
    length: int, asked: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    detector = detector_of([])
    monkeypatch.setattr(_DETECTOR, lambda *, declared=False: detector)
    text = ("word " * 40)[: length - 1] + "s"
    assert len(text.strip()) == length
    found = read_statement(text, FILE)
    assert found is not None
    assert found.outcome == (NO_MATCH if asked else NOT_READ)
    assert cast("Mock", detector.detect).call_count == asked


def test_a_short_tag_is_a_statement(monkeypatch: pytest.MonkeyPatch) -> None:
    """A file that is only a tag is read before its length is judged (D8),
    as the originator's own words (D9)."""
    tag = "SPDX-License-Identifier: Foo-1.0"
    detector = detector_of(
        [row("MIT", method="tag", exact=True, similarity=None, coverage=None)]
    )
    monkeypatch.setattr(_DETECTOR, lambda *, declared=False: detector)
    found = read_statement(tag, FILE)
    assert found is not None
    assert (found.method, found.outcome, found.expression) == (READ, ID, "MIT")
    assert (found.exact, found.similarity, found.coverage) == (True, None, None)
    cast("Mock", detector.detect).assert_called_once_with(tag)


def test_a_text_is_matched_with_no_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    """The detector is given the text and nothing else."""
    detector = detector_of(MIT_TEXT)
    asked: list[bool] = []

    def fake(*, declared: bool = False) -> object:
        asked.append(declared)
        return detector

    monkeypatch.setattr(_DETECTOR, fake)
    plain = read_statement(TEXT, FILE)
    beside = read_statement(TEXT, FILE, beside_stated=True)
    assert plain == beside
    assert asked == [False, True]
    assert cast("Mock", detector.detect).call_args_list == [((TEXT,),), ((TEXT,),)]
    assert plain is not None
    assert (plain.label, plain.path, plain.method) == ("LICENSE", "LICENSE", MATCHED)
    assert (plain.outcome, plain.expression) == (ID, "MIT")
    assert (plain.exact, plain.similarity, plain.coverage) == (False, 0.9751, 1.0)
    assert (plain.variant_stated, plain.same_text, plain.texts) == (None, (), ("MIT",))
    assert plain.written is None


@pytest.mark.parametrize(
    ("rows", "expression", "same_text", "open_ids"),
    [
        (
            GPL2_TEXT,
            "GPL-2.0",
            ("GPL-2.0-only", "GPL-2.0-or-later"),
            ("GPL-2.0-only", "GPL-2.0-or-later"),
        ),
        (GPL2_LATER_TEXT, "GPL-2.0-or-later", ("GPL-2.0-only",), ()),
        (
            MPL_TEXT,
            "MPL-2.0",
            ("MPL-2.0-no-copyleft-exception",),
            ("MPL-2.0-no-copyleft-exception",),
        ),
        (
            [
                row(
                    "GPL-2.0-only WITH Classpath-exception-2.0",
                    method="name",
                    variant_stated=False,
                )
            ],
            "GPL-2.0 WITH Classpath-exception-2.0",
            (),
            (),
        ),
        ([row("Foo-1.0", variant_stated=False)], "Foo-1.0", (), ()),
        ([row("GPL-2.0", method="tag", variant_stated=False)], "GPL-2.0", (), ()),
    ],
    ids=[
        "twins-bare",
        "states-variant",
        "one-text-two-ids",
        "with",
        "no-variant-form",
        "bare-tag",
    ],
)
def test_a_text_declares_no_guessed_variant(
    rows: Sequence[Detection],
    expression: str,
    same_text: tuple[str, ...],
    open_ids: tuple[str, ...],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A text that states no variant is the bare id, never ``-only`` (D1);
    one that states it keeps it; LicenseID's first where no variant is in
    question."""
    found = read_rows(monkeypatch, rows)
    assert (found.outcome, found.expression) == (ID, expression)
    assert found.same_text == same_text
    assert found.open_ids == open_ids


def test_a_guessed_variant_with_no_twin_data_is_a_tie(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A name match carries no ``same_text``: a guessed ``-only`` with no
    bare id is still not declared (D1); both forms are the candidates."""
    guess = row(
        "GFDL-1.1-invariants-only", method="name", variant_stated=False, coverage=None
    )
    found = read_rows(monkeypatch, [guess])
    assert (found.outcome, found.expression) == (TIE, None)
    assert found.candidates == (
        "GFDL-1.1-invariants-only",
        "GFDL-1.1-invariants-or-later",
    )


def test_twins_with_no_bare_id_are_a_tie(monkeypatch: pytest.MonkeyPatch) -> None:
    """The GFDL families: the variant is a guess and no id names the text
    without one, so the statement declares none."""
    found = read_rows(monkeypatch, _GFDL_TEXT)
    assert (found.outcome, found.expression) == (TIE, None)
    assert found.candidates == ("GFDL-1.3-invariants-only", *_GFDL)
    assert not found.fragments


@pytest.mark.parametrize(
    ("rows", "notice_similarity", "expression", "candidates"),
    [
        (APACHE_NOTICE, 0.9, "Apache-2.0", ("Apache-2.0",)),
        (APACHE_NOTICE, 0.9247, "Apache-2.0", ("Apache-2.0",)),
        (APACHE_NOTICE, 0.93, None, ("Apache-2.0",)),
        (APACHE_NOTICE_BESIDE, 0.9, None, ("Apache-2.0",)),
        (
            [row("Apache-2.0", similarity=None, coverage=0.05, texts=None)],
            0.0,
            None,
            ("Apache-2.0",),
        ),
        (GPL2_LATER_NOTICE, 0.9, "GPL-2.0-or-later", ("GPL-2.0-or-later",)),
        (
            [
                row(
                    "GPL-2.0-only",
                    coverage=0.02,
                    variant_stated=False,
                    same_text=["GPL-2.0-or-later"],
                    texts=None,
                )
            ],
            0.9,
            "GPL-2.0",
            ("GPL-2.0",),
        ),
    ],
    ids=["whole", "at", "under", "beside", "unmeasured", "variant", "bare"],
)
def test_a_notice_declares_from_its_similarity(
    rows: Sequence[Detection],
    notice_similarity: float,
    expression: str | None,
    candidates: tuple[str, ...],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A notice names its licence; it declares it only when it is the
    whole file, judged by a threshold that is a parameter (D8a)."""
    thresholds = ReadingThresholds(notice_similarity=notice_similarity)
    found = read_rows(monkeypatch, rows, thresholds=thresholds)
    assert (found.method, found.outcome) == (MATCHED, NOTICE)
    assert found.expression == expression
    assert found.candidates == candidates
    assert found.texts is None


@pytest.mark.parametrize(
    ("rows", "candidates", "fragments"),
    [
        (MIT_JSON_TIE, ("JSON", "MIT"), ()),
        (GRANT, ("MIT", "MIT-0"), ("MIT", "MIT-0")),
        (
            [*GPL2_TEXT, row("JSON", coverage=0.1, texts=None)],
            ("GPL-2.0-only", "GPL-2.0-or-later", "JSON"),
            ("JSON",),
        ),
    ],
    ids=["whole", "fragments", "mixed"],
)
def test_two_texts_ranked_first_are_a_tie(
    rows: Sequence[Detection],
    candidates: tuple[str, ...],
    fragments: tuple[str, ...],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A tie declares nothing and names its ids, sorted (D8b), and those
    the input is only a fragment of."""
    found = read_rows(monkeypatch, rows)
    assert (found.outcome, found.expression) == (TIE, None)
    assert (found.candidates, found.fragments) == (candidates, fragments)
    # measured for the first of the rows; its own id is no other id of its text
    assert found.coverage == rows[0]["coverage"]
    assert str(rows[0]["expression"]) not in found.same_text


@pytest.mark.parametrize(
    ("rows", "near_miss", "outcome", "candidates"),
    [
        (NEAR_MIT, 0.7, NEAR_MISS, ("MIT",)),
        (NEAR_MIT, 0.7767, NEAR_MISS, ("MIT",)),
        (NEAR_MIT, 0.78, NO_MATCH, ()),
        ([row("MIT", 0.5, similarity=None)], 0.0, NO_MATCH, ()),
        ([row("JSON", 0.6), row("MIT", 0.8)], 0.7, NEAR_MISS, ("MIT",)),
        ([], 0.0, NO_MATCH, ()),
    ],
    ids=["near", "at", "far", "unmeasured", "highest-score", "nothing"],
)
def test_a_match_under_the_gate(
    rows: Sequence[Detection],
    near_miss: float,
    outcome: str,
    candidates: tuple[str, ...],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Under the gate nothing is declared: a near miss names the nearest,
    by a threshold that is a parameter (D8b); else no match."""
    thresholds = ReadingThresholds(near_miss_similarity=near_miss)
    found = read_rows(monkeypatch, rows, thresholds=thresholds)
    assert (found.outcome, found.expression) == (outcome, None)
    assert found.candidates == candidates


def test_the_gate_is_a_parameter(monkeypatch: pytest.MonkeyPatch) -> None:
    """The same match is an id over the gate and a near miss under it."""
    over = read_rows(monkeypatch, NEAR_MIT, thresholds=ReadingThresholds(gate=0.8))
    under = read_rows(monkeypatch, NEAR_MIT)
    assert (over.outcome, over.expression) == (ID, "MIT")
    assert (under.outcome, under.expression) == (NEAR_MISS, None)


@pytest.mark.parametrize(
    ("rows", "held", "candidates", "texts"),
    [
        (
            [row("Apache-2.0", texts=["Apache-2.0", "MIT"])],
            None,
            ("Apache-2.0", "MIT"),
            ("Apache-2.0", "MIT"),
        ),
        ([], ["MIT", "BSD-3-Clause"], ("BSD-3-Clause", "MIT"), None),
    ],
    ids=["matched", "unmatched"],
)
def test_a_text_of_several_licences(
    rows: Sequence[Detection],
    held: list[str] | None,
    candidates: tuple[str, ...],
    texts: tuple[str, ...] | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Several texts declare nothing; the statement names them, sorted."""
    detector = detector_of(rows, held)
    monkeypatch.setattr(_DETECTOR, lambda *, declared=False: detector)
    found = read_statement(TEXT, FILE)
    assert found is not None
    assert (found.method, found.outcome, found.expression) == (
        MATCHED,
        SEVERAL_TEXTS,
        None,
    )
    assert (found.candidates, found.texts) == (candidates, texts)


def test_no_database_is_not_read(monkeypatch: pytest.MonkeyPatch) -> None:
    """A text the detector cannot be asked about was not read: no match is
    another outcome."""
    monkeypatch.setattr(_DETECTOR, lambda *, declared=False: None)
    found = read_statement(TEXT, FILE)
    assert found is not None
    assert (found.method, found.outcome, found.path) == (MATCHED, NOT_READ, "LICENSE")


@pytest.mark.parametrize(
    ("licence_id", "twins", "bare"),
    [
        ("GPL-2.0-only", ("GPL-2.0-only", "GPL-2.0-or-later"), "GPL-2.0"),
        ("GPL-2.0-or-later", ("GPL-2.0-only", "GPL-2.0-or-later"), "GPL-2.0"),
        (
            "GFDL-1.3-invariants-only",
            ("GFDL-1.3-invariants-only", "GFDL-1.3-invariants-or-later"),
            None,
        ),
        ("GPL-2.0", (), None),
        ("MIT", (), None),
    ],
    ids=["only", "or-later", "no-bare-id", "bare", "no-variant"],
)
def test_the_variant_forms_of_an_id(
    licence_id: str, twins: tuple[str, ...], bare: str | None
) -> None:
    assert variant_twins(licence_id) == twins
    assert bare_id(licence_id) == bare


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("GPL-2.0", {"GPL-2.0": ("GPL-2.0-only", "GPL-2.0-or-later")}),
        (
            "GPL-2.0 WITH Classpath-exception-2.0 OR MIT",
            {"GPL-2.0": ("GPL-2.0-only", "GPL-2.0-or-later")},
        ),
        ("GPL-2.0-only OR MIT", {}),
        ("BSD License", {}),
        ("", {}),
    ],
    ids=["bare", "with", "none-bare", "unread", "empty"],
)
def test_the_ids_a_bare_id_may_be(
    expression: str, expected: dict[str, tuple[str, ...]]
) -> None:
    assert variant_candidates(expression) == expected


def test_a_resolver_that_cannot_be_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    """With no packaged list nothing is bare and nothing states a variant."""
    monkeypatch.setattr(statement_module, "resolve_declared_value", lambda value: None)
    assert not variant_candidates("GPL-2.0")
    assert bare_id("GPL-2.0-only") is None
    # pylint: disable-next=protected-access
    assert statement_module._value_variant_stated("GPL-2.0-only") is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [(True, None), (1, 1.0), (0.5, 0.5), (None, None), ("1", None)],
    ids=["bool", "int", "float", "none", "str"],
)
def test_a_number_is_no_bool(value: object, expected: float | None) -> None:
    # pylint: disable-next=protected-access
    assert statement_module._number(value) == expected


def test_what_licenseid_did_not_measure_stays_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A value of the wrong type from LicenseID is absent, not coerced."""
    odd = row("MIT", exact="yes", variant_stated="no", same_text="JSON", texts="MIT")
    found = read_rows(monkeypatch, [odd])
    assert (found.exact, found.variant_stated) == (None, None)
    assert (found.same_text, found.texts) == ((), None)
