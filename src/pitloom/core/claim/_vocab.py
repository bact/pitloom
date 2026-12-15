# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The closed vocabularies of the claim model.

One ``Literal`` type, one ``Final`` constant per value and one ``Final``
tuple of every value, in the order of the design page that defines the
vocabulary, for: Asserter, Basis, method class, source kind, change step
kind, value strength, candidate status, grade of a conflict, selection
rule, licence conclusion rule, outcome of a source, reason, the reasons
of a reading that gives no claim, the reasons nothing is concluded, and
the stand-in techniques; then the licence field, slots and techniques and
the conflict record's kind and schema, shared by every module. A name
the owner has not ruled yet is listed in :data:`PROVISIONAL` and kept
behind one constant, so a rename is one line.

The technique registry and the table from reason to class are not here
(:mod:`pitloom.core.claim._techniques`, :mod:`pitloom.core.claim._reasons`).

See also: :mod:`pitloom.core.claim._records` (the records typed by these
vocabularies) and the design pages of the claim model.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final, Literal

# Asserter: who brought the value in (asserter.md, "Values").
Asserter = Literal["originator", "sbom-tool", "other-party", "ai-agent", "sbom-author"]
ORIGINATOR: Final = "originator"
SBOM_TOOL: Final = "sbom-tool"
OTHER_PARTY: Final = "other-party"
AI_AGENT: Final = "ai-agent"
SBOM_AUTHOR: Final = "sbom-author"
ASSERTERS: Final[tuple[Asserter, ...]] = (
    ORIGINATOR,
    SBOM_TOOL,
    OTHER_PARTY,
    AI_AGENT,
    SBOM_AUTHOR,
)

# Basis: how the asserter came to the value (basis.md, "Values").
Basis = Literal[
    "declared", "measured", "detected", "inferred", "lower-bound", "not-measured"
]
DECLARED: Final = "declared"
MEASURED: Final = "measured"
DETECTED: Final = "detected"
INFERRED: Final = "inferred"
LOWER_BOUND: Final = "lower-bound"
NOT_MEASURED: Final = "not-measured"
BASES: Final[tuple[Basis, ...]] = (
    DECLARED,
    MEASURED,
    DETECTED,
    INFERRED,
    LOWER_BOUND,
    NOT_MEASURED,
)
#: Reserved for a redaction option, not to be used (basis.md, "Unknown
#: and withheld"); not a member of :data:`Basis`.
WITHHELD: Final = "withheld"
RESERVED_BASES: Final[tuple[str, ...]] = (WITHHELD,)

# Method class: what Pitloom did to get the value (method.md, "Classes").
MethodClass = Literal["read", "parsed", "matched", "derived", "synthesized"]
READ: Final = "read"
PARSED: Final = "parsed"
MATCHED: Final = "matched"
DERIVED: Final = "derived"
SYNTHESIZED: Final = "synthesized"
METHOD_CLASSES: Final[tuple[MethodClass, ...]] = (
    READ,
    PARSED,
    MATCHED,
    DERIVED,
    SYNTHESIZED,
)

