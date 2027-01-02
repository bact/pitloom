# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of the ONNX and Safetensors readers (wiring step 3): each
site carries the facets of ``claims.md`` and the ruled notation of its
format (ONNX: the field names of ``onnx.proto`` joined by ``/``, an entry
of a repeated field by its index; Safetensors: ``#`` and a JSON Pointer),
written in the claim form.

The ``*_entries`` tests pin the entries as written; the ``*_facets`` tests
read the claims through a spy.

See also: tests/extract/ai_model/test_model_reader_claims.py (GGUF, the
archive listing).
"""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.model_keys import property_key
from pitloom.core.source_metadata import MAX_MODEL_ENTRIES
from pitloom.extract.ai_model.onnx import read_onnx
from pitloom.extract.ai_model.safetensors import read_safetensors
from tests.extract.ai_model.claim_spy import spy_claims, written
from tests.extract.ai_model.entry_text import from_stated, stated

pytestmark = pytest.mark.platform  # model files written and read

_AC = "artifact-content"
_READ = ("originator", None, None, "declared", ())
#: 1.2.3 packed as SemVer (MAJOR 16 bits, MINOR 16, PATCH 32).
_SEMVER = (1 << 48) | (2 << 32) | 3


def _onnx(tmp_path: Path, author: str, version: int, **props: str) -> AiModelMetadata:
    """An ONNX file of one ``Identity`` node, its fields and *props* (the
    model's author first, so a repeated key's last entry is at index 2)."""
    onnx = pytest.importorskip("onnx")
    helper = onnx.helper
    tensor = helper.make_tensor_value_info
    graph = helper.make_graph(
        [helper.make_node("Identity", ["x"], ["y"])],
        "net",
        [tensor("x", onnx.TensorProto.FLOAT, [1])],
        [tensor("y", onnx.TensorProto.FLOAT, [1])],
    )
    model = helper.make_model(
        graph,
        producer_name="exp",
        producer_version="1",
        doc_string="d",
        model_version=version,
        opset_imports=[helper.make_opsetid("", 13), helper.make_opsetid("x.y", 1)],
    )
    entries = [("model_author", "old"), *props.items(), ("model_author", author)]
    for key, value in entries:
        model.metadata_props.add(key=key, value=value)
    path = tmp_path / "m.onnx"
    onnx.save(model, str(path))
    return read_onnx(path)


def _o(location: str) -> str:
    return stated("m.onnx", location)


def test_the_onnx_entries(tmp_path: Path) -> None:
    """The entries of O1 to O4 and O6 to O11; the IR version (O5) has none:
    the SBOM holds no format version."""
    meta = _onnx(tmp_path, "A, B", _SEMVER, model_license="MIT")
    expected = {
        "name": _o("/graph/name"),
        "writing_tool": _o("/producer_name"),
        "writing_tool_version": _o("/producer_version"),
        "description": _o("/doc_string"),
        "version": from_stated("m.onnx", "/model_version", "packed-version"),
        "license": _o("/metadata_props/1/value"),
        "author": (
            "Source: m.onnx | Kind: artifact-content"
            " | Location: /metadata_props/2/value | Asserter: originator"
            " | Method: parsed | Technique: list-split | Basis: declared"
            " | Change: split"
        ),
        "input": _o("/graph/input"),
        "output": _o("/graph/output"),
        "property.producer_name": _o("/producer_name"),
        "property.opset.ai.onnx": _o("/opset_import/0/version"),
        "property.opset.x.y": _o("/opset_import/1/version"),
        "property.metadata_props.model_author": _o("/metadata_props/2/value"),
    }
    assert {k: meta.provenance[k] for k in expected} == expected
    assert meta.format_info.format_version
    assert meta.provenance["format_version"] == _o("/ir_version")


def test_the_onnx_facets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every location in the ONNX notation; a repeated key at the index of
    the entry kept; a split author ``parsed``, ``list-split``, ``Change:
    split``; a SemVer version ``derived``, ``packed-version``."""
    seen = spy_claims(monkeypatch)
    _onnx(tmp_path, "A, B", _SEMVER, model_license="MIT")
    f = "m.onnx"
    expected = {
        "name": ("name", f, _AC, "/graph/name", *_READ),
        "writing_tool": ("writing_tool", f, _AC, "/producer_name", *_READ),
        "writing_tool_version": (
            ("writing_tool_version", f, _AC, "/producer_version", *_READ)
        ),
        "description": ("description", f, _AC, "/doc_string", *_READ),
        "version": ("version", f, _AC, "/model_version", "sbom-tool", "derived")
        + ("packed-version", "declared", ()),
        "license": ("license", f, _AC, "/metadata_props/1/value", *_READ),
        "author": ("author", f, _AC, "/metadata_props/2/value")
        + ("originator", "parsed", "list-split", "declared", ("split",)),
        "input": ("input", f, _AC, "/graph/input", *_READ),
        "output": ("output", f, _AC, "/graph/output", *_READ),
        "property.domain": None,
        "property.producer_version": (
            ("property.producer_version", f, _AC, "/producer_version", *_READ)
        ),
        "property.opset.ai.onnx": (
            ("property.opset.ai.onnx", f, _AC, "/opset_import/0/version", *_READ)
        ),
        "property.opset.x.y": (
            ("property.opset.x.y", f, _AC, "/opset_import/1/version", *_READ)
        ),
        "property.metadata_props.model_author": (
            "property.metadata_props.model_author",
            f,
            _AC,
            "/metadata_props/2/value",
            *_READ,
        ),
    }
    got: dict[str, tuple[object, ...] | None] = {}
    for field in expected:
        found = written(seen, field)
        got[field] = found[0] if found else None
    assert got == expected


def test_one_onnx_author_and_a_plain_version_are_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """O4 with no comma and O9 with no SemVer flag: read as written."""
    seen = spy_claims(monkeypatch)
    meta = _onnx(tmp_path, "A", 7)
    assert meta.provenance["author"] == _o("/metadata_props/1/value")
    assert meta.provenance["version"] == _o("/model_version")
    assert written(seen, "author") == [
        ("author", "m.onnx", _AC, "/metadata_props/1/value", *_READ)
    ]
    assert written(seen, "version") == [
        ("version", "m.onnx", _AC, "/model_version", *_READ)
    ]


def _safetensors(tmp_path: Path, metadata: dict[str, Any]) -> AiModelMetadata:
    """A Safetensors file of one tensor with *metadata*."""
    pytest.importorskip("safetensors")
    table: dict[str, Any] = {"__metadata__": metadata}
    table["t"] = {"dtype": "U8", "shape": [1], "data_offsets": [0, 1]}
    header = json.dumps(table).encode()
    path = tmp_path / "m.safetensors"
    path.write_bytes(struct.pack("<Q", len(header)) + header + b"\0")
    return read_safetensors(path)


_ST = {
    "format": "pt",
    "modelspec.title": "T",
    "description": "D",
    "modelspec.author": "A, B",
    "license": "MIT",
    "a/b~c": "x",
}


def _st(key: str) -> str:
    return stated("m.safetensors", f"#/__metadata__/{key}")


def test_the_safetensors_entries(tmp_path: Path) -> None:
    """The entries of S2 to S5; S4's ``framework`` has none: the SBOM holds
    no framework."""
    meta = _safetensors(tmp_path, _ST)
    expected = {
        "name": _st("modelspec.title"),
        "description": _st("description"),
        "author": _st("modelspec.author"),
        "license": _st("license"),
        "property.a/b~c": _st("a~1b~0c"),
    }
    assert {k: meta.provenance[k] for k in expected} == expected
    assert meta.format_info.framework == "pytorch"
    assert "framework" not in meta.provenance


def test_the_safetensors_facets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``#`` and a JSON Pointer into the header, ``~`` and ``/`` escaped;
    no claim for the framework, which has no entry."""
    seen = spy_claims(monkeypatch)
    _safetensors(tmp_path, {**_ST, "format": "", "modelspec.implementation": "jax"})
    f = "m.safetensors"
    expected = {
        "name": [("name", f, _AC, "#/__metadata__/modelspec.title", *_READ)],
        "description": [("description", f, _AC, "#/__metadata__/description", *_READ)],
        "author": [("author", f, _AC, "#/__metadata__/modelspec.author", *_READ)],
        "license": [("license", f, _AC, "#/__metadata__/license", *_READ)],
        "property.a/b~c": [
            ("property.a/b~c", f, _AC, "#/__metadata__/a~1b~0c", *_READ)
        ],
        "framework": [],
    }
    assert {field: written(seen, field) for field in expected} == expected


def test_onnx_makes_a_claim_only_of_a_property_that_is_kept(tmp_path: Path) -> None:
    props = {f"k{n}": "v" for n in range(MAX_MODEL_ENTRIES + 5)}
    meta = _onnx(tmp_path, "new", 1, **props)
    assert len(meta.properties) > MAX_MODEL_ENTRIES  # cut by the caller, later
    claimed = [key for key in meta.provenance if key.startswith("property.")]
    kept = list(meta.properties)[:MAX_MODEL_ENTRIES]
    assert sorted(claimed) == sorted(property_key(key) for key in kept)
