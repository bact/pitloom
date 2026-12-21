# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of a model reader, written in the claim form.

The content facts of a reader (a parameter count, a sum of tensor
elements or the feature count a header states; an array's length; an
archive's member count) and every other value it records (a key of the
file read as it is, a code looked up, a version decoded) are typed claims
written by
:func:`~pitloom.core.legacy_entry.record_claim`; one whose location is
several keys keeps its claim, so its record holds them as a list
(:func:`reader_entry`). A licence's entry keeps today's form
(:func:`record_licence_claim`). Each facet is spelt here once.

A value Pitloom derived is ``measured`` when Pitloom read or counted the
things themselves (:func:`measured_claim`: the entries of an array each
met by the read, the members an archive lists, a file's first bytes) and
``declared`` when it computed the value from what the file states
(:func:`from_stated_claim`: tensor shapes, a code, a packed integer); one
helper decides (:func:`~pitloom.core.claim.derived_basis.derived_basis`).
A count the file states and Pitloom takes as it is, counting nothing, is
the file's own statement (:func:`stated_count_claim`: ``originator``,
``stated-count``, ``declared``).

See also: :mod:`pitloom.core.legacy_entry` and
:mod:`pitloom.extract.ai_model.parameter_count`.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterable, Sequence

from pitloom.core import claim as cm
from pitloom.core.claim.derived_basis import derived_basis
from pitloom.core.claim.outcome_names import REASON_OVER_READER_FIELD_LIMIT
from pitloom.core.claim.technique_names import TECHNIQUE_FORMAT_IMPLIED
from pitloom.core.claim.text_edit import cut_claim_text
from pitloom.core.field_origin import stated_claim
from pitloom.core.legacy_entry import (
    PLAIN_FORM,
    LegacyForm,
    claim_entry,
    claims_entry,
    record_claim,
    record_legacy_claim,
)
from pitloom.core.model_keys import ARCHIVE_CONTENT_PROPERTY, property_key
from pitloom.core.model_parameters import PARAMETER_COUNT_PROVENANCE_KEY

__all__ = [
    "archive_contents_claim",
    "archive_member_count_claim",
    "array_length_claim",
    "content_source",
    "cut_claim",
    "feature_count_claim",
    "from_stated_claim",
    "inferred_claim",
    "json_pointer",
    "keys_location",
    "mark_cut",
    "measured_claim",
    "model_claim",
    "not_measured_count_claim",
    "pointer_location",
    "reader_entry",
    "record_format_implied",
    "record_key_claims",
    "record_licence_claim",
    "record_looked_up",
    "record_measured_claim",
    "record_model_claim",
    "record_reader_claim",
    "stated_count_claim",
    "tensor_sum_claim",
]


def content_source(
    label: str, location: str | tuple[str, ...] | None = None
) -> cm.SourceRef:
    """The file named *label* (as read), and where in it a value was read:
    one key, or the keys of a value read from several (a tuple)."""
    return cm.SourceRef(label=label, kind=cm.KIND_ARTIFACT_CONTENT, location=location)


def keys_location(keys: Sequence[str]) -> str | tuple[str, ...]:
    """The location of a value read from *keys* (at least one) of one file:
    one key as a string, several as a tuple in the order read
    (``source.md``, rule 4)."""
    if len(keys) == 1:
        return keys[0]
    return tuple(keys)


def json_pointer(*parts: str) -> str:
    """*parts* as a JSON Pointer (RFC 6901): each after a ``/``, with
    ``~`` written ``~0`` and ``/`` written ``~1``."""
    return "".join("/" + p.replace("~", "~0").replace("/", "~1") for p in parts)


def pointer_location(part: str, *keys: str) -> str:
    """Where the value at *keys* of the JSON document *part* (a member, an
    attribute) is: the part, ``#`` and a JSON Pointer
    (``config.json#/config/name``)."""
    return f"{part}#{json_pointer(*keys)}"


def model_claim(
    field: str, label: str, location: str | tuple[str, ...] | None
) -> cm.Claim:
    """The claim that the model file *label* states *field* at *location*
    (``originator``, ``declared``, read). A claim with other facets is made
    from it by :func:`dataclasses.replace`."""
    return stated_claim(field, content_source(label, location))


