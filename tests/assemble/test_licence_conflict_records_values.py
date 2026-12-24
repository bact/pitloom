# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One licence conflict record: what a value that names no licence is in it,
that no statement is lost or told twice, whose a library caller's licence is,
and that ``source-order`` marks the highest source's.

See also: test_licence_conflict_records.py and
test_licence_conflict_records_lists.py (every other case).
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import permutations
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_root import RootLicences, read_root_licences
from pitloom.extract._license_root_conflict import recorded_sides
from pitloom.extract._license_root_read import DECLARED_KEY
from pitloom.extract.project import read_project
from tests._root_licence import MIT_TEXT
from tests.assemble._licence_conflict_cases import (
    TROVE,
    Case,
    lacking,
    with_setup_py,
)
from tests.assemble._licence_conflict_records import (
    DECLARED,
    differ,
    kept,
    passed,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_NOT = cm.ELIGIBILITY_NOT_COMPARABLE
_MIT, _ISC = f"{TROVE}MIT License", f"{TROVE}ISC License (ISCL)"
_BSD, _PUBLIC = f"{TROVE}BSD License", "License :: Public Domain"
_PY, _CFG = "setup.py", "setup.cfg"
_UNKNOWN = cm.NO_CONCLUSION_RELATION_UNKNOWN


def _listed(*names: str) -> str:
    return "classifiers =\n" + "".join(f"    {name}\n" for name in names)


CASES = {
    # a value two sources state, once in a list, is one candidate
    "a-value-said-twice": Case(
        with_setup_py(
            f"license='NONE', classifiers={[_MIT, _PUBLIC]}", "license = Public Domain"
        ),
        ["expandedlicensing_NoneLicense"],
        [],
        differ(
            kept("NONE", _PY),
            passed("MIT", _PY),
            passed("Public Domain", _PY, why=_NOT),
        ),
    ),
    "a-name-in-a-list-that-gives-way": Case(
        with_setup_py("license='GPL-3.0-only'", _listed(_MIT, _PUBLIC)),
        ["GPL-3.0-only"],
        [],
        differ(
            kept("GPL-3.0-only", _PY),
            passed("MIT", _CFG),
            passed("Public Domain", _CFG, why=_NOT),
        ),
    ),
    "neither-can-be-compared": Case(
        with_setup_py("license='Dual'", "license = Internal"),
        ["Dual"],
        [],
        differ(kept("Dual", _PY), passed("Internal", _CFG, why=_NOT), reason=_UNKNOWN),
    ),
    "a-term-of-the-expression-kept": Case(
        with_setup_py(f"classifiers={[_MIT, _ISC]}", "license = MIT OR Apache-2.0"),
        ["Apache-2.0 OR MIT"],
        [],
        differ(kept("Apache-2.0 OR MIT", _CFG), passed("MIT", _PY), passed("ISC", _PY)),
    ),
    # the file's licence is what the value chosen names, less exactly
    "a-name-less-exact-is-kept": Case(
        with_setup_py("license='MIT/X11'", _listed(_BSD), LICENSE="MIT\n"),
        ["MIT"],
        [],
        differ(
            kept("MIT", "LICENSE", agrees=(_PY,)),
            passed("BSD License", _CFG),
            passed("MIT/X11", _PY, why=_NOT),
        ),
    ),
    # the source kept differs in itself, and one before it says the same
    "a-licence-stated-before-the-one-kept": Case(
        with_setup_py("license='ISC'", f"license = ISC\n{_listed(_MIT)}"),
        ["ISC"],
        [],
        differ(kept("ISC", _PY, agrees=(_CFG,)), passed("MIT", _CFG)),
    ),
    # what states no licence is no side of a conflict
    "no-assertion-beside-a-near-miss": Case(
        with_setup_py("license='NOASSERTION'", "", LICENSE=MIT_TEXT.decode()[:700]),
        ["expandedlicensing_NoAssertionLicense"],
        [],
        None,
    ),
}


@pytest.mark.parametrize("name", CASES)
def test_one_record_says_it(name: str, tmp_path: Path) -> None:
    lacks = lacking(CASES[name], tmp_path)
    assert not lacks, "\n".join(lacks)


# ---------------------------------------------------------------------------
# A library caller's licence


def _sides(found: RootLicences) -> list[tuple[str | None, str, str | None]]:
    assert found.record is not None
    assert not cm.conflict_problems(found.record)
    return [(c.claim.value, c.status, c.claim.rule) for c in found.record.candidates]


@pytest.mark.parametrize("read", [True, False], ids=["read-then-set", "held"])
def test_a_callers_licence_stands_over_what_the_readers_compared(
    read: bool, tmp_path: Path
) -> None:
    """No order of sources chose it, and both licences read gave way."""
    with_setup_py("license='MIT'", "license = ISC")(tmp_path)
    metadata = read_project(tmp_path)[0]
    metadata.license_name = "Zlib"
    if not read:
        metadata = ProjectMetadata(
            name="p",
            version="1",
            license_name="Zlib",
            field_conflicts=metadata.field_conflicts,
        )
    found = read_root_licences(metadata)
    assert [one.value for one in found.declared] == ["Zlib"]
    assert _sides(found) == [
        ("Zlib", cm.COEXISTING, None),
        *((name, cm.PASSED_OVER, None) for name in ("ISC", "MIT")),
    ]
    assert found.record is not None and found.record.rules == ()
    caller = found.record.candidates[0].claim
    assert caller.source is not None and caller.source.kind == cm.KIND_CALLER


def test_a_claim_of_a_caller_with_no_source_is_no_internal_error() -> None:
    """A record a caller held by hand is not checked by what reads it."""
    kept_one, other = (
        cm.Claim(
            field=cm.LICENSE_FIELD,
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
            value=name,
        )
        for name in ("MIT", "ISC")
    )
    record = cm.ConflictRecord(
        field=cm.LICENSE_FIELD,
        candidates=(
            cm.Candidate(claim=kept_one, status=cm.SELECTED, slot=DECLARED),
            cm.Candidate(claim=other, status=cm.PASSED_OVER),
        ),
    )
    metadata = ProjectMetadata(name="p", version="1", license_name="MIT")
    metadata.field_conflicts[DECLARED_KEY] = (record,)
    found = read_root_licences(metadata)
    assert [one.value for one in found.declared] == ["MIT"]
    assert found.record is not None
    values = [one.claim.value for one in found.record.candidates]
    assert values == ["MIT", "ISC"]


def test_a_held_side_of_one_classifier_is_not_the_whole_list() -> None:
    """Both sides name the source of the list: each is its own value."""
    (listed,) = _source("top.cfg", (_MIT, _ISC))
    sides = {"MIT": cm.SELECTED, "ISC": cm.PASSED_OVER}
    record = cm.ConflictRecord(
        field=cm.LICENSE_FIELD,
        candidates=tuple(
            cm.Candidate(
                claim=cm.Claim(
                    field=cm.LICENSE_FIELD,
                    asserter=cm.ORIGINATOR,
                    basis=cm.DECLARED,
                    source=listed.source,
                    value=name,
                ),
                status=status,
                slot=DECLARED if status == cm.SELECTED else None,
            )
            for name, status in sides.items()
        ),
    )
    metadata = ProjectMetadata(name="p", version="1", stated_licences=(listed,))
    metadata.field_conflicts[DECLARED_KEY] = (record,)
    held = [side.licence.value for side in recorded_sides(metadata)]
    assert held == ["MIT", "ISC"]


# ---------------------------------------------------------------------------
# The order of sources


def _source(label: str, *texts: str | tuple[str, ...]) -> list[StatedLicence]:
    where = cm.SourceRef(kind=cm.KIND_MANIFEST, label=label)
    return [StatedLicence(text, where) for text in texts]


#: What a lower source states: licences of its own that differ, too.
_LOWER: dict[str, tuple[str | tuple[str, ...], ...]] = {
    "a.cfg": ("BSD", (_MIT,)),
    "b.cfg": ("ISC", (_BSD,)),
    "c.cfg": ("BSD", (_MIT, _ISC)),
}


@pytest.mark.parametrize("order", list(permutations(_LOWER)), ids="-".join)
@pytest.mark.parametrize("name", ["MIT", "Apache-2.0"])
def test_the_order_chooses_the_highest_sources(name: str, order: Sequence[str]) -> None:
    """Whatever a lower source says against itself."""
    top = _source("top.cfg", name)
    lower = [one for label in order for one in _source(label, *_LOWER[label])]
    claim = cm.Claim(
        field=cm.LICENSE_FIELD,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        source=top[0].source,
    )
    metadata = ProjectMetadata(
        name="p",
        version="1",
        license_name=name,
        provenance={DECLARED_KEY: LegacyEntry.of("Source: top.cfg", claim)},
        stated_licences=(*top, *lower),
    )
    found = read_root_licences(metadata)
    assert found.record is not None
    chosen = [
        (one.claim.value, one.claim.source and one.claim.source.label, one.status)
        for one in found.record.candidates
        if one.claim.rule == cm.RULE_SOURCE_ORDER
    ]
    assert chosen == [(name, "top.cfg", cm.SELECTED)]
    lost = {one.claim.value for one in found.record.candidates} - {name}
    assert {"ISC", "BSD License"} <= lost
