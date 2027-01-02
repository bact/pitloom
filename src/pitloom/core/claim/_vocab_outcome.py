# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The closed vocabularies of what happened at a source: the outcome of
a source, the reasons a source gave nothing or not all, the reasons of a
reading that gives no claim and the reasons nothing is concluded.

One ``Final`` constant per value and one ``Final`` tuple of every value,
in the order of the design page that defines the vocabulary. Import these
names from here.

See also: :mod:`pitloom.core.claim._vocab` (the other vocabularies;
``VOCABULARIES``, which lists these too; and ``PROVISIONAL``),
:mod:`pitloom.core.claim._reasons` (the class of each reason and the
reasons an outcome may carry).
"""

from __future__ import annotations

from typing import Final, Literal

# Outcome of a source (basis.md, "Outcome of a source"); the
# fifth, a source read that gave no claim (reason.md, 2026-12-08), then a
# source that gave claims and not all of it was used (ruled 2026-12-08,
# widened 2026-12-09).
Outcome = Literal["used", "unavailable", "refused", "failed", "inconclusive", "partial"]
OUTCOME_USED: Final = "used"
#: Never recorded.
OUTCOME_UNAVAILABLE: Final = "unavailable"
OUTCOME_REFUSED: Final = "refused"
OUTCOME_FAILED: Final = "failed"
OUTCOME_INCONCLUSIVE: Final = "inconclusive"
#: The source gave claims and not all of it was used: a limit stopped the
#: reading of a field or part, Pitloom does not support an entry of it, or
#: a part of it is in a form Pitloom does not interpret or decode.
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
# written first, then a reader not run, a missing library or licence
# database and access denied, then the ruled names of the model
# readers (wiring step 3), then the two of model provenance, then the
# three of a tool Pitloom runs: one held to a local cache, one that did
# not finish (both ruled 2026-12-21), one that does not apply (2026-12-24),
# then the two of a licence file not read.
REASON_OVER_DATASET_HASH_SIZE: Final = "over-dataset-hash-size"
REASON_OVER_MODEL_EXTRACT_SIZE: Final = "over-model-extract-size"
REASON_OVER_SIZE_NUMBER_LIMIT: Final = "over-size-number-limit"
REASON_DOWNLOAD_TIMEOUT: Final = "download-timeout"
REASON_DOWNLOAD_NETWORK_FAILED: Final = "download-network-failed"
REASON_LFS_POINTER: Final = "lfs-pointer"
REASON_FILE_UNREADABLE: Final = "file-unreadable"
REASON_DIR_UNLISTABLE: Final = "dir-unlistable"
REASON_READER_NOT_RUN: Final = "reader-not-run"
REASON_TOOL_MISSING: Final = "tool-missing"
REASON_ACCESS_DENIED: Final = "access-denied"
#: A library Pitloom needs is present and does not behave as Pitloom
#: requires (ruled 2026-12-09); ``Note`` names the library.
REASON_TOOL_INCOMPATIBLE: Final = "tool-incompatible"
#: The Hub route's limits (wiring step 6, ruled 2026-12-09): one socket
#: operation of a request to the Hub past the setting ``hub_timeout`` (not
#: the overall deadlines, nor the library's own request); a fixed cap of
#: the route (a file over the cap of its kind or not whole in its time, a
#: dataset past the lookups made; the limit in ``Note``), setting
#: ``hub_fetch_limit``.
REASON_OVER_HUB_TIMEOUT: Final = "over-hub-timeout"
REASON_OVER_HUB_FETCH_LIMIT: Final = "over-hub-fetch-limit"
#: A download redirected to a host that is not allowed (ruled 2026-12-09),
#: or away from the file asked for (an authors file's; ruled 2026-12-23).
REASON_ADDRESS_REFUSED: Final = "address-refused"
#: A fixed limit of a Pitloom reader on one field or part of a file: a model
#: reader's (the model is kept), or that on the metadata headers of a package
#: ``loom env`` finds and ``pipdeptree`` does not list.
REASON_OVER_READER_FIELD_LIMIT: Final = "over-reader-field-limit"
#: A fixed limit of a model reader on the whole model.
REASON_OVER_READER_MODEL_LIMIT: Final = "over-reader-model-limit"
#: The content was read and is not what its format requires.
REASON_SOURCE_MALFORMED: Final = "source-malformed"
#: The content may be sound; Pitloom cannot read this version or feature
#: of the format. On ``failed`` the reader could not read the file; on
#: ``partial`` the source gave claims and one part of it, named in
#: ``Note``, is in a form Pitloom does not interpret.
REASON_FORMAT_UNSUPPORTED: Final = "format-unsupported"
#: The model file was read, and the stored bytes of its
#: weights are not the weights yet: an operation Pitloom does not perform
#: (decompression, de-quantisation, a lookup-table expansion) stands
#: between, so nothing was counted from them; the source is ``partial``.
#: Only for a model type whose weights Pitloom has a rule to count; else
#: ``format-unsupported``.
REASON_WEIGHTS_UNDECODED: Final = "weights-undecoded"
#: Pitloom recognises the format of a model file or directory
#: and has no reader for it, so no fact is taken from its content; no
#: install and no option changes that. The source is ``failed``.
REASON_NO_READER: Final = "no-reader"
#: Ruled 2026-12-20, its name 2026-12-21: what a run needs from
#: the Hugging Face Hub is not in the local cache, and Pitloom runs it from
#: the cache only (a Model Provenance Kit ``compare`` whose base model is
#: not cached), so it is not run; ``Note`` names the run and what it needs.
#: The source is ``refused``.
REASON_NOT_CACHED: Final = "not-cached"
#: Ruled 2026-12-21: a tool Pitloom runs started and did not finish
#: properly (stopped at the time limit, its output over the cap, exited
#: with an error status, wrote nothing, broke off, or was left running
#: after its kill), so it gave nothing to read; ``Note`` names the run and
#: how it ended. Output the tool wrote that Pitloom cannot read is
#: ``tool-incompatible``. The source is ``failed``.
REASON_TOOL_FAILED: Final = "tool-failed"
#: Ruled 2026-12-24: a run of a tool Pitloom was asked for cannot be of
#: this model or base model (a Model Provenance Kit ``scan`` of a GGUF
#: file, a ``compare`` with a name that is no Hub id), so it is not run;
#: ``Note`` names the run and why. The source is ``refused``.
REASON_TOOL_NOT_APPLICABLE: Final = "tool-not-applicable"
#: A fixed limit on the licence files of one package (setting
#: ``license_file_limit``): a file over the size read, the files past
#: the count read or the time given (a Hub model's), or a file with more
#: text than is compared; ``Note`` names the limit. The source is ``refused``.
REASON_OVER_LICENSE_FILE_LIMIT: Final = "over-license-file-limit"
#: A file that the project's metadata names, or that a link in the project
#: or in a package leads to, is outside it, so it is no part of it and is
#: not read. The source is ``refused``.
REASON_OUTSIDE_PROJECT: Final = "outside-project"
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
    REASON_WEIGHTS_UNDECODED,
    REASON_NO_READER,
    REASON_NOT_CACHED,
    REASON_TOOL_FAILED,
    REASON_TOOL_NOT_APPLICABLE,
    REASON_OVER_LICENSE_FILE_LIMIT,
    REASON_OUTSIDE_PROJECT,
)
#: An entry of a source that Pitloom does not support: the entry is there
#: and readable, and Pitloom has no exact registry version to take from it (a
#: lock entry with a directory, path, VCS or URL source, a ``Pipfile.lock``
#: version that is no exact pin), so the source is ``partial``;
#: ``Note`` names the entry (ruled 2026-12-09).
REASON_ENTRY_UNSUPPORTED: Final = "entry-unsupported"

# Reasons of the fifth outcome, a source read that gave no claim
# (reason.md, 2026-12-08, in the order of its table).
NO_CLAIM_SEVERAL_TEXTS: Final = "several-texts"
NO_CLAIM_PARTIAL_NOTICE: Final = "partial-notice"
NO_CLAIM_NEAR_MISS: Final = "near-miss"
NO_CLAIM_TIE_UNBROKEN: Final = "tie-unbroken"
NO_CLAIM_NO_MATCH: Final = "no-match"
NO_CLAIM_NAMES_NO_LICENSE: Final = "names-no-license"
#: Ruled 2026-12-21: a tool's report says it computed
#: no weight signals for the model (a Model Provenance Kit run whose
#: ``has_weight_signals`` is false), so it matched nothing it could tell.
NO_CLAIM_NO_WEIGHT_SIGNALS: Final = "no-weight-signals"
#: Ruled 2026-12-30: a tool had no reference to compare the model's weights
#: with, so it compared none (a Model Provenance Kit scan with no weight
#: fingerprints installed). One that cannot be told is ``no-match``.
NO_CLAIM_NO_REFERENCE: Final = "no-reference"
NO_CLAIM_REASONS: Final[tuple[str, ...]] = (
    NO_CLAIM_SEVERAL_TEXTS,
    NO_CLAIM_PARTIAL_NOTICE,
    NO_CLAIM_NEAR_MISS,
    NO_CLAIM_TIE_UNBROKEN,
    NO_CLAIM_NO_MATCH,
    NO_CLAIM_NAMES_NO_LICENSE,
    NO_CLAIM_NO_WEIGHT_SIGNALS,
    NO_CLAIM_NO_REFERENCE,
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

# Why nothing is concluded, the conflict record's own key
# (:attr:`pitloom.core.claim._records.ConflictRecord.no_conclusion`), not a
# ``Reason``. A source's own no-claim reason carried up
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
