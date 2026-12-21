# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the mapping of today's values to the claim model.

The structure of the taxonomy across areas: every legacy value lands on
one asserter, one basis and one method class of the closed vocabularies,
or is reported as unmapped with its reason.

Nothing Pitloom writes reads this module yet.

See also: ``test_legacy_methods.py``, ``test_legacy_labels.py`` and
:mod:`pitloom.core.claim._legacy`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from pitloom.core.claim import _vocab, _vocab_outcome
from pitloom.core.claim._legacy import (
    LEGACY_EVIDENCE,
    LEGACY_MAPPINGS,
    LEGACY_METHODS,
    LEGACY_REASONS,
    LEGACY_ROLES,
    UNMAPPED_LEGACY,
    legacy_counts,
    legacy_lookup,
    legacy_role,
    normalise_legacy_method,
)
from pitloom.core.claim._legacy_methods import AREAS, LANDINGS, LegacyMapping
from pitloom.core.evidence import EVIDENCE_LEVELS, REASON_CODES

# These tests read repository files, which a Windows checkout may hold with
# CRLF line ends (read_text() reads every line end as LF).
pytestmark = pytest.mark.platform

_SRC = Path(__file__).parents[3] / "src" / "pitloom"
_FAMILIES = ("method", "role", "evidence", "reason", "label", "key")
_BY_CLASS = {
    _vocab.DERIVED: (_vocab.MEASURED, _vocab.DECLARED),
    _vocab.MATCHED: (_vocab.DETECTED,),
    _vocab.SYNTHESIZED: (_vocab.INFERRED,),
}
_TOOL_ONLY = (_vocab.MEASURED, _vocab.LOWER_BOUND, _vocab.NOT_MEASURED)


def _pair_problem(row: LegacyMapping) -> str | None:
    """Why the (asserter, basis, class) of *row* breaks the rules of
    basis.md and method.md, or ``None``."""
    asserter, basis, cls = row.asserter, row.basis, row.method_class
    tool = asserter == _vocab.SBOM_TOOL
    problems = [
        (
            tool and basis == _vocab.DECLARED and cls != _vocab.DERIVED,
            "sbom-tool has declared for a derived value only",
        ),
        (tool and cls in (_vocab.READ, _vocab.PARSED), "sbom-tool states nothing"),
        (
            tool and cls in _BY_CLASS and basis not in _BY_CLASS[cls],
            "basis is not one of the class",
        ),
        (not tool and basis in _TOOL_ONLY, "this basis is the tool's only"),
        (
            asserter == _vocab.AI_AGENT and (basis != _vocab.INFERRED or cls),
            "an agent infers and has no method",
        ),
        (
            asserter != _vocab.AI_AGENT and not tool and basis == _vocab.INFERRED,
            "only the tool and an agent infer",
        ),
        (
            asserter in (_vocab.ORIGINATOR, _vocab.SBOM_AUTHOR)
            and basis != _vocab.DECLARED,
            "an originator or the author declares",
        ),
    ]
    return next((text for failed, text in problems if failed), None)


def test_every_row_is_well_formed() -> None:
    """Family, area and landing are in the closed lists; the facets each
    landing needs are set, and the vocabulary values are real."""
    needs = {
        "claim": ("asserter", "basis", "method_class"),
        "asserter-basis": ("asserter", "basis"),
        "basis": ("basis",),
        "rule": ("rule",),
        "stand-in": ("technique",),
        "reason": ("reason",),
        "source-kind": ("source_kind",),
        "keys": ("keys",),
        "change": (),
        "no-source": (),
    }
    assert set(needs) == set(LANDINGS)
    for row in LEGACY_MAPPINGS:
        assert row.family in _FAMILIES
        assert row.area in AREAS
        assert row.lands_on in LANDINGS
        for facet in needs[row.lands_on]:
            assert getattr(row, facet), (row.legacy, facet)
        assert row.asserter is None or row.asserter in _vocab.ASSERTERS
        assert row.basis is None or row.basis in _vocab.BASES
        assert row.method_class is None or row.method_class in _vocab.METHOD_CLASSES
        assert row.source_kind is None or row.source_kind in _vocab.SOURCE_KINDS
        assert row.rule is None or row.rule in _vocab.SELECTION_RULES
        assert row.reason is None or row.reason in _vocab_outcome.REASONS
        assert (
            row.technique is None
            or row.lands_on != "stand-in"
            or (row.technique in _vocab.STAND_IN_TECHNIQUES)
        )


