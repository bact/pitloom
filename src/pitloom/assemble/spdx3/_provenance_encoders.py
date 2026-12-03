# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Encoders for SPDX 3 metadata provenance.

See also: :mod:`pitloom.assemble.spdx3.provenance` for annotation builders and
emission, and :func:`pitloom.core.provenance.parse_provenance_value`.
"""

from __future__ import annotations

from typing import Any, NamedTuple, Protocol, runtime_checkable

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import COMMENT, StatementEscapes
from pitloom.assemble.spdx3._provenance_comment import build_provenance_comment
from pitloom.core.canonical_json import canonical_json
from pitloom.core.evidence import EVIDENCE_KEY
from pitloom.core.internal_error import InternalError
from pitloom.core.provenance import parse_provenance_value
from pitloom.core.untrusted_text import (
    escape_display_controls,
    escape_display_controls_in_json,
    holds_display_escape,
)
from pitloom.export.spdx3_json import require_spdx_id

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


class DisplayStatement(NamedTuple):
    """An Annotation statement as written for a reader."""

    #: The statement text.
    text: str
    #: Whether it holds an invisible or bidi control escaped (the
    #: ``statement`` of a ``text-unsafe`` warning): its display escape
    #: changed it, or a provenance string it records held one already
    #: (:func:`provenance_escaped`).
    escaped: bool

    def note_into(self, escapes: StatementEscapes | None, subject: str) -> str:
        """The text, with *subject* (its Annotation's) noted in *escapes*
        when the escape changed it; ``None``: no model collects."""
        if escapes is not None and self.escaped:
            escapes.note(subject)
        return self.text


def display_statement(statement: dict[str, Any]) -> DisplayStatement:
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
    text = canonical_json(statement)
    shown = escape_display_controls_in_json(text)
    return DisplayStatement(shown, shown != text)


def provenance_escaped(provenance: dict[str, str]) -> bool:
    """Whether a source string of *provenance* holds a control escaped
    when it was built (a file or key name,
    :func:`~pitloom.core.provenance.sanitize_provenance_text`): the escape
    a later display pass cannot see, since it finds nothing to change. The
    one test for the statement and the comment written from it
    (:func:`~pitloom.core.untrusted_text.holds_display_escape`)."""
    return any(holds_display_escape(source) for source in provenance.values())


def write_provenance_comment(
    subject: spdx3.Element, provenance: dict[str, str], escapes: StatementEscapes | None
) -> None:
    """Add *provenance* to *subject*'s comment as its provenance line
    (:func:`~pitloom.assemble.spdx3._provenance_comment.build_provenance_comment`),
    when it gives one, and note in *escapes* (``None``: nowhere) a comment
    written from provenance that held an escape (:func:`provenance_escaped`)."""
    comment = build_provenance_comment(provenance)
    if not comment:
        return
    subject.comment = f"{subject.comment}\n{comment}" if subject.comment else comment
    if escapes is not None and provenance_escaped(provenance):
        escapes.note(require_spdx_id(subject), COMMENT)


def fields_statement_key(field: str) -> str:
    """*field* as :func:`display_statement` spells it as a key of a
    ``fields`` statement: what a reader of the statement looks up."""
    return escape_display_controls(field)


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


@runtime_checkable
# pylint: disable-next=too-few-public-methods
class DisplayEscapingEncoder(Protocol):
    """A :class:`ProvenanceEncoder` that display-escapes its statement
    (:func:`display_statement`) and reports whether that changed it: what
    :class:`~pitloom.assemble.spdx3._display_text.StatementEscapes`
    collects. Optional: another encoder's text is its own, never
    escaped."""

    def encode_display(self, provenance: dict[str, str]) -> DisplayStatement:
        """Return the body ``encode`` writes, and whether its display
        escape changed it."""
        raise NotImplementedError  # pragma: no cover -- a protocol stub


def encode_display(
    encoder: ProvenanceEncoder, provenance: dict[str, str]
) -> DisplayStatement:
    """*provenance* as *encoder* writes it, and whether a display escape
    changed it (``False`` unless *encoder* is a
    :class:`DisplayEscapingEncoder`)."""
    if isinstance(encoder, DisplayEscapingEncoder):
        return encoder.encode_display(provenance)
    return DisplayStatement(encoder.encode(provenance), False)


# pylint: disable-next=too-few-public-methods
class PitloomV1Encoder:
    """Pitloom's own simple JSON schema (the default)."""

    schema_id = "pitloom/1"
    schema_url = "https://pitloom.dev/provenance/fields/1"
    content_type = "application/json"

    def encode(self, provenance: dict[str, str]) -> str:
        return self.encode_display(provenance).text

    def encode_display(self, provenance: dict[str, str]) -> DisplayStatement:
        fields = {
            field: parse_provenance_value(src) for field, src in provenance.items()
        }
        envelope = {"schema": self.schema_url, "kind": "fields", "fields": fields}
        shown = display_statement(envelope)
        return DisplayStatement(
            shown.text, shown.escaped or provenance_escaped(provenance)
        )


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
