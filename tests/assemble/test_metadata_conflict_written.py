# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The parts of :mod:`pitloom.assemble.spdx3._conflict_written` and the
writer of :mod:`pitloom.assemble.spdx3._document_conflicts`, on conflicts a
library caller can give.

See also: test_metadata_conflict_records.py (the records of a project).
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._conflict_written import (
    with_agrees,
    with_rule,
    written_record,
)
from pitloom.assemble.spdx3._document_conflicts import attach_metadata_field_conflicts
from pitloom.assemble.spdx3._main_package_provenance import with_conflict_rules
from pitloom.assemble.spdx3.provenance import (
    CONFLICT_SCHEMA_URL,
    build_conflict_record_annotation,
)
from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.field_conflict import (
    FieldConflict,
    UntypedConflict,
)
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter

_CI = spdx3.CreationInfo(
    _id="_:ci",
    specVersion="3.0.1",
    created=datetime(2026, 1, 1, tzinfo=timezone.utc),
    createdBy=["https://spdx.org/spdxdocs/d#A"],
)


def _claim(source: str, location: Any = "version", **facets: Any) -> cm.Claim:
    return cm.Claim(
        field=facets.pop("field", "version"),
        source=cm.SourceRef(label=source, kind=cm.KIND_MANIFEST, location=location),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        **facets,
    )


def _candidate(source: str, value: str, status: Any, **facets: Any) -> cm.Candidate:
    field = facets.get("field", "version")
    return cm.Candidate(
        claim=_claim(source, value=value, **facets),
        status=status,
        slot=None if status == cm.PASSED_OVER else field,
    )


def _record(*candidates: cm.Candidate, field: str = "version") -> cm.ConflictRecord:
    return cm.ConflictRecord(
        field=field,
        candidates=candidates,
        rules=((field, cm.RULE_SOURCE_ORDER),),
    )


_KEPT = _candidate("setup.py", "2", cm.SELECTED)
_CFG = _candidate("setup.cfg", "1", cm.PASSED_OVER)
_INFO = _candidate("PKG-INFO", "3", cm.PASSED_OVER)


def test_two_listing_orders_give_one_record() -> None:
    orders = [_record(_KEPT, _CFG, _INFO), _record(_INFO, _CFG, _KEPT)]
    assert orders[0] != orders[1]
    first, second = (written_record(order, "version") for order in orders)
    assert first is not None
    assert first == second


def test_an_author_record_is_named_as_the_sbom_names_it() -> None:
    held = _record(
        _candidate("setup.py", "Ann", cm.SELECTED, field="authors"),
        _candidate("setup.cfg", "Bob", cm.PASSED_OVER, field="authors"),
        field="authors",
    )
    record = written_record(held, "author")
    assert record is not None
    assert (record.field, record.rules) == ("author", (("author", "source-order"),))
    assert [(c.slot, c.claim.field) for c in record.candidates] == [
        ("author", "author"),
        (None, "author"),
    ]


def test_a_kept_claims_own_rule_is_not_replaced() -> None:
    own = replace(_KEPT, claim=replace(_KEPT.claim, rule="variant-default"))
    record = written_record(_record(own, _CFG), "version")
    assert record is not None
    assert record.candidates[0].claim.rule == "variant-default"


@pytest.mark.parametrize(
    "conflict",
    [
        UntypedConflict(({"value": "1", "role": "declared", "source": "x"},)),
        _record(_KEPT, replace(_KEPT, claim=replace(_KEPT.claim, value="9"))),
    ],
    ids=["untyped", "two-selected"],
)
def test_what_breaks_a_rule_has_no_record(conflict: FieldConflict) -> None:
    assert written_record(conflict, "version") is None


def _of(source: str, **facets: Any) -> cm.Claim:
    """A claim of *source* that differs in a facet of its source."""
    claim = _claim(source)
    assert claim.source is not None
    return replace(claim, source=replace(claim.source, **facets))


def _entry(claim: cm.Claim) -> str:
    return claims_entry(claim)


@pytest.mark.parametrize(
    ("entry", "ruled"),
    [
        (_entry(_claim("setup.py")), True),
        (_entry(_claim("setup.py", ("version", "other"))), True),
        (_entry(_claim("setup.cfg")), False),
        (_entry(_claim("setup.py", "other")), False),
        (_entry(_of("setup.py", container="q.zip")), False),
        (_entry(_of("setup.py", kind=cm.KIND_CORE_METADATA)), False),
        (_entry(_claim("setup.py", rule="variant-default")), False),
        (LegacyEntry.of("Note: n", replace(_claim("setup.py"), source=None)), False),
        # of a licence, whose claim is written on the package
        (LegacyEntry.of("Source: setup.py | Field: x", _claim("setup.py")), False),
        ("Source: setup.py | Field: version", False),
        # one a library caller wrote by hand, with no source to match by
        (claims_entry(held=(replace(_claim("setup.py"), source=None),)), False),
    ],
    ids=[
        "claim", "several-locations", "other-source",
        "other-location", "other-container", "other-kind", "own-rule",
        "no-source", "legacy", "text", "claim-of-no-source",
    ],
)  # fmt: skip
def test_only_the_entry_of_the_kept_claim_names_the_rule(
    entry: str, ruled: bool
) -> None:
    record = written_record(_record(_KEPT, _CFG), "version")
    assert record is not None
    after = with_rule(entry, record)
    assert after.endswith(" | Rule: source-order") is ruled
    assert (after == entry) is not ruled


