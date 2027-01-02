# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read an SPDX 3 JSON-LD SBOM for ``id import``.

See also: :mod:`pitloom.id_registry._registry` (``IdRegistry.import_sbom``),
:mod:`pitloom.id_registry._harvest` (what is done with the elements).
"""

from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom._sbom_format import read_given_sbom
from pitloom.core.internal_error import reraise_internal
from pitloom.core.spdx_object_set import PitloomObjectSet
from pitloom.id_registry._harvest import _sorted_by_spdx_id
from pitloom.messages import CodedValueError, emit
from pitloom.messages.files import AGAIN_IMPORT
from pitloom.messages.fragments import SBOM_INVALID, SBOM_UNREADABLE_LINE
from pitloom.messages.text import JSON_MALFORMED_BOM

log = logging.getLogger(__name__)

__all__ = ["document_id", "read_sbom_objects"]


def read_sbom_objects(sbom_path: Path) -> list[Any]:
    """The objects of the SBOM at *sbom_path*, sorted by ``spdxId``
    (:func:`~pitloom.id_registry._harvest._sorted_by_spdx_id`).

    Raises:
        pitloom.messages.CodedFileNotFoundError: Nothing is at *sbom_path*,
            or not a regular file (``input-not-found``).
        pitloom.messages.CodedValueError: It is refused as ``embed-wheel
            --sbom`` refuses it (:func:`~pitloom._sbom_format.read_given_sbom`:
            ``file-unreadable``, ``over-cap``, ``json-malformed``,
            ``sbom-wrong-format``, ``sbom-invalid`` for an ``@graph`` that
            is not a list of objects); ``sbom-invalid`` too for one the
            SPDX 3 deserialiser refuses. Each names *sbom_path*.

    An SBOM that starts with a UTF-8 byte order mark is read without it,
    with one ``WARNING:`` (``json-malformed/bom``), as ``embed-wheel --sbom``
    reads it.
    """
    object_set = PitloomObjectSet()
    given = read_given_sbom(sbom_path, again=AGAIN_IMPORT)
    if given.dropped_bom:
        emit(log, JSON_MALFORMED_BOM, logging.WARNING, file=sbom_path)
    raw = io.BytesIO(given.text.encode("utf-8"))
    try:
        spdx3.JSONLDDeserializer().read(raw, object_set)
    except MemoryError:  # the machine's, not the SBOM's
        raise
    # The deserialiser raises TypeError, ValueError and others on content it
    # cannot follow (an object with no type): all are the SBOM's.
    except Exception as exc:
        reraise_internal(exc)
        raise CodedValueError(
            SBOM_INVALID, line=SBOM_UNREADABLE_LINE, file=sbom_path, failure=exc
        ) from exc
    return _sorted_by_spdx_id(object_set)


def document_id(sorted_objects: list[Any]) -> str | None:
    """The id of the first ``SpdxDocument`` of *sorted_objects*, or
    ``None`` (none, or one with no id)."""
    document = next(
        (o for o in sorted_objects if isinstance(o, spdx3.SpdxDocument)), None
    )
    return str(document.spdxId) if document is not None and document.spdxId else None
