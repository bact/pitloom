# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every value Pitloom writes today, mapped to the claim model.

Four families of today's output land here (the label and key tables are
in :mod:`pitloom.core.claim._legacy_labels`, the ``Method`` rows of the
file readers in :mod:`pitloom.core.claim._legacy_methods`):

- ``Method`` values (31): a class (``read``, ``parsed``, ``matched``,
  ``derived``, ``synthesized``), a technique, an asserter, a basis and a
  source kind; or a rule, a change step or a stand-in;
- ``Role`` values (5): an asserter and one basis each (a role that held
  two kinds of reading is split into one row for each);
- ``Evidence`` levels (5) and reason codes (6);
- source labels and segment keys.

One legacy value lands on one asserter, one basis and one method class
from the closed vocabularies of :mod:`pitloom.core.claim._vocab`; one
that fits none is in :data:`UNMAPPED_LEGACY` with the reason, never
forced. :func:`legacy_counts` gives the count of each area.

:func:`pitloom.core.legacy_entry.legacy_claim_entry`, the printer of an
area not yet flipped, looks up the ``Method`` and ``Evidence`` rows
(:func:`legacy_lookup`) to check each claim it prints against the old
word, and :func:`pitloom.core.field_conflict.candidate_role` reads the
``Role`` rows (:func:`legacy_role`) for the ``role`` of a ``conflict/1``
candidate. The content facts are written in the claim form, with no row
check.

