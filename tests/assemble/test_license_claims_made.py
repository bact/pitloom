# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How the claims of a package's licences are made of those of the readers:
which one stands, which are in its ``agrees``, and what changed a value.

See also: test_license_package_claims.py (the claims in an SBOM).
"""

from __future__ import annotations

from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.__about__ import __version__
from pitloom.assemble.spdx3._license_package_claims import (
    package_licence_entry,
    with_licence_claims,
)
from pitloom.assemble.spdx3.deps_license import (
    WeakLicense,
    apply_dependency_license,
    emit_weak_license,
)
from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry, LegacyEntry
from pitloom.core.field_conflict import UntypedConflict
from pitloom.extract._dependency_licences import DependencyLicence
from pitloom.extract._license_root import RootLicence, RootLicences
from pitloom.extract._license_root_list import noted
from tests._license_graph import graph_of, new_document

from ._licence_claims_shared import MATCHED, TOOL, claim_of, entry_of, licence

pytestmark = pytest.mark.usefixtures("licenseid_db_path")


def test_the_statement_stands_before_a_match_and_two_keys_are_one_source() -> None:
    matched = licence("MIT", claim_of("LICENSE", **MATCHED))
    stated = licence("MIT", claim_of("pyproject.toml", "project.license"))
    listed = licence("MIT", claim_of("pyproject.toml", "project.classifiers"))
    (claim,) = entry_of(matched, stated, listed)
    assert claim.source is not None and claim.source.location == "project.license"
    assert [one.source for one in claim.agrees] == ["LICENSE"]


def test_two_keys_of_one_agreeing_file_are_one_source() -> None:
    """The first stands for it, whatever the second says of how it was read."""
    agreeing = [
        licence("MIT", claim_of("setup.cfg", "metadata.license", **MATCHED)),
        licence("MIT", claim_of("setup.cfg", "metadata.classifiers")),
    ]
    (claim,) = entry_of(licence("MIT", claim_of("p")), *agreeing)
    assert [(one.source, one.method) for one in claim.agrees] == [
        ("setup.cfg", cm.MATCHED)
    ]


def test_claims_with_no_value_agree_with_none() -> None:
    unread: dict[str, Any] = {"asserter": cm.SBOM_TOOL, "basis": cm.NOT_MEASURED}
    unread["reason"] = "tool-missing"
    claims = entry_of(
        licence("MIT", claim_of("a", **unread)), licence("ISC", claim_of("b", **unread))
    )
    assert [(c.source and c.source.label, c.agrees) for c in claims] == [
        ("a", ()),
        ("b", ()),
    ]


def test_a_conflict_with_no_typed_record_names_no_rule() -> None:
    """One with no typed record; the claim beside both values is listed once."""
    beside = claim_of("c", value="BSD License")
    given = tuple(
        RootLicence(value, LegacyEntry.of("Source: x", claim_of(name), (beside,)))
        for value, name in (("MIT", "a"), ("ISC", "b"))
    )
    entry = package_licence_entry(RootLicences(given), [UntypedConflict(())])
    assert entry is not None
    said = [(c.source and c.source.label, c.rule) for c in entry.claims]
    assert said == [("a", None), ("b", None), ("c", None)]


def test_the_rule_of_a_match_is_said_by_the_claim_that_stands() -> None:
    matched = claim_of("setup.py", rule=cm.RULE_SOURCE_ORDER, **MATCHED)
    (claim,) = entry_of(licence("MIT", matched), licence("MIT", claim_of("c.cff")))
    assert claim.source is not None and claim.source.label == "c.cff"
    assert claim.rule == cm.RULE_SOURCE_ORDER


def test_a_statement_read_by_a_parser_stands_before_a_later_file() -> None:
    """``setup.py`` is parsed: its claim has a method, and is no match."""
    parsed = {"method": cm.PARSED, "technique": "call-keyword"}
    script = licence("MIT", claim_of("setup.py", "license", **parsed))
    cited = licence("MIT", claim_of("CITATION.cff", "license"))
    (claim,) = entry_of(script, cited)
    assert claim.source is not None and claim.source.label == "setup.py"
    assert [one.source for one in claim.agrees] == ["CITATION.cff"]


def test_a_claim_with_no_source_is_listed_by_no_other() -> None:
    concluded = cm.Claim(
        field="license",
        asserter=cm.SBOM_TOOL,
        method=cm.SYNTHESIZED,
        basis=cm.INFERRED,
        rule=cm.CONCLUSION_SOLE_STATEMENT,
    )
    (claim,) = entry_of(licence("MIT", claim_of("p")), licence("MIT", concluded))
    assert claim.source is not None and claim.source.label == "p"
    assert claim.agrees == ()


def test_two_matched_files_keep_the_first_and_the_source_it_lists() -> None:
    other = cm.Agreeing(
        source="NOTICE",
        kind=cm.KIND_PACKAGE_FILE,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
    first = licence("MIT", claim_of("LICENSE", agrees=(other,), **MATCHED))
    second = licence("MIT", claim_of("COPYING", **MATCHED))
    (claim,) = entry_of(first, second)
    assert claim.source is not None and claim.source.label == "LICENSE"
    assert [one.source for one in claim.agrees] == ["NOTICE", "COPYING"]


_LEFT_OUT = "classifiers left out: BSD License"
_PITLOOM = f"pitloom {__version__}"


@pytest.mark.parametrize(
    ("written", "value", "change"),
    [
        ("UNKNOWN", "NOASSERTION", (("respelled",), "UNKNOWN", _PITLOOM)),
        (" UNKNOWN ", "NOASSERTION", (("respelled",), "UNKNOWN", _PITLOOM)),
        ("noassertion", "NOASSERTION", (("form",), None, None)),
        ("None", "NONE", (("form",), None, None)),
        ("NONE", "NONE", None),
        ("mit", "MIT", (("form",), None, None)),
        (" MIT", "MIT", None),
        ("MIT\u200b", "MIT", (("respelled",), "MIT\u200b", TOOL)),
    ],
    ids=["unknown", "spaced", "low", "none", "same", "case", "led", "invisible"],
)
def test_how_a_value_was_changed(
    written: str, value: str, change: tuple[Any, ...] | None
) -> None:
    """Case and blank space are the format's own; a word for "not known" is
    re-spelt by Pitloom, and a character that shows nothing is dropped by
    LicenseID."""
    (claim,) = entry_of(licence(written, claim_of("PKG-INFO")))
    found = claim.change
    assert (claim.value, claim.tool) == (value, None)
    assert (found and (found.kinds, found.written, found.tool)) == change


def test_the_deprecated_ids_are_in_the_order_of_the_value_recorded() -> None:
    """LicenseID sorts the operands: the ids are those of the value, not of
    the text."""
    (claim,) = entry_of(licence("GPL-3.0 OR GPL-2.0", claim_of("p")))
    assert claim.value == "GPL-2.0 OR GPL-3.0"
    assert claim.superseded == (
        "GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later); "
        "GPL-3.0 (GPL-3.0-only or GPL-3.0-or-later)"
    )


def test_a_source_or_claim_is_listed_once() -> None:
    """A source the claim that stands lists already, and a family stated
    beside two licences."""
    listed = cm.Agreeing(
        source="COPYING",
        kind=cm.KIND_MANIFEST,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        **MATCHED,
    )
    family = claim_of("setup.py", value="BSD License")
    first = LegacyEntry.of("Source: p", claim_of("p", agrees=(listed,)), (family,))
    second = LegacyEntry.of("Source: q", claim_of("q"), (family,))
    claims = entry_of(
        RootLicence("BSD-3-Clause", first),
        licence("BSD-3-Clause", claim_of("COPYING", **MATCHED)),
        RootLicence("BSD-2-Clause", second),
    )
    assert [c.value for c in claims] == ["BSD-3-Clause", "BSD-2-Clause", "BSD License"]
    assert claims[0].agrees == (listed,)


@pytest.mark.parametrize(
    ("other", "is_one"),
    [
        (claim_of("a", "project.classifiers"), True),
        (claim_of("a", "tool.poetry.license"), False),
        (claim_of("a", "project.license", container="b.whl"), False),
    ],
    ids=["key", "poetry", "container"],
)
def test_two_statements_of_one_name_are_one_source_only_in_one_place(
    other: cm.Claim, is_one: bool
) -> None:
    """``[tool.poetry]`` is a second statement of one file, and a file of an
    archive is not the project's of that name."""
    first = licence("MIT", claim_of("a", "project.license"))
    (claim,) = entry_of(first, licence("MIT", other))
    assert [one.source for one in claim.agrees] == ([] if is_one else ["a"])