def test_asserter_basis_and_class_obey_the_rules() -> None:
    """R3 to R5 and R7 hold for every row that carries an asserter."""
    problems = {
        (row.family, row.legacy, row.variant): problem
        for row in LEGACY_MAPPINGS
        if (problem := _pair_problem(row))
    }
    assert not problems


def test_a_value_has_one_row_or_distinct_variants() -> None:
    """No row repeats; a value with several rows names each variant."""
    keys = [(r.family, r.legacy, r.variant) for r in LEGACY_MAPPINGS]
    assert len(keys) == len(set(keys))
    by_value: dict[tuple[str, str], list[str | None]] = {}
    for family, legacy, variant in keys:
        by_value.setdefault((family, legacy), []).append(variant)
    for variants in by_value.values():
        assert len(variants) == 1 or None not in variants


def test_a_value_is_not_both_mapped_and_unmapped() -> None:
    """Unmapped values are in a valid area, with a reason, and apart."""
    mapped = {(r.family, r.legacy) for r in LEGACY_MAPPINGS}
    for row in UNMAPPED_LEGACY:
        assert row.area in AREAS
        assert row.reason
        assert (row.family, row.legacy) not in mapped


def test_the_rows_keep_a_fixed_order() -> None:
    """Method rows follow the order of the areas (no set order leaks)."""
    order = [AREAS.index(row.area) for row in LEGACY_METHODS]
    assert order == sorted(order)
    assert all(isinstance(group, tuple) for group in (LEGACY_MAPPINGS, UNMAPPED_LEGACY))


def test_all_text_is_ascii() -> None:
    """The rows write no non-ASCII character."""
    for row in LEGACY_MAPPINGS:
        assert f"{row}".isascii()
    for gone in UNMAPPED_LEGACY:
        assert f"{gone}".isascii()


def test_evidence_levels_and_reason_codes_are_all_mapped() -> None:
    """The levels and codes of the code (imported) are the rows."""
    assert {r.legacy for r in LEGACY_EVIDENCE} == set(EVIDENCE_LEVELS)
    # ``over-cap`` named two limits: each has its own reason now.
    split = {"over-dataset-hash-size", "over-size-number-limit"}
    assert {r.legacy for r in LEGACY_REASONS} == (set(REASON_CODES) - split) | {
        "over-cap"
    }
    variants = {r.variant for r in LEGACY_REASONS if r.legacy == "over-cap"}
    assert variants == {"the dataset hash cap", "a size past 2**53-1"}
    assert [r.reason for r in LEGACY_REASONS if r.legacy == "over-cap"] == [
        "over-dataset-hash-size",
        "over-size-number-limit",
    ]
    assert all(r.reason == r.legacy for r in LEGACY_REASONS if r.legacy != "over-cap")


def test_roles_found_in_the_code_are_mapped() -> None:
    """The five roles; ``"role": "x"`` and ``"Role", "x"`` in the code are
    mapped (a role is a string literal, with no public constant)."""
    text = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted(_SRC.rglob("*.py"))
        if "core/claim" not in p.as_posix()
    )
    written = set(re.findall(r'"role": "(\w+)"|"Role", "(\w+)"', text))
    # ``_KEY_MAP`` maps the key "role" to itself: no role value.
    found = {name for pair in written for name in pair if name} - {"role"}
    mapped = {r.legacy for r in LEGACY_ROLES}
    assert found <= mapped
    assert mapped == {
        "declared",
        "detected",
        "externalReported",
        "inferred",
        "sbomAuthorSupplied",
    }
    assert all(role in text for role in mapped)


