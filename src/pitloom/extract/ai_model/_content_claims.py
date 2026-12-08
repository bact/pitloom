# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of a model reader.

The content facts a reader derives (a parameter count, a sum of tensor
elements or one weight per feature; an array's length; an archive's member
count) are written in the claim form by
:func:`~pitloom.core.legacy_entry.record_claim`. Every other value a reader
records (a key of the file read as it is, a code looked up, a version
decoded) is a typed claim printed as today's entry
(:func:`model_claim`, :func:`record_key_claims`). Each facet is spelt here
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
    record_legacy_claim,
)
from pitloom.core.model_parameters import PARAMETER_COUNT_PROVENANCE_KEY

__all__ = [
    "ARCHIVE_FIELD",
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
    "record_format_implied",
    "record_key_claims",
    "record_looked_up",
    "record_measured_claim",
    "record_model_claim",
    "tensor_sum_claim",
]

#: The ``Field`` text of the archive's listing (``archive_contents``), an
#: entry of today's form; the member count's claim has no location.
ARCHIVE_FIELD = "ZIP archive structure"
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
    field: str,
    label: str,
    location: str | tuple[str, ...] | None,
    text: str | None = None,
) -> tuple[cm.Claim, LegacyForm]:
    """The claim that the model file *label* states *field* at *location*
    (``originator``, ``declared``, read), and the form of today's entry:
    ``Field`` *text*, else the location.

    The pair goes to :func:`~pitloom.core.legacy_entry.record_legacy_claim`;
    a claim with other facets is made from it by
    :func:`dataclasses.replace`."""
    claim = stated_claim(field, content_source(label, location))
    if text is None:
        return claim, PLAIN_FORM
    return claim, LegacyForm(field=text)


def record_model_claim(
    provenance: dict[str, str],
    field: str,
    label: str,
    location: str | tuple[str, ...] | None,
    text: str | None = None,
) -> None:
    """Record :func:`model_claim` in *provenance* under *field*, as today's
    entry.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.legacy_claim_entry`.
    """
    record_legacy_claim(provenance, *model_claim(field, label, location, text))


def record_key_claims(
    provenance: dict[str, str],
    field_name: str,
    keys: Iterable[str],
    label: str,
    *,
    location: Callable[[str], str],
    text: Callable[[str], str] | None = None,
) -> None:
    """Record, for each of *keys* in sorted order, the claim that the model
    file *label* states ``<field_name>.<key>`` at ``location(key)``, as
    today's entry with ``Field`` ``text(key)`` (else the location): the
    claim form of
    :func:`~pitloom.extract._extract_utils.record_dict_field_provenance`.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.legacy_claim_entry`.
    """
    # Sorted: the source's own key order (a file header, a JSON object)
    # must not change the output bytes.
    for key in sorted(keys, key=str):
        shown = None
        if text is not None:
            shown = text(key)
        claim, form = model_claim(f"{field_name}.{key}", label, location(key), shown)
        record_legacy_claim(provenance, claim, form)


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
    provenance: dict[str, str],
    field: str,
    source: cm.SourceRef,
    technique: str,
    form: LegacyForm,
) -> None:
    """Record in *provenance*, as today's entry of *form*, the claim that
    Pitloom measured *field* from *source* by *technique*
    (:func:`measured_claim`).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.legacy_claim_entry`.
    """
    record_legacy_claim(provenance, measured_claim(field, source, technique), form)


def record_looked_up(
    provenance: dict[str, str],
    field: str,
    label: str,
    location: str,
    form: LegacyForm | None = None,
) -> None:
    """Record that *field* is the word for a code the file *label* stores
    at *location* (``args/model``): looked up, not read as written. Today's
    entry is *form*, else one that names the place with a dot.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.legacy_claim_entry`.
    """
    if form is None:
        form = LegacyForm(field=location.replace("/", "."))
    source = content_source(label, location)
    record_measured_claim(provenance, field, source, cm.TECHNIQUE_CODE_LOOKUP, form)


def record_format_implied(
    provenance: dict[str, str], field: str, label: str, location: str, text: str
) -> None:
    """Record that *field* is what the format implies for the value the
    file *label* holds at *location*, which states no such value; today's
    entry has ``Field`` *text*.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.legacy_claim_entry`.
    """
    claim = inferred_claim(
        field, content_source(label, location), TECHNIQUE_FORMAT_IMPLIED
    )
    record_legacy_claim(
        provenance, claim, LegacyForm(field=text, method="derived_from_format")
    )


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
