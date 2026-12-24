# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the tests of a merge's conflict records share: documents to merge,
the merge, and the records read back, each held to the rules of one.

See also: ``tests/assemble/test_fragments_conflicts.py``.
"""

from __future__ import annotations

import io
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Final, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim.conflict import LIST_FIELDS, parse_conflict_statement
from pitloom.core.config import FragmentConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._license_graph import fragment_graph, write_fragment

__all__ = [
    "ELEMENT",
    "Merged",
    "annotation",
    "claim_line",
    "claims_statement",
    "document",
    "element",
    "merge",
    "shown",
]

NS: Final = "https://spdx.org/spdxdocs/frag"
#: The id of the element every document states.
ELEMENT: Final = f"{NS}#P"


def element(kind: str = "software_Package", **fields: Any) -> dict[str, Any]:
    """The element of a document, with *fields*."""
    return {"type": kind, "spdxId": ELEMENT, "name": "p", **fields}


def claim_line(field: str, claim: str) -> str:
    """A provenance line of a comment: *field* by the one-line *claim*."""
    return f"Metadata provenance/2: {field}: {claim}"


def claims_statement(**fields: Any) -> str:
    """A ``fields/2`` statement of the claim records *fields*."""
    return canonical_json(
        {"field": fields, "kind": "fields", "schema": cm.FIELDS_SCHEMA_V2}
    )


def annotation(statement: str, name: str = "N1", of: str = ELEMENT) -> dict[str, Any]:
    """An Annotation of the element with *statement*."""
    return {
        "type": "Annotation",
        "spdxId": f"{NS}#{name}",
        "annotationType": "other",
        "contentType": "application/json",
        "subject": of,
        "statement": statement,
    }


class Merged(NamedTuple):
    """A merged document: its *text*, its elements by id, the conflict
    records a merge made by element and field and the ids of their
    Annotations."""

    text: str
    elements: dict[str, dict[str, Any]]
    records: dict[tuple[str, str], cm.ConflictRecord]
    ids: list[str]

    @property
    def statements(self) -> list[str]:
        """The statement of each Annotation."""
        held = self.elements.values()
        return [e["statement"] for e in held if e["type"] == "Annotation"]


def document(name: str, elements: Iterable[dict[str, Any]] = ()) -> Spdx3JsonExporter:
    """A document *name* with *elements*, to merge into."""
    ns = f"https://spdx.org/spdxdocs/{name}"
    whole = [{"type": "SpdxDocument", "spdxId": ns, "name": name}, *elements]
    objects = spdx3.SHACLObjectSet()
    data = json.dumps(fragment_graph(whole, ns=ns)).encode()
    spdx3.JSONLDDeserializer().read(io.BytesIO(data), objects)
    exporter = Spdx3JsonExporter()
    for obj in objects.objects:
        exporter.object_set.add(obj)
    return exporter


def _read(text: str) -> Merged:
    elements = {e["spdxId"]: e for e in json.loads(text)["@graph"] if "spdxId" in e}
    records: dict[tuple[str, str], cm.ConflictRecord] = {}
    ids: list[str] = []
    for spdx_id, held in elements.items():
        if held["type"] != "Annotation" or cm.CONFLICT_SCHEMA not in held["statement"]:
            continue
        try:
            record = parse_conflict_statement(json.loads(held["statement"])).record
        except (ValueError, RecursionError):
            continue
        if record is None or all(one.fragment is None for one in record.candidates):
            continue
        if record.field in (cm.LICENSE_FIELD, *LIST_FIELDS):
            continue  # another tool's
        assert not cm.conflict_problems(record)
        key = (held["subject"], record.field)
        assert key not in records, f"two records of {key}"
        assert held["subject"] in elements
        records[key] = record
        ids.append(spdx_id)
    return Merged(text, elements, records, ids)


def merge(
    tmp: Path,
    base: Spdx3JsonExporter,
    fragments: Iterable[tuple[str, list[dict[str, Any]] | Merged]],
    *,
    directory: bool = False,
) -> Merged:
    """*fragments* (each a path and its elements, or a merged document)
    merged into *base*; *directory*: as ``loom merge`` merges the files of
    one."""
    configs = []
    for name, held in fragments:
        path = tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(held, Merged):
            path.write_text(held.text, encoding="utf-8")
        else:
            write_fragment(path, fragment_graph(held))
        configs.append(FragmentConfig(path=name))
    merge_fragments(tmp, configs, base, adopt_fragment_roots=directory)
    return _read(base.to_json())


def shown(record: cm.ConflictRecord) -> tuple[dict[str, str], list[tuple[Any, ...]]]:
    """The rules of *record* and each candidate's value, status, fragment,
    source and asserter."""
    return dict(record.rules), [
        (
            one.claim.value,
            one.status,
            one.fragment,
            one.claim.source and one.claim.source.label,
            one.claim.asserter,
        )
        for one in record.candidates
    ]
