# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Encoders for SPDX 3 metadata provenance.

See also: :mod:`pitloom.assemble.spdx3.provenance` for annotation builders and
emission, and :func:`pitloom.core.provenance.parse_provenance_value`.
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from typing import Any, NamedTuple, Protocol, runtime_checkable

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import COMMENT, StatementEscapes
from pitloom.assemble.spdx3._provenance_agrees import with_agreement
from pitloom.assemble.spdx3._provenance_comment import build_provenance_comment
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import (
    DECLARED,
    FIELDS_KIND,
    FIELDS_SCHEMA_V2,
    KIND_BUILD_BACKEND,
    KIND_CARD,
    KIND_MANIFEST,
    KIND_REPOSITORY,
    ORIGINATOR,
    RULE_BASIS_ORDER,
    RULE_SOURCE_ORDER,
    RULE_STRENGTH,
    SOURCE_OUTCOME_KEY,
    STAND_IN_MAP,
    Claim,
    ClaimText,
    SourceOutcome,
    claim_record,
    location_text,
    outcome_string,
    parse_claim_string,
)
from pitloom.core.claim.entry import ClaimEntry, StandInText, entry_claims
from pitloom.core.claim.kind_names import KIND_COMPANION_FILE
from pitloom.core.evidence import EVIDENCE_KEY
from pitloom.core.internal_error import InternalError
from pitloom.core.provenance import parse_provenance_value, provenance_record
from pitloom.core.untrusted_text import (
    escape_display_controls,
    escape_display_controls_in_json,
    escape_lone_surrogates_in,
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

#: The source kinds of a transparent, re-readable source: a claim of one
#: of them that says nothing but where its value was stated is dropped at
#: the ``minimal`` detail (the kind does the work of the labels above for
#: the claim form; a label of that set still counts for an area not yet
#: flipped): a manifest, a build backend's reading of it, a repository's
#: card and its files, and a file beside a local model. Not
#: ``registry``: what a registry's API answers is kept.
TRANSPARENT_KINDS: frozenset[str] = frozenset(
    {
        KIND_MANIFEST,
        KIND_BUILD_BACKEND,
        KIND_CARD,
        KIND_REPOSITORY,
        KIND_COMPANION_FILE,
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


def comment_provenance(
    provenance: dict[str, str], *, of_dataset: bool = False
) -> dict[str, str]:
    """The entries of *provenance* the comment form writes: every entry of
    today's form and every stand-in mark, and of the claim strings only
    those the ``minimal`` rule keeps (:func:`_claim_is_high_signal`, for a
    dataset's element *of_dataset*), at
    every detail level: the
    ``Metadata provenance/2:`` line is the short form, the Annotation holds
    the full record. A claim a kept claim names in ``Agrees`` is kept too,
    and one that names who agrees
    (:func:`~pitloom.assemble.spdx3._provenance_agrees.with_agreement`)."""
    kept = {
        field: src
        for field, src in provenance.items()
        if not isinstance(src, ClaimText) or _claim_is_high_signal(src, of_dataset)
    }
    return with_agreement(provenance, kept)


def is_dataset(subject: spdx3.Element) -> bool:
    """Whether *subject* is the element of a dataset."""
    return isinstance(subject, spdx3.dataset_DatasetPackage)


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


def _source_name(entry: dict[str, str]) -> str:
    """The lower-case source of a parsed provenance entry, without a
    parenthesised qualifier."""
    return _label_name(entry.get("source", ""))


def _label_name(label: str) -> str:
    """*label*, a source label, lower-case and without a parenthesised
    qualifier."""
    return label.strip().lower().split(" (", 1)[0].strip()


def _names_transparent(source: str) -> bool:
    """Whether *source* (:func:`_label_name`) names one or more manifests
    (``setup.py, setup.cfg``), each of :data:`TRANSPARENT_SOURCES`."""
    return bool(source) and all(
        name.strip() in TRANSPARENT_SOURCES for name in source.split(",")
    )


def _is_classifier(location: str) -> bool:
    """Whether a value was read from the ``classifiers``, by its location."""
    return "classifier" in location.lower()


def _claim_is_high_signal(text: ClaimText, of_dataset: bool) -> bool:
    """Whether the entry *text* in the claim form carries high signal: one
    of its claims does (:func:`_one_claim_is_high_signal`), or, for an entry
    *of_dataset*, is from a card in no repository. A string that cannot be
    read whole is kept."""
    claims = entry_claims(text)
    return claims is None or any(
        _one_claim_is_high_signal(claim)
        or (of_dataset and _is_from_a_card_of_no_repository(claim))
        for claim in claims
    )


def _is_from_a_card_of_no_repository(found: Claim) -> bool:
    """Whether *found* is from a local card or dataset description file: one
    a caller named for the dataset, or a model's, so the dataset's element
    does not imply it, as a Hub dataset's does its own card."""
    source = found.source
    return source is not None and source.kind == KIND_CARD and source.container is None


def _one_claim_is_high_signal(found: Claim) -> bool:
    """Whether *found* carries high signal: anything but a plain statement
    of a transparent manifest, which is an ``originator`` claim,
    ``declared``, with no method, technique, change or superseded value, a
    source of a kind of :data:`TRANSPARENT_KINDS` (or a label of
    :data:`TRANSPARENT_SOURCES`) and not read from the ``classifiers``.
    One kept over another source's (:data:`_KEPT_RULES`) carries it: a field
    with a conflict record that chose keeps its entry."""
    source = found.source
    if source is None or _says_how(found) or found.rule in _KEPT_RULES:
        return True
    if found.asserter != ORIGINATOR or found.basis != DECLARED:
        return True
    transparent = source.kind in TRANSPARENT_KINDS or _names_transparent(
        _label_name(source.label)
    )
    return _is_classifier(location_text(source.location) or "") or not transparent


def _says_how(found: Claim) -> bool:
    """Whether *found* records how its value was got or changed: a method,
    a technique, a change or a superseded value."""
    return any(
        facet is not None
        for facet in (found.method, found.technique, found.change, found.superseded)
    )


#: The rules an entry names only when its value was kept over another
#: source's, which a conflict record holds.
_KEPT_RULES = (RULE_SOURCE_ORDER, RULE_BASIS_ORDER, RULE_STRENGTH)
#: The parsed keys that say how a value was got or changed.
_HIGH_SIGNAL_KEYS = (
    "method",
    "normalized-from",
    "narrowed-from",
    "deprecated-license-id",
)


def _is_high_signal(entry: dict[str, str]) -> bool:
    """Return whether a parsed field-provenance entry carries high signal: a
    method, a normalisation, a family narrowed to a licence, a non-manifest
    source, or a value read from a field other than its own (a licence from
    the ``classifiers``), a value kept over another source's
    (:data:`_KEPT_RULES`), or an
    ``Evidence:`` segment (a fact that was not measured or only declared, which
    must survive even from a transparent source). A source naming several
    manifests (``setup.py, setup.cfg``) is a manifest read."""
    if (
        any(entry.get(key) for key in _HIGH_SIGNAL_KEYS)
        or EVIDENCE_KEY in entry
        or _is_classifier(entry.get("location", ""))
        or entry.get("rule") in _KEPT_RULES
    ):
        return True
    return not _names_transparent(_source_name(entry))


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


def filter_high_signal(
    provenance: dict[str, str], *, of_dataset: bool = False
) -> dict[str, str]:
    """Return the subset of provenance whose entries are high-signal, by
    the form of each: a claim string (:class:`pitloom.core.claim.ClaimText`)
    by :func:`_claim_is_high_signal` (*of_dataset*: the entries are of a
    dataset's element), a stand-in mark always (Pitloom made
    the value), any other string by :func:`_is_high_signal`; and an entry
    holding a claim a kept claim names in ``Agrees``, so that no name
    dangles, or one that names who agrees
    (:func:`~pitloom.assemble.spdx3._provenance_agrees.with_agreement`)."""
    kept = {
        field: src
        for field, src in provenance.items()
        if isinstance(src, StandInText)
        or (
            _claim_is_high_signal(src, of_dataset)
            if isinstance(src, ClaimText)
            else _is_high_signal(parse_provenance_value(src))
        )
    }
    return with_agreement(provenance, kept)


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
    if parsed.problems:
        codes = ", ".join(p.code for p in parsed.problems)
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
