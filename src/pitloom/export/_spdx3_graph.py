# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``@graph`` of an SPDX 3 JSON-LD document as written: lone surrogates
escaped, duplicate creation infos and same-content elements folded, a
duplicate ``spdxId`` refused, relationships described on request, and a
deterministic element order.

See also: :mod:`pitloom.export.spdx3_json` (the exporter that runs these, in
:meth:`~pitloom.export.spdx3_json.Spdx3JsonExporter.to_json`).
"""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any

from pitloom.core.internal_error import InternalError
from pitloom.core.license_individuals import INDIVIDUAL_BY_COMPACT_NAME
from pitloom.core.rfc8785_text import rfc8785_text
from pitloom.core.untrusted_text import (
    escape_display_controls_in_license_text,
    escape_lone_surrogates,
    escape_lone_surrogates_in_elements,
)
from pitloom.export.spdx3_describe import describe_graph_element
from pitloom.messages.text import (
    warn_element_surrogates,
    warn_lone_surrogates,
    warn_same_spelling,
    warn_text_unsafe,
)

log = logging.getLogger(__name__)

# Lower value = earlier in @graph. Types not listed here get priority 4.
# Order rationale:
#   0 CreationInfo  -- blank node referenced by every element; must resolve first
#   1 SpdxDocument  -- document envelope; carries profileConformance for validation
#   2 Bom           -- Core profile BOM root (base class of software_Sbom)
#   3 software_Sbom -- Software profile BOM; root element pointer and sbomType
_GRAPH_TYPE_PRIORITY: dict[str, int] = {
    "CreationInfo": 0,
    "SpdxDocument": 1,
    "Bom": 2,
    "software_Sbom": 3,
}


def escape_lone_surrogates_in_graph(graph: list[dict[str, Any]]) -> None:
    """Every lone surrogate in *graph*, which no UTF-8 output can hold,
    written as text (``\\udcff``), with one ``WARNING:`` naming the least
    element changed (a file by its name, ``FILE=``, before any other by its
    ``spdxId``, ``ELEMENT=``): the one place every surface's SBOM passes, so
    a name read from anywhere (a non-UTF-8 POSIX file name) is covered.
    Registry keys come from the on-disk spelling, not from this text. A name
    that reads as that of another element of the same type once written so is
    said too (a model and its own directory are named alike)."""
    names = {
        (str(e.get("type")), e["name"]): str(e.get("spdxId"))
        for e in graph
        if isinstance(e.get("name"), str)
    }
    changed = escape_lone_surrogates_in_elements(graph)
    clashes = sorted(
        (escape_lone_surrogates(name), names[(kind, escape_lone_surrogates(name))])
        for kind, name in names
        if escape_lone_surrogates(name) != name
        and (kind, escape_lone_surrogates(name)) in names
    )
    if clashes:
        warn_same_spelling(log, file=clashes[0][0], spdx_id=clashes[0][1])
    if not changed:
        return
    first = min(changed, key=lambda found: (not found.is_file, found.label))
    if first.is_file:
        warn_lone_surrogates(log, file=first.label)
    else:
        warn_element_surrogates(log, spdx_id=first.label)


def graph_sort_key(element: dict[str, Any]) -> tuple[int, str, str]:
    """Return a deterministic sort key for a @graph element.

    Primary key: type-priority tier (see _GRAPH_TYPE_PRIORITY).
    Secondary key: spdxId or @id, lexicographic -- puts root Package-1 before
    Package-2, etc., and gives stable order within every other type.
    Tertiary key: JCS canonical form of the element, used only when two
    elements share the same priority and identifier (e.g. conflicting
    duplicates retained by :func:`deduplicate_named_elements`).
    """
    priority = _GRAPH_TYPE_PRIORITY.get(element.get("type", ""), 4)
    node_id = element.get("spdxId") or element.get("@id") or ""
    content_key = rfc8785_text(element)
    return (priority, node_id, content_key)


def _creation_info_fingerprint(element: dict[str, Any]) -> tuple[str, ...]:
    """Return a content-based fingerprint for a CreationInfo @graph entry.

    Covers all user-visible fields while excluding the blank-node @id, which
    is an implementation artefact assigned at serialisation time and not part
    of the semantic content.  List fields are sorted so that two nodes whose
    createdBy/createdUsing lists differ only in order are still considered
    identical.
    """
    return (
        element.get("specVersion", ""),
        element.get("created", ""),
        ",".join(sorted(element.get("createdBy", []))),
        ",".join(sorted(element.get("createdUsing", []))),
        element.get("comment", ""),
    )


def deduplicate_creation_infos(
    graph: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Consolidate CreationInfo blank nodes with identical content.

    When SPDX fragments from different sources are merged into the same
    object set, each fragment may contribute its own CreationInfo blank node
    carrying identical data.  Keeping only one canonical node per unique
    content fingerprint eliminates redundancy and is a prerequisite for
    reproducibility.

    Returns a new graph list with duplicates and any CreationInfo without
    an ``@id`` removed, and every element's ``creationInfo`` reference to a
    removed node redirected to the surviving canonical node.
    """
    # First pass: elect one canonical @id per unique fingerprint; record
    # every other @id that carries the same content as a redirect target.
    # A CreationInfo without an @id (nothing refers to it) is dropped: it
    # has no identity to elect or redirect.
    canonical: dict[tuple[str, ...], str] = {}  # fingerprint -> kept @id
    redirect: dict[str, str] = {}  # dropped @id -> canonical @id

    for element in graph:
        blank_id = element.get("@id")
        if element.get("type") != "CreationInfo" or not blank_id:
            continue
        fp = _creation_info_fingerprint(element)
        if fp in canonical:
            redirect[blank_id] = canonical[fp]
        else:
            canonical[fp] = blank_id

    orphans = [e for e in graph if e.get("type") == "CreationInfo" and not e.get("@id")]
    if not redirect and not orphans:
        return graph

    # Second pass: drop duplicate and orphan nodes and rewrite the
    # references to a dropped one (an element's ``creationInfo`` only: any
    # other string equal to a blank-node id is plain text).
    def _remap(element: dict[str, Any]) -> dict[str, Any]:
        reference = element.get("creationInfo")
        if not isinstance(reference, str) or reference not in redirect:
            return element
        return {**element, "creationInfo": redirect[reference]}

    return [
        _remap(element)
        for element in graph
        if element.get("type") != "CreationInfo"
        or (element.get("@id") and element["@id"] not in redirect)
    ]