def reader_entry(claim: cm.Claim) -> str:
    """*claim* as a model reader's entry in the claim form: one that keeps
    the claim (:func:`~pitloom.core.legacy_entry.claims_entry`) when its
    location is several keys, so the record holds them as a list.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claim_entry`.
    """
    if claim.source is not None and isinstance(claim.source.location, tuple):
        return claims_entry(claim)
    return claim_entry(claim)


def record_reader_claim(provenance: dict[str, str], claim: cm.Claim) -> None:
    """Write *claim* in *provenance* under its field, as
    :func:`reader_entry` gives it.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claim_entry`.
    """
    provenance[claim.field] = reader_entry(claim)


def record_model_claim(
    provenance: dict[str, str],
    field: str,
    label: str,
    location: str | tuple[str, ...] | None,
) -> None:
    """Record :func:`model_claim` in *provenance* under *field*
    (:func:`record_reader_claim`).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claim_entry`.
    """
    record_reader_claim(provenance, model_claim(field, label, location))


def record_licence_claim(
    provenance: dict[str, str], label: str, location: str, text: str | None = None
) -> None:
    """Record that the model file *label* states its ``license`` at
    *location*, as today's entry with ``Field`` *text* (else the location):
    a licence's written form changes with every licence's (wiring step 7).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.legacy_claim_entry`.
    """
    form = PLAIN_FORM if text is None else LegacyForm(field=text)
    record_legacy_claim(provenance, model_claim("license", label, location), form)


def record_key_claims(
    provenance: dict[str, str],
    field_name: str,
    keys: Iterable[str],
    label: str,
    *,
    location: Callable[[str], str],
) -> None:
    """Record, for each of *keys* in sorted order, the claim that the model
    file *label* states ``<field_name>.<key>`` at ``location(key)``.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claim_entry`.
    """
    # Sorted: the source's own key order (a file header, a JSON object)
    # must not change the output bytes.
    for key in sorted(keys, key=str):
        record_model_claim(provenance, f"{field_name}.{key}", label, location(key))


def _derived_claim(
    field: str, source: cm.SourceRef, technique: str, inputs: Iterable[str]
) -> cm.Claim:
    """A claim of a value Pitloom derived (``sbom-tool``, ``derived``) from
    things of the bases *inputs*: its basis is the weakest of them."""
    return cm.Claim(
        field=field,
        source=source,
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=technique,
        basis=derived_basis(inputs),
    )


def measured_claim(field: str, source: cm.SourceRef, technique: str) -> cm.Claim:
    """A claim of what Pitloom itself read or counted at *source*, the
    things and not a statement of them: ``sbom-tool``, ``derived``,
    ``measured``."""
    return _derived_claim(field, source, technique, (cm.MEASURED,))


def from_stated_claim(field: str, source: cm.SourceRef, technique: str) -> cm.Claim:
    """A claim of a value Pitloom computed from what the file states at
    *source* (a sum of stated shapes, the word for a stored code, a
    version unpacked from a stored integer; what the statement is about
    was not read): ``sbom-tool``, ``derived``, ``declared``. A stated
    count taken as it is is no computation: :func:`stated_count_claim`."""
    return _derived_claim(field, source, technique, (cm.DECLARED,))


def stated_count_claim(field: str, source: cm.SourceRef) -> cm.Claim:
    """A claim of a count the file states at *source* and Pitloom takes
    as it is, the things counted not read: the file's own statement
    (``originator``, ``stated-count``, ``declared``, no method)."""
    return cm.Claim(
        field=field,
        source=source,
        asserter=cm.ORIGINATOR,
        technique=cm.TECHNIQUE_STATED_COUNT,
        basis=cm.DECLARED,
    )


def record_measured_claim(
    provenance: dict[str, str], field: str, source: cm.SourceRef, technique: str
) -> None:
    """Record in *provenance* the claim that Pitloom measured *field* from
    *source* by *technique* (:func:`measured_claim`).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claim_entry`.
    """
    record_claim(provenance, measured_claim(field, source, technique))


def record_looked_up(
    provenance: dict[str, str], field: str, label: str, location: str
) -> None:
    """Record that *field* is the word for a code the file *label* stores
    at *location* (``args/model``): looked up, not read as written, and
    resting on the code the file states (``declared``).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claim_entry`.
    """
    source = content_source(label, location)
    record_claim(provenance, from_stated_claim(field, source, cm.TECHNIQUE_CODE_LOOKUP))


