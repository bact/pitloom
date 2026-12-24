# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A small SBOM, as JSON, for the tests of ``scripts/content_sweep``."""

from __future__ import annotations

import json
from typing import Any

ROOT = "https://spdx.org/spdxdocs/d#Package-1"
_CLAIM = (
    "Source: {} | Kind: manifest | Location: version | Asserter: originator"
    " | Basis: declared"
)


def claim_text(source: str) -> str:
    """The claim string of *source*, a manifest."""
    return _CLAIM.format(source)


def annotation(ident: str, said: dict[str, Any]) -> dict[str, Any]:
    """The Annotation *ident* of the package, stating *said*."""
    return {
        "type": "Annotation",
        "spdxId": f"https://spdx.org/spdxdocs/d#{ident}",
        "annotationType": "other",
        "subject": ROOT,
        "statement": json.dumps(said),
    }


def document(*annotations: dict[str, Any]) -> dict[str, Any]:
    """An SBOM of one package and its *annotations*."""
    return {
        "@graph": [
            {"type": "software_Sbom", "spdxId": "s", "rootElement": [ROOT]},
            {"type": "software_Package", "spdxId": ROOT, "name": "p"},
            *annotations,
        ]
    }


def fields(**extra: Any) -> dict[str, Any]:
    """A ``fields`` statement of a version, its entry also with *extra*."""
    return {"kind": "fields", "field": {"version": {"source": "setup.py", **extra}}}
