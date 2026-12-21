# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Check 7b of manual-cli-checks.md: a fragment restating an edge of
another fragment amends it, whichever file `loom merge` reads first.

See also: ``_checks_core.py`` (check 7, the merge's determinism),
``_harness.py``.
"""

from __future__ import annotations

import json
from typing import Any

from _harness import Context, check, expect, load_graph, run_ok


def _restated_edge_documents() -> tuple[dict[str, Any], dict[str, Any]]:
    """A base fragment drawing ``model descendantOf base``, and one
    restating that edge under its own id with a comment and a note."""

    def document(ns: str, *elements: dict[str, Any]) -> dict[str, Any]:
        agent = f"{ns}#A"
        info = {
            "type": "CreationInfo",
            "@id": "_:ci",
            "specVersion": "3.0.1",
            "created": "2026-01-01T00:00:00Z",
            "createdBy": [agent],
        }
        agent_element = {"type": "SoftwareAgent", "spdxId": agent, "name": "x"}
        graph = [info] + [
            dict(e, creationInfo="_:ci") for e in (agent_element, *elements)
        ]
        return {
            "@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld",
            "@graph": graph,
        }

    base_ns, frag_ns = "https://example.org/base", "https://example.org/frag"

    def edge(spdx_id: str, **extra: Any) -> dict[str, Any]:
        return {
            "type": "Relationship",
            "spdxId": spdx_id,
            "from": f"{base_ns}#model",
            "to": [f"{base_ns}#base"],
            "relationshipType": "descendantOf",
            **extra,
        }

    models = [
        {"type": "ai_AIPackage", "spdxId": f"{base_ns}#{n}", "name": n}
        for n in ("model", "base")
    ]
    note = {
        "type": "Annotation",
        "spdxId": f"{frag_ns}#Annotation-1",
        "subject": f"{frag_ns}#Relationship-9",
        "annotationType": "other",
        "statement": "a note on the edge",
    }
    return (
        document(base_ns, *models, edge(f"{base_ns}#Relationship-1")),
        document(frag_ns, edge(f"{frag_ns}#Relationship-9", comment="x"), note),
    )


@check("7b", "fragment merge: a restated edge is amended, in either file order")
def check_fragment_restated_edge(ctx: Context) -> None:
    base, fragment = _restated_edge_documents()
    kept = "https://example.org/base#Relationship-1"
    seen = []
    for order, names in (("ab", ("a", "b")), ("ba", ("b", "a"))):
        directory = ctx.work / f"restated-{order}"
        directory.mkdir()
        for name, doc in zip(names, (base, fragment), strict=True):
            (directory / f"{name}.spdx3.json").write_text(
                json.dumps(doc), encoding="utf-8"
            )
        out = ctx.work / f"restated-{order}.out.json"
        run_ok("merge", str(directory), "-o", str(out))
        graph = load_graph(out)
        edges = [e for e in graph if e["type"] == "Relationship"]
        expect(
            [(e["spdxId"], e.get("comment")) for e in edges] == [(kept, "x")],
            f"order {order}: edges {[(e['spdxId'], e.get('comment')) for e in edges]}",
        )
        note_id = "https://example.org/frag#Annotation-1"
        notes = [e for e in graph if e.get("spdxId") == note_id]
        expect(
            [e["subject"] for e in notes] == [kept],
            f"order {order}: note on {[e['subject'] for e in notes]}",
        )
        seen.append(edges)
    expect(seen[0] == seen[1], "the amended edge depends on the file order")
