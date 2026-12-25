# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict record of a licence that the order of sources chose, and of
one a library caller gives.

See also: test_license_root_record.py (every other record).
"""

from __future__ import annotations

from dataclasses import replace

from pitloom.core import claim as cm
from pitloom.extract import _license_conclude as conclude
from pitloom.extract import _license_statement as typed
from pitloom.extract._license_root_read import RootLicence
from pitloom.extract._license_root_record import Group
from pitloom.extract._license_statement import LicenseStatement
from tests.extract._license_records import (
    MANIFEST,
    caller_read,
    facets,
    record_of,
    root_read,
)
from tests.extract.license_statement_rows import stated

_DECLARED = cm.LICENSE_DECLARED_SLOT
_CONCLUDED = cm.LICENSE_CONCLUDED_SLOT
_FILE = cm.SourceRef(label="LICENSE", kind=cm.KIND_PACKAGE_FILE)
_SETUP = cm.SourceRef(label="setup.py", kind=cm.KIND_MANIFEST, location="license")
_THIRD = cm.SourceRef(label="more.cfg", kind=cm.KIND_MANIFEST)
_NEAR = LicenseStatement(
    "LICENSE",
    typed.MATCHED,
    typed.NEAR_MISS,
    path="LICENSE",
    candidates=("Apache-2.0",),
)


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
    assert facets(record, "value status rule source") == [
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
    assert facets(record, "value status rule source") == [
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
    assert facets(record, "value status slot asserter note") == [
        ("ISC", cm.SELECTED, _CONCLUDED, cm.SBOM_AUTHOR, None),
        ("MIT", cm.COEXISTING, _DECLARED, cm.SBOM_AUTHOR, "as our lawyers say"),
    ]
    blank = replace(read, licence=RootLicence("MIT", " "))
    assert ("MIT", None) in facets(
        record_of(
            declared=[blank], disagree=True, concluded=caller_read("ISC").licence
        ),
        "value note",
    )
    assert record is not None and (record.rules, record.no_conclusion) == ((), None)
