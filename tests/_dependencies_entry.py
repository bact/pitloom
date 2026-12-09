# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Test helpers for the ``dependencies`` entry of a project's metadata,
written in the claim form: the text a file of the list writes, and the keys
an entry names.

See also: :func:`pitloom.core.project.ProjectMetadata.record_dependencies_origin`.
"""

from __future__ import annotations

from pitloom.core import claim as cm


def stated_text(
    label: str, keys: str, kind: str = cm.KIND_MANIFEST, tool: str = ""
) -> str:
    """The claim string of a dependency list that the file *label* (of the
    kind *kind*) states at *keys* (several joined by ``", "``), read by
    *tool* (``""``: none named)."""
    named = f" | Tool: {tool}" if tool else ""
    return (
        f"Source: {label} | Kind: {kind} | Location: {keys}"
        f" | Asserter: originator{named} | Basis: declared"
    )


def entry_keys(entry: str) -> str:
    """The keys the claims of *entry* name, joined by ``", "`` (each claim
    on its own line joined by ``"; "``)."""
    found = []
    for line in entry.split("\n"):
        source = cm.parse_claim_string(line, field="dependencies").claim.source
        found.append(cm.location_text(None if source is None else source.location))
    return "; ".join(text or "" for text in found)