@pytest.mark.parametrize(
    ("role", "pairs"),
    [
        ("declared", {("originator", "declared")}),
        (
            "detected",
            {
                ("sbom-tool", "measured"),
                ("sbom-tool", "declared"),
                ("sbom-tool", "detected"),
                ("sbom-tool", "inferred"),
                ("originator", "declared"),
            },
        ),
        (
            "externalReported",
            {("other-party", "declared"), ("other-party", "detected")},
        ),
        ("inferred", {("ai-agent", "inferred")}),
        ("sbomAuthorSupplied", {("sbom-author", "declared")}),
    ],
    ids=["declared", "detected", "external", "inferred", "author"],
)
def test_role_splits(role: str, pairs: set[tuple[str, str]]) -> None:
    """Each role is a pair, one row per reading (renames-and-migration.md)."""
    rows = legacy_lookup("role", role)
    assert {(r.asserter, r.basis) for r in rows} == pairs
    assert len(rows) == len(pairs)


def test_declared_evidence_by_who_states_the_value() -> None:
    """``Evidence: declared`` is the source's own statement (an LFS
    pointer, a GGUF header's array length) or a registry's digest, which
    the registry computed (asserter.md, field table): ``detected``."""
    rows = legacy_lookup("evidence", "declared")
    assert {(r.variant, r.asserter, r.basis) for r in rows} == {
        ("the source's own", "originator", "declared"),
        ("a registry's digest", "other-party", "detected"),
    }


def test_lookup() -> None:
    """A method is looked up without its parenthesised suffix."""
    assert normalise_legacy_method("pdm_dynamic_version(file)") == (
        "pdm_dynamic_version"
    )
    assert normalise_legacy_method("inspect_caller (tool: pitloom.loom)") == (
        "inspect_caller"
    )
    assert normalise_legacy_method("latest-release") == "latest-release"
    assert len(legacy_lookup("method", "pdm_dynamic_version(source)")) == 1
    assert not legacy_lookup("method", "no-such-method")
    assert legacy_lookup("label", "pyproject.toml")[0].source_kind == "manifest"
    assert not legacy_lookup("evidence", "no-such-level")
    read = {r.variant: r.technique for r in legacy_lookup("evidence", "measured_read")}
    assert read == {"a digest": "content-hash", "a size": "byte-count"}


def test_counts_by_area() -> None:
    """The count of each area: values, mapped, unmapped; the totals."""
    counts = legacy_counts()
    assert [c[0] for c in counts] == list(AREAS)
    for _area, values, mapped, unmapped in counts:
        assert values == mapped + unmapped
    by_family = {
        family: {r.legacy for r in LEGACY_MAPPINGS if r.family == family}
        for family in _FAMILIES
    }
    assert [len(by_family[f]) for f in _FAMILIES] == [31, 5, 5, 6, 32, 15]
    total = sum(c[1] for c in counts)
    assert total == sum(len(v) for v in by_family.values()) + len(UNMAPPED_LEGACY)
    assert sum(c[3] for c in counts) == len(UNMAPPED_LEGACY)


@pytest.mark.parametrize(
    ("asserter", "basis", "role"),
    [
        ("originator", "declared", "declared"),
        ("originator", "detected", None),
        ("originator", None, None),
        ("sbom-tool", "detected", "detected"),
        ("sbom-tool", "declared", "detected"),
        ("sbom-tool", None, "detected"),
        ("other-party", "declared", "externalReported"),
        ("other-party", "inferred", "externalReported"),
        ("ai-agent", "inferred", "inferred"),
        ("sbom-author", "declared", "sbomAuthorSupplied"),
        (None, "declared", None),
    ],
)
def test_legacy_role_reads_the_role_rows(
    asserter: _vocab.Asserter | None, basis: _vocab.Basis | None, role: str | None
) -> None:
    """The role whose reading with no variant is the pair (``originator``
    on ``declared`` is not the "read as stated" ``detected``), else the
    one role of every row of the asserter, else none."""
    assert legacy_role(asserter, basis) == role