def deduplicate_named_elements(
    graph: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Remove exact-duplicate named elements that share the same spdxId.

    When SPDX fragments are merged, the same named element (e.g. a shared
    licence text or a common dependency package) may appear more than once
    with an identical spdxId.  An element is removed only when every field
    of every copy is semantically identical to the first copy seen (deep
    JSON-object equality, key-ordering-independent) -- the 100 % certainty
    threshold.  If any two copies with the same spdxId differ in even one
    field, all copies are retained unchanged so that no data is silently lost.

    Blank nodes (CreationInfo, which uses ``@id`` instead of ``spdxId``) are
    handled separately by :func:`deduplicate_creation_infos` and are passed
    through here without modification.
    """
    # Group elements by spdxId; elements without spdxId pass straight through.
    groups: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    no_id: list[dict[str, Any]] = []

    for element in graph:
        spdx_id = element.get("spdxId")
        if spdx_id:
            groups[spdx_id].append(element)
        else:
            no_id.append(element)

    result: list[dict[str, Any]] = list(no_id)
    for copies in groups.values():
        if len(copies) == 1:
            result.append(copies[0])
            continue
        # Python dict == performs deep equality with key-order independence for
        # nested dicts, which is the right semantics for JSON objects.
        if all(c == copies[0] for c in copies[1:]):
            result.append(copies[0])  # all identical -- keep one
        else:
            result.extend(copies)  # conflict -- retain all, do not guess
    return result


def check_no_duplicate_spdx_ids(graph: list[dict[str, Any]]) -> None:
    """Raise ``InternalError`` if two elements of *graph* share a
    ``spdxId`` after :func:`deduplicate_named_elements` has run.

    Runs on that pass's output, not on
    :attr:`~pitloom.export.spdx3_json.Spdx3JsonExporter.object_set`:
    byte-identical same-id elements (``set_model()`` called twice, a file
    added as both input and training dataset) are expected and collapse to
    one copy. What reaches here is the "conflict, retain all" branch: same-id
    elements that differ in content. A last-resort net for what
    :class:`~pitloom.id_registry.IdRegistrySession` claims exist to prevent;
    see ``working-docs/implementation/id-registry-autosync.md``.
    """
    seen: dict[str, dict[str, Any]] = {}
    for element in graph:
        spdx_id = element.get("spdxId")
        if not spdx_id:
            continue
        first = seen.get(spdx_id)
        if first is not None:
            raise InternalError(
                f"Duplicate spdxId {spdx_id!r}: "
                f"{describe_graph_element(first)} and "
                f"{describe_graph_element(element)}"
            )
        seen[spdx_id] = element


def _resolve_element_name(el: dict[str, Any], spdx_id: str) -> str:
    """Derive human-friendly name for an SPDX element."""
    name = el.get("name")
    if not name:
        name = el.get("simplelicensing_licenseExpression") or el.get("description")
    if not name:
        name = spdx_id.split("#")[-1]
    return name if isinstance(name, str) else str(name)


def build_id_to_name_map(graph: list[dict[str, Any]]) -> dict[str, str]:
    """Build mapping from spdxId to human-readable element name."""
    id_to_name: dict[str, str] = {
        name: individual.spdx_name
        for name, individual in INDIVIDUAL_BY_COMPACT_NAME.items()
    }
    for el in graph:
        spdx_id = el.get("spdxId") or el.get("@id")
        if spdx_id:
            id_to_name[spdx_id] = _resolve_element_name(el, spdx_id)
    for el in graph:
        # A text's wrapper (one ``LicenseRef-`` mapped to the text) is named
        # as the text is, not by its opaque reference.
        expression = el.get("simplelicensing_licenseExpression")
        mapped = [
            entry["value"]
            for entry in el.get("simplelicensing_customIdToUri") or []
            if isinstance(entry, dict)
            and entry.get("key") == expression
            and entry.get("value") in id_to_name
        ]
        if mapped:
            id_to_name[el["spdxId"]] = id_to_name[mapped[0]]
    return id_to_name


def _annotate_single_relationship(
    node: dict[str, Any], id_to_name: dict[str, str]
) -> None:
    """Format and set description on a relationship node, unless it already
    has one (an empty one included). A name it quotes that was left raw (a
    file's path as on disk) is escaped here as display text is, a licence
    text's form feed kept, and said (``text-unsafe``, once per
    relationship)."""
    if "description" in node:
        return
    rel_type = node.get("relationshipType")
    from_id = node.get("from")
    to_ids = node.get("to")
    if not (rel_type and from_id and isinstance(to_ids, list)):
        return
    from_name = id_to_name.get(from_id, from_id.rsplit("#", maxsplit=1)[-1])
    to_names = [
        id_to_name.get(str(tid)) or str(tid).rsplit("#", maxsplit=1)[-1]
        for tid in to_ids
    ]
    described = f"{from_name} {rel_type}: {', '.join(to_names)}"
    node["description"] = escape_display_controls_in_license_text(described)
    if node["description"] != described:
        warn_text_unsafe(log, ["description"], spdx_id=str(node.get("spdxId")))


def annotate_relationships(graph: list[dict[str, Any]]) -> None:
    """Add a descriptive 'description' field to Relationship elements
    to ease human reading.

    Format: <name of from Element> <relationship type>: <name of to Elements>
    """
    id_to_name = build_id_to_name_map(graph)
    for node in graph:
        if isinstance(node, dict) and "relationshipType" in node:
            _annotate_single_relationship(node, id_to_name)
