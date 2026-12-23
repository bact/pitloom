# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Helpers for the base-model lineage tests: draw a model's lineage in a
document of its own, read back each ``descendantOf`` and each stub, and
the lines a code said.

See also: :mod:`tests.assemble.test_ai_base_models_several`,
:mod:`tests.assemble.test_ai_base_models_identity` and
:mod:`tests.assemble.test_ai_base_models_said` (their users).
"""

from __future__ import annotations

import struct
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import base_model_lineage_from
from pitloom.assemble.spdx3._ai_package import _build_ai_package, _LineageContext
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_key import package_key
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from tests.extract.ai_model.gguf_builders import UINT32, gguf_file, kv, text_kv

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

__all__ = [
    "context",
    "edges",
    "gguf_with_bases",
    "lineage",
    "said",
    "stub_packages",
    "stubs",
]


def context(exporter: Spdx3JsonExporter) -> _LineageContext:
    """A lineage context of a document of its own, writing to *exporter*."""
    return _LineageContext(
        creation_info=_make_ci(),
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
    )


def lineage(
    model: AiModelMetadata, run_from: int | None = None, rel_type: str | None = None
) -> tuple[list[tuple[str, str | None]], Spdx3JsonExporter]:
    """The relationships from *model* to its base models (of a fragment
    whose run added the base models from index *run_from* on; only those
    of *rel_type* when given): each target's name and comment."""
    exporter = Spdx3JsonExporter()
    pkg = _build_ai_package(model, _make_ci(), _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    pkg_id = require_spdx_id(pkg)
    base_model_lineage_from(
        pkg_id, package_key(str(pkg.name)), model, context(exporter), run_from
    )
    return edges(exporter, pkg_id, rel_type), exporter


def edges(
    exporter: Spdx3JsonExporter, from_id: str, rel_type: str | None = None
) -> list[tuple[str, str | None]]:
    """Each relationship from *from_id* (only those of *rel_type* when
    given): its target's name and comment, in the order made."""
    names = {
        require_spdx_id(o): str(o.name)
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.ai_AIPackage)
    }
    rels = [
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Relationship)
        and o.from_ == from_id
        and rel_type in (None, o.relationshipType)
    ]
    assert len({require_spdx_id(r) for r in rels}) == len(rels)
    rels.sort(key=lambda r: number(require_spdx_id(r)))
    return [(names[str(r.to[0])], r.comment) for r in rels]


def number(spdx_id: str) -> int:
    """The number of an spdxId (``...#Relationship-lineage-2``): the order
    the relationships were made in."""
    return int(spdx_id.rsplit("-", 1)[1])


def stub_packages(exporter: Spdx3JsonExporter) -> list[spdx3.ai_AIPackage]:
    """Every package in *exporter* but the model ``m``'s, by spdxId."""
    return sorted(
        (
            o
            for o in exporter.object_set.objects
            if isinstance(o, spdx3.ai_AIPackage) and o.name != "m"
        ),
        key=require_spdx_id,
    )


def stubs(exporter: Spdx3JsonExporter) -> list[str]:
    """The names of :func:`stub_packages`, sorted."""
    return sorted(str(o.name) for o in stub_packages(exporter))


def said(caplog: pytest.LogCaptureFixture, code: str) -> list[str]:
    """Each line said with the code *code*, in order."""
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == code
    ]


def gguf_with_bases(
    folder: Path, name: str, entries: list[dict[str, str]], description: str = ""
) -> None:
    """``m.gguf`` in *folder*, the model *name* whose
    ``general.base_model.*`` header states *entries* (each key a field of
    one entry; no count when there is none), its *description* if any."""
    pairs = [text_kv("general.name", name), text_kv("general.architecture", "llama")]
    if description:
        pairs.append(text_kv("general.description", description))
    if entries:
        count = struct.pack("<I", len(entries))
        pairs.append(kv(b"general.base_model.count", UINT32, count))
    pairs += [
        text_kv(f"general.base_model.{i}.{key}", value)
        for i, entry in enumerate(entries)
        for key, value in entry.items()
    ]
    (folder / "m.gguf").write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