def test_a_claim_read_from_two_places_has_the_rule_of_the_first_candidate() -> None:
    entry = _entry(_claim("setup.py", ("version", "other")))
    found = [
        _candidate("setup.py", "2", cm.SELECTED, location="other", rule="r1"),
        _candidate("setup.py", "3", cm.SELECTED, rule="r2"),
    ]
    assert with_rule(entry, _record(*found)).endswith(" | Rule: r1")
    assert with_rule(entry, _record(*found[::-1])).endswith(" | Rule: r2")


def _attached(conflicts: tuple[FieldConflict, ...]) -> dict[str, dict[str, Any]]:
    metadata = ProjectMetadata(name="p", field_conflicts={"version": conflicts})
    package = spdx3.software_Package(
        spdxId="https://spdx.org/spdxdocs/d#Package-1", name="p", creationInfo=_CI
    )
    exporter = Spdx3JsonExporter()
    attach_metadata_field_conflicts(
        metadata, package, _CI, "00000000-0000-0000-0000-000000000000", exporter
    )
    return {
        e["spdxId"].rpartition("#")[2]: json.loads(e["statement"])
        for e in json.loads(exporter.to_json())["@graph"]
        if e.get("type") == "Annotation"
    }


def test_a_claim_of_no_source_is_not_the_one_of_a_candidate() -> None:
    """Two that name no source are not known to be from one."""
    kept = _claim("a", value="1", agrees=(cm.Agreeing(source="b"),))
    entry = claims_entry(held=(replace(_claim("a", value="1"), source=None),))
    assert with_agrees(entry, kept) == entry
    assert with_agrees(entry, replace(kept, source=None)) == entry
    held = claims_entry(held=(_claim("a", value="1"),))
    assert with_agrees(held, kept) != held


def test_a_conflict_with_no_record_is_still_written() -> None:
    """As ``conflict/1``, the ones of a field in one, beside the typed."""
    loose = [
        UntypedConflict(({"value": v, "role": "declared", "source": "x"},))
        for v in ("7", "8")
    ]
    found = _attached((loose[0], _record(_KEPT, _CFG), loose[1]))
    typed, untyped = (found[f"Annotation-conflict-{n}"] for n in (1, 2))
    assert typed["schema"] == cm.CONFLICT_SCHEMA
    assert untyped["schema"] == CONFLICT_SCHEMA_URL
    assert [c["value"] for c in untyped["candidates"]] == ["7", "8"]
    assert len(found) == 2


def test_a_candidate_a_merge_made_names_its_fragment() -> None:
    record = _record(_KEPT, replace(_CFG, fragment="fragments/a.spdx3.json"))
    statement = build_conflict_record_annotation(
        "https://spdx.org/spdxdocs/d#P", record, _CI, "https://spdx.org/spdxdocs/d#c"
    ).statement
    first, second = json.loads(str(statement))["candidate"]
    assert "fragment" not in first
    assert second["fragment"] == "fragments/a.spdx3.json"


@pytest.mark.parametrize(
    ("conflict", "stated", "ruled"),
    [
        (_record(_KEPT, _CFG), True, True),
        (_record(_KEPT, _CFG), False, False),
        (UntypedConflict(()), True, False),
    ],
    ids=["typed", "no-entry", "untyped"],
)
def test_the_main_packages_entry_says_the_rule_of_a_typed_record(
    conflict: FieldConflict, stated: bool, ruled: bool
) -> None:
    """A caller's conflict with no entry of the field makes none."""
    entry = _entry(_claim("setup.py"))
    metadata = ProjectMetadata(name="p", field_conflicts={"version": (conflict,)})
    held = with_conflict_rules({"version": entry} if stated else {}, metadata)
    want = f"{entry} | Rule: source-order" if ruled else entry
    assert held.get("version") == (want if stated else None)


def test_every_string_of_a_record_is_display_escaped() -> None:
    """Each text a project or a fragment gives, wherever the record holds
    it: a control, a bidi mark and a lone surrogate."""
    hostile = "x\x07\u202e\u200b\ud800"
    claim = _claim(hostile, (hostile, "b"), value=hostile)
    assert claim.source is not None
    claim = replace(claim, source=replace(claim.source, container=hostile))
    passed = replace(
        _CFG, claim=claim, fragment=hostile, ref=hostile, value_type=hostile
    )
    text = str(
        build_conflict_record_annotation(
            "https://spdx.org/spdxdocs/d#P", _record(_KEPT, passed), _CI, "https://x#c"
        ).statement
    )
    assert not any(char in text for char in "\x07\u202e\u200b\ud800")
    shown = r"x\u0007\u202e\u200b\ud800"
    (_, found) = json.loads(text)["candidate"]
    assert found.pop("location") == [shown, "b"]
    said = {key for key, value in found.items() if value == shown}
    assert said == {"value", "source", "container", "fragment", "ref", "value_type"}
