# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The files of the user site, under ``docs/provenance/``: what a schema
marker and a term's address resolve to (step 9, Q4 A and Q19 B).

* ``<kind>/<version>/index.md``, the page at a marker's address, and
  ``schema.json`` beside it, at the ``$id`` of the schema: one of each
  for each schema that has a marker (a source outcome has none);
* ``terms/<term>.md``, one page per term, at
  ``.../provenance/terms/<term>``, and ``terms/index.md``;
* ``index.md``, the list of the markers.

Every path follows from the schemas and the registries, so a new marker
version or word moves or adds a file with no name typed here. No page
links into ``working-docs/``.

See also: :mod:`scripts.claim_schemas.pages` (the internal pages).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from pitloom.core import claim as cm
from scripts.claim_schemas.layout import json_text
from scripts.claim_schemas.pages import count, page, table, wrap
from scripts.claim_schemas.parts import Schema
from scripts.claim_schemas.terms import UNWRITTEN, Term, vocabularies

__all__ = ["SCHEMA_FILE", "UNWRITTEN_MARK", "published"]

#: The file of a schema, beside the page of its marker.
SCHEMA_FILE: Final = "schema.json"
#: What the page of a word of :data:`~scripts.claim_schemas.terms.UNWRITTEN`
#: says of it, as ``docs/metadata-provenance-terms.md`` does.
UNWRITTEN_MARK: Final = "*Not written by Pitloom.*"
_INDEX: Final = "index.md"

#: The user page that says what the statement of each kind holds, as a
#: link from ``docs/``.
_EXPLAINED: Final[Mapping[str, str]] = {
    "fields": "metadata-provenance.md#content-facts-the-claim-form",
    "run": "metadata-provenance-run-record.md",
    "conflict": "metadata-provenance-project.md#conflicts",
    "unification": "fragments.md",
    "enrichment": ("metadata-provenance-model-claims.md#what-an-enrichment-run-added"),
    "artifact-metadata": "metadata-provenance-artifact-metadata.md",
}

#: What a word of each vocabulary says.
_ABOUT: Final[Mapping[str, str]] = {
    "asserter": "who says a value",
    "basis": "what a value rests on",
    "basis-reserved": "a basis kept for later use, which no claim can have yet",
    "candidate-status": "what became of a candidate of a conflict",
    "change-kind": "how a recorded value differs from the one in the source",
    "conclusion-rule": "the rule by which a licence was concluded",
    "eligibility-rule": "why a candidate was shut out before any selection",
    "grade": "how far two values of a conflict are apart",
    "method-class": "what Pitloom did to get a value from the source",
    "no-claim-reason": "why a source that was read gave no claim",
    "no-conclusion-reason": "why nothing was concluded",
    "outcome": "what happened when Pitloom went to a source",
    "reason": "why there is no value, or why a source gave less than it holds",
    "reason-class": "the group a reason belongs to",
    "selection-rule": "the rule by which one candidate was selected",
    "source-kind": "what kind of thing a source is",
    "stand-in-technique": "how a value that no source gave was made up",
    "technique": "the exact procedure that got a value",
    "value-strength": "what kind of statement a source makes; never written",
}


def _sentence(text: str) -> str:
    """*text* begun with a capital and ended with a full stop."""
    text = text[:1].upper() + text[1:]
    return text if text.endswith(".") else f"{text}."


def _marker_page(schema: Schema, marker: str) -> str:
    """The page at *marker*, ``docs/provenance/<kind>/<version>/``."""
    kind, _version = marker.removeprefix(cm.SCHEMA_BASE).split("/")
    explained = _EXPLAINED.get(kind)
    if explained is None:
        raise ValueError(f"no user page is named for the statement kind {kind}")
    title = schema["title"].removeprefix("Pitloom provenance: ")
    said = [
        f"A statement that names the marker `{marker}` is of this form. "
        f"[{SCHEMA_FILE}]({SCHEMA_FILE}) is its JSON Schema (draft 2020-12).",
        "The schema checks the shape of a statement, not every rule of it. "
        "Each closed list is open in it, so that a word added later is "
        "accepted: the words of this version are in [the "
        "terms](../../terms/index.md). The pages follow the development "
        "version of Pitloom.",
    ]
    return page(
        f"{marker.removeprefix(cm.SCHEMA_BASE)}: {title}",
        f"[every schema](../../{_INDEX}) and [what the statement "
        f"holds](../../../{explained}).",
        *(wrap(text) for text in said),
    )


