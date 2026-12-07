# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The helpers of a licence statement: the variant forms of an id, the
ids a bare id may be, and the fields LicenseID did not measure.

See also: test_license_statement.py (the statement these serve).
"""

from __future__ import annotations

import pytest

from pitloom.extract import _license_statement as statement_module
from pitloom.extract import _license_variant as variant_module
from pitloom.extract._license_variant import (
    bare_id,
    variant_candidates,
    variant_twins,
)
from tests.extract.license_statement_rows import (
    read_rows,
    row,
)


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
    monkeypatch.setattr(variant_module, "resolve_declared_value", lambda value: None)
    assert not variant_candidates("GPL-2.0")
    assert bare_id("GPL-2.0-only") is None
    assert variant_module.value_variant_stated("GPL-2.0-only") is None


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