# Source kind (source.md, "Kinds").
SourceKind = Literal[
    "manifest",
    "build-backend",
    "core-metadata",
    "lock-file",
    "pin-file",
    "package-file",
    "artifact-content",
    "artifact-name",
    "pointer",
    "card",
    "repository",
    "companion-file",
    "linked-document",
    "registry",
    "environment",
    "config",
    "caller",
    "session",
    "fragment",
]
KIND_MANIFEST: Final = "manifest"
KIND_BUILD_BACKEND: Final = "build-backend"
KIND_CORE_METADATA: Final = "core-metadata"
KIND_LOCK_FILE: Final = "lock-file"
KIND_PIN_FILE: Final = "pin-file"
KIND_PACKAGE_FILE: Final = "package-file"
KIND_ARTIFACT_CONTENT: Final = "artifact-content"
KIND_ARTIFACT_NAME: Final = "artifact-name"
KIND_POINTER: Final = "pointer"
KIND_CARD: Final = "card"
KIND_REPOSITORY: Final = "repository"
#: Provisional: a file that travels beside the artefact, not part of it.
KIND_COMPANION_FILE: Final = "companion-file"
KIND_LINKED_DOCUMENT: Final = "linked-document"
KIND_REGISTRY: Final = "registry"
KIND_ENVIRONMENT: Final = "environment"
KIND_CONFIG: Final = "config"
KIND_CALLER: Final = "caller"
KIND_SESSION: Final = "session"
KIND_FRAGMENT: Final = "fragment"
SOURCE_KINDS: Final[tuple[SourceKind, ...]] = (
    KIND_MANIFEST,
    KIND_BUILD_BACKEND,
    KIND_CORE_METADATA,
    KIND_LOCK_FILE,
    KIND_PIN_FILE,
    KIND_PACKAGE_FILE,
    KIND_ARTIFACT_CONTENT,
    KIND_ARTIFACT_NAME,
    KIND_POINTER,
    KIND_CARD,
    KIND_REPOSITORY,
    KIND_COMPANION_FILE,
    KIND_LINKED_DOCUMENT,
    KIND_REGISTRY,
    KIND_ENVIRONMENT,
    KIND_CONFIG,
    KIND_CALLER,
    KIND_SESSION,
    KIND_FRAGMENT,
)

# Change step kind (change.md, "Step kinds"); the provisional kind of a
# split by a rule that can be wrong (C4) comes last.
ChangeKind = Literal["form", "respelled", "expanded", "cut", "escaped", "split"]
CHANGE_FORM: Final = "form"
CHANGE_RESPELLED: Final = "respelled"
CHANGE_EXPANDED: Final = "expanded"
CHANGE_CUT: Final = "cut"
CHANGE_ESCAPED: Final = "escaped"
#: Provisional.
CHANGE_SPLIT: Final = "split"
CHANGE_KINDS: Final[tuple[ChangeKind, ...]] = (
    CHANGE_FORM,
    CHANGE_RESPELLED,
    CHANGE_EXPANDED,
    CHANGE_CUT,
    CHANGE_ESCAPED,
    CHANGE_SPLIT,
)
#: The change kind of the step from a licence named in prose to an id:
#: the existing kind, so not provisional itself.
LICENSE_NAME_CHANGE: Final = CHANGE_RESPELLED

# Value strength, internal and never written (value-strength.md,
# "Classes"). ``placeholder`` is a value a source wrote; a value Pitloom
# makes up is a stand-in (``stand-in-`` techniques).
ValueStrength = Literal["absent", "placeholder", "none", "real"]
STRENGTH_ABSENT: Final = "absent"
STRENGTH_PLACEHOLDER: Final = "placeholder"
STRENGTH_NONE: Final = "none"
STRENGTH_REAL: Final = "real"
VALUE_STRENGTHS: Final[tuple[ValueStrength, ...]] = (
    STRENGTH_ABSENT,
    STRENGTH_PLACEHOLDER,
    STRENGTH_NONE,
    STRENGTH_REAL,
)

# Candidate status (conflict.md, "Candidate status").
CandidateStatus = Literal["selected", "coexisting", "passed-over"]
SELECTED: Final = "selected"
COEXISTING: Final = "coexisting"
PASSED_OVER: Final = "passed-over"
CANDIDATE_STATUSES: Final[tuple[CandidateStatus, ...]] = (
    SELECTED,
    COEXISTING,
    PASSED_OVER,
)

# Grade of a conflict (conflict.md, "Grade of a conflict").
ConflictGrade = Literal["compatible", "incompatible"]
COMPATIBLE: Final = "compatible"
INCOMPATIBLE: Final = "incompatible"
GRADES: Final[tuple[ConflictGrade, ...]] = (COMPATIBLE, INCOMPATIBLE)