def _term_page(name: str, found: list[tuple[str, Term]]) -> str:
    """The page of *name*, a word of each vocabulary of *found*."""
    blocks: list[list[str]] = []
    for vocabulary, term in found:
        about = _ABOUT.get(vocabulary)
        if about is None or term.definition is None:
            raise ValueError(f"{vocabulary} {name}: no definition or no subject")
        blocks.append(wrap(f"A word of `{vocabulary}`: {about}."))
        blocks.append(wrap(_sentence(term.definition)))
        if name in UNWRITTEN.get(vocabulary, ()):
            blocks.append([UNWRITTEN_MARK])
        if term.group:
            label = "Reason class" if vocabulary == "reason" else "Method"
            blocks.append([f"{label}: [`{term.group}`]({term.group}.md)."])
    see_also = (
        f"[every term]({_INDEX}) and [Metadata provenance, "
        "terms](../../metadata-provenance-terms.md)."
    )
    return page(name, see_also, *blocks)


def _term_index(terms: Mapping[str, list[tuple[str, Term]]]) -> str:
    listed = table(
        ["Term", "Word of"],
        (
            [f"[`{name}`]({name}.md)", ", ".join(f"`{v}`" for v, _ in found)]
            for name, found in sorted(terms.items())
        ),
    )
    said = f"{count(len(terms), 'term')}, sorted."
    see_also = f"[the schemas](../{_INDEX})."
    return page("Provenance terms", see_also, wrap(said), listed)


def _index(markers: Mapping[str, Schema]) -> str:
    listed = table(
        ["Marker", "Statement", "Schema"],
        (
            [
                f"[`{short}`]({short}/{_INDEX})",
                schema["title"].removeprefix("Pitloom provenance: "),
                f"[{SCHEMA_FILE}]({short}/{SCHEMA_FILE})",
            ]
            for short, schema in sorted(markers.items())
        ),
    )
    said = (
        "A provenance statement in an SBOM names its form by a marker, the "
        f"address `{cm.SCHEMA_BASE}` and the kind and version below. "
        "A record marked `conflict/1` has no schema here: older releases wrote "
        "it, and this version still writes it for a library caller's list "
        "with provenance text it does not recognise."
    )
    return page(
        "Provenance schemas and terms",
        "[the terms](terms/index.md) and [Metadata "
        "provenance](../metadata-provenance.md).",
        wrap(said),
        listed,
    )


def published(schemas: Mapping[str, Schema]) -> dict[str, str]:
    """Every file of ``docs/provenance/`` by its path under it, ``/``
    between its parts; *schemas*, the schema files by their names.

    Raises:
        ValueError: A schema of a kind with no user page named, or a term
            with no definition.
    """
    markers: dict[str, Schema] = {}
    files: dict[str, str] = {}
    for schema in schemas.values():
        address = schema.get("$id")
        if address is None:
            continue
        marker = address.removesuffix(f"/{SCHEMA_FILE}")
        short = marker.removeprefix(cm.SCHEMA_BASE)
        markers[short] = schema
        files[f"{short}/{SCHEMA_FILE}"] = json_text(schema)
        files[f"{short}/{_INDEX}"] = _marker_page(schema, marker)
    terms: dict[str, list[tuple[str, Term]]] = {}
    for vocabulary in vocabularies():
        for term in vocabulary.terms:
            terms.setdefault(term.name, []).append((vocabulary.name, term))
    for name, found in terms.items():
        files[f"terms/{name}.md"] = _term_page(name, found)
    files[f"terms/{_INDEX}"] = _term_index(terms)
    files[_INDEX] = _index(markers)
    return files
