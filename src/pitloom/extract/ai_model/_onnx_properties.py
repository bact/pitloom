# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The properties of an ONNX model and the typed claims of the fields the
ONNX reader records, printed as today's entries.

A location is an address in the ONNX notation (ruled 2026-12-09): the
field names of ``onnx.proto`` joined by ``/`` from the ``ModelProto``
(``/graph/name``), an entry of a repeated field by its index
(``/metadata_props/2/value``). The ``Field`` text of today's entry
(``graph.name``, ``metadata_props.model_author``) is passed through
:class:`~pitloom.core.legacy_entry.LegacyForm`.

See also: :mod:`pitloom.extract.ai_model.onnx` (the reader) and
:mod:`pitloom.extract.ai_model._content_claims`.
"""

from __future__ import annotations

import dataclasses
import logging
from typing import Any

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import record_scalar_property
from pitloom.core.field_origin import split_claim
from pitloom.core.legacy_entry import LegacyForm, record_legacy_claim
from pitloom.core.model_originators import (
    COMMA_LIST_METHOD,
    ORIGINATOR_PARTS_CAP,
    ORIGINATOR_PARTS_SKIPPED,
    ORIGINATORS_PROVENANCE_KEY,
    originator_names_cut,
)
from pitloom.extract.ai_model._content_claims import (
    content_source,
    measured_claim,
    model_claim,
    record_key_claims,
)
from pitloom.logging_config import one_line
from pitloom.messages import emit
from pitloom.messages.files import warn_over_cap
from pitloom.messages.model_fields import (
    MODEL_FIELD_CONFLICT,
    ONNX_REPEATED_LINE,
)

__all__ = [
    "onnx_properties",
    "record_read",
    "record_version",
    "resolve_onnx_license",
    "resolve_onnx_originators",
]

# The ONNX reader's logger: a warning here is the reader's.
log = logging.getLogger("pitloom.extract.ai_model.onnx")

# metadata_props keys sit under this prefix in properties, so a free-form
# key never collides with a field-derived one (domain, opset.<domain>)
_METADATA_PROPS_PREFIX = "metadata_props."

# Characters of a metadata_props key shown in a warning
_SHOWN_KEY_CHARS = 40

# Standard metadata_props key defined by the ONNX IR spec ("Optional Metadata"):
# https://onnx.ai/onnx/repo-docs/IR.html#optional-metadata
_MODEL_LICENSE_KEY = _METADATA_PROPS_PREFIX + "model_license"
_MODEL_AUTHOR_KEY = _METADATA_PROPS_PREFIX + "model_author"


def onnx_properties(
    model: Any, label: str, provenance: dict[str, str]
) -> tuple[dict[str, str], dict[str, int], dict[str, str]]:
    """Extract the producer, domain, opset versions, and metadata_props into
    a properties dict.

    Returns ``(properties, natives, locations)``: *natives* holds each
    opset version as the integer it is, for
    :func:`~pitloom.core.ai_metadata.source_metadata`; *locations* where
    each property is in the file: the field names of ``onnx.proto`` joined
    by ``/``, an entry of a repeated field by its index (ruled,
    ``/metadata_props/2/value``), the entry kept for a repeated key.

    ``metadata_props`` keys get the ``metadata_props.`` prefix, so they never
    collide with ``producer_name``, ``domain`` or ``opset.<domain>``. A key
    the file repeats (the ONNX checker rejects that) keeps its last value;
    one warning per file names how many keys repeat and the first few.
    """
    properties: dict[str, str] = {}
    natives: dict[str, int] = {}
    locations: dict[str, str] = {}
    for field in ("producer_name", "producer_version", "domain"):
        if getattr(model, field):
            properties[field] = getattr(model, field)
            locations[field] = f"/{field}"
    for index, opset in enumerate(model.opset_import):
        opset_domain = opset.domain if opset.domain else "ai.onnx"
        record_scalar_property(
            properties, natives, f"opset.{opset_domain}", opset.version
        )
        locations[f"opset.{opset_domain}"] = f"/opset_import/{index}/version"
    repeated: dict[str, None] = {}  # insertion-ordered set
    for index, prop in enumerate(model.metadata_props):
        key = _METADATA_PROPS_PREFIX + prop.key
        if key in properties:
            repeated[prop.key] = None
        properties[key] = prop.value
        locations[key] = f"/metadata_props/{index}/value"
    if repeated:
        _warn_repeated_keys(list(repeated))
    record_key_claims(
        provenance,
        "properties",
        properties,
        label,
        location=locations.__getitem__,
        text=str,
    )
    return properties, natives, locations


def _warn_repeated_keys(keys: list[str]) -> None:
    """One warning for every repeated ``metadata_props`` key in a file,
    naming the first few, each cut short."""
    shown = ", ".join(one_line(key, limit=_SHOWN_KEY_CHARS) for key in keys[:3])
    more = ", ..." if len(keys) > 3 else ""
    emit(
        log,
        MODEL_FIELD_CONFLICT,
        logging.WARNING,
        line=ONNX_REPEATED_LINE,
        number=len(keys),
        name=shown + more,
    )


def record_read(
    provenance: dict[str, str], field: str, label: str, location: str, text: str
) -> None:
    """Record that *field* is read at *location* of the file *label*,
    today's ``Field`` *text*."""
    record_legacy_claim(provenance, *model_claim(field, label, location, text))