@pytest.mark.parametrize("held", [True, False], ids=["entries", "no-entries"])
@pytest.mark.parametrize("value", ["UNKNOWN", "Apache2"])
def test_what_changed_a_value_is_only_in_the_entry_of_each_package(
    value: str, held: bool
) -> None:
    """Two packages share one element, or a placeholder's individual, and its
    relationships say nothing of either, also with no entry to hold it."""
    exporter, creation, uuid = new_document("two")
    doc = (creation, "two", uuid)
    entries: list[dict[str, str] | None] = [{}, {}] if held else [None, None]
    for number, own in enumerate(entries):
        package = spdx3.software_Package(
            spdxId=f"https://x/1#Package-{number}", name="p", creationInfo=creation
        )
        exporter.add_package(package)
        weak = WeakLicense()
        read = DependencyLicence(value, "Source: PKG-INFO | Field: License")
        if not apply_dependency_license(
            read, (), package, doc, exporter, weak=weak, entries=own
        ):
            emit_weak_license(weak, package, doc, exporter, own)
    graph = graph_of(exporter)
    kinds = [e["type"] for e in graph]
    assert kinds.count("simplelicensing_LicenseExpression") == (value == "Apache2")
    assert kinds.count("Relationship") == (4 if value == "Apache2" else 2)
    assert "Annotation" not in kinds
    assert not [e for e in graph if e["type"] != "CreationInfo" and "comment" in e]
    assert [own if own is None else list(own) for own in entries] == (
        [["license"]] * 2 if held else [None, None]
    )


