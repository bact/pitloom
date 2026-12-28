# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The reasons of the claim model: their classes and the catalogue table.

A ``Reason`` says why a source gave nothing. Seven classes group the
reasons (``reason.md``). The class is written beside every reason
(``reason_class``, ``Reason-Class``), derived by the printers
(:func:`reason_class`), never given by a writer; a reader checks it
(:func:`reason_class_problem`). The reasons of a source that was read
and gave no claim (the fifth outcome) are a second, separate list, all
of the class ``inconclusive``.
:data:`CATALOGUE_TO_REASON` maps a message catalogue code to the reason
that can stand behind it; a catalogue variant never enters an SBOM, so
a variant maps like its family unless it has a reason of its own.

A test holds the catalogue's ``over-cap`` variants to their reasons.

See also: :mod:`pitloom.core.claim._vocab_outcome` (the reason and
outcome lists) and ``working-docs/design/provenance-taxonomy/reason.md``.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any, Final, Literal

from pitloom.core.claim._vocab_outcome import (
    NO_CLAIM_REASONS,
    OUTCOME_FAILED,
    OUTCOME_INCONCLUSIVE,
    OUTCOME_PARTIAL,
    OUTCOME_REFUSED,
    REASON_ACCESS_DENIED,
    REASON_ADDRESS_REFUSED,
    REASON_DIR_UNLISTABLE,
    REASON_DOWNLOAD_NETWORK_FAILED,
    REASON_DOWNLOAD_TIMEOUT,
    REASON_ENTRY_UNSUPPORTED,
    REASON_FILE_UNREADABLE,
    REASON_FORMAT_UNSUPPORTED,
    REASON_LFS_POINTER,
    REASON_NO_READER,
    REASON_NOT_CACHED,
    REASON_OUTSIDE_PROJECT,
    REASON_OVER_DATASET_HASH_SIZE,
    REASON_OVER_HUB_FETCH_LIMIT,
    REASON_OVER_HUB_TIMEOUT,
    REASON_OVER_LICENSE_FILE_LIMIT,
    REASON_OVER_MODEL_EXTRACT_SIZE,
    REASON_OVER_READER_FIELD_LIMIT,
    REASON_OVER_READER_MODEL_LIMIT,
    REASON_OVER_SIZE_NUMBER_LIMIT,
    REASON_READER_NOT_RUN,
    REASON_SOURCE_MALFORMED,
    REASON_TOOL_FAILED,
    REASON_TOOL_INCOMPATIBLE,
    REASON_TOOL_MISSING,
    REASON_TOOL_NOT_APPLICABLE,
    REASON_WEIGHTS_UNDECODED,
    REASONS,
)

__all__ = [
    "CATALOGUE_TO_REASON",
    "REASON_CLASSES",
    "REASON_TO_CLASS",
    "ReasonClass",
    "reason_class",
    "reason_class_problem",
    "record_class_problem",
    "reasons_of_class",
    "reasons_of_outcome",
]

ReasonClass = Literal[
    "fault", "limit", "policy", "denied", "reference", "unable", "inconclusive"
]

#: The seven classes, in the order of the design page.
REASON_CLASSES: Final[tuple[ReasonClass, ...]] = (
    "fault",
    "limit",
    "policy",
    "denied",
    "reference",
    "unable",
    "inconclusive",
)

#: The class of each reason, the no-claim reasons included.
REASON_TO_CLASS: Final[Mapping[str, ReasonClass]] = MappingProxyType(
    {
        REASON_OVER_DATASET_HASH_SIZE: "limit",
        REASON_OVER_MODEL_EXTRACT_SIZE: "limit",
        REASON_OVER_SIZE_NUMBER_LIMIT: "limit",
        REASON_DOWNLOAD_TIMEOUT: "limit",
        REASON_DOWNLOAD_NETWORK_FAILED: "fault",
        REASON_LFS_POINTER: "reference",
        REASON_FILE_UNREADABLE: "fault",
        REASON_DIR_UNLISTABLE: "fault",
        REASON_READER_NOT_RUN: "policy",
        REASON_TOOL_MISSING: "unable",
        REASON_ACCESS_DENIED: "denied",
        REASON_TOOL_INCOMPATIBLE: "unable",
        REASON_OVER_HUB_TIMEOUT: "limit",
        # Ruled 2026-12-09 (reason.md, step 9 Q18).
        REASON_OVER_HUB_FETCH_LIMIT: "limit",
        REASON_ADDRESS_REFUSED: "policy",
        REASON_OVER_READER_FIELD_LIMIT: "limit",
        REASON_OVER_READER_MODEL_LIMIT: "limit",
        REASON_SOURCE_MALFORMED: "fault",
        REASON_FORMAT_UNSUPPORTED: "unable",
        # Model provenance: Pitloom does not perform the
        # operation that turns the stored bytes into the weights; it has
        # no reader for the format.
        REASON_WEIGHTS_UNDECODED: "unable",
        REASON_NO_READER: "unable",
        REASON_NOT_CACHED: "policy",
        REASON_TOOL_FAILED: "fault",
        REASON_TOOL_NOT_APPLICABLE: "unable",
        REASON_ENTRY_UNSUPPORTED: "unable",
        REASON_OVER_LICENSE_FILE_LIMIT: "limit",
        REASON_OUTSIDE_PROJECT: "policy",
        # A source read that gave no claim (ruled 2026-12-24).
        **dict.fromkeys(NO_CLAIM_REASONS, "inconclusive"),
    }
)

