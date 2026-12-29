# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""GGUF array fields: recorded as ``<key>.length`` (properties) and
``{"length", "type"}`` (raw metadata), never as an element.

See also: :mod:`tests.extract.ai_model.test_gguf` (the scalar fields) and
:mod:`tests.extract.ai_model.gguf_builders`.
"""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

import json
import logging
import struct
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.extract._model_named import read_model_file
from pitloom.extract.ai_model import gguf as gguf_reader
from pitloom.extract.ai_model.gguf import read_gguf
from pitloom.extract.ai_model.limits import MAX_MODEL_ENTRIES, cap_and_warn
from tests.extract.ai_model.entry_text import made, stated, stated_count
from tests.extract.ai_model.gguf_builders import (
    ARRAY,
    BOOL,
    INT32,
    STRING,
    UINT8,
    UINT32,
    array,
    gguf_file,
    kv,
    string,
)
from tests.warning_helpers import logged_warnings

_FIXTURES = sorted(
    (Path(__file__).parents[2] / "fixtures" / "aimodels" / "gguf").glob("*.gguf")
)
# The reader's own pseudo-fields (GGUF.version, .tensor_count, .kv_count).
_PSEUDO_FIELDS = 3


def _read(tmp_path: Path, n_kv: int, body: bytes) -> AiModelMetadata:
    pytest.importorskip("gguf")
    path = tmp_path / "m.gguf"
    path.write_bytes(gguf_file(0, n_kv, body))
    return read_gguf(path)


def _counted(key: str, source: str = "m.gguf") -> str:
    """The claim of the length of the array *key* that Pitloom counted."""
    return made(source, key, "element-count")


def _taken(key: str, source: str = "m.gguf") -> str:
    """The claim of the length of the array *key* as its head states it."""
    return stated_count(source, key)


#: The arrays of each fixture whose elements the read meets one by one
#: (strings); every other array of the fixtures has fixed-size elements.
_STRING_ARRAYS = {
    "ggml-vocab-bert-bge.gguf": {"tokenizer.ggml.tokens"},
    "ggml-vocab-phi-3.gguf": {"tokenizer.ggml.tokens"},
    "mmproj-tinygemma3.gguf": {"general.tags"},
    "stories260K.gguf": {"tokenizer.ggml.tokens"},
}


@pytest.mark.parametrize("fixture", _FIXTURES, ids=lambda p: p.name)
def test_every_array_of_a_real_file_is_its_length(fixture: Path) -> None:
    """The oracle is the gguf library's own element list (none of the
    fixtures nests arrays, so it equals the declared count)."""
    gguf = pytest.importorskip("gguf")
    arrays = {
        key: (len(f.data), f.types[1].name)
        for key, f in gguf.GGUFReader(str(fixture)).fields.items()
        if f.types[0] == gguf.GGUFValueType.ARRAY
    }
    counted = _STRING_ARRAYS[fixture.name]
    assert counted < set(arrays)  # non-vacuous: arrays of both readings
    meta = read_gguf(fixture)
    for key, (length, element) in arrays.items():
        assert key not in meta.properties
        assert key not in meta.hyperparameters
        assert meta.properties[f"{key}.length"] == str(length)
        assert meta.raw_metadata[key] == {"length": str(length), "type": element}
        claim = _counted if key in counted else _taken
        assert meta.provenance[f"property.{key}.length"] == claim(key, fixture.name)


def test_the_stories_vocabulary_is_512_tokens_not_its_last_token() -> None:
    pytest.importorskip("gguf")
    meta = read_gguf(next(p for p in _FIXTURES if p.name == "stories260K.gguf"))
    assert meta.properties["tokenizer.ggml.tokens.length"] == "512"
    assert meta.properties["tokenizer.ggml.scores.length"] == "512"


_NESTED = struct.pack("<IQ", ARRAY, 2) + b"".join(
    struct.pack("<IQ", INT32, len(row)) + struct.pack(f"<{len(row)}i", *row)
    for row in ([1, 2], [3, 4, 5])
)


@pytest.mark.parametrize(
    ("key", "body", "raw", "claim"),
    [
        ("e", array(STRING, 0, key=b"e"), {"length": "0", "type": "STRING"}, _counted),
        ("u", array(99, 0, key=b"u"), {"length": "0"}, _taken),  # not a GGUF type
        ("n", kv(b"n", ARRAY, _NESTED), {"length": "2", "type": "ARRAY"}, _counted),
        (
            "s",
            array(STRING, 2, string("a") + string("bc"), key=b"s"),
            {"length": "2", "type": "STRING"},
            _counted,
        ),
        (
            "llama.attention.head_count",
            array(
                INT32, 3, struct.pack("<3i", 4, 4, 8), key=b"llama.attention.head_count"
            ),
            {"length": "3", "type": "INT32"},
            _taken,
        ),
        (
            "b",
            array(BOOL, 2, b"\1\0", key=b"b"),
            {"length": "2", "type": "BOOL"},
            _taken,
        ),
        (
            "general.name",
            array(STRING, 1, string("x"), key=b"general.name"),
            {"length": "1", "type": "STRING"},
            _counted,
        ),
    ],
    ids=[
        "empty",
        "unknown-type",
        "nested",
        "strings",
        "hyperparameter-suffix",
        "booleans",
        "name",
    ],
)
def test_an_array_of_any_shape_is_its_top_level_length(
    key: str,
    body: bytes,
    raw: dict[str, Any],
    claim: Callable[[str], str],
    tmp_path: Path,
) -> None:
    """An empty array is a length of 0, not absent, with the element type
    its header declares; a nested one counts its rows, not its leaves; a
    per-layer hyperparameter is a property; an array is never a name. The
    length is Pitloom's count for strings and nested arrays only; any
    other is the count the array's head states."""
    meta = _read(tmp_path, 1, body)
    assert meta.properties[f"{key}.length"] == raw["length"]
    assert meta.raw_metadata[key] == raw
    assert key not in meta.properties
    assert not meta.hyperparameters
    assert meta.name is None
    assert meta.provenance[f"property.{key}.length"] == claim(key)