See also: :mod:`pitloom.core.claim._legacy_methods` (row types),
:mod:`pitloom.core.claim._legacy_labels` (labels and keys) and
``working-docs/design/provenance-taxonomy/renames-and-migration.md``.
"""

from __future__ import annotations

from typing import Final

from pitloom.core.claim._legacy_labels import (
    LEGACY_KEYS,
    LEGACY_LABELS,
    UNMAPPED_LABELS,
)
from pitloom.core.claim._legacy_methods import (
    AREAS,
    FILE_METHODS,
    LegacyMapping,
    LegacyUnmapped,
    claim_row,
    other_row,
)
from pitloom.core.claim._vocab import (
    AI_AGENT,
    DECLARED,
    DERIVED,
    DETECTED,
    INFERRED,
    KIND_ARTIFACT_CONTENT,
    KIND_BUILD_BACKEND,
    KIND_CALLER,
    KIND_CARD,
    KIND_LOCK_FILE,
    KIND_MANIFEST,
    KIND_PACKAGE_FILE,
    KIND_PIN_FILE,
    KIND_REGISTRY,
    LOWER_BOUND,
    MATCHED,
    MEASURED,
    NOT_MEASURED,
    ORIGINATOR,
    OTHER_PARTY,
    PARSED,
    READ,
    RULE_LATEST,
    RULE_RUNNING_ENVIRONMENT,
    SBOM_AUTHOR,
    SBOM_TOOL,
    STAND_IN_ROOT,
    TECHNIQUE_LICENSE_TEXT,
    Asserter,
    Basis,
    MethodClass,
)
from pitloom.core.claim._vocab_outcome import (
    REASON_DIR_UNLISTABLE,
    REASON_DOWNLOAD_NETWORK_FAILED,
    REASON_DOWNLOAD_TIMEOUT,
    REASON_FILE_UNREADABLE,
    REASON_LFS_POINTER,
    REASON_OVER_DATASET_HASH_SIZE,
    REASON_OVER_SIZE_NUMBER_LIMIT,
)

__all__ = [
    "LEGACY_EVIDENCE",
    "LEGACY_MAPPINGS",
    "LEGACY_METHODS",
    "LEGACY_REASONS",
    "LEGACY_ROLES",
    "LegacyMapping",
    "UNMAPPED_LEGACY",
    "legacy_counts",
    "legacy_lookup",
    "legacy_role",
    "normalise_legacy_method",
]

_DP = "dependencies"
_HG = "hub-git-pypi"
_LI = "licence"

_SOURCE_METHODS: Final[tuple[LegacyMapping, ...]] = (
    claim_row(
        _DP,
        "resolved_lockfile",
        ORIGINATOR,
        DECLARED,
        READ,
        kind=KIND_LOCK_FILE,
        note="the project's own statement of the version it uses",
    ),
    claim_row(
        _DP, "pinned_requirements", ORIGINATOR, DECLARED, READ, kind=KIND_PIN_FILE
    ),
    claim_row(
        _DP,
        "parsed_author_list",
        ORIGINATOR,
        DECLARED,
        PARSED,
        technique="list-split",
        note="source kind follows the reader",
    ),
    other_row(
        _DP,
        "synthetic",
        "stand-in",
        technique=STAND_IN_ROOT,
        note="written as 'synthetic environment root': no claim, no basis",
    ),
    other_row(
        _HG,
        "latest-release",
        "rule",
        rule=RULE_LATEST,
        note="a selection fact that sat in Method",
    ),
    other_row(
        _HG,
        "running-environment",
        "rule",
        rule=RULE_RUNNING_ENVIRONMENT,
        note="a selection fact that sat in Method",
    ),
    claim_row(
        _HG,
        "repository_owner",
        OTHER_PARTY,
        DECLARED,
        READ,
        kind=KIND_REGISTRY,
        note="Location: repository owner",
    ),
    claim_row(
        _HG,
        "hub_dataset_id",
        ORIGINATOR,
        DECLARED,
        PARSED,
        technique="url-path",
        kind=KIND_CARD,
        variant="name",
    ),
    claim_row(
        _HG,
        "hub_dataset_id",
        ORIGINATOR,
        DECLARED,
        READ,
        kind=KIND_CARD,
        variant="location",
        note="Change: respelled, the stated URL in Written",
    ),
    # The same two on the GGUF route: the model file states the URL.
    claim_row(
        _HG,
        "hub_dataset_id",
        ORIGINATOR,
        DECLARED,
        PARSED,
        technique="url-path",
        kind=KIND_ARTIFACT_CONTENT,
        variant="GGUF name",
    ),
    claim_row(
        _HG,
        "hub_dataset_id",
        ORIGINATOR,
        DECLARED,
        READ,
        kind=KIND_ARTIFACT_CONTENT,
        variant="GGUF location",
        note="Change: respelled, the stated URL in Written",
    ),
    claim_row(
        "fragments",
        "inspect_caller",
        SBOM_TOOL,
        MEASURED,
        DERIVED,
        technique="caller-frame",
        kind=KIND_CALLER,
        variant="the caller of a loom call",
        note="the tool and function leave the tag: Tool: pitloom.loom, "
        "Location: <function>",
    ),
    claim_row(
        "fragments",
        "inspect_caller",
        ORIGINATOR,
        DECLARED,
        READ,
        kind=KIND_CALLER,
        variant="a value the caller gave (a hyperparameter)",
        note="the function leaves the tag: Note: function <function>",
    ),
    claim_row(
        _LI,
        "licenseid_detection",
        ORIGINATOR,
        DECLARED,
        MATCHED,
        technique=TECHNIQUE_LICENSE_TEXT,
        kind=KIND_PACKAGE_FILE,
        variant="the element's own text",
        note="asserter.md, rule 5 exception; Tool is always written",
    ),
    claim_row(
        _LI,
        "licenseid_detection",
        ORIGINATOR,
        DECLARED,
        MATCHED,
        technique=TECHNIQUE_LICENSE_TEXT,
        kind=KIND_MANIFEST,
        variant="a text or file table of the manifest",
        note="one source, the manifest's claim (wiring-step-7/questions.md, Q4)",
    ),
    claim_row(
        _LI,
        "licenseid_detection",
        ORIGINATOR,
        DECLARED,
        MATCHED,
        technique=TECHNIQUE_LICENSE_TEXT,
        kind=KIND_BUILD_BACKEND,
        variant="a text or file table as a build backend resolved it",
        note="the manifest's claim read in memory (the Hatchling hook)",
    ),
    claim_row(
        _LI,
        "licenseid_detection",
        SBOM_TOOL,
        DETECTED,
        MATCHED,
        technique=TECHNIQUE_LICENSE_TEXT,
        kind=KIND_PACKAGE_FILE,
        variant="any other text",
    ),
    other_row(
        _LI,
        "licenseid_resolution",
        "change",
        note="Written and Change (respelled or expanded) with Tool; the "
        "class and asserter are those of the read",
    ),
    claim_row(
        _LI,
        "copyright_notice_lines",
        ORIGINATOR,
        DECLARED,
        PARSED,
        technique="copyright-lines",
        kind=KIND_PACKAGE_FILE,
    ),
)

#: Every ``Method`` value of today (31, by the grep in the tests), in the
#: order of :data:`~pitloom.core.claim._legacy_methods.AREAS`.
LEGACY_METHODS: Final[tuple[LegacyMapping, ...]] = FILE_METHODS + _SOURCE_METHODS


def _role(
    legacy: str,
    asserter: Asserter,
    basis: Basis,
    variant: str | None = None,
    note: str = "",
    method_class: MethodClass | None = None,
) -> LegacyMapping:
    """A ``Role`` value: its asserter and the one basis of this reading,
    with the *method_class* the reading holds for, when it is of one."""
    return LegacyMapping(
        family="role",
        area="cross-cutting",
        legacy=legacy,
        lands_on="asserter-basis",
        variant=variant,
        asserter=asserter,
        basis=basis,
        method_class=method_class,
        note=note,
    )


#: The five roles. ``detected`` was fixed by the slot a value sat in, not
#: by how it was got, so it splits into five readings; ``externalReported``
#: into two (renames-and-migration.md, "Role splits into Asserter and
#: Basis").
LEGACY_ROLES: Final[tuple[LegacyMapping, ...]] = (
    _role("declared", ORIGINATOR, DECLARED),
    _role("detected", SBOM_TOOL, MEASURED, "derived by Pitloom"),
    _role(
        "detected",
        SBOM_TOOL,
        DECLARED,
        "derived by Pitloom from what the source states",
        "a parameter count summed from tensor shapes, the word for a code",
        DERIVED,
    ),
    _role("detected", SBOM_TOOL, DETECTED, "matched by Pitloom"),
    _role("detected", SBOM_TOOL, INFERRED, "synthesized by Pitloom"),
    _role(
        "detected",
        ORIGINATOR,
        DECLARED,
        "read as stated",
        "a licence id in CITATION.cff, a dataset named in card front matter",
    ),
    _role("externalReported", OTHER_PARTY, DECLARED, "the party's own record"),
    _role(
        "externalReported",
        OTHER_PARTY,
        DETECTED,
        "the party computed it",
        "where the field table of asserter.md says so",
    ),
    _role("inferred", AI_AGENT, INFERRED),
    _role("sbomAuthorSupplied", SBOM_AUTHOR, DECLARED),
)


def _evidence(
    legacy: str,
    asserter: Asserter,
    basis: Basis,
    method_class: MethodClass | None = None,
    technique: str | None = None,
    variant: str | None = None,
) -> LegacyMapping:
    """An ``Evidence`` level: its basis, with the asserter that holds it."""
    return LegacyMapping(
        family="evidence",
        area="cross-cutting",
        legacy=legacy,
        lands_on="basis",
        variant=variant,
        asserter=asserter,
        basis=basis,
        method_class=method_class,
        technique=technique,
    )


#: The five ``Evidence`` levels (``EVIDENCE_LEVELS``). ``declared`` is
#: written for a value the source states of itself (an LFS pointer's oid,
#: the length a GGUF header states for an array the read stopped inside)
#: and for the digest a registry's index gives, which the registry computed
#: (asserter.md, the field table: a PyPI file digest).
LEGACY_EVIDENCE: Final[tuple[LegacyMapping, ...]] = (
    _evidence(
        "measured_read",
        SBOM_TOOL,
        MEASURED,
        DERIVED,
        "content-hash",
        variant="a digest",
    ),
    _evidence(
        "measured_read",
        SBOM_TOOL,
        MEASURED,
        DERIVED,
        "byte-count",
        variant="a size",
    ),
    _evidence("measured_stat", SBOM_TOOL, MEASURED, DERIVED, "file-stat"),
    _evidence("declared", ORIGINATOR, DECLARED, variant="the source's own"),
    _evidence("declared", OTHER_PARTY, DETECTED, variant="a registry's digest"),
    _evidence("lower_bound", SBOM_TOOL, LOWER_BOUND),
    _evidence("not_measured", SBOM_TOOL, NOT_MEASURED),
)


def _reason(legacy: str, new: str, variant: str | None = None) -> LegacyMapping:
    return LegacyMapping(
        family="reason",
        area="cross-cutting",
        legacy=legacy,
        lands_on="reason",
        reason=new,
        variant=variant,
    )


#: The six reason codes the old form wrote, each the same spelling in the
#: taxonomy's list (reason.md) but ``over-cap``, which named two limits:
#: it is now ``over-`` and the name of the setting that stopped the read.
#: The class that groups them is not written.
LEGACY_REASONS: Final[tuple[LegacyMapping, ...]] = (
    _reason("over-cap", REASON_OVER_DATASET_HASH_SIZE, "the dataset hash cap"),
    _reason("over-cap", REASON_OVER_SIZE_NUMBER_LIMIT, "a size past 2**53-1"),
    _reason("download-timeout", REASON_DOWNLOAD_TIMEOUT),
    _reason("download-network-failed", REASON_DOWNLOAD_NETWORK_FAILED),
    _reason("lfs-pointer", REASON_LFS_POINTER),
    _reason("file-unreadable", REASON_FILE_UNREADABLE),
    _reason("dir-unlistable", REASON_DIR_UNLISTABLE),
)

#: Every mapped legacy value, family by family.
LEGACY_MAPPINGS: Final[tuple[LegacyMapping, ...]] = (
    LEGACY_METHODS
    + LEGACY_ROLES
    + LEGACY_EVIDENCE
    + LEGACY_REASONS
    + LEGACY_LABELS
    + LEGACY_KEYS
)

#: Every legacy value that fits no vocabulary, with the reason.
UNMAPPED_LEGACY: Final[tuple[LegacyUnmapped, ...]] = UNMAPPED_LABELS


def normalise_legacy_method(text: str) -> str:
    """The ``Method`` value of *text* without a parenthesised suffix:
    ``pdm_dynamic_version(file)`` and ``inspect_caller (tool: ...)`` are
    one value each, with the part in parentheses as data."""
    return text.split("(", 1)[0].strip()


def legacy_lookup(family: str, text: str) -> tuple[LegacyMapping, ...]:
    """The rows of *family* for the legacy value *text* (one per variant);
    empty when there is none (see :data:`UNMAPPED_LEGACY`). A ``method`` is
    normalised first (:func:`normalise_legacy_method`)."""
    legacy = normalise_legacy_method(text) if family == "method" else text
    return tuple(
        row for row in LEGACY_MAPPINGS if row.family == family and row.legacy == legacy
    )


def legacy_role(asserter: Asserter | None) -> str | None:
    """The ``Role`` word of :data:`LEGACY_ROLES` for a claim by *asserter*:
    the role of the asserter's one reading with no variant (``originator``
    is ``declared``, not the ``detected`` reading "read as stated"), else
    the one role every row of *asserter* names (``sbom-tool`` is
    ``detected``, ``other-party`` ``externalReported``); ``None`` when
    neither gives one role (no asserter). No asserter's rows name a
    different role for a different basis, so the basis decides nothing."""
    rows = [row for row in LEGACY_ROLES if row.asserter == asserter]
    primary = [row for row in rows if row.variant is None]
    if len(primary) == 1:
        return primary[0].legacy
    roles = {row.legacy for row in rows}
    return roles.pop() if len(roles) == 1 else None


def legacy_counts() -> tuple[tuple[str, int, int, int], ...]:
    """``(area, legacy values, mapped, unmapped)`` for each of
    :data:`~pitloom.core.claim._legacy_methods.AREAS`; a value read in
    several ways counts once."""
    counts = []
    for area in AREAS:
        mapped = {(r.family, r.legacy) for r in LEGACY_MAPPINGS if r.area == area}
        unmapped = {(r.family, r.legacy) for r in UNMAPPED_LEGACY if r.area == area}
        counts.append((area, len(mapped) + len(unmapped), len(mapped), len(unmapped)))
    return tuple(counts)
