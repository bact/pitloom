# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``customIdToUri`` map of a licence text's ``LicenseExpression``: a
target in the document's own namespace names an element of it.

See also: :mod:`pitloom.assemble.spdx3._fragments_refs`.
"""

from __future__ import annotations

from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import _fragments_refs
from pitloom.assemble.spdx3._fragments_refs import _find_dangling_references
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectFile, ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._assembling import build


def _text_document(**extra: Any) -> Spdx3JsonExporter:
    """A project whose licence is a text, with *extra* metadata."""
    project = ProjectMetadata(
        name="p", version="1.0", license_name="Own terms", **extra
    )
    return build(DocumentModel(project=project, creation_metadata=CreationMetadata()))


def test_a_custom_id_target_in_the_document_must_resolve() -> None:
    """A ``customIdToUri`` value in the document's own namespace that names
    no element is dangling; an external licence URI is not."""
    exporter = _text_document()
    expression = next(
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.simplelicensing_LicenseExpression)
    )
    assert not _find_dangling_references(exporter)
    namespace = str(expression.spdxId).split("#", 1)[0]
    missing = f"{namespace}#License-404"
    expression.simplelicensing_customIdToUri.append(
        spdx3.DictionaryEntry(key="LicenseRef-x", value=missing)
    )
    expression.simplelicensing_customIdToUri.append(
        spdx3.DictionaryEntry(key="LicenseRef-y", value="https://example.org/l")
    )
    assert _find_dangling_references(exporter) == [
        (str(expression.spdxId), "simplelicensing_customIdToUri", missing)
    ]


def test_the_document_is_looked_up_once_whatever_the_graph_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The namespace is read once, not per object: a per-object lookup scans
    the graph each time (quadratic; 20,000 files took 19 s)."""
    files = [
        ProjectFile(
            physical_path=f"p/f{index}.py",
            distribution_path=f"p/f{index}.py",
            digest_sha256=f"{index:064x}",
        )
        for index in range(50)
    ]
    exporter = _text_document(files=files)
    assert len(exporter.object_set.objects) > 50
    calls: list[object] = []
    # pylint: disable-next=protected-access
    real = _fragments_refs._find_main_document

    def counting(object_set: spdx3.SHACLObjectSet) -> object:
        calls.append(object_set)
        return real(object_set)

    monkeypatch.setattr(_fragments_refs, "_find_main_document", counting)
    assert not _find_dangling_references(exporter)
    # once for the declared external ids, once for the namespace
    assert len(calls) == 2
