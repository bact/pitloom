# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Encoders for SPDX 3 metadata provenance.

See also: :mod:`pitloom.assemble.spdx3.provenance` for annotation builders and
emission, :mod:`pitloom.assemble.spdx3._provenance_minimal` for the entries
the ``minimal`` detail keeps, and
:func:`pitloom.core.provenance.parse_provenance_value`.
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from typing import Any, NamedTuple, Protocol, runtime_checkable

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import COMMENT, StatementEscapes
from pitloom.assemble.spdx3._provenance_comment import build_provenance_comment
from pitloom.assemble.spdx3._provenance_minimal import comment_provenance, is_dataset
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import (
    FIELDS_KIND,
    FIELDS_SCHEMA_V2,
    SOURCE_OUTCOME_KEY,
    STAND_IN_MAP,
    ClaimText,
    SourceOutcome,
    claim_record,
    outcome_string,
    parse_claim_string,
)
from pitloom.core.claim.class_problems import blocking
from pitloom.core.claim.entry import ClaimEntry, StandInText
from pitloom.core.internal_error import InternalError
from pitloom.core.provenance import provenance_record
from pitloom.core.untrusted_text import (
    escape_display_controls,
    escape_display_controls_in_json,
    escape_lone_surrogates_in,
    holds_display_escape,
)
from pitloom.export.spdx3_json import require_spdx_id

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

    For a ``fields`` provenance statement, an enrichment statement and a
    ``conflict/1`` record only. Never the artifact-metadata statement, which
    keeps the text as read (it is what undoes this escape), nor a
    statement naming elements by an ``spdxId`` a fragment gave (a
    unification statement): such an id may hold a control, and must stay
    as the fragment spells it. The escape walks every string, a conflict
    record's ``ref`` too: that is an id the build minted
    (:func:`~pitloom.core.models.generate_spdx_id`, its controls
    percent-encoded) or an SPDX individual's IRI, so it holds no control
    character and nothing changes.

    A lone surrogate, which no UTF-8 text can hold, is written as text
    first (:func:`~pitloom.core.untrusted_text.escape_lone_surrogates_in`,
    on a copy: *statement* is the caller's)."""
    held, _ = escape_lone_surrogates_in(copy.deepcopy(statement))
    text = canonical_json(held)
    shown = escape_display_controls_in_json(text)
    return DisplayStatement(shown, shown != text)


def provenance_escaped(
    provenance: dict[str, str], outcomes: Sequence[SourceOutcome] = ()
) -> bool:
    """Whether a source string of *provenance*, or the string of one of
    *outcomes*, holds a control escaped when it was built (a file or key
    name, :func:`~pitloom.core.provenance.sanitize_provenance_text`): the
    escape a later display pass cannot see, since it finds nothing to
    change. The one test for the statement and the comment written from it
    (:func:`~pitloom.core.untrusted_text.holds_display_escape`)."""
    texts = [*provenance.values(), *map(outcome_string, outcomes)]
    return any(holds_display_escape(text) for text in texts)


def write_provenance_comment(
    subject: spdx3.Element,
    provenance: dict[str, str],
    escapes: StatementEscapes | None,
    outcomes: Sequence[SourceOutcome] = (),
) -> None:
    """Add *provenance* and the source *outcomes* to *subject*'s comment as
    its provenance lines
    (:func:`~pitloom.assemble.spdx3._provenance_comment.build_provenance_comment`
    of :func:`comment_provenance`, every outcome kept), when they give one,
    and note in *escapes* (``None``: nowhere) a comment written from
    provenance that held an escape (:func:`provenance_escaped`)."""
    provenance = comment_provenance(provenance, of_dataset=is_dataset(subject))
    comment = build_provenance_comment(provenance, outcomes)
    if not comment:
        return
    subject.comment = f"{subject.comment}\n{comment}" if subject.comment else comment
    if escapes is not None and provenance_escaped(provenance, outcomes):
        escapes.note(require_spdx_id(subject), COMMENT)


def fields_statement_key(field: str) -> str:
    """*field* as :func:`display_statement` spells it as a key of a
    ``fields`` statement: what a reader of the statement looks up."""
    return escape_display_controls(field)


# pylint: disable-next=too-few-public-methods
class ProvenanceEncoder(Protocol):
    """Turns Pitloom's ``field -> source string`` map into an SPDX statement."""

    schema_id: str
    content_type: str

    def encode(
        self, provenance: dict[str, str], outcomes: Sequence[SourceOutcome] = ()
    ) -> str:
        """Return the serialised Annotation.statement body of *provenance*
        and the element's source *outcomes*."""
        raise NotImplementedError


@runtime_checkable
# pylint: disable-next=too-few-public-methods
class DisplayEscapingEncoder(Protocol):
    """A :class:`ProvenanceEncoder` that display-escapes its statement
    (:func:`display_statement`) and reports whether that changed it: what
    :class:`~pitloom.assemble.spdx3._display_text.StatementEscapes`
    collects. Optional: another encoder's text is its own, never
    escaped."""

    def encode_display(
        self, provenance: dict[str, str], outcomes: Sequence[SourceOutcome] = ()
    ) -> DisplayStatement:
        """Return the body ``encode`` writes, and whether its display
        escape changed it."""
        raise NotImplementedError  # pragma: no cover -- a protocol stub


def encode_display(
    encoder: ProvenanceEncoder,
    provenance: dict[str, str],
    outcomes: Sequence[SourceOutcome] = (),
) -> DisplayStatement:
    """*provenance* and the source *outcomes* as *encoder* writes them, and
    whether a display escape changed it (``False`` unless *encoder* is a
    :class:`DisplayEscapingEncoder`)."""
    if isinstance(encoder, DisplayEscapingEncoder):
        return encoder.encode_display(provenance, outcomes)
    return DisplayStatement(encoder.encode(provenance, outcomes), False)


def display_claims(
    statement: dict[str, Any],
    provenance: dict[str, str],
    outcomes: Sequence[SourceOutcome] = (),
) -> DisplayStatement:
    """*statement*, written from *provenance* and *outcomes*, as
    :func:`display_statement` writes it; ``escaped`` too when a string it
    was written from held an escape (:func:`provenance_escaped`): the JSON
    record of a claim is escaped when made."""
    shown = display_statement(statement)
    return DisplayStatement(
        shown.text, shown.escaped or provenance_escaped(provenance, outcomes)
    )


def claim_entry_record(field: str, text: ClaimText) -> Any:
    """The JSON record of *text*, the entry of *field*: the record of each
    claim a :class:`~pitloom.core.claim.ClaimEntry` keeps (a list for
    several), else of the claim string parsed.

    Raises:
        pitloom.core.internal_error.InternalError: *text* does not read
            whole: every claim string is Pitloom's own
            (:func:`pitloom.core.legacy_entry.claim_entry`).
    """
    if isinstance(text, ClaimEntry):
        records = [claim_record(claim) for claim in text.claims]
        if len(records) == 1:
            return records[0]
        return records
    parsed = parse_claim_string(text, field=field)
    broken = blocking(parsed.problems)
    if broken:
        codes = ", ".join(p.code for p in broken)
        raise InternalError(f"a claim string of {field!r} does not read: {codes}")
    return claim_record(parsed.claim)


def fields_statement(
    schema_url: str,
    provenance: dict[str, str],
    outcomes: Sequence[SourceOutcome] = (),
) -> dict[str, Any]:
    """*provenance* as a version 2 ``fields`` statement: each claim string
    (:class:`~pitloom.core.claim.ClaimText`) as its record under
    ``field``, each stand-in mark (:class:`~pitloom.core.claim.StandInText`)
    under ``stand_in``, every other entry parsed
    (:func:`~pitloom.core.provenance.provenance_record`: notes a list) under
    ``legacy``, and each of *outcomes*, in order, as its string
    (:func:`~pitloom.core.claim.outcome_string`) in the list
    ``source_outcome``; an empty map or list left out."""
    claims: dict[str, Any] = {}
    legacy: dict[str, Any] = {}
    stand_ins: dict[str, str] = {}
    for field, src in provenance.items():
        if isinstance(src, ClaimText):
            claims[field] = claim_entry_record(field, src)
        elif isinstance(src, StandInText):
            stand_ins[field] = src.technique
        else:
            legacy[field] = provenance_record(src)
    statement: dict[str, Any] = {"schema": schema_url, "kind": FIELDS_KIND}
    if claims:
        statement["field"] = claims
    if legacy:
        statement["legacy"] = legacy
    if stand_ins:
        statement[STAND_IN_MAP] = stand_ins
    if outcomes:
        statement[SOURCE_OUTCOME_KEY] = [outcome_string(o) for o in outcomes]
    return statement


# pylint: disable-next=too-few-public-methods
class PitloomV2Encoder:
    """Pitloom's own JSON schema (the default): a ``fields/2`` statement,
    the claims under ``field``, the entries of the areas not yet written
    in the claim form under ``legacy`` and the source outcomes under
    ``source_outcome`` (:func:`fields_statement`)."""

    schema_id = "pitloom/2"
    schema_url = FIELDS_SCHEMA_V2
    content_type = "application/json"

    def encode(
        self, provenance: dict[str, str], outcomes: Sequence[SourceOutcome] = ()
    ) -> str:
        return self.encode_display(provenance, outcomes).text

    def encode_display(
        self, provenance: dict[str, str], outcomes: Sequence[SourceOutcome] = ()
    ) -> DisplayStatement:
        statement = fields_statement(self.schema_url, provenance, outcomes)
        return display_claims(statement, provenance, outcomes)


_ENCODERS: dict[str, ProvenanceEncoder] = {
    PitloomV2Encoder.schema_id: PitloomV2Encoder(),
}

DEFAULT_SCHEMA_ID = PitloomV2Encoder.schema_id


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
