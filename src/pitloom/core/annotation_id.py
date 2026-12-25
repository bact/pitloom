# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The id of an Annotation that holds one of Pitloom's records:
``<document>#Annotation-<kind>-<n>``, one count per kind, the word being the
``kind`` of the record's statement (:func:`annotation_id`).

A record a merge writes or moves onto the merged document has a content
digest in place of the number (:func:`content_annotation_id`), so the order
of the fragments does not change it. :func:`statement_kind` reads the kind
back, for a merge that gives a record a new id.

Every writer mints its id here; ``tests/test_annotation_id_sites.py`` holds
that, but for an Annotation that is no such record (another tool's, or one of
0.25.x), which a merge that renames it names ``Annotation-<n>``.

See also: :func:`pitloom.core.models.generate_spdx_id` (the count).
"""

from __future__ import annotations

import hashlib
import json
from typing import Final

from pitloom.core.claim import CONFLICT_KIND, FIELDS_KIND, RUN_KIND, SCHEMA_BASE
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.core.models import generate_spdx_id

__all__ = [
    "RECORD_KINDS",
    "annotation_id",
    "annotation_id_prefix",
    "content_annotation_id",
    "statement_kind",
]

#: The ``kind`` of every statement Pitloom writes in an Annotation.
RECORD_KINDS: Final = frozenset(
    {
        FIELDS_KIND,
        RUN_KIND,
        CONFLICT_KIND,
        "artifact-metadata",
        "enrichment",
        "unification",
    }
)

_DIGEST_CHARS: Final = 16


def annotation_id_prefix(kind: str) -> str:
    """``Annotation-<kind>``, what the ids of the records of *kind* start with.

    Raises:
        pitloom.core.internal_error.InternalError: *kind* is none of
            :data:`RECORD_KINDS`.
    """
    if kind not in RECORD_KINDS:
        raise InternalError(f"no Annotation record is of the kind {kind!r}")
    return f"Annotation-{kind}"


def annotation_id(kind: str, doc_name: str, doc_uuid: str) -> str:
    """The next id of a record of *kind* in the document of *doc_name* and
    *doc_uuid*, counted for that kind alone.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`annotation_id_prefix`.
    """
    return generate_spdx_id(annotation_id_prefix(kind), doc_name, doc_uuid)


def content_annotation_id(document_id: str, kind: str, content: str) -> str:
    """The id of a record of *kind* that a merge puts on the document
    *document_id*, from the SHA-256 of *content*: equal content, one id.
    *content* tells the record from every other of its kind, so it is the
    element's id where the statement does not say which element it is of.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`annotation_id_prefix`.
    """
    digest = hashlib.sha256(content.encode("utf-8", "surrogatepass")).hexdigest()
    return f"{document_id}#{annotation_id_prefix(kind)}-{digest[:_DIGEST_CHARS]}"


def statement_kind(statement: str | None) -> str | None:
    """The kind of the Pitloom record *statement* is, else ``None``: another
    tool's statement, or one that cannot be read. An element's statement in a
    fragment is outside text, so a kind Pitloom does not write is none, and so
    is one whose schema is of another kind."""
    try:
        read = json.loads(statement or "")
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    if not isinstance(read, dict):
        return None
    schema, kind = read.get("schema"), read.get("kind")
    if not isinstance(schema, str) or not isinstance(kind, str):
        return None
    fits = kind in RECORD_KINDS and schema.startswith(f"{SCHEMA_BASE}{kind}/")
    return kind if fits else None