def test_the_tool_of_the_change_is_the_claims() -> None:
    """A claim holds one ``Tool``: LicenseID's, which read the value, before
    that of the build backend that handed it on."""
    (kept,) = entry_of(licence("MIT", claim_of("p", tool="hatchling 1.0")))
    (read,) = entry_of(licence("Apache2", claim_of("p", tool="hatchling 1.0")))
    assert (kept.tool, kept.change) == ("hatchling 1.0", None)
    assert (read.value, read.tool) == ("Apache-2.0", None)
    assert read.change is not None and read.change.tool == TOOL


def test_only_the_entries_of_a_licence_go_with_it() -> None:
    held = {"license": "Source: a", "license_concluded": "Source: b", "name": "x"}
    blank = RootLicences((licence(" ", claim_of("p")),))
    assert with_licence_claims(held, blank) == {"name": "x"}


def test_a_note_keeps_the_claims_beside() -> None:
    """The classifiers left out for a licence whose family another file
    states."""
    family = claim_of("setup.py", value="BSD License")
    entry = LegacyEntry.of("Source: p", claim_of("p"), (family,))
    claims = entry_of(noted(RootLicence("BSD-3-Clause", entry), ["MIT License"]))
    assert [c.note for c in claims] == ["classifiers left out: MIT License", None]
    assert claims[1] == family


@pytest.mark.parametrize(
    ("entry", "note"),
    [
        (ClaimEntry.of((claim_of("p", note="n"),)), f"n, {_LEFT_OUT}"),
        (cm.claim_text(claim_of("p")), _LEFT_OUT),
        ("Source: wiki", "Source: wiki"),
    ],
    ids=["entry", "claim-text", "words"],
)
def test_a_note_leaves_what_a_caller_gave(entry: str, note: str) -> None:
    (claim,) = entry_of(noted(RootLicence("MIT", entry), ["BSD License"]))
    assert claim.note == note
