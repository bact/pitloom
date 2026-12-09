# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of a model reader, written in the claim form.

The content facts a reader derives (a parameter count, a sum of tensor
elements or one weight per feature; an array's length; an archive's member
count) and every other value it records (a key of the file read as it is,
a code looked up, a version decoded) are typed claims written by
:func:`~pitloom.core.legacy_entry.record_claim`. Two kinds of entry keep
today's form: a licence's (:func:`record_licence_claim`) and one whose
location is several keys (:func:`reader_entry`). Each facet is spelt here
once.

See also: :mod:`pitloom.core.legacy_entry` and
:mod:`pitloom.extract.ai_model.parameter_count`.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterable, Sequence

from pitloom.core import claim as cm
from pitloom.core.field_origin import stated_claim
from pitloom.core.legacy_entry import (
    PLAIN_FORM,
    LegacyForm,
    claim_entry,
    legacy_claim_entry,
    record_claim,
    record_legacy_claim,
)
from pitloom.core.model_parameters import PARAMETER_COUNT_PROVENANCE_KEY

__all__ = [
    "TECHNIQUE_FORMAT_IMPLIED",
    "TECHNIQUE_LABEL_SUMMARY",
    "archive_contents_claim",
    "archive_member_count_claim",
    "array_length_claim",
    "content_source",
    "cut_claim",
    "feature_count_claim",
    "inferred_claim",
    "json_pointer",
    "keys_location",
    "measured_claim",
    "model_claim",
    "pointer_location",
    "reader_entry",
    "record_format_implied",
    "record_key_claims",
    "record_licence_claim",
    "record_looked_up",
    "record_measured_claim",
    "record_model_claim",
    "record_reader_claim",
    "tensor_sum_claim",
]

#: The technique of a value the format's rules imply (the shape of a
#: tagger's output), no value of the file.
TECHNIQUE_FORMAT_IMPLIED = "format-implied"
#: The technique of a text composed from a model's labels.
TECHNIQUE_LABEL_SUMMARY = "label-summary"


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
    """*claim* as a model reader's entry: in the claim form; in today's
    form (``Field``: the keys joined) when its location is several keys,
    which a claim string holds as one text and not as the list read.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claim_entry`.
    """
    if claim.source is not None and isinstance(claim.source.location, tuple):
        return legacy_claim_entry(claim, PLAIN_FORM)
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


def measured_claim(field: str, source: cm.SourceRef, technique: str) -> cm.Claim:
    """A claim Pitloom measured: ``sbom-tool``, ``derived``, ``measured``."""
    return cm.Claim(
        field=field,
        source=source,
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=technique,
        basis=cm.MEASURED,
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
    at *location* (``args/model``): looked up, not read as written.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claim_entry`.
    """
    source = content_source(label, location)
    record_measured_claim(provenance, field, source, cm.TECHNIQUE_CODE_LOOKUP)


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
    read at *source*."""
    return measured_claim(
        PARAMETER_COUNT_PROVENANCE_KEY, source, cm.TECHNIQUE_TENSOR_ELEMENT_SUM
    )


def feature_count_claim(source: cm.SourceRef) -> cm.Claim:
    """The parameter count as one weight per feature listed at *source*."""
    return measured_claim(
        PARAMETER_COUNT_PROVENANCE_KEY, source, cm.TECHNIQUE_ELEMENT_COUNT
    )


def array_length_claim(
    length_key: str, source: cm.SourceRef, *, declared: bool
) -> cm.Claim:
    """The length of the array at *source* as the property *length_key*:
    counted when the read reached the array's end, else (*declared*) the
    length its header states."""
    field = f"properties.{length_key}"
    if declared:
        return cm.Claim(
            field=field,
            source=source,
            asserter=cm.ORIGINATOR,
            technique=cm.TECHNIQUE_STATED_LENGTH,
            basis=cm.DECLARED,
        )
    return measured_claim(field, source, cm.TECHNIQUE_ELEMENT_COUNT)


def cut_claim(claim: cm.Claim) -> cm.Claim:
    """*claim* for a value of which only the start is kept (``Change:
    cut``)."""
    return dataclasses.replace(claim, change=cm.ChangeSteps(kinds=(cm.CHANGE_CUT,)))


def archive_contents_claim(label: str, *, cut: bool) -> cm.Claim:
    """The names of the members of the archive *label*, read from its
    listing: no location (what was listed is told by the field); *cut*:
    only the first names are kept (``Change: cut``)."""
    claim = stated_claim("properties.archive_contents", content_source(label))
    if not cut:
        return claim
    return cut_claim(claim)


def archive_member_count_claim(label: str) -> cm.Claim:
    """The count of the members of the archive *label*: no location (what
    was counted is told by the field)."""
    return measured_claim(
        "properties.archive_member_count",
        content_source(label),
        cm.TECHNIQUE_ELEMENT_COUNT,
    )
