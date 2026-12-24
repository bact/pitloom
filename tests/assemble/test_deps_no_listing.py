# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency list with no recorded source gets no ``dependency`` entry,
never a default label."""

from __future__ import annotations

import json

from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectMetadata
from tests._assembling import build


def _metadata() -> ProjectMetadata:
    """A library caller's list and a lock that disagree, with no source."""
    return ProjectMetadata(
        name="p",
        version="1.0",
        dependencies=["somepkg==1.0"],
        locked_dependencies=["somepkg==2.0"],
    )


def test_dependencies_with_no_source_get_no_default_label() -> None:
    text = build(DocumentModel(project=_metadata()), offline=True).to_json()
    assert "Unknown source" not in text
    assert "dependency:" not in text
    statements = [
        json.loads(element["statement"])
        for element in json.loads(text)["@graph"]
        if element.get("type") == "Annotation"
    ]
    (conflict,) = [s for s in statements if s["kind"] == "conflict"]
    declared, locked = conflict["candidates"]
    assert declared == {"role": "declared", "value": "1.0"}
    assert locked["value"] == "2.0"
    assert locked["source"]
