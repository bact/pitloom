# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Evidence levels of a recorded fact, and the one writer of their provenance
segment.

A fact is ``measured_stat`` (taken from the file system without reading),
``measured_read`` (computed by reading; written as no segment at all),
``declared`` (stated by metadata, not checked), ``lower_bound`` (a read stopped
at its limit) or ``not_measured`` (not safe to read, nothing declared).

:func:`evidence_segment` returns the ``Evidence:`` (and ``Reason:``) part of a
``"Source: X | Field: Y | Method: Z | Evidence: E | Reason: R"`` provenance
string; :func:`pitloom.core.provenance.parse_provenance_value` reads it back
under :data:`EVIDENCE_KEY` and :data:`REASON_KEY`.

:class:`Fact` is a value with its level and source, and writes its own
provenance through :func:`evidence_segment`; :func:`count_fact` makes one of
a byte size or count within Rule 3's bound; :func:`record_fact` records one
in an element's provenance by the levels' precedence, and
:func:`record_stated` adds what the sources stated without replacing it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Generic, TypeVar

from pitloom.core import claim
from pitloom.core.internal_error import InternalError
from pitloom.core.provenance import (
    parse_provenance_value,
    provenance_source,
    sanitize_provenance_text,
)

T = TypeVar("T")

MEASURED_STAT = "measured_stat"
MEASURED_READ = "measured_read"
DECLARED = "declared"
LOWER_BOUND = "lower_bound"
NOT_MEASURED = "not_measured"

EVIDENCE_LEVELS: frozenset[str] = frozenset(
    {MEASURED_STAT, MEASURED_READ, DECLARED, LOWER_BOUND, NOT_MEASURED}
)

#: Keys of the parsed provenance dict.
EVIDENCE_KEY = "evidence"
REASON_KEY = "reason"

#: The reason code of a fact over a setting's limit: ``over-`` and the
#: setting's name in the run record with ``_`` as ``-``
#: (:mod:`pitloom.core.run_settings`); the catalogue says it as the variant
#: of ``over-cap`` named for that setting
#: (:data:`pitloom.core.claim.CATALOGUE_TO_REASON`). A dataset not hashed
#: over ``max-dataset-hash-bytes``; a size or count over the largest
#: integer canonical JSON writes.
OVER_DATASET_HASH_SIZE = "over-dataset-hash-size"
OVER_SIZE_NUMBER_LIMIT = "over-size-number-limit"
#: The reason codes of a fact whose file could not be read, or whose
#: directory could not be listed: the codes of the catalogue's messages too
#: (:data:`pitloom.messages.files.FILE_UNREADABLE`,
#: :data:`pitloom.messages.files.DIR_UNLISTABLE`).
FILE_UNREADABLE = "file-unreadable"
DIR_UNLISTABLE = "dir-unlistable"
#: The reason codes of a fact whose download did not finish in time, or
#: failed: the codes of the catalogue's messages too
#: (:data:`pitloom.messages.network.DOWNLOAD_TIMEOUT`,
#: :data:`pitloom.messages.network.DOWNLOAD_FAILED`). No writer yet.
DOWNLOAD_TIMEOUT = "download-timeout"
DOWNLOAD_FAILED = "download-network-failed"

#: Provenance field names of the facts a ``not_measured`` entry stands in
#: for: the hash (``verifiedUsing``) of a file, dataset or model, and a
#: dataset's size (``dataset_datasetSize``, ``DatasetMetadata.byte_size``).
VERIFIED_USING_FIELD = "verified_using"
BYTE_SIZE_FIELD = "byte_size"

#: Why a fact is ``not_measured``; a code is never free text, so it cannot
#: carry untrusted input into an SBOM. A reason the message catalogue has a
#: message for is that message's code (``lfs-pointer``), or the reason a
#: code of the catalogue maps to (``over-cap/dataset-hash-size``), kept a
#: literal here (``tests/messages/test_drift_sources.py`` holds them).
REASON_CODES: frozenset[str] = frozenset(
    {
        OVER_DATASET_HASH_SIZE,
        OVER_SIZE_NUMBER_LIMIT,
        DOWNLOAD_TIMEOUT,
        DOWNLOAD_FAILED,
        "lfs-pointer",
        FILE_UNREADABLE,
        DIR_UNLISTABLE,
    }
)


