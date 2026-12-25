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

from collections.abc import Callable, Sequence
from itertools import permutations
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_root import RootLicences, read_root_licences
from pitloom.extract._license_root_read import DECLARED_KEY
from pitloom.extract.project import read_project
from tests._root_licence import MIT_TEXT, main_package
from tests.assemble._licence_conflict_cases import (
    APACHE,
    TROVE,
    Case,
    lacking,
    licence_text,
    on_route,
    with_setup_py,
)
from tests.assemble._licence_conflict_records import (
    CONCLUDED,
    DECLARED,
    Side,
    Wanted,
    concluded,
    differ,
    kept,
    licence_records,
    passed,
    stands,
)

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_NOT = cm.ELIGIBILITY_NOT_COMPARABLE
_MIT, _ISC = f"{TROVE}MIT License", f"{TROVE}ISC License (ISCL)"
_BSD, _PUBLIC = f"{TROVE}BSD License", "License :: Public Domain"
_HEAD = "Metadata-Version: 2.1\nName: p\nVersion: 1\n"
_PY, _CFG = "setup.py", "setup.cfg"
_SOLE = cm.CONCLUSION_SOLE_STATEMENT
_UNKNOWN = cm.NO_CONCLUSION_RELATION_UNKNOWN


def _listed(*names: str) -> str:
    return "classifiers =\n" + "".join(f"    {name}\n" for name in names)


def _beside_installed(
    licence: str, headers: str
) -> Callable[[Path], list[dict[str, Any]]]:
    """``setup.py`` with *licence*, and an installed copy with *headers*."""
    installed = {"p.egg-info/PKG-INFO": f"{_HEAD}{headers}\n"}
    return with_setup_py(f"license={licence!r}", "", **installed)


def _over(value: str, *gave_way: Side) -> Wanted:
    """*value*, of ``setup.py``, concluded though *gave_way* did."""
    sides = concluded(value, _SOLE), kept(value, _PY), *gave_way
    rules = {DECLARED: cm.RULE_SOURCE_ORDER, CONCLUDED: _SOLE}
    return Wanted(sides, rules, {}, None)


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
    # the installed copy's value, over a list of no version and the word of the script
    "a-later-source-is-kept": Case(
        with_setup_py(
            f"license='Dual', classifiers=['{TROVE}{APACHE}']",
            "",
            **{"p.egg-info/PKG-INFO": f"{_HEAD}License: MIT\n"},
        ),
        ["MIT"],
        [],
        differ(
            kept("MIT", "PKG-INFO"), passed(APACHE, _PY), passed("Dual", _PY, why=_NOT)
        ),
    ),
    # none gave way, so none is by the order of sources
    "a-text-beside-a-name": Case(
        with_setup_py("license='Some terms\\n  \\nof mine'", "", LICENSE="Dual\n"),
        ["Dual", "Some terms\n\nof mine"],
        [],
        differ(
            stands("Some terms\n\nof mine", _PY),
            stands("Dual", "LICENSE"),
            reason=_UNKNOWN,
        ),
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
    # the order chose, and no reader found a conflict: what gave way is named
    "a-term-gives-way-to-the-choice-concluded": Case(
        _beside_installed("MIT OR ISC", "License: MIT"),
        ["ISC OR MIT"],
        ["ISC OR MIT"],
        _over("ISC OR MIT", passed("MIT", "PKG-INFO")),
    ),
    "a-choice-gives-way-to-its-term": Case(
        _beside_installed("MIT", "License: MIT OR ISC"),
        ["MIT"],
        ["MIT"],
        _over("MIT", passed("ISC OR MIT", "PKG-INFO")),
    ),
    "the-list-of-its-terms-agrees": Case(
        _beside_installed("ISC AND MIT", f"Classifier: {_MIT}\nClassifier: {_ISC}"),
        ["ISC AND MIT"],
        ["ISC AND MIT"],
        None,
    ),
    # the first pair that differs is what a reader says; the record has all
    "a-classifier-beside-proprietary-and-an-installed-copy": Case(
        with_setup_py(
            "",
            f"license = Proprietary\n{_listed(_MIT)}",
            **{"p.egg-info/PKG-INFO": f"{_HEAD}License: ISC\n"},
        ),
        ["Proprietary"],
        [],
        differ(
            kept("Proprietary", _CFG), passed("MIT", _CFG), passed("ISC", "PKG-INFO")
        ),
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


def test_a_whole_text_read_is_not_the_callers(tmp_path: Path) -> None:
    """Its name is LicenseID's, not the text of the source."""
    graph = on_route("directory", licence_text(MIT_TEXT.decode()), LICENSE=b"ISC\n")
    ((_, record),) = licence_records(found := graph(tmp_path), main_package(found))
    sources = {c["value"]: c["source"] for c in record["candidate"]}
    assert sources == {"ISC": "LICENSE", "MIT": "pyproject.toml"}


def test_a_blank_classifier_of_a_caller_is_no_statement() -> None:
    metadata = ProjectMetadata(name="p", version="1", license_name="MIT")
    metadata.stated_licences = (*_source("top.cfg", "MIT", ("  ", _ISC)),)
    record = read_root_licences(metadata).record
    assert record is not None
    assert {one.claim.value for one in record.candidates} == {"MIT", "ISC"}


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
                status=cm.PASSED_OVER,
            )
            for name in ("MIT", "ISC")
        ),
    )
    metadata = ProjectMetadata(name="p", version="1", stated_licences=(listed,))
    metadata.field_conflicts[DECLARED_KEY] = (record,)
    metadata.license_name = "Zlib"
    made = read_root_licences(metadata).record
    assert made is not None
    assert {one.claim.value for one in made.candidates} == {"Zlib", "MIT", "ISC"}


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
