# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The row types of the legacy mapping, and the ``Method`` rows of the
file readers (content facts, model readers, project metadata).

Each ``Method`` value Pitloom writes today (31 in all; the rest are in
:mod:`pitloom.core.claim._legacy`) lands on one asserter, one basis and one
method class (and a technique, a source kind or a rule where the design
pages give one), or on another facet of the claim (a rule, a change step, a
stand-in). A value that
fits none is a :class:`LegacyUnmapped` row (in
:mod:`pitloom.core.claim._legacy`), never forced. A value read in two ways
has one row for each way (``variant``).

Its rows are read through :func:`pitloom.core.claim._legacy.legacy_lookup`
by :func:`pitloom.core.legacy_entry.legacy_claim_entry`, the printer of
an area not yet flipped.

See also: :mod:`pitloom.core.claim._legacy` (the whole mapping and its
lookups), :mod:`pitloom.core.claim._legacy_labels` (source labels and
keys), ``working-docs/design/provenance-taxonomy/method.md`` and
``renames-and-migration.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from pitloom.core.claim._techniques import (
    TECHNIQUE_FILE_DIRECTIVE,
    TECHNIQUE_MODULE_ATTRIBUTE,
    TECHNIQUE_POINTER_OID,
    TECHNIQUE_STATED_LENGTH,
)
from pitloom.core.claim._vocab import (
    DECLARED,
    DERIVED,
    DETECTED,
    INFERRED,
    KIND_ARTIFACT_CONTENT,
    KIND_ARTIFACT_NAME,
    KIND_BUILD_BACKEND,
    KIND_CARD,
    KIND_PACKAGE_FILE,
    KIND_POINTER,
    KIND_REGISTRY,
    MATCHED,
    MEASURED,
    ORIGINATOR,
    OTHER_PARTY,
    PARSED,
    READ,
    SBOM_TOOL,
    SYNTHESIZED,
    Asserter,
    Basis,
    MethodClass,
    SourceKind,
)

__all__ = [
    "AREAS",
    "FILE_METHODS",
    "LANDINGS",
    "LegacyMapping",
    "LegacyUnmapped",
    "claim_row",
    "other_row",
]

#: The areas of Pitloom a legacy value belongs to, in the order of the
#: report; ``cross-cutting`` holds the values every area shares (roles,
#: evidence levels, reason codes, keys).
AREAS: Final[tuple[str, ...]] = (
    "content-facts",
    "model-readers",
    "project-metadata",
    "dependencies",
    "hub-git-pypi",
    "fragments",
    "licence",
    "cross-cutting",
)

#: What a legacy value becomes: a whole ``claim`` (asserter, basis and
#: method class), an ``asserter-basis`` pair (a role), a ``basis`` (an
#: evidence level), a ``rule``, a ``change`` step, a ``stand-in``, a
#: ``reason``, a ``source-kind``, a pair of new ``keys``, or ``no-source``.
LANDINGS: Final[tuple[str, ...]] = (
    "claim",
    "asserter-basis",
    "basis",
    "rule",
    "change",
    "stand-in",
    "reason",
    "source-kind",
    "keys",
    "no-source",
)


@dataclass(frozen=True, kw_only=True)
# pylint: disable-next=too-many-instance-attributes
class LegacyMapping:
    """One legacy value (*legacy*, of *family*: ``method``, ``label``,
    ``role``, ``evidence``, ``reason`` or ``key``) in *area*, and where it
    lands (*lands_on*, one of :data:`LANDINGS`).

    A legacy value read in two ways has one row each, told apart by
    *variant*. *pattern* is true for a label family that is a form, not a
    fixed text (a model file name). The facets that do not apply stay
    ``None`` (or empty); *note* says why, in short.
    """

    family: str
    area: str
    legacy: str
    lands_on: str
    variant: str | None = None
    pattern: bool = False
    asserter: Asserter | None = None
    basis: Basis | None = None
    method_class: MethodClass | None = None
    technique: str | None = None
    source_kind: SourceKind | None = None
    rule: str | None = None
    reason: str | None = None
    keys: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True, kw_only=True)
class LegacyUnmapped:
    """A legacy value that fits no value of the closed vocabularies, with
    the *reason*; it is reported, never forced."""

    family: str
    area: str
    legacy: str
    reason: str


# pylint: disable-next=too-many-arguments
def claim_row(
    area: str,
    legacy: str,
    asserter: Asserter,
    basis: Basis,
    method_class: MethodClass,
    *,
    technique: str | None = None,
    kind: SourceKind | None = None,
    variant: str | None = None,
    note: str = "",
) -> LegacyMapping:
    """A ``Method`` value that is a whole claim."""
    return LegacyMapping(
        family="method",
        area=area,
        legacy=legacy,
        lands_on="claim",
        variant=variant,
        asserter=asserter,
        basis=basis,
        method_class=method_class,
        technique=technique,
        source_kind=kind,
        note=note,
    )


def other_row(
    area: str,
    legacy: str,
    lands_on: str,
    *,
    technique: str | None = None,
    rule: str | None = None,
    note: str = "",
) -> LegacyMapping:
    """A ``Method`` value that is another facet (a rule, a change, a
    stand-in)."""
    return LegacyMapping(
        family="method",
        area=area,
        legacy=legacy,
        lands_on=lands_on,
        technique=technique,
        rule=rule,
        note=note,
    )


_CF = "content-facts"
_MR = "model-readers"
_PM = "project-metadata"