def evidence_segment(level: str, reason: str | None = None) -> str:
    """The provenance segment for an evidence *level*: ``"Evidence: <level>"``,
    or ``"Evidence: not_measured | Reason: <code>"``. The only writer.

    Raises:
        pitloom.core.internal_error.InternalError: *level* is not one of the
            levels, *reason* is not in :data:`REASON_CODES`, a *reason* comes
            with any level but ``not_measured``, or ``not_measured`` comes
            without one.
    """
    if level not in EVIDENCE_LEVELS:
        raise InternalError(f"unknown evidence level: {level!r}")
    if reason is None:
        if level == NOT_MEASURED:
            raise InternalError("evidence level not_measured needs a reason")
        return f"Evidence: {level}"
    if level != NOT_MEASURED:
        raise InternalError(f"a reason belongs to not_measured, not {level}")
    if reason not in REASON_CODES:
        raise InternalError(f"unknown evidence reason: {reason!r}")
    return f"Evidence: {level} | Reason: {reason}"


#: Precedence of a recorded level (Rule 1): measured beats declared beats a
#: lower bound beats not_measured. An entry with no ``Evidence:`` segment is
#: a source's statement, so declared.
_RANK: dict[str, int] = {
    MEASURED_STAT: 3,
    MEASURED_READ: 3,
    DECLARED: 2,
    LOWER_BOUND: 1,
    NOT_MEASURED: 0,
}

#: The basis of the claim model each level is written as (``measured_stat``
#: and ``measured_read`` are one basis; basis.md, rule 7).
LEVEL_BASIS: Mapping[str, str] = MappingProxyType(
    {
        MEASURED_STAT: claim.MEASURED,
        MEASURED_READ: claim.MEASURED,
        DECLARED: claim.DECLARED,
        LOWER_BOUND: claim.LOWER_BOUND,
        NOT_MEASURED: claim.NOT_MEASURED,
    }
)

#: Precedence of a claim's basis, the order of :data:`_RANK` (basis.md,
#: "Precedence for content facts"): measured beats a value any other
#: asserter gave (declared, detected, inferred) beats a lower bound beats
#: not-measured.
_BASIS_RANK: dict[str, int] = {
    claim.MEASURED: 3,
    claim.DECLARED: 2,
    claim.DETECTED: 2,
    claim.INFERRED: 2,
    claim.LOWER_BOUND: 1,
    claim.NOT_MEASURED: 0,
}


def readable_basis(parsed: claim.ParsedClaim) -> str | None:
    """The basis of the claim *parsed* holds; ``None`` when its string
    could not be read whole (a problem) or gives none: a reader then
    takes its own safe default, never a guess."""
    return None if parsed.problems else parsed.claim.basis


@dataclass(frozen=True)
class Fact(Generic[T]):
    """A recorded value with its evidence level. Make one with
    :meth:`measured_read`, :meth:`measured_stat`, :meth:`declared` or
    :meth:`not_measured` (or :func:`count_fact` for a count).

    Attributes:
        value: The value; ``None`` exactly when ``not_measured``.
        level: :data:`MEASURED_READ`, :data:`MEASURED_STAT`,
            :data:`DECLARED` or :data:`NOT_MEASURED` (a lower bound needs a
            budget a fact does not carry yet).
        source: What the value was taken from (the provenance
            ``Source:``), sanitised against a forged segment; ``None``
            exactly for ``measured_read``, which writes no provenance.
        reason: Why ``not_measured``, a :data:`REASON_CODES` code; ``None``
            for every other level.

    Raises:
        pitloom.core.internal_error.InternalError: The fields do not fit
            together as above.
    """

    value: T | None
    level: str
    source: str | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.level not in _RANK or self.level == LOWER_BOUND:
            raise InternalError(f"no fact at evidence level {self.level!r}")
        evidence_segment(self.level, self.reason)  # raises on a misfit reason
        if (self.value is None) != (self.level == NOT_MEASURED):
            raise InternalError(f"a {self.level} fact: only not_measured has no value")
        if (self.source is None) != (self.level == MEASURED_READ):
            raise InternalError(
                f"a {self.level} fact: only measured_read has no source"
            )
        if self.source is not None:
            object.__setattr__(self, "source", sanitize_provenance_text(self.source))

    @classmethod
    def measured_read(cls, value: T) -> Fact[T]:
        """*value*, computed by reading the content within the caps."""
        return cls(value, MEASURED_READ)

    @classmethod
    def measured_stat(cls, value: T, source: str) -> Fact[T]:
        """*value*, taken from *source*'s file system entry unread."""
        return cls(value, MEASURED_STAT, source)

    @classmethod
    def declared(cls, value: T, source: str) -> Fact[T]:
        """*value* as *source* states it, unchecked."""
        return cls(value, DECLARED, source)

    @classmethod
    def not_measured(cls, source: str, reason: str) -> Fact[T]:
        """No value from *source*, for *reason* (a :data:`REASON_CODES`
        code)."""
        return cls(None, NOT_MEASURED, source, reason)

    def provenance(self) -> str | None:
        """The provenance entry: ``"Source: <source> | <segment>"``
        (:func:`evidence_segment`); ``None`` for ``measured_read``."""
        if self.source is None:
            return None
        segment = evidence_segment(self.level, self.reason)
        return f"{provenance_source(self.source)} | {segment}"


