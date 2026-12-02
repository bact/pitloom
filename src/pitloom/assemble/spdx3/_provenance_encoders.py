# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Encoders for SPDX 3 metadata provenance.

See also: :mod:`pitloom.assemble.spdx3.provenance` for annotation builders and
emission, and :func:`pitloom.core.provenance.parse_provenance_value`.
"""

from __future__ import annotations

import json
from typing import Any, Protocol

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.canonical_json import canonical_json
from pitloom.core.evidence import EVIDENCE_KEY
from pitloom.core.internal_error import InternalError
from pitloom.core.provenance import parse_provenance_value
from pitloom.core.untrusted_text import (
    escape_display_controls,
    escape_display_controls_in_json,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter

#: Transparent, re-readable manifest sources.
TRANSPARENT_SOURCES: frozenset[str] = frozenset(
    {
        "pyproject.toml",
        "hatchling build backend",
        "setup.cfg",
        "setup.py",
        "wheel metadata",
        "sdist pkg-info",
        "hugging face hub",
    }
)

#: A dependency's installed copy, read for a project SBOM: a record of the
#: local environment, which need not be the artifact the SBOM describes.
INSTALLED_DEPENDENCY_SOURCE = "installed metadata"
#: A deployed package's own installed metadata (``loom env``): that copy is
#: the package the SBOM describes.
DEPLOYED_PACKAGE_SOURCE = "deployed package metadata"


def display_statement(statement: dict[str, Any]) -> str:
    """*statement* as the RFC 8785 text of an Annotation shown to a reader:
    each string, key or value, display-escaped
    (:func:`~pitloom.core.untrusted_text.escape_display_controls_in_json`),
    so text read from a model or a model card cannot reorder what a reader
    sees. Maps keyed by such text stay raw for lookups; the escape is here
    only. Two keys of one object that escape to the same text are one
    entry, the later in key order (that function's rule).

    For a ``fields`` provenance statement and an enrichment statement
    only. Never the artifact-metadata statement, which keeps the text as
    read (it is what undoes this escape), nor a statement naming elements
    by ``spdxId``."""
    return escape_display_controls_in_json(canonical_json(statement))


def display_escaped(value: Any) -> Any:
    """*value* (JSON data) with each string as :func:`display_statement`
    writes it: for a statement a builder serialises itself, as
    :func:`pitloom.assemble.spdx3.provenance.build_enrichment_annotation`
    does for its ``changes``."""
    return json.loads(display_statement({"value": value}))["value"]


def fields_statement_key(field: str) -> str:
    """*field* as :func:`display_statement` spells it as a key of a
    ``fields`` statement: what a reader of the statement looks up."""
    return escape_display_controls(field)


def add_provenance_annotation(
    exporter: Spdx3JsonExporter,
    annotation: spdx3.Annotation | None,
    provenance: dict[str, str],
    encoder: ProvenanceEncoder | None,
) -> spdx3.Annotation | None:
    """Add *annotation* (``None``: none) to *exporter*, noting whether the
    display escape changed its statement, which only :class:`PitloomV1Encoder`
    writes; another encoder's text is its own. Return it."""
    if annotation is not None:
        enc = encoder or resolve_encoder()
        exporter.add_annotation(
            annotation,
            display_escaped=isinstance(enc, PitloomV1Encoder)
            and annotation.statement != enc.statement(provenance),
        )
    return annotation


def _source_name(entry: dict[str, str]) -> str:
    """The lower-case source of a parsed provenance entry, without a
    parenthesised qualifier."""
    source = entry.get("source", "").strip().lower()
    return source.split(" (", 1)[0].strip()


def _is_high_signal(entry: dict[str, str]) -> bool:
    """Return whether a parsed field-provenance entry carries high signal: a
    method, a normalisation, a non-manifest source, or a value read from a
    field other than its own (a licence from the ``classifiers``), or an
    ``Evidence:`` segment (a fact that was not measured or only declared, which
    must survive even from a transparent source). A source naming several
    manifests (``setup.py, setup.cfg``) is a manifest read."""
    if (
        entry.get("method")
        or EVIDENCE_KEY in entry
        or entry.get("normalized-from")
        or entry.get("deprecated-license-id")
        or "classifier" in entry.get("location", "").lower()
    ):
        return True
    source = _source_name(entry)
    return not source or any(
        name.strip() not in TRANSPARENT_SOURCES for name in source.split(",")
    )


def is_license_concluded(entry: dict[str, str]) -> bool:
    """Whether a licence from the parsed provenance *entry* is concluded,
    not declared: only when its source is unknown. Every source -- a
    manifest, an in-package file (``LICENSE``, ``CITATION.cff``, a model
    card), an AI model file's own metadata, a dependency's PyPI record or
    installed metadata -- is the package's own statement, so declared,
    however it was read (a ``Method``, such as LicenseID detection of a
    ``LICENSE`` file, does not change whose statement it is).
    """
    return not _source_name(entry)


def filter_high_signal(provenance: dict[str, str]) -> dict[str, str]:
    """Return the subset of provenance whose entries are high-signal."""
    return {
        field: src
        for field, src in provenance.items()
        if _is_high_signal(parse_provenance_value(src))
    }


# pylint: disable-next=too-few-public-methods
class ProvenanceEncoder(Protocol):
    """Turns Pitloom's ``field -> source string`` map into an SPDX statement."""

    schema_id: str
    content_type: str

    def encode(self, provenance: dict[str, str]) -> str:
        """Return the serialised Annotation.statement body."""
        raise NotImplementedError


# pylint: disable-next=too-few-public-methods
class PitloomV1Encoder:
    """Pitloom's own simple JSON schema (the default)."""

    schema_id = "pitloom/1"
    schema_url = "https://pitloom.dev/provenance/fields/1"
    content_type = "application/json"

    def statement(self, provenance: dict[str, str]) -> str:
        """The ``fields`` statement text as read, before its display escape."""
        fields = {
            field: parse_provenance_value(src) for field, src in provenance.items()
        }
        envelope = {"schema": self.schema_url, "kind": "fields", "fields": fields}
        return canonical_json(envelope)

    def encode(self, provenance: dict[str, str]) -> str:
        return escape_display_controls_in_json(self.statement(provenance))


_ENCODERS: dict[str, ProvenanceEncoder] = {
    PitloomV1Encoder.schema_id: PitloomV1Encoder(),
}

DEFAULT_SCHEMA_ID = PitloomV1Encoder.schema_id


def resolve_encoder(schema_id: str | None = None) -> ProvenanceEncoder:
    """Return the encoder registered for *schema_id* (default when ``None``).

    Raises:
        pitloom.core.internal_error.InternalError: None is: a schema is
            checked when its setting is read or its ``ProvenanceConfig``
            built (:data:`~pitloom.core.provenance.KNOWN_PROVENANCE_SCHEMAS`).
    """
    key = DEFAULT_SCHEMA_ID if schema_id is None else schema_id
    try:
        return _ENCODERS[key]
    except KeyError:
        known = ", ".join(sorted(_ENCODERS))
        raise InternalError(
            f"Unknown provenance schema {key!r}; known: {known}"
        ) from None