# Selection rule (conflict.md, "Rules", in the order they apply); the
# provisional eligibility rule "the value can be compared" comes last.
RULE_STRENGTH: Final = "strength"
RULE_SYNTHESIZED_YIELDS: Final = "synthesized-yields"
RULE_BASIS_ORDER: Final = "basis-order"
RULE_EXPLICIT_PIN: Final = "explicit-pin"
RULE_SOURCE_ORDER: Final = "source-order"
RULE_LATEST: Final = "latest"
RULE_RUNNING_ENVIRONMENT: Final = "running-environment"
RULE_DEFAULT_BRANCH: Final = "default-branch"
RULE_TIE_BREAK: Final = "tie-break"
RULE_NO_RULE: Final = "no-rule"
#: Provisional.
RULE_NOT_COMPARABLE: Final = "not-comparable"
SELECTION_RULES: Final[tuple[str, ...]] = (
    RULE_STRENGTH,
    RULE_SYNTHESIZED_YIELDS,
    RULE_BASIS_ORDER,
    RULE_EXPLICIT_PIN,
    RULE_SOURCE_ORDER,
    RULE_LATEST,
    RULE_RUNNING_ENVIRONMENT,
    RULE_DEFAULT_BRANCH,
    RULE_TIE_BREAK,
    RULE_NO_RULE,
    RULE_NOT_COMPARABLE,
)

# Licence conclusion rule, the values of
# ``pitloom.extract._license_conclude.CONCLUSION_RULES`` in its order
# (copied: core does not import extract; a test holds the two equal).
CONCLUSION_VARIANT_DEFAULT: Final = "variant-default"
CONCLUSION_NARROWED: Final = "narrowed"
CONCLUSION_TEXT_VARIANT: Final = "text-variant"
CONCLUSION_STATED_TWIN: Final = "stated-twin"
CONCLUSION_STATED_TIE: Final = "stated-tie"
CONCLUSION_STATED_AGREES: Final = "stated-agrees"
CONCLUSION_STATEMENTS_AGREE: Final = "statements-agree"
CONCLUSION_SOLE_STATEMENT: Final = "sole-statement"
CONCLUSION_RULES: Final[tuple[str, ...]] = (
    CONCLUSION_VARIANT_DEFAULT,
    CONCLUSION_NARROWED,
    CONCLUSION_TEXT_VARIANT,
    CONCLUSION_STATED_TWIN,
    CONCLUSION_STATED_TIE,
    CONCLUSION_STATED_AGREES,
    CONCLUSION_STATEMENTS_AGREE,
    CONCLUSION_SOLE_STATEMENT,
)

# Outcome of a source (basis.md, "Outcome of a source"); the provisional
# fifth, a source read that gave no claim (reason.md, 2026-12-08), then a
# source that gave claims and not all of it was used (ruled 2026-12-08,
# widened 2026-12-09).
Outcome = Literal["used", "unavailable", "refused", "failed", "inconclusive", "partial"]
OUTCOME_USED: Final = "used"
#: Never recorded.
OUTCOME_UNAVAILABLE: Final = "unavailable"
OUTCOME_REFUSED: Final = "refused"
OUTCOME_FAILED: Final = "failed"
#: Provisional.
OUTCOME_INCONCLUSIVE: Final = "inconclusive"
#: The source gave claims and not all of it was used: a limit stopped the
#: reading of a field or part, or an entry of it could not be used.
OUTCOME_PARTIAL: Final = "partial"
OUTCOMES: Final[tuple[Outcome, ...]] = (
    OUTCOME_USED,
    OUTCOME_UNAVAILABLE,
    OUTCOME_REFUSED,
    OUTCOME_FAILED,
    OUTCOME_INCONCLUSIVE,
    OUTCOME_PARTIAL,
)

