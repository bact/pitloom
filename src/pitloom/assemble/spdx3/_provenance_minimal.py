# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which provenance entries the ``minimal`` detail and the comment line
keep: those that say more than where a transparent source stated a value.

See also: :mod:`pitloom.assemble.spdx3._provenance_encoders` (how an entry is
written).
"""

from __future__ import annotations

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_agrees import with_agreement
from pitloom.core.claim import (
    DECLARED,
    KIND_BUILD_BACKEND,
    KIND_CARD,
    KIND_MANIFEST,
    KIND_REPOSITORY,
    ORIGINATOR,
    RULE_BASIS_ORDER,
    RULE_SOURCE_ORDER,
    RULE_STRENGTH,
    Claim,
    ClaimText,
    location_text,
)
from pitloom.core.claim.entry import StandInText, entry_claims
from pitloom.core.claim.kind_names import KIND_COMPANION_FILE
from pitloom.core.evidence import EVIDENCE_KEY
from pitloom.core.provenance import parse_provenance_value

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


def comment_provenance(
    provenance: dict[str, str], *, of_dataset: bool = False
) -> dict[str, str]:
    """The entries of *provenance* the comment form writes: every entry of
    today's form and every stand-in mark, and of the claim strings only
    those the ``minimal`` rule keeps (:func:`_claim_is_high_signal`, for a
    dataset's element *of_dataset*), at every detail level: the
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
    not declared: only when the entry names no source (a licence with no
    entry at all is declared, which the caller tells). Every source -- a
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
