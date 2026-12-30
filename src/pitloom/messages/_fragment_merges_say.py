# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Saying the lines of a fragment merge: one helper per line, each taking
the element's spdxId and the values as the merge holds them.

A value of a conflict is a ``str`` (written in quotes) or a
:class:`~pitloom.messages._field_writers.DescribedValue` the caller made
from any other value with its own describer
(:func:`pitloom.export.spdx3_describe.describe_value`): the catalogue
imports nothing of :mod:`pitloom.export`.

See also: :mod:`pitloom.messages._fragments_merge` (the entries) and
:mod:`pitloom.messages._fragments_say` (a fragment that is not merged).
"""

from __future__ import annotations

import logging

from pitloom.core.internal_error import InternalError
from pitloom.messages._emit import emit
from pitloom.messages._field_writers import DescribedValue
from pitloom.messages._fragments_merge import (
    AMBIGUOUS_REFERENCE_LINE,
    AMBIGUOUS_REFERENCES_LINE,
    COMMITS_KEPT_LINE,
    CONCLUSION_DROPPED_LINE,
    CONCLUSION_REPLACED_LINE,
    ENTRY_CONFLICT_LINE,
    FRAGMENT_CONFLICT,
    FRAGMENT_CONFLICT_RUN_RECORD,
    FRAGMENT_HASH_CONFLICT,
    FRAGMENT_ID_CONFLICT,
    FRAGMENT_ID_CONFLICT_REFERENCE,
    GENERATED_REPLACED_LINE,
    GENERATED_VALUE_CONFLICT,
    HASH_CONFLICT_LINE,
    ID_NO_COMMON_DIGEST_LINE,
    ID_OTHER_CONTENT_LINE,
    ID_OTHER_LICENCE_LINE,
    ID_OTHER_TYPE_LINE,
    MODEL_NAME_REPLACED_LINE,
    NOT_MEASURED_DROPPED_LINE,
    PROPERTY_CONFLICT_LINE,
    RELATIONSHIP_BOTH_KEPT_BUILT_LINE,
    RELATIONSHIP_BOTH_KEPT_LINE,
    RELATIONSHIP_COMMENTS_JOINED_BUILT_LINE,
    RELATIONSHIP_COMMENTS_JOINED_LINE,
    RELATIONSHIP_CONFLICT,
    RELATIONSHIP_OTHER_LINES,
    RUN_RECORDS_DIFFER_LINE,
    RUN_RECORDS_UNWRITTEN_LINE,
)


def _value(value: object) -> str:
    """*value*, a value of a conflict, as the caller must pass it.

    Raises:
        pitloom.core.internal_error.InternalError: It is not a ``str`` (a
            :class:`~pitloom.messages._field_writers.DescribedValue` is
            one): an object's own repr can hold a memory address.
    """
    if not isinstance(value, str):
        raise InternalError(
            f"a merged {type(value).__name__} value must be described "
            "(DescribedValue) before it is said"
        )
    return value


# One keyword per field of the line.
def warn_property_conflict(
    log: logging.Logger,
    *,
    spdx_id: str,
    prop: str,
    kept: str | DescribedValue,
    dropped: str | DescribedValue,
    key: str | None = None,
) -> None:
    """The one ``WARNING:`` on *log* for the element *spdx_id*'s property
    *prop* (its Python name, ``from_``, or the document's) holding *kept*,
    which a later source states as *dropped* (``fragment-conflict``); with
    *key*, of that key of a dictionary property."""
    kept_text, dropped_text = _value(kept), _value(dropped)
    if key is None:
        emit(
            log,
            FRAGMENT_CONFLICT,
            logging.WARNING,
            line=PROPERTY_CONFLICT_LINE,
            spdx_id=spdx_id,
            property=prop,
            kept=kept_text,
            dropped=dropped_text,
        )
        return
    emit(
        log,
        FRAGMENT_CONFLICT,
        logging.WARNING,
        line=ENTRY_CONFLICT_LINE,
        spdx_id=spdx_id,
        property=prop,
        entry_key=key,
        kept=kept_text,
        dropped=dropped_text,
    )


def warn_commits_kept(
    log: logging.Logger, *, spdx_id: str, prop: str, number: int, kept: str
) -> None:
    """The ``WARNING:`` on *log* for the element *spdx_id*, which holds SWHIDs
    of *number* commits, *kept* the first, while its location, the property
    *prop*, does not name exactly one of them (``fragment-conflict``)."""
    emit(
        log,
        FRAGMENT_CONFLICT,
        logging.WARNING,
        line=COMMITS_KEPT_LINE,
        spdx_id=spdx_id,
        property=prop,
        number=number,
        kept=_value(kept),
    )


# One keyword per field of the line.
def warn_id_conflict(
    log: logging.Logger,
    *,
    spdx_id: str,
    element_type: str,
    holder_type: str,
    new_id: str,
    hash_algorithm: str | None,
) -> None:
    """The one ``WARNING:`` on *log* for an element of *element_type* that
    wants the id *spdx_id*, held by an element of *holder_type*, and is
    given *new_id* (``fragment-id-conflict``): another type, or, with
    *hash_algorithm*, the same type with digests of that algorithm that
    share no value, or, with neither, two licences (elements of one licence
    type) or two packages with no algorithm in common."""
    if hash_algorithm is None and holder_type == element_type:
        of_licences = element_type.startswith("simplelicensing_")
        emit(
            log,
            FRAGMENT_ID_CONFLICT,
            logging.WARNING,
            line=ID_OTHER_LICENCE_LINE if of_licences else ID_NO_COMMON_DIGEST_LINE,
            spdx_id=spdx_id,
            element_type=element_type,
            new_id=new_id,
        )
        return
    if hash_algorithm is None:
        emit(
            log,
            FRAGMENT_ID_CONFLICT,
            logging.WARNING,
            line=ID_OTHER_TYPE_LINE,
            spdx_id=spdx_id,
            element_type=element_type,
            holder_type=holder_type,
            new_id=new_id,
        )
        return
    emit(
        log,
        FRAGMENT_ID_CONFLICT,
        logging.WARNING,
        line=ID_OTHER_CONTENT_LINE,
        spdx_id=spdx_id,
        element_type=element_type,
        hash_algorithm=hash_algorithm,
        new_id=new_id,
    )


# One keyword per field of the line.
def warn_hash_conflict(
    log: logging.Logger,
    *,
    spdx_id: str,
    element_type: str,
    name: str,
    digest: str,
    other_digest: str,
) -> None:
    """The one ``WARNING:`` on *log* for the element *spdx_id* of
    *element_type* named *name* with SHA-256 *digest*, where another of
    that type and name states *other_digest* (``fragment-hash-conflict``)."""
    emit(
        log,
        FRAGMENT_HASH_CONFLICT,
        logging.WARNING,
        line=HASH_CONFLICT_LINE,
        spdx_id=spdx_id,
        element_type=element_type,
        name=name,
        digest=digest,
        other_digest=other_digest,
    )


def say_generated_value_replaced(
    log: logging.Logger,
    *,
    spdx_id: str,
    prop: str,
    kept: str | DescribedValue,
    dropped: str | DescribedValue,
) -> None:
    """The one ``INFO:`` on *log* for the base model *spdx_id*'s property
    *prop*, generated from the model file as *dropped*, which a fragment
    replaces with *kept* (``generated-value-conflict``)."""
    emit(
        log,
        GENERATED_VALUE_CONFLICT,
        logging.INFO,
        line=GENERATED_REPLACED_LINE,
        spdx_id=spdx_id,
        property=prop,
        kept=_value(kept),
        dropped=_value(dropped),
    )


def say_model_name_replaced(
    log: logging.Logger,
    *,
    spdx_id: str,
    kept: str | DescribedValue,
    dropped: str | DescribedValue,
) -> None:
    """The one ``INFO:`` on *log* for the base model *spdx_id* whose name
    *dropped* is replaced by *kept*, the one the fragments agree on
    (``generated-value-conflict``)."""
    emit(
        log,
        GENERATED_VALUE_CONFLICT,
        logging.INFO,
        line=MODEL_NAME_REPLACED_LINE,
        spdx_id=spdx_id,
        kept=_value(kept),
        dropped=_value(dropped),
    )


def say_conclusion_replaced(
    log: logging.Logger, *, spdx_id: str, kept: str, dropped: str
) -> None:
    """The one ``INFO:`` on *log* for the package *spdx_id*, for which
    Pitloom concluded the licence *dropped* and a fragment concludes *kept*
    (``generated-value-conflict``)."""
    emit(
        log,
        GENERATED_VALUE_CONFLICT,
        logging.INFO,
        line=CONCLUSION_REPLACED_LINE,
        spdx_id=spdx_id,
        kept=kept,
        dropped=dropped,
    )


def say_conclusion_dropped(log: logging.Logger, *, spdx_id: str, dropped: str) -> None:
    """The one ``INFO:`` on *log* for the model *spdx_id*, for which Pitloom
    concluded the licence *dropped* and none any more, as a fragment declares
    one that differs (``generated-value-conflict``)."""
    emit(
        log,
        GENERATED_VALUE_CONFLICT,
        logging.INFO,
        line=CONCLUSION_DROPPED_LINE,
        spdx_id=spdx_id,
        dropped=dropped,
    )


def say_relationship_comments_joined(
    log: logging.Logger, *, spdx_id: str, other_id: str, merge: bool
) -> None:
    """The one ``INFO:`` on *log* for the relationship *spdx_id*, kept, that
    *other_id* restates with another comment, now joined on it
    (``relationship-conflict``); *merge*: in a fragment merge, else in one
    build."""
    emit(
        log,
        RELATIONSHIP_CONFLICT,
        logging.INFO,
        line=(
            RELATIONSHIP_COMMENTS_JOINED_LINE
            if merge
            else RELATIONSHIP_COMMENTS_JOINED_BUILT_LINE
        ),
        spdx_id=spdx_id,
        reference=other_id,
    )


def say_relationship_both_kept(
    log: logging.Logger, *, spdx_id: str, other_id: str, prop: str, merge: bool
) -> None:
    """The one ``INFO:`` on *log* for the relationship *spdx_id* that
    *other_id* restates with another value of *prop*, or for the reason
    *prop* (``RELATIONSHIP_UNSAID``, ``RELATIONSHIP_NOTES``): both kept
    (``relationship-conflict``); *merge* as
    :func:`say_relationship_comments_joined`'s."""
    line = RELATIONSHIP_OTHER_LINES[merge].get(prop)
    if line is not None:
        emit(
            log,
            RELATIONSHIP_CONFLICT,
            logging.INFO,
            line=line,
            spdx_id=spdx_id,
            reference=other_id,
        )
        return
    emit(
        log,
        RELATIONSHIP_CONFLICT,
        logging.INFO,
        line=RELATIONSHIP_BOTH_KEPT_LINE
        if merge
        else RELATIONSHIP_BOTH_KEPT_BUILT_LINE,
        spdx_id=spdx_id,
        reference=other_id,
        property=prop,
    )


def say_not_measured_dropped(
    log: logging.Logger, *, spdx_id: str, prop: str, provenance_field: str
) -> None:
    """The one ``INFO:`` on *log* for the element *spdx_id* whose property
    *prop* now holds a value, so the ``not-measured`` provenance entry of
    *provenance_field* is dropped (``generated-value-conflict``)."""
    emit(
        log,
        GENERATED_VALUE_CONFLICT,
        logging.INFO,
        line=NOT_MEASURED_DROPPED_LINE,
        spdx_id=spdx_id,
        property=prop,
        provenance_field=provenance_field,
    )


def say_run_records_differ(
    log: logging.Logger, spdx_id: str, number: int, written: bool
) -> None:
    """The ``INFO:`` of a merge with *number* elements in the scopes of run
    records that differ, naming the first of them, *spdx_id*
    (``fragment-conflict/run-record``); *written* false for those whose
    hashes get no entry."""
    emit(
        log,
        FRAGMENT_CONFLICT_RUN_RECORD,
        logging.INFO,
        line=RUN_RECORDS_DIFFER_LINE if written else RUN_RECORDS_UNWRITTEN_LINE,
        spdx_id=spdx_id,
        number=number,
    )


# One keyword per field of the line.
def warn_ambiguous_reference(
    log: logging.Logger,
    *,
    spdx_id: str,
    taken: str,
    other: str,
    number: int,
    both: bool = False,
) -> None:
    """The one ``WARNING:`` on *log* for the id *spdx_id* of *number*
    elements, to which an input that holds none refers: taken as *taken*,
    not *other*, one of the rest, or with *both* as either
    (``fragment-id-conflict/reference``)."""
    emit(
        log,
        FRAGMENT_ID_CONFLICT_REFERENCE,
        logging.WARNING,
        line=AMBIGUOUS_REFERENCES_LINE if both else AMBIGUOUS_REFERENCE_LINE,
        spdx_id=spdx_id,
        number=number,
        reference=taken,
        other_id=other,
    )