#: The ``Method`` values of the file readers (content facts, model readers,
#: project metadata), each by the tables of method.md ("Techniques", "Old
#: values that need no technique") and asserter.md.
FILE_METHODS: Final[tuple[LegacyMapping, ...]] = (
    claim_row(
        _CF,
        "magika_content_detection",
        SBOM_TOOL,
        DETECTED,
        MATCHED,
        technique="content-type",
        kind=KIND_ARTIFACT_CONTENT,
    ),
    claim_row(
        _CF,
        "extension_guess",
        SBOM_TOOL,
        INFERRED,
        SYNTHESIZED,
        technique="file-extension",
        kind=KIND_ARTIFACT_NAME,
    ),
    claim_row(
        _CF,
        "lfs_pointer",
        ORIGINATOR,
        DECLARED,
        READ,
        technique=TECHNIQUE_POINTER_OID,
        kind=KIND_POINTER,
        note="Location: oid; the file's content was not read",
    ),
    claim_row(
        _MR,
        "file_name_stem",
        SBOM_TOOL,
        INFERRED,
        SYNTHESIZED,
        technique="file-name-stem",
        kind=KIND_ARTIFACT_NAME,
    ),
    claim_row(
        _MR,
        "tensor_element_sum",
        SBOM_TOOL,
        DECLARED,
        DERIVED,
        technique="tensor-element-sum",
        kind=KIND_ARTIFACT_CONTENT,
        variant="file route",
    ),
    claim_row(
        _MR,
        "tensor_element_sum",
        OTHER_PARTY,
        DETECTED,
        READ,
        kind=KIND_REGISTRY,
        variant="Hub route",
        note="the Hub states the total; it computed it",
    ),
    claim_row(
        _MR,
        "array_length",
        SBOM_TOOL,
        MEASURED,
        DERIVED,
        technique="element-count",
        kind=KIND_ARTIFACT_CONTENT,
        variant="whole array",
    ),
    claim_row(
        _MR,
        "array_length",
        SBOM_TOOL,
        DECLARED,
        DERIVED,
        technique="element-count",
        kind=KIND_ARTIFACT_CONTENT,
        variant="whole array, passed as one block",
        note="elements of a fixed size: the count the array's head states",
    ),
    claim_row(
        _MR,
        "array_length",
        ORIGINATOR,
        DECLARED,
        READ,
        technique=TECHNIQUE_STATED_LENGTH,
        kind=KIND_ARTIFACT_CONTENT,
        variant="header budget",
        note="the read stopped inside the array: the length the header "
        "states (written with Evidence: declared)",
    ),
    claim_row(
        _MR,
        "member_count",
        SBOM_TOOL,
        MEASURED,
        DERIVED,
        technique="element-count",
        kind=KIND_ARTIFACT_CONTENT,
    ),
    claim_row(
        _MR,
        "one_weight_per_feature",
        SBOM_TOOL,
        DECLARED,
        DERIVED,
        technique="element-count",
        kind=KIND_ARTIFACT_CONTENT,
    ),
    claim_row(
        _MR,
        "semver_bit_packed",
        SBOM_TOOL,
        DECLARED,
        DERIVED,
        technique="packed-version",
        kind=KIND_ARTIFACT_CONTENT,
    ),
    claim_row(
        _MR,
        "crfsuite_model_type",
        SBOM_TOOL,
        DECLARED,
        DERIVED,
        technique="code-lookup",
        kind=KIND_ARTIFACT_CONTENT,
    ),
    claim_row(
        _MR,
        "generated_from_labels",
        SBOM_TOOL,
        INFERRED,
        SYNTHESIZED,
        technique="label-summary",
        kind=KIND_ARTIFACT_CONTENT,
    ),
    claim_row(
        _MR,
        "derived_from_format",
        SBOM_TOOL,
        INFERRED,
        SYNTHESIZED,
        technique="format-implied",
        kind=KIND_ARTIFACT_CONTENT,
    ),
    claim_row(
        _MR,
        "comma_list",
        ORIGINATOR,
        DECLARED,
        PARSED,
        technique="list-split",
        kind=KIND_ARTIFACT_CONTENT,
        note="a split by a rule that can be wrong stays parsed (C4)",
    ),
    claim_row(_MR, "yaml_frontmatter", ORIGINATOR, DECLARED, READ, kind=KIND_CARD),
    claim_row(
        _PM,
        "file_directive",
        ORIGINATOR,
        DECLARED,
        READ,
        technique=TECHNIQUE_FILE_DIRECTIVE,
        kind=KIND_PACKAGE_FILE,
    ),
    claim_row(
        _PM,
        "attr_directive",
        ORIGINATOR,
        DECLARED,
        PARSED,
        technique=TECHNIQUE_MODULE_ATTRIBUTE,
        kind=KIND_PACKAGE_FILE,
    ),
    claim_row(
        _PM,
        "dynamic_extraction",
        ORIGINATOR,
        DECLARED,
        PARSED,
        technique=TECHNIQUE_MODULE_ATTRIBUTE,
        kind=KIND_PACKAGE_FILE,
    ),
    claim_row(
        _PM,
        "pdm_dynamic_version",
        ORIGINATOR,
        DECLARED,
        READ,
        kind=KIND_BUILD_BACKEND,
        note="the written tag ends with the PDM source in parentheses: "
        "it goes in Location; Tool names the backend",
    ),
    claim_row(
        _PM,
        "flit_dynamic_metadata",
        ORIGINATOR,
        DECLARED,
        READ,
        kind=KIND_BUILD_BACKEND,
        note="Tool names the backend",
    ),
)