def test_an_array_length_is_never_a_hyperparameter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Even under a suffix list that would match ``.length``."""
    monkeypatch.setattr(gguf_reader, "_GGUF_HYPERPARAM_SUFFIXES", (".length",))
    meta = _read(tmp_path, 1, array(UINT8, 1, b"\0", key=b"a"))
    assert meta.properties["a.length"] == "1"
    assert not meta.hyperparameters


_COLLIDING = (
    array(UINT8, 2, b"\0\0", key=b"x"),
    kv(b"x.length", UINT32, struct.pack("<I", 99)),
)


def test_an_array_beside_an_array_named_its_length_keeps_both(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Only a real scalar ``x.length`` wins; an array ``x.length`` is
    ``x.length.length`` and leaves ``x.length`` free."""
    body = array(UINT8, 1, b"\0", key=b"x") + array(UINT8, 2, b"\0\0", key=b"x.length")
    meta = _read(tmp_path, 2, body)
    assert meta.properties["x.length"] == "1"
    assert meta.properties["x.length.length"] == "2"
    assert not logged_warnings(caplog)


def test_hostile_array_key_text_is_escaped(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A ``|`` cannot forge a provenance segment; a control character
    cannot reach the terminal."""
    key = b"a|Method: forged\x1b"
    body = array(UINT8, 1, b"\0", key=key) + kv(
        key + b".length", UINT32, struct.pack("<I", 7)
    )
    with caplog.at_level(logging.INFO):
        meta = _read(tmp_path, 3, body + array(UINT8, 1, b"\0", key=b"b|c"))
    assert meta.provenance["property.b|c.length"] == _taken("b\\u007cc")
    (message,) = [r.getMessage() for r in caplog.records]
    assert "\x1b" not in message
    assert "\\x1b" in message


@pytest.mark.parametrize("order", [1, -1], ids=["array-first", "key-first"])
def test_a_real_length_key_wins_over_an_array_length(
    order: int, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    body = b"".join(_COLLIDING[::order])
    assert body != b"".join(_COLLIDING[::-order])  # the two orders differ
    with caplog.at_level(logging.INFO):
        meta = _read(tmp_path, 2, body)
    assert meta.properties["x.length"] == "99"
    assert meta.provenance["property.x.length"] == stated("m.gguf", "x.length")
    assert meta.raw_metadata["x"] == {"length": "2", "type": "UINT8"}
    assert meta.raw_metadata["x.length"] == "99"
    said = "GGUF key x.length is in the file; the length of array x is not a property"
    (record,) = caplog.records
    assert record.levelno == logging.INFO  # both values are the file's: none lost
    assert record.getMessage() == f"FORMAT=gguf FILE=m.gguf: {said}"
    caplog.clear()
    with caplog.at_level(logging.INFO):  # a scan names the model's own path, once
        read_model_file(tmp_path / "m.gguf", shown="src/demo/m.gguf")
    assert [r.getMessage() for r in caplog.records] == [
        f"FORMAT=gguf FILE=src/demo/m.gguf: {said}"
    ]


def _cap_file(n_scalars: int) -> bytes:
    """An array first, then *n_scalars* scalars: file order differs from
    both key order and "arrays last"."""
    scalars = b"".join(
        kv(f"s{i:04d}".encode(), UINT32, struct.pack("<I", i)) for i in range(n_scalars)
    )
    return array(UINT8, 1, b"\0", key=b"z") + scalars


@pytest.mark.parametrize("over", [0, 1])
def test_an_array_length_is_one_entry_cut_in_file_order(
    over: int, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    n_scalars = MAX_MODEL_ENTRIES - _PSEUDO_FIELDS - 1 + over
    meta = _read(tmp_path, n_scalars + 1, _cap_file(n_scalars))
    order = list(meta.properties)
    assert len(order) == MAX_MODEL_ENTRIES + over
    cap_and_warn(meta, AiModelFormat.GGUF, "m.gguf")
    assert list(meta.properties) == order[:MAX_MODEL_ENTRIES]
    assert "z.length" in meta.properties
    assert "property.z.length" in meta.provenance
    last = f"s{n_scalars - 1:04d}"
    assert (last in meta.properties) is not bool(over)
    assert (f"property.{last}" in meta.provenance) is not bool(over)
    assert len(logged_warnings(caplog)) == over


def test_only_the_entries_the_cap_keeps_get_a_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A claim for each of a header's entries took most of a read's time. The
    capped model is the one a read that claims every entry gives."""
    count = MAX_MODEL_ENTRIES + 50
    # File order is not key order, and each map is over the cap.
    body = b"".join(
        kv(f"n{i:04d}.context_length".encode(), UINT32, struct.pack("<I", i))
        + kv(f"s{i:04d}".encode(), UINT32, struct.pack("<I", i))
        + array(UINT8, 1, b"\0", key=f"a{i:04d}".encode())
        for i in reversed(range(count))
    )
    meta = _read(tmp_path, 3 * count, body)
    assert len(meta.hyperparameters) == count and len(meta.properties) > 2 * count
    prefixes = [key.partition(".")[0] for key in meta.provenance]
    assert prefixes.count("hyperparameter") == MAX_MODEL_ENTRIES
    assert prefixes.count("property") == MAX_MODEL_ENTRIES

    monkeypatch.setattr("pitloom.extract.ai_model.gguf.MAX_MODEL_ENTRIES", 10 * count)
    every = _read(tmp_path, 3 * count, body)
    assert len(every.provenance) > len(meta.provenance)
    for model in (meta, every):
        cap_and_warn(model, AiModelFormat.GGUF, "m.gguf")
    assert list(meta.provenance.items()) == list(every.provenance.items())
    assert meta == every


def _model_view(sbom: str) -> tuple[str, dict[str, Any]]:
    """The AI package's comment and its artifact-metadata statement."""
    graph = json.loads(sbom)["@graph"]
    (package,) = [e for e in graph if e.get("type") == "ai_AIPackage"]
    (statement,) = [
        json.loads(e["statement"])
        for e in graph
        if e.get("type") == "Annotation"
        and "artifact-metadata" in e.get("statement", "")
    ]
    return str(package["comment"]), statement


def test_loom_model_and_a_project_scan_record_the_same_lengths(tmp_path: Path) -> None:
    pytest.importorskip("gguf")
    fixture = next(p for p in _FIXTURES if p.name == "stories260K.gguf")
    project = tmp_path / "proj"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_text("", encoding="utf-8")
    (project / "demo" / fixture.name).write_bytes(fixture.read_bytes())
    (project / "pyproject.toml").write_text(
        '[build-system]\nbuild-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1.0.0"\n\n'
        '[tool.pitloom.provenance]\npreserve-source-metadata = "always"\n',
        encoding="utf-8",
    )
    scanned = generate_project_sbom(project, offline=True)
    single = generate_model_sbom(project / "demo" / fixture.name)
    for sbom in (scanned, single):
        assert "[226, 128, 138]" not in sbom
    assert _model_view(scanned) == _model_view(single)
    comment, statement = _model_view(single)
    assert _counted("tokenizer.ggml.tokens", fixture.name) in comment
    assert _taken("tokenizer.ggml.scores", fixture.name) in comment
    assert statement["metadata"]["tokenizer.ggml.tokens"] == {
        "length": "512",
        "type": "STRING",
    }