def resolve_onnx_license(
    properties: dict[str, str],
    label: str,
    provenance: dict[str, str],
    locations: dict[str, str],
) -> str | None:
    """Return the ``model_license`` metadata property, if it has a value;
    its claim is read at the entry kept (*locations*)."""
    license_expr = properties.get(_MODEL_LICENSE_KEY, "").strip()
    if not license_expr:
        return None
    location = locations[_MODEL_LICENSE_KEY]
    record_read(provenance, "license", label, location, _MODEL_LICENSE_KEY)
    return license_expr


def resolve_onnx_originators(
    properties: dict[str, str],
    label: str,
    provenance: dict[str, str],
    locations: dict[str, str],
    where: str,
) -> list[str]:
    """The names in the ``model_author`` metadata property, which the IR spec
    defines as a comma-separated list; a text with a comma to split on is
    ``parsed`` with ``list-split`` and ``Change: split``, recorded today as
    ``Method: comma_list``. One ``WARNING:`` naming *where* (the model) when
    the parts bound leaves names unread."""
    text = properties.get(_MODEL_AUTHOR_KEY, "")
    names, cut = originator_names_cut(text, comma_list=True)
    if cut:
        warn_over_cap(log, ORIGINATOR_PARTS_CAP, where, ORIGINATOR_PARTS_SKIPPED)
    if not names:
        return names
    location = locations[_MODEL_AUTHOR_KEY]
    claim = model_claim(ORIGINATORS_PROVENANCE_KEY, label, location)[0]
    if "," not in text:
        record_legacy_claim(provenance, claim, LegacyForm(field=_MODEL_AUTHOR_KEY))
        return names
    claim = dataclasses.replace(
        split_claim(claim), change=cm.ChangeSteps(kinds=(cm.CHANGE_SPLIT,))
    )
    form = LegacyForm(field=_MODEL_AUTHOR_KEY, method=COMMA_LIST_METHOD)
    record_legacy_claim(provenance, claim, form)
    return names


def record_version(provenance: dict[str, str], label: str, *, is_semver: bool) -> None:
    """Record the claim of ``model_version``: decoded from a bit-packed
    SemVer (``derived``, ``packed-version``; today ``Method:
    semver_bit_packed``), else read as it is."""
    if not is_semver:
        record_read(provenance, "version", label, "/model_version", "model_version")
        return
    source = content_source(label, "/model_version")
    claim = measured_claim("version", source, cm.TECHNIQUE_PACKED_VERSION)
    form = LegacyForm(field="model_version", method="semver_bit_packed")
    record_legacy_claim(provenance, claim, form)