# Reason why a source gave nothing (basis.md, "Reason codes"; reason.md):
# the limits, each `over-` and the name of its setting in the run record
# with `_` as `-` (flip-rulings.md, O-14), then the five other reasons
# written today, then the provisional names of the cases that have none
# yet (a reader not run, a file outside the project, a missing library or
# licence database, access denied), then the ruled names of the model
# readers (wiring step 3).
REASON_OVER_DATASET_HASH_SIZE: Final = "over-dataset-hash-size"
REASON_OVER_MODEL_EXTRACT_SIZE: Final = "over-model-extract-size"
REASON_OVER_SIZE_NUMBER_LIMIT: Final = "over-size-number-limit"
REASON_DOWNLOAD_TIMEOUT: Final = "download-timeout"
REASON_DOWNLOAD_NETWORK_FAILED: Final = "download-network-failed"
REASON_LFS_POINTER: Final = "lfs-pointer"
REASON_FILE_UNREADABLE: Final = "file-unreadable"
REASON_DIR_UNLISTABLE: Final = "dir-unlistable"
#: Provisional.
REASON_READER_NOT_RUN: Final = "reader-not-run"
#: Provisional.
REASON_OUTSIDE_PROJECT: Final = "outside-project"
#: Provisional.
REASON_TOOL_MISSING: Final = "tool-missing"
#: Provisional.
REASON_ACCESS_DENIED: Final = "access-denied"
#: A library Pitloom needs is present and does not behave as Pitloom
#: requires (ruled 2026-12-09); ``Note`` names the library.
REASON_TOOL_INCOMPATIBLE: Final = "tool-incompatible"
#: The Hub route's limits (wiring step 6, ruled 2026-12-09): one socket
#: operation of a request to the Hub past the setting ``hub_timeout`` (not
#: the overall deadlines, nor the library's own request); a fixed cap of
#: the route (a file over the cap of its kind, a dataset past the lookups
#: made; the limit in ``Note``), setting ``hub_fetch_limit``.
REASON_OVER_HUB_TIMEOUT: Final = "over-hub-timeout"
REASON_OVER_HUB_FETCH_LIMIT: Final = "over-hub-fetch-limit"
#: A download redirected to a host that is not allowed (ruled 2026-12-09).
REASON_ADDRESS_REFUSED: Final = "address-refused"
#: A fixed limit of a model reader on one field or part; the model is kept.
REASON_OVER_READER_FIELD_LIMIT: Final = "over-reader-field-limit"
#: A fixed limit of a model reader on the whole model.
REASON_OVER_READER_MODEL_LIMIT: Final = "over-reader-model-limit"
#: The content was read and is not what its format requires.
REASON_SOURCE_MALFORMED: Final = "source-malformed"
#: The content may be sound; Pitloom cannot read this version or feature
#: of the format.
REASON_FORMAT_UNSUPPORTED: Final = "format-unsupported"
#: Provisional: a model file was read and the bytes of its weights were
#: not, so nothing was counted from them; the source is ``partial``.
REASON_WEIGHTS_UNREAD: Final = "weights-unread"
REASONS: Final[tuple[str, ...]] = (
    REASON_OVER_DATASET_HASH_SIZE,
    REASON_OVER_MODEL_EXTRACT_SIZE,
    REASON_OVER_SIZE_NUMBER_LIMIT,
    REASON_DOWNLOAD_TIMEOUT,
    REASON_DOWNLOAD_NETWORK_FAILED,
    REASON_LFS_POINTER,
    REASON_FILE_UNREADABLE,
    REASON_DIR_UNLISTABLE,
    REASON_READER_NOT_RUN,
    REASON_OUTSIDE_PROJECT,
    REASON_TOOL_MISSING,
    REASON_ACCESS_DENIED,
    REASON_TOOL_INCOMPATIBLE,
    REASON_OVER_HUB_TIMEOUT,
    REASON_OVER_HUB_FETCH_LIMIT,
    REASON_ADDRESS_REFUSED,
    REASON_OVER_READER_FIELD_LIMIT,
    REASON_OVER_READER_MODEL_LIMIT,
    REASON_SOURCE_MALFORMED,
    REASON_FORMAT_UNSUPPORTED,
    REASON_WEIGHTS_UNREAD,
)
#: An entry of a source that cannot be used (a lock entry with a directory,
#: path or VCS source, or a version per marker), so the source is
#: ``partial``; ``Note`` names the entry (ruled 2026-12-09).
REASON_ENTRY_UNUSABLE: Final = "entry-unusable"