def count_fact(value: int, level: str, source: str, field: str) -> Fact[int]:
    """A byte size or count *value* of *source*'s *field* at the evidence
    *level* (Rule 3): up to the largest integer canonical JSON writes; past
    it, ``not_measured`` (``over-size-number-limit``) after the one
    ``WARNING:``
    of :func:`pitloom.extract.dataset.values.stated_count`. *source* names
    a ``measured_read`` fact's file in that warning and fallback only.

    Raises:
        pitloom.core.internal_error.InternalError: *value* is not an ``int``
            of zero or more (a ``bool`` is not), or *level* is
            ``not_measured``.
    """
    # extract sits above core.
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.dataset.values import stated_count

    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise InternalError(f"a count is a whole number of zero or more, not {value!r}")
    if stated_count(value, source, field) is None:
        return Fact.not_measured(source, OVER_SIZE_NUMBER_LIMIT)
    return Fact(value, level, None if level == MEASURED_READ else source)


def _entry_rank(entry: str) -> int:
    """The precedence of a provenance *entry* already recorded: of its
    ``Basis`` for a claim string (:class:`pitloom.core.claim.ClaimText`),
    of its ``Evidence`` for any other string; an entry with neither, or a
    claim string that cannot be read, ranks as declared."""
    if isinstance(entry, claim.ClaimText):
        basis = readable_basis(claim.parse_claim_string(entry, field=""))
        return _RANK[DECLARED] if basis is None else _BASIS_RANK[basis]
    level = parse_provenance_value(entry).get(EVIDENCE_KEY, DECLARED)
    return _RANK.get(level, _RANK[DECLARED])


def record_fact(
    provenance: dict[str, str],
    field: str,
    fact: Fact[T] | None,
    set_value: Callable[[T], object] | None = None,
    *,
    entry: str | None = None,
) -> None:
    """Record *fact* about *field* in an element's *provenance*, and its
    value through *set_value*, unless *field*'s entry there is of the same
    or a higher level: measured beats declared (a source's statement, an
    entry with no ``Evidence:``) beats ``not_measured``, which so never
    replaces a value. A winning fact's entry goes last (a ``measured_read``
    one writes none, so it only removes the entry it replaces); it is
    *entry* when given, for a fact still written in an older form (a Git
    LFS pointer's hash). A field with no entry is open: record a measured
    fact after the statements it may replace. Nothing for no *fact*."""
    if fact is None:
        return
    held = provenance.get(field)
    if held is not None and _RANK[fact.level] <= _entry_rank(held):
        return
    if fact.value is not None and set_value is not None:
        set_value(fact.value)
    provenance.pop(field, None)
    written = fact.provenance() if entry is None else entry
    if written is not None:
        provenance[field] = written


def record_stated(provenance: dict[str, str], stated: dict[str, str]) -> None:
    """Add the entries the sources *stated* to *provenance*, in order, each
    only where its field has none: a statement does not carry the value of
    an entry already recorded (the caller, the hash's evidence), so it never
    replaces one."""
    for field, entry in stated.items():
        provenance.setdefault(field, entry)
