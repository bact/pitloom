# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The properties of an ONNX model and the typed claims of the fields the
ONNX reader records.

A location is an address in the ONNX notation (ruled 2026-12-09): the
field names of ``onnx.proto`` joined by ``/`` from the ``ModelProto``
(``/graph/name``), an entry of a repeated field by its index
(``/metadata_props/2/value``).

See also: :mod:`pitloom.extract.ai_model.onnx` (the reader) and
:mod:`pitloom.extract.ai_model._content_claims`.
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Mapping
from itertools import islice
from typing import Any, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim_entry import record_claim
from pitloom.core.field_conflict import broken_rules, claim_candidate
from pitloom.core.field_origin import split_claim
from pitloom.core.model_keys import PROPERTY_PREFIX, property_key
from pitloom.core.model_originators import (
    ORIGINATOR_PARTS_CAP,
    ORIGINATOR_PARTS_SKIPPED,
    ORIGINATORS_PROVENANCE_KEY,
    originator_names_cut,
)
from pitloom.core.quote_source import quote_source
from pitloom.core.source_metadata import MAX_MODEL_ENTRIES, record_scalar_property
from pitloom.extract.ai_model._content_claims import (
    content_source,
    from_stated_claim,
    mark_cut,
    model_claim,
    record_key_claims,
    record_model_claim,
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


class OnnxProperties(NamedTuple):
    """The properties of an ONNX file."""

    properties: dict[str, str]
    #: Each opset version as the integer it is, for
    #: :func:`~pitloom.core.source_metadata.source_metadata`.
    natives: dict[str, int]
    #: Where each property is in the file: the field names of ``onnx.proto``
    #: joined by ``/``, an entry of a repeated field by its index (ruled,
    #: ``/metadata_props/2/value``), the entry kept for a repeated key.
    locations: dict[str, str]
    #: One record for each repeated key whose values differ.
    conflicts: tuple[cm.ConflictRecord, ...]
    #: How many values of those keys are in no record, for the cap
    #: :data:`~pitloom.core.source_metadata.MAX_MODEL_ENTRIES` on them all.
    unlisted: int


def onnx_properties(
    model: Any, label: str, provenance: dict[str, str]
) -> OnnxProperties:
    """Extract the producer, domain, opset versions, and metadata_props into
    a properties dict.

    ``metadata_props`` keys get the ``metadata_props.`` prefix, so they never
    collide with ``producer_name``, ``domain`` or ``opset.<domain>``. A key
    the file repeats (the ONNX checker rejects that) keeps its last value,
    as protobuf does; one warning per file names how many keys repeat and
    the first few with their values, and each key whose values differ has a
    conflict record.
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
    stated: dict[str, list[tuple[str, str]]] = {}
    for index, prop in enumerate(model.metadata_props):
        key = _METADATA_PROPS_PREFIX + prop.key
        properties[key] = prop.value
        locations[key] = f"/metadata_props/{index}/value"
        stated.setdefault(prop.key, []).append((prop.value, locations[key]))
    record_key_claims(
        provenance,
        PROPERTY_PREFIX,
        properties,
        label,
        location=locations.__getitem__,
    )
    records, unlisted = _repeated_records(stated, label)
    return OnnxProperties(properties, natives, locations, records, unlisted)


def _repeated_records(
    stated: Mapping[str, list[tuple[str, str]]], label: str
) -> tuple[tuple[cm.ConflictRecord, ...], int]:
    """The record of each ``metadata_props`` key that *stated*, the values and
    locations of each, has with different values, and how many values are
    in none; the one warning for them all."""
    repeated = {key: found for key, found in stated.items() if len(found) > 1}
    if repeated:
        _warn_repeated_keys(
            {key: [value for value, _ in found] for key, found in repeated.items()}
        )
    records: list[cm.ConflictRecord] = []
    left, unlisted = MAX_MODEL_ENTRIES, 0
    for key, found in repeated.items():
        record, over = _repeated_record(key, found, label, left)
        unlisted += over
        if record is not None:
            records.append(record)
            left -= len(record.candidates) - 1
    return tuple(records), unlisted


def _repeated_record(
    key: str, found: list[tuple[str, str]], label: str, most: int
) -> tuple[cm.ConflictRecord | None, int]:
    """The conflict record of the ``metadata_props`` *key* that the file
    *label* states by each value and location of *found*: the last stands, the
    format's own reading (``source-order``: owner, step 8 Q5). It lists the
    first *most* of the others, but an empty one, which states nothing; the
    number left out is returned with it, and said in the note of the one that
    stands. ``None`` when it lists no other."""
    field = property_key(_METADATA_PROPS_PREFIX + key)
    kept, at = found[-1]
    others: dict[str, str] = {}
    for value, place in found:
        if value and value != kept:
            others.setdefault(value, place)
    listed = dict(islice(others.items(), most))
    over = len(others) - len(listed)
    note = f"{over} more value(s) of the key not listed" if over else None
    record = cm.ConflictRecord(
        field=field,
        candidates=tuple(
            claim_candidate(
                field,
                cm.Claim(
                    field=field,
                    source=content_source(label, place),
                    asserter=cm.ORIGINATOR,
                    basis=cm.DECLARED,
                    note=note if value == kept else None,
                ),
                value,
                cm.SELECTED if value == kept else cm.PASSED_OVER,
            )
            for value, place in ((kept, at), *listed.items())
        ),
        rules=((field, cm.RULE_SOURCE_ORDER),),
    )
    return (None if broken_rules(record) else record), over


def _shown(text: str) -> str:
    return one_line(text, limit=_SHOWN_KEY_CHARS)


def _shown_values(key: str, values: list[str]) -> str:
    """A repeated *key* with the value kept, then the first other one."""
    kept = values[-1]
    others = list(dict.fromkeys(value for value in values if value != kept))
    if not others:
        return f"{_shown(key)}={quote_source(_shown(kept))}"
    more = ", ..." if others[1:] else ""
    return (
        f"{_shown(key)}={quote_source(_shown(kept))}, "
        f"not {quote_source(_shown(others[0]))}{more}"
    )


def _warn_repeated_keys(keys: Mapping[str, list[str]]) -> None:
    """One warning for every repeated ``metadata_props`` key in a file, each
    with its values in file order, naming the first few, cut short."""
    shown = "; ".join(_shown_values(*item) for item in islice(keys.items(), 3))
    more = "; ..." if len(keys) > 3 else ""
    emit(
        log,
        MODEL_FIELD_CONFLICT,
        logging.WARNING,
        line=ONNX_REPEATED_LINE,
        number=len(keys),
        name=shown + more,
    )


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
    record_model_claim(provenance, cm.LICENSE_FIELD, label, location)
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
    ``parsed`` with ``list-split`` and ``Change: split``. One ``WARNING:``
    naming *where* (the model) when the parts bound leaves names unread."""
    text = properties.get(_MODEL_AUTHOR_KEY, "")
    names, cut = originator_names_cut(text, comma_list=True)
    if cut:
        warn_over_cap(log, ORIGINATOR_PARTS_CAP, where, ORIGINATOR_PARTS_SKIPPED)
    if not names:
        return names
    location = locations[_MODEL_AUTHOR_KEY]
    claim = model_claim(ORIGINATORS_PROVENANCE_KEY, label, location)
    if "," in text:
        claim = dataclasses.replace(
            split_claim(claim), change=cm.ChangeSteps(kinds=(cm.CHANGE_SPLIT,))
        )
    record_claim(provenance, claim)
    if cut:  # only the first names are kept
        mark_cut(provenance, ORIGINATORS_PROVENANCE_KEY)
    return names


def record_version(provenance: dict[str, str], label: str, *, is_semver: bool) -> None:
    """Record the claim of ``model_version``: decoded from a bit-packed
    SemVer (``derived``, ``packed-version``; ``declared``, as it rests on
    the integer the file states), else read as it is."""
    if not is_semver:
        record_model_claim(provenance, "version", label, "/model_version")
        return
    source = content_source(label, "/model_version")
    record_claim(
        provenance,
        from_stated_claim("version", source, cm.TECHNIQUE_PACKED_VERSION),
    )
