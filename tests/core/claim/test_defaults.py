# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the defaults of the claim model: asserter by source kind and
method class (R6), basis by asserter and method class (R5), the missing
method (R7) and the licence slot (R14).

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._defaults`, ``test_check.py``.
"""

from __future__ import annotations

import pytest

from pitloom.core.claim import _vocab as v
from pitloom.core.claim._check import ALLOWED_PAIRS, is_kebab_case
from pitloom.core.claim._defaults import (
    CALLER_ARGUMENTS,
    FIELD_DEFAULTS,
    FIELD_DEFAULTS_BY_KEY,
    LOCK_ARTEFACT_ENTRIES,
    default_asserter,
    default_basis,
    effective_method,
    licence_slots,
)

_ORIGINATOR_KINDS = (
    v.KIND_MANIFEST,
    v.KIND_BUILD_BACKEND,
    v.KIND_CORE_METADATA,
    v.KIND_LOCK_FILE,
    v.KIND_PIN_FILE,
    v.KIND_PACKAGE_FILE,
    v.KIND_ARTIFACT_CONTENT,
    v.KIND_ARTIFACT_NAME,
    v.KIND_POINTER,
    v.KIND_CARD,
    v.KIND_REPOSITORY,
    v.KIND_COMPANION_FILE,
)


@pytest.mark.parametrize("method", [None, v.READ, v.PARSED], ids=["none", "r", "p"])
@pytest.mark.parametrize(
    ("kinds", "expected"),
    [
        (_ORIGINATOR_KINDS, v.ORIGINATOR),
        ((v.KIND_LINKED_DOCUMENT,), v.OTHER_PARTY),
        ((v.KIND_CONFIG, v.KIND_SESSION), v.SBOM_AUTHOR),
        ((v.KIND_FRAGMENT,), None),
    ],
    ids=["originator", "linked", "author", "fragment"],
)
def test_read_column(
    kinds: tuple[v.SourceKind, ...],
    expected: v.Asserter | None,
    method: v.MethodClass | None,
) -> None:
    """R6: the `read`, `parsed` column; a missing method reads as `read`."""
    assert [default_asserter(kind, method) for kind in kinds] == [expected] * len(kinds)


@pytest.mark.parametrize("method", [v.MATCHED, v.DERIVED, v.SYNTHESIZED])
def test_tool_column(method: v.MethodClass) -> None:
    """R6: every kind but a fragment gives `sbom-tool` for Pitloom's own
    methods; a fragment has no default; no source at all is `sbom-tool`."""
    kinds = [kind for kind in v.SOURCE_KINDS if kind != v.KIND_FRAGMENT]
    assert {default_asserter(kind, method) for kind in kinds} == {v.SBOM_TOOL}
    assert default_asserter(v.KIND_FRAGMENT, method) is None
    assert default_asserter(None, method) == v.SBOM_TOOL


def test_every_kind_has_a_read_default_route() -> None:
    """Each source kind is handled for `read`: no kind falls through."""
    handled = {*_ORIGINATOR_KINDS, v.KIND_LINKED_DOCUMENT, v.KIND_CONFIG}
    handled |= {v.KIND_SESSION, v.KIND_FRAGMENT, v.KIND_CALLER}
    handled |= {v.KIND_REGISTRY, v.KIND_ENVIRONMENT}
    assert handled == set(v.SOURCE_KINDS)


@pytest.mark.parametrize(
    ("kind", "method", "own", "expected"),
    [
        (v.KIND_PACKAGE_FILE, v.MATCHED, True, v.ORIGINATOR),
        (v.KIND_REPOSITORY, v.MATCHED, True, v.ORIGINATOR),
        (v.KIND_COMPANION_FILE, v.MATCHED, True, v.ORIGINATOR),
        (v.KIND_PACKAGE_FILE, v.DERIVED, True, v.SBOM_TOOL),
        (v.KIND_PACKAGE_FILE, v.MATCHED, False, v.SBOM_TOOL),
        (v.KIND_LINKED_DOCUMENT, v.MATCHED, True, v.SBOM_TOOL),
    ],
    ids=["own", "repo", "companion", "not-matched", "not-own", "linked"],
)
def test_own_licence_text(
    kind: v.SourceKind, method: v.MethodClass, own: bool, expected: v.Asserter
) -> None:
    """R5, R6: a matched licence text of the element's own stays the
    originator's, except from a linked document; each condition alone."""
    assert default_asserter(kind, method, own_licence_text=own) == expected


@pytest.mark.parametrize(
    ("kind", "entry", "expected"),
    [
        (v.KIND_REGISTRY, "pypi-info", v.ORIGINATOR),
        (v.KIND_REGISTRY, "pypi-file-digests", v.OTHER_PARTY),
        (v.KIND_REGISTRY, "hub-sha", v.ORIGINATOR),
        (v.KIND_ENVIRONMENT, "installed-metadata", v.ORIGINATOR),
        (v.KIND_ENVIRONMENT, "installed-versions", v.SBOM_TOOL),
        (v.KIND_REGISTRY, "installed-metadata", None),
        (v.KIND_REGISTRY, "no-such-field", None),
        (v.KIND_ENVIRONMENT, None, None),
    ],
    ids=[
        "info",
        "digest",
        "sha",
        "meta",
        "versions",
        "kind-mismatch",
        "unknown",
        "none",
    ],
)
def test_field_table(
    kind: v.SourceKind, entry: str | None, expected: v.Asserter | None
) -> None:
    """R6: a registry or environment field gives the asserter of its row; a
    field not listed, or listed for the other kind, is not read."""
    assert default_asserter(kind, v.READ, entry=entry) == expected


@pytest.mark.parametrize(
    ("kind", "entry", "expected"),
    [
        (v.KIND_LOCK_FILE, "hash", v.OTHER_PARTY),
        (v.KIND_PIN_FILE, "url", v.OTHER_PARTY),
        (v.KIND_LOCK_FILE, "version", v.ORIGINATOR),
        (v.KIND_MANIFEST, "hash", v.ORIGINATOR),
        (v.KIND_CALLER, "license_concluded", v.SBOM_AUTHOR),
        (v.KIND_CALLER, "license_name", v.SBOM_AUTHOR),
        (v.KIND_CALLER, "description", v.ORIGINATOR),
        (v.KIND_CALLER, None, v.ORIGINATOR),
    ],
    ids=["lock", "pin", "lock-dep", "manifest", "concl", "name", "other", "none"],
)
def test_lock_and_caller_entries(
    kind: v.SourceKind, entry: str | None, expected: v.Asserter | None
) -> None:
    """R6: a lock or pin file's artefact entry is another party's; a caller's
    argument fixes the asserter."""
    assert default_asserter(kind, v.PARSED, entry=entry) == expected


def test_field_table_shape() -> None:
    """Unique kebab-case keys, registry and environment kinds only, every
    row an allowed pair, and the data sets the page gives."""
    keys = [row.key for row in FIELD_DEFAULTS]
    assert len(set(keys)) == len(keys) == len(FIELD_DEFAULTS_BY_KEY) == 12
    assert all(is_kebab_case(key) for key in keys)
    assert {row.kind for row in FIELD_DEFAULTS} == {
        v.KIND_REGISTRY,
        v.KIND_ENVIRONMENT,
    }
    assert all(row.basis in ALLOWED_PAIRS[row.asserter] for row in FIELD_DEFAULTS)
    assert LOCK_ARTEFACT_ENTRIES == {"hash", "size", "url"}
    assert set(CALLER_ARGUMENTS.values()) == {v.SBOM_AUTHOR, v.ORIGINATOR}


@pytest.mark.parametrize(
    ("asserter", "method", "expected"),
    [
        (v.ORIGINATOR, None, v.DECLARED),
        (v.ORIGINATOR, v.MATCHED, v.DECLARED),
        (v.SBOM_AUTHOR, None, v.DECLARED),
        (v.AI_AGENT, None, v.INFERRED),
        (v.OTHER_PARTY, v.READ, v.DECLARED),
        (v.SBOM_TOOL, v.DERIVED, v.MEASURED),
        (v.SBOM_TOOL, v.MATCHED, v.DETECTED),
        (v.SBOM_TOOL, v.SYNTHESIZED, v.INFERRED),
        (v.SBOM_TOOL, v.READ, None),
        (v.SBOM_TOOL, v.PARSED, None),
        (v.SBOM_TOOL, None, None),
        (None, v.READ, None),
    ],
    ids=[
        "orig",
        "orig-matched",
        "author",
        "agent",
        "other",
        "derived",
        "matched",
        "synth",
        "tool-read",
        "tool-parsed",
        "tool-none",
        "no-asserter",
    ],
)
def test_default_basis(
    asserter: v.Asserter | None, method: v.MethodClass | None, expected: v.Basis | None
) -> None:
    """R5: the default basis by asserter, and by method class for
    `sbom-tool`."""
    assert default_basis(asserter, method) == expected


@pytest.mark.parametrize(
    ("asserter", "method", "entry", "expected"),
    [
        (v.OTHER_PARTY, None, "pypi-file-digests", v.DETECTED),
        (v.OTHER_PARTY, None, "hub-owner", v.DECLARED),
        (v.SBOM_TOOL, None, "installed-versions", v.MEASURED),
        (v.ORIGINATOR, None, "pypi-file-digests", v.DECLARED),
        (v.OTHER_PARTY, None, "no-such-field", v.DECLARED),
    ],
    ids=["digest", "owner", "versions", "other-asserter", "unknown"],
)
def test_default_basis_by_field(
    asserter: v.Asserter | None,
    method: v.MethodClass | None,
    entry: str,
    expected: v.Basis | None,
) -> None:
    """R5: a field-table row gives its own basis to its own asserter only."""
    assert default_basis(asserter, method, entry=entry) == expected


@pytest.mark.parametrize(
    ("asserter", "method", "expected"),
    [
        (v.ORIGINATOR, None, v.READ),
        (v.OTHER_PARTY, None, v.READ),
        (v.SBOM_TOOL, None, v.READ),
        (v.SBOM_AUTHOR, None, None),
        (v.AI_AGENT, None, None),
        (None, None, None),
        (v.AI_AGENT, v.PARSED, v.PARSED),
    ],
    ids=["orig", "other", "tool", "author", "agent", "none", "written"],
)
def test_effective_method(
    asserter: v.Asserter | None,
    method: v.MethodClass | None,
    expected: v.MethodClass | None,
) -> None:
    """R7: a missing method is `read` for a party Pitloom read, none for
    the SBOM author and an AI agent; a written one is kept."""
    assert effective_method(asserter, method) == expected


@pytest.mark.parametrize(
    ("asserter", "kind", "expected"),
    [
        (v.ORIGINATOR, v.KIND_MANIFEST, (v.LICENSE_DECLARED_SLOT,)),
        (v.ORIGINATOR, v.KIND_LINKED_DOCUMENT, (v.LICENSE_DECLARED_SLOT,)),
        (v.SBOM_TOOL, v.KIND_PACKAGE_FILE, (v.LICENSE_CONCLUDED_SLOT,)),
        (v.SBOM_TOOL, None, (v.LICENSE_CONCLUDED_SLOT,)),
        (v.SBOM_TOOL, v.KIND_LINKED_DOCUMENT, ()),
        (v.SBOM_AUTHOR, v.KIND_LINKED_DOCUMENT, (v.LICENSE_CONCLUDED_SLOT,)),
        (
            v.SBOM_AUTHOR,
            v.KIND_CALLER,
            (v.LICENSE_DECLARED_SLOT, v.LICENSE_CONCLUDED_SLOT),
        ),
        (v.SBOM_AUTHOR, None, (v.LICENSE_CONCLUDED_SLOT,)),
        (v.SBOM_TOOL, v.KIND_CALLER, (v.LICENSE_CONCLUDED_SLOT,)),
        (v.OTHER_PARTY, v.KIND_REGISTRY, ()),
        (v.AI_AGENT, v.KIND_CARD, ()),
        (None, v.KIND_MANIFEST, ()),
    ],
    ids=["orig", "orig-linked", "tool", "tool-none", "tool-linked", "author"]
    + ["caller", "author-none", "tool-caller", "other", "agent", "none"],
)
def test_licence_slots(
    asserter: v.Asserter | None, kind: v.SourceKind | None, expected: tuple[str, ...]
) -> None:
    """R14: the licence relationship by asserter; an `sbom-tool` match on a
    linked document makes none (each condition alone),
    and a library caller may state either licence."""
    assert licence_slots(asserter, kind) == expected


#: The "Fixed by the element's state" column of asserter.md's field table,
#: by row key: "yes" and "it is the commit" are True, "no" False, "not
#: stated by the Hub's library" None; the PyPI row whose column splits
#: gives ``upload_time`` yes and the rest no.
_PAGE_FIXED: dict[str, bool | None] = {
    "pypi-info": True,
    "pypi-file-digests": True,
    "pypi-upload-time": True,
    "pypi-release-state": False,
    "hub-card-data": True,
    "hub-sha": True,
    "hub-tags": False,
    "hub-totals": None,
    "hub-owner": False,
    "hub-times": False,
    "installed-metadata": False,
    "installed-versions": False,
}


def test_field_table_fixed_column_follows_the_page() -> None:
    assert {row.key: row.fixed for row in FIELD_DEFAULTS} == _PAGE_FIXED


def test_no_source_read_is_sbom_tool() -> None:
    """A claim with no source is ``sbom-tool`` by ``read`` too."""
    assert default_asserter(None, v.READ) == v.SBOM_TOOL
