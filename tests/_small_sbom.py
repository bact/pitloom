# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A small SPDX 3 document for the tests of validation, right or broken."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"


def small_sbom(kind: str = "valid") -> dict[str, Any]:
    """A small SBOM; one that breaks only a SHACL rule (made by a package),
    or one that breaks the schema (no name of a type)."""
    package: dict[str, Any] = {
        "type": "software_Package",
        "spdxId": "https://example.org/p",
        "creationInfo": "_:c",
        "name": "one",
    }
    if kind == "shacl":
        package["originatedBy"] = ["https://example.org/p"]
    if kind == "schema":
        package["type"] = "software_Pakkage"
    info = {
        "type": "CreationInfo",
        "@id": "_:c",
        "specVersion": "3.0.1",
        "created": "2026-01-01T00:00:00Z",
        "createdBy": ["https://example.org/a"],
    }
    person = {
        "type": "Person",
        "spdxId": "https://example.org/a",
        "creationInfo": "_:c",
        "name": "a",
    }
    return {"@context": CONTEXT, "@graph": [info, person, package]}


def write_json(folder: Path, name: str, data: object) -> str:
    """The path, as text, of *data* written as JSON to *name* in *folder*."""
    path = folder / name
    path.write_bytes(json.dumps(data).encode())
    return str(path)