#: The reason behind a message catalogue code, where one can stand behind
#: a recorded outcome. A test holds the keys to the catalogue and the
#: values to the reasons. ``library-missing`` and ``license-db-missing``
#: are the "tool missing" cases of the design page. Of ``over-cap`` only
#: a variant named for a setting of the run record has a reason (O-9,
#: O-12); the bare code is that of many limits, so a licence file over one
#: (``over-license-file-limit``) and a Hub limit are not listed.
CATALOGUE_TO_REASON: Final[Mapping[str, str]] = MappingProxyType(
    {
        "over-cap/dataset-hash-size": REASON_OVER_DATASET_HASH_SIZE,
        "over-cap/model-extract-size": REASON_OVER_MODEL_EXTRACT_SIZE,
        "over-cap/reader-field-limit": REASON_OVER_READER_FIELD_LIMIT,
        "over-cap/reader-model-limit": REASON_OVER_READER_MODEL_LIMIT,
        "over-cap/size-number-limit": REASON_OVER_SIZE_NUMBER_LIMIT,
        "access-denied": REASON_ACCESS_DENIED,
        "download-timeout": REASON_DOWNLOAD_TIMEOUT,
        "download-network-failed": REASON_DOWNLOAD_NETWORK_FAILED,
        "lfs-pointer": REASON_LFS_POINTER,
        "file-unreadable": REASON_FILE_UNREADABLE,
        "file-unreadable/outside-project": REASON_OUTSIDE_PROJECT,
        "file-unreadable/outside-repository": REASON_OUTSIDE_PROJECT,
        "dir-unlistable": REASON_DIR_UNLISTABLE,
        "library-missing": REASON_TOOL_MISSING,
        "license-db-missing": REASON_TOOL_MISSING,
        "no-reader": REASON_NO_READER,
    }
)


#: The reasons ``refused`` may not carry: each is held to another outcome.
_PINNED_ELSEWHERE: Final[frozenset[str]] = frozenset(
    {REASON_NO_READER, REASON_WEIGHTS_UNDECODED}
)


def reason_class(reason: str) -> ReasonClass | None:
    """The class of *reason*, or ``None`` when it is not a reason."""
    return REASON_TO_CLASS.get(reason)


def reason_class_problem(
    reason: str | None, written: str | None, *, no_reason: bool = False
) -> str | None:
    """The code of what is wrong with the class *written* beside *reason*,
    else ``None``: a reason of a closed list with no class or another, or a
    class with no reason. A reason this version does not know is not
    checked; *no_reason* says *reason* is a known value that is no reason
    (a conclusion's own), so it takes no class."""
    expected = None if reason is None else reason_class(reason)
    if expected is not None:
        if written is None:
            return "reason-class-missing"
        return None if written == expected else "reason-class-wrong"
    if written is not None and (reason is None or no_reason):
        return "reason-class-without-reason"
    return None


def record_class_problem(
    reason: str | None, record: Mapping[Any, object], *, no_reason: bool = False
) -> str | None:
    """:func:`reason_class_problem` of the ``reason_class`` of the JSON
    object *record*; one that is no string is ``reason-class-malformed``."""
    written = record.get("reason_class")
    if "reason_class" in record and not isinstance(written, str):
        return "reason-class-malformed"
    return reason_class_problem(
        reason,
        written if isinstance(written, str) else None,
        no_reason=no_reason,
    )


def reasons_of_class(class_name: str) -> tuple[str, ...]:
    """The reasons of a class, in :data:`~pitloom.core.claim._vocab.REASONS`
    order, then that of the no-claim reasons (none for an unknown class)."""
    listed = (*REASONS, *NO_CLAIM_REASONS)
    return tuple(r for r in listed if REASON_TO_CLASS.get(r) == class_name)


def reasons_of_outcome(outcome: str) -> tuple[str, ...]:
    """The reasons an outcome may carry: ``refused`` and ``failed`` the
    reasons of a source that gave nothing, ``inconclusive`` those of a
    source read that gave no claim, ``partial`` a limit's (the class
    ``limit``, a model reader's field limit among them), that of an entry
    Pitloom does not support, a part in a form Pitloom does not interpret
    (``format-unsupported``) or weights whose stored bytes Pitloom does
    not turn into the weights (``weights-undecoded``; basis.md, "Outcome
    of a source"), any other outcome none.

    Two reasons are pinned to one outcome each (owner, 2026-12-21):
    ``no-reader`` to ``failed`` and ``weights-undecoded`` to ``partial``
    (reason-model-provenance.md)."""
    if outcome == OUTCOME_FAILED:
        return tuple(r for r in REASONS if r != REASON_WEIGHTS_UNDECODED)
    if outcome == OUTCOME_REFUSED:
        return tuple(r for r in REASONS if r not in _PINNED_ELSEWHERE)
    if outcome == OUTCOME_INCONCLUSIVE:
        return NO_CLAIM_REASONS
    if outcome == OUTCOME_PARTIAL:
        return (
            *reasons_of_class("limit"),
            REASON_ENTRY_UNSUPPORTED,
            REASON_FORMAT_UNSUPPORTED,
            REASON_WEIGHTS_UNDECODED,
        )
    return ()