def record_format_implied(
    provenance: dict[str, str], field: str, label: str, location: str
) -> None:
    """Record that *field* is what the format implies for the value the
    file *label* holds at *location*, which states no such value.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claim_entry`.
    """
    source = content_source(label, location)
    record_claim(provenance, inferred_claim(field, source, TECHNIQUE_FORMAT_IMPLIED))


def inferred_claim(field: str, source: cm.SourceRef, technique: str) -> cm.Claim:
    """A claim Pitloom composed from what *source* holds, which states no
    such value: ``sbom-tool``, ``synthesized``, ``inferred``."""
    return cm.Claim(
        field=field,
        source=source,
        asserter=cm.SBOM_TOOL,
        method=cm.SYNTHESIZED,
        technique=technique,
        basis=cm.INFERRED,
    )


def tensor_sum_claim(source: cm.SourceRef) -> cm.Claim:
    """The parameter count as the sum of the elements of the tensor shapes
    the file states at *source*: the tensors themselves are not read, so
    the count rests on the shapes (``declared``)."""
    return from_stated_claim(
        PARAMETER_COUNT_PROVENANCE_KEY, source, cm.TECHNIQUE_TENSOR_ELEMENT_SUM
    )


def feature_count_claim(source: cm.SourceRef) -> cm.Claim:
    """The parameter count as the feature count a header states at
    *source*, one weight per feature: the features are not read and
    nothing is counted (:func:`stated_count_claim`)."""
    return stated_count_claim(PARAMETER_COUNT_PROVENANCE_KEY, source)


def array_length_claim(
    length_key: str, source: cm.SourceRef, *, walked: bool
) -> cm.Claim:
    """The length of the array at *source* as the property *length_key*.

    Counted by Pitloom (``sbom-tool``, ``element-count``, ``measured``)
    when the read met every element (*walked*). Any other length is the
    count the array's head states, taken as it is
    (:func:`stated_count_claim`): elements passed as one block, or a read
    that did not reach the array's end."""
    field = property_key(length_key)
    if walked:
        return measured_claim(field, source, cm.TECHNIQUE_ELEMENT_COUNT)
    return stated_count_claim(field, source)


def cut_claim(claim: cm.Claim) -> cm.Claim:
    """*claim* for a value of which only the start is kept (``Change:
    cut``)."""
    return dataclasses.replace(claim, change=cm.ChangeSteps(kinds=(cm.CHANGE_CUT,)))


def mark_cut(provenance: dict[str, str], key: str) -> None:
    """Say on the claim *provenance* holds for *key*, if any, that only
    the start of its value is kept (``cut`` as the last step of its
    ``Change``,
    :func:`~pitloom.core.claim.text_edit.cut_claim_text`)."""
    entry = provenance.get(key)
    if isinstance(entry, cm.ClaimText):
        provenance[key] = cut_claim_text(entry)


def not_measured_count_claim(
    source: cm.SourceRef,
    reason: str = REASON_OVER_READER_FIELD_LIMIT,
    note: str | None = None,
) -> cm.Claim:
    """The parameter count Pitloom did not sum from the tensor shapes at
    *source*: ``not-measured``, for *reason* (by default
    ``over-reader-field-limit``: a limit of the reader on one part of the
    file left it unread or uncounted), *note* naming the part."""
    return dataclasses.replace(
        tensor_sum_claim(source), basis=cm.NOT_MEASURED, reason=reason, note=note
    )


def archive_contents_claim(label: str, *, cut: bool) -> cm.Claim:
    """The names of the members of the archive *label*, read from its
    listing: no location (what was listed is told by the field); *cut*:
    only the first names are kept (``Change: cut``)."""
    claim = stated_claim(property_key(ARCHIVE_CONTENT_PROPERTY), content_source(label))
    if not cut:
        return claim
    return cut_claim(claim)


def archive_member_count_claim(label: str) -> cm.Claim:
    """The count of the members of the archive *label*: no location (what
    was counted is told by the field)."""
    return measured_claim(
        property_key("archive_member_count"),
        content_source(label),
        cm.TECHNIQUE_ELEMENT_COUNT,
    )