# Reasons of the fifth outcome, a source read that gave no claim
# (reason.md, 2026-12-08, in the order of its table); all provisional.
NO_CLAIM_SEVERAL_TEXTS: Final = "several-texts"
NO_CLAIM_PARTIAL_NOTICE: Final = "partial-notice"
NO_CLAIM_NEAR_MISS: Final = "near-miss"
NO_CLAIM_TIE_UNBROKEN: Final = "tie-unbroken"
NO_CLAIM_NO_MATCH: Final = "no-match"
NO_CLAIM_NAMES_NO_LICENSE: Final = "names-no-license"
NO_CLAIM_REASONS: Final[tuple[str, ...]] = (
    NO_CLAIM_SEVERAL_TEXTS,
    NO_CLAIM_PARTIAL_NOTICE,
    NO_CLAIM_NEAR_MISS,
    NO_CLAIM_TIE_UNBROKEN,
    NO_CLAIM_NO_MATCH,
    NO_CLAIM_NAMES_NO_LICENSE,
)
#: The no-claim reasons of a source that names a licence without declaring
#: it, so that the licence is a ``passed-over`` candidate (conflict.md,
#: ruled 2026-12-08): the only reasons a candidate may carry.
NAMING_NO_CLAIM_REASONS: Final[tuple[str, ...]] = (
    NO_CLAIM_SEVERAL_TEXTS,
    NO_CLAIM_PARTIAL_NOTICE,
    NO_CLAIM_NEAR_MISS,
    NO_CLAIM_TIE_UNBROKEN,
)

# Stand-in techniques, a closed list of four (method.md, "Stand-ins").
StandInTechnique = Literal[
    "stand-in-root", "stand-in-name", "stand-in-version", "stand-in-created"
]
STAND_IN_ROOT: Final = "stand-in-root"
STAND_IN_NAME: Final = "stand-in-name"
STAND_IN_VERSION: Final = "stand-in-version"
STAND_IN_CREATED: Final = "stand-in-created"
STAND_IN_TECHNIQUES: Final[tuple[StandInTechnique, ...]] = (
    STAND_IN_ROOT,
    STAND_IN_NAME,
    STAND_IN_VERSION,
    STAND_IN_CREATED,
)

# Why nothing is concluded, the conflict record's own key
# (:attr:`pitloom.core.claim._records.ConflictRecord.no_conclusion`), not a
# ``Reason``; all provisional. A source's own no-claim reason carried up
# (``several-texts``, ``tie-unbroken``) is the same concept and keeps its
# :data:`NO_CLAIM_REASONS` constant; these are the values only a conclusion
# has, in the order of ``pitloom.extract._license_conclude``; the relation
# ``unknown`` is spelt ``relation-unknown``.
NO_CONCLUSION_NO_STATEMENT: Final = "no-statement"
NO_CONCLUSION_DIFFERS: Final = "differs"
NO_CONCLUSION_RELATION_UNKNOWN: Final = "relation-unknown"
NO_CONCLUSION_NOTICE_NOT_AGREED: Final = "notice-not-agreed"
NO_CONCLUSION_NOT_COMBINED: Final = "not-combined"
NO_CONCLUSION_STATEMENT_BLOCKS: Final = "statement-blocks"
NO_CONCLUSION_OWN: Final[tuple[str, ...]] = (
    NO_CONCLUSION_NO_STATEMENT,
    NO_CONCLUSION_DIFFERS,
    NO_CONCLUSION_RELATION_UNKNOWN,
    NO_CONCLUSION_NOTICE_NOT_AGREED,
    NO_CONCLUSION_NOT_COMBINED,
    NO_CONCLUSION_STATEMENT_BLOCKS,
)
#: Every value the conflict record's no-conclusion key may hold: a
#: source's no-claim reason, then a conclusion's own.
NO_CONCLUSION_REASONS: Final[tuple[str, ...]] = NO_CLAIM_REASONS + NO_CONCLUSION_OWN

