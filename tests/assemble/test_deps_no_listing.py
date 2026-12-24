# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency list with no recorded source gets no ``dependency`` entry,
never a default label."""

from __future__ import annotations

from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectMetadata
from tests._assembling import build


def test_dependencies_with_no_source_get_no_default_label() -> None:
    metadata = ProjectMetadata(name="p", version="1.0", dependencies=["somepkg==1.0.0"])
    text = build(DocumentModel(project=metadata), offline=True).to_json()
    assert "somepkg" in text
    assert "Unknown source" not in text
    assert "dependency:" not in text
