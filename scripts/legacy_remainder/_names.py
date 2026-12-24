# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one table of what the report looks for: each row cites the inventory
item of ``working-docs/design/provenance-taxonomy/wiring-step-9/inventory.md``
that names it. A later change is one row.

See also: ``scripts/legacy_remainder/__init__.py``.
"""

from __future__ import annotations

from typing import Final, NamedTuple

NAME: Final = "name"  # an identifier: a def, an import, a use, an attribute
LITERAL: Final = "literal"  # a whole string constant, equal to the text
MODULE: Final = "module"  # a module's file name, as an import path segment
SEGMENT: Final = "segment"  # a string that holds an old segment: "Source: ..."
# A name of core/evidence.py that the claim model has too: counted in that
# module, and where it is imported from it.
EVIDENCE: Final = "evidence"
EVIDENCE_FILE: Final = "pitloom/core/evidence.py"


class Row(NamedTuple):
    """One thing to look for: the *item* of the inventory that names it, how
    it is matched (*kind*) and the *text*."""

    item: str
    kind: str
    text: str


def _names(item: str, *texts: str) -> tuple[Row, ...]:
    return tuple(Row(item, NAME, text) for text in texts)


ROWS: Final[tuple[Row, ...]] = (
    *_names("L1", "provenance_source", "provenance_segment"),
    # An old string written by hand: the first keys, and those only it has.
    *(
        Row("L1", SEGMENT, key)
        for key in (
            "Source",
            "File",
            "Field",
            "Method",
            "Evidence",
            "Role",
            "Note",
            "Normalized-From",
            "Narrowed-From",
            "Deprecated-License-Id",
        )
    ),
    *_names(
        "L2",
        "parse_provenance_value",
        "_KEY_MAP",
        "PROVENANCE_SEGMENT_KEYS",
        "_KNOWN_KEYS",
        "provenance_record",
        "provenance_notes",
        "joined_notes",
        "without_provenance_segment",
    ),
    *_names(
        "L3",
        "LegacyForm",
        "LegacySource",
        "LicenceForm",
        "PLAIN_FORM",
        "NO_FIELD",
        "legacy_claim_entry",
        "legacy_claim_source",
        "legacy_licence_entry",
        "record_legacy_claim",
        "states_same_fact",
        "relabel_entry",
        "LegacyEntry",
    ),
    Row("L3", MODULE, "legacy_entry"),
    Row("L3", MODULE, "legacy_licence_entry"),
    *_names(
        "L4",
        "LegacyMapping",
        "LegacyUnmapped",
        "legacy_lookup",
        "legacy_counts",
        "normalise_legacy_method",
    ),
    Row("L4", MODULE, "_legacy"),
    Row("L4", MODULE, "_legacy_labels"),
    Row("L4", MODULE, "_legacy_methods"),
    Row("L5", LITERAL, "legacy"),  # the key of a fields/2 statement (L5, L6)
    *(
        Row("L7", EVIDENCE, text)
        for text in (
            "MEASURED_STAT",
            "MEASURED_READ",
            "DECLARED",
            "LOWER_BOUND",
            "NOT_MEASURED",
        )
    ),
    *_names(
        "L7",
        "EVIDENCE_KEY",
        "LEVEL_BASIS",
        "evidence_segment",
        "_entry_rank",
    ),
    Row("L8", LITERAL, "Role"),
    *_names("V1", "FIELDS_SCHEMA_V1", "fields_statement_version"),
    Row("M1", LITERAL, "fields/1"),
    *_names("M3", "CONFLICT_SCHEMA_URL", "build_conflict_annotation"),
    Row("M3", LITERAL, "conflict/1"),
    *_names("K4", "ConflictCandidate", "UntypedConflict", "legacy_role"),
    *_names("V3", "newer_fields_statement", "one_comment_form"),
    *_names("V5", "NOTE_MAPS"),
    *_names("C1", "PROVENANCE_COMMENT_PREFIX"),
    Row("C1", LITERAL, "Metadata provenance: "),
    *_names("C2", "read_provenance_comment_line"),
    *_names("C3", "GENERATED_METHODS"),  # also K3
    *_names(
        "K1",
        "TRANSPARENT_SOURCES",
        "_source_name",
        "_names_transparent",
        "_is_high_signal",
    ),
    *_names("K2", "is_license_concluded"),
)

# Inventory names with no identifier to look for (open points, listed in
# working-docs/implementation/legacy-remainder-report.md): L7 `Fact.provenance`
# (a generic attribute), V2 and V4 (no unique function), C4, C5, S2 (the
# keys "field" and "legacy" at five hand-copied sites).

#: Files whose strings look like an old segment and are not: the path's end
#: to the reason. Their other rows count as anywhere.
NO_OLD_SEGMENT: Final[dict[str, str]] = {
    "pitloom/core/claim/line.py": "the first key of a claim line",
    "pitloom/core/lock_origin.py": "the seed text of a document id",
}