#: Provisional technique, class ``parsed``, of a licence named in prose;
#: its registry entry is :mod:`pitloom.core.claim._techniques`'.
TECHNIQUE_LICENSE_NAME: Final = "license-name"
#: The technique, class ``matched``, of a licence text matched to an id.
TECHNIQUE_LICENSE_TEXT: Final = "license-text"
#: Provisional techniques of model provenance, ``synthesized`` then
#: ``matched``; their registry entries say what each does.
TECHNIQUE_RELATION_IMPLIED: Final = "relation-implied"
TECHNIQUE_SAME_FOLDER_GROUPING: Final = "same-folder-grouping"
TECHNIQUE_WEIGHT_COMPARISON: Final = "weight-comparison"
TECHNIQUE_ARCHITECTURE_COMPARISON: Final = "architecture-comparison"

#: The field name of a licence claim, whose candidates fill a licence slot.
LICENSE_FIELD: Final = "license"
#: The slot of the declared licence, an ``originator`` licence's, which
#: takes several values (conflict.md, "Candidate status"). A slot word is
#: Pitloom's own, never a name of one SBOM format, and is spelt as a key
#: (snake_case): it is a key of a conflict record's ``rule`` map. SPDX's
#: ``hasDeclaredLicense``.
DECLARED_LICENSE_SLOT: Final = "declared_license"
#: The slot of the concluded licence, which takes one value. SPDX's
#: ``hasConcludedLicense``.
CONCLUDED_LICENSE_SLOT: Final = "concluded_license"

#: The address every schema marker Pitloom writes starts with; a marker
#: is this, the kind of the statement and its version.
SCHEMA_BASE: Final = "https://bact.github.io/pitloom/provenance/"

#: The Annotation kind and schema of a conflict record (conflict.md,
#: "Record shape"); a record may leave them unset for its serialiser.
CONFLICT_KIND: Final = "conflict"
CONFLICT_SCHEMA: Final = SCHEMA_BASE + "conflict/2"

#: The Annotation kind and schema of a run record: one statement on the
#: ``SpdxDocument``, its ``setting``, ``default`` and ``scope`` (flip.md, RR-1).
RUN_KIND: Final = "run"
RUN_SCHEMA: Final = SCHEMA_BASE + "run/1"

#: Every spelling the owner has not ruled yet.
PROVISIONAL: Final[frozenset[str]] = frozenset(
    {
        OUTCOME_INCONCLUSIVE,
        *NO_CLAIM_REASONS,
        *NO_CONCLUSION_OWN,
        RULE_NOT_COMPARABLE,
        TECHNIQUE_LICENSE_NAME,
        CHANGE_SPLIT,
        REASON_READER_NOT_RUN,
        REASON_OUTSIDE_PROJECT,
        REASON_TOOL_MISSING,
        REASON_ACCESS_DENIED,
        KIND_COMPANION_FILE,
        REASON_WEIGHTS_UNREAD,
        TECHNIQUE_RELATION_IMPLIED,
        TECHNIQUE_SAME_FOLDER_GROUPING,
        TECHNIQUE_WEIGHT_COMPARISON,
        TECHNIQUE_ARCHITECTURE_COMPARISON,
    }
)

#: Each closed vocabulary by name, for the checks across vocabularies
#: (kebab-case, no word in two vocabularies).
VOCABULARIES: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType(
    {
        "asserter": ASSERTERS,
        "basis": BASES,
        "basis-reserved": RESERVED_BASES,
        "method-class": METHOD_CLASSES,
        "source-kind": SOURCE_KINDS,
        "change-kind": CHANGE_KINDS,
        "value-strength": VALUE_STRENGTHS,
        "candidate-status": CANDIDATE_STATUSES,
        "grade": GRADES,
        "selection-rule": SELECTION_RULES,
        "conclusion-rule": CONCLUSION_RULES,
        "outcome": OUTCOMES,
        "reason": (*REASONS, REASON_ENTRY_UNUSABLE),
        "no-claim-reason": NO_CLAIM_REASONS,
        "no-conclusion-reason": NO_CONCLUSION_OWN,
        "stand-in-technique": STAND_IN_TECHNIQUES,
    }
)
