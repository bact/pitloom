# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An SBOM of a project with a stated licence, in the form Pitloom wrote
before a package's licence was a claim: the declared licence under
``legacy``, on the package and on the licence element, and the concluded one
in a field of its own, ``license_concluded``.

See also: tests/provenance_helpers.py (the readers of the claim form).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

#: What an entry of today's form keeps of a claim with no match or change.
_KEYS = ("location", "package", "source")
_STATED_TEXT = "license: Source: pyproject.toml | Field: project.license"


def _older_comment(comment: str) -> str:
    """*comment* with each ``license`` claim in the older form."""
    comment = re.sub(
        r"license: (?=Asserter: sbom-tool \| Method: synthesized)",
        "license_concluded: ",
        comment,
    )
    older = re.sub(r"license: Source: [^;\n]*(; )?", "", comment)
    if older == comment:
        return comment
    return f"Metadata provenance: {_STATED_TEXT}\n{older}"


def in_older_form(sbom: Path) -> None:
    """Rewrite the file *sbom* in the older form."""
    document = json.loads(sbom.read_bytes())
    changed = 0
    for element in document["@graph"]:
        comment = element.get("comment")
        if isinstance(comment, str):
            element["comment"] = _older_comment(comment)
            changed += element["comment"] != comment
        if element["type"] == "Annotation" and element["statement"].startswith("{"):
            statement = json.loads(element["statement"])
            claims = _claims(statement)
            if claims:
                (stated, concluded) = claims
                assert concluded["asserter"] == "sbom-tool"
                del statement["field"]["license"]
                statement["field"]["license_concluded"] = concluded
                statement.setdefault("legacy", {})["license"] = {
                    key: value for key, value in stated.items() if key in _KEYS
                }
                element["statement"] = json.dumps(statement)
                changed += 1
    assert changed  # else the caller compares one form with itself
    sbom.write_bytes(json.dumps(document).encode())


def _claims(statement: dict[str, Any]) -> list[dict[str, Any]]:
    fields = statement.get("field")
    held = fields.get("license", []) if isinstance(fields, dict) else []
    return held if isinstance(held, list) else [held]
