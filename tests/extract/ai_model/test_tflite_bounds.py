# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The TensorFlow Lite adapter at its bounds and on broken files: each
bound as a cap (the whole model, or the parameter count alone), each
failure as a :class:`ValueError` with its cause, and a fuzz corpus through
the adapter, which raises nothing but those.

See also: :mod:`pitloom.extract.ai_model.tflite` and ``test_tflite.py``.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import random
import struct
from pathlib import Path
from typing import NoReturn

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.source_metadata import MAX_MODEL_ENTRIES
from pitloom.extract.ai_model import _mapped_file as mapped_file
from pitloom.extract.ai_model import tflite as adapter
from pitloom.extract.ai_model.formats import Limits, Malformed, UnsupportedVersion
from pitloom.extract.ai_model.formats.tflite import LISTED
from pitloom.extract.ai_model.limits import ModelOverCap, cap_and_warn
from pitloom.extract.ai_model.tflite import read_tflite
from pitloom.logging_config import CODE_ATTR
from tests.extract.ai_model.entry_text import stated
from tests.fixtures.tflite_build import (
    aliased_signatures,
    model,
    offset_buffer,
    rich,
    shared_buffers,
    subgraph,
    tensor,
    tflite,
)

pytestmark = pytest.mark.platform  # a memory map, files in tmp_path


def _write(tmp_path: Path, data: bytes, name: str = "m.tflite") -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


@pytest.mark.parametrize(
    ("bound", "limit", "reason"),
    [
        ("max_tflite_subgraphs", 1, "larger than the 1-entry TFLite-subgraphs cap"),
        ("max_tflite_string_bytes", 2, "larger than the 2-byte TFLite-string cap"),
        # a work budget, said in units (bytes looked at, 16 a table more),
        # never the file's size
        ("max_tflite_read_bytes", 64, "larger than the 64-unit TFLite-read cap"),
    ],
    ids=["count", "string", "work"],
)
def test_a_bound_on_the_model_is_a_cap_on_the_model(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    bound: str,
    limit: int,
    reason: str,
) -> None:
    monkeypatch.setattr(adapter, "TFLITE_LIMITS", Limits(**{bound: limit}))
    with pytest.raises(ModelOverCap) as raised:
        read_tflite(_write(tmp_path, rich()))
    cap = raised.value.cap
    assert (cap.limit, cap.reason, cap.model_format) == (limit, reason, "tflite")
    assert raised.value.fault == "over-reader-model-limit"


@pytest.mark.parametrize("most", [1, 2], ids=["over", "at"])
def test_the_weight_bound_leaves_only_the_count_unmeasured(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    most: int,
) -> None:
    """Two weight buffers: past the bound the model is read and its count
    is claimed ``not-measured`` with one ``over-cap`` line; at it, counted."""
    monkeypatch.setattr(adapter, "TFLITE_LIMITS", Limits(max_tflite_weights=most))
    meta = read_tflite(_write(tmp_path, shared_buffers()))
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert meta.properties["subgraph_count"] == "2"
    if most == 2:
        assert meta.parameter_count == 10 and not warnings
        assert meta.properties["weight_buffer_count"] == "2"
        return
    assert meta.parameter_count is None
    assert "weight_buffer_count" not in meta.properties
    assert meta.provenance["parameter_count"] == (
        "Source: m.tflite | Kind: artifact-content"
        " | Location: subgraphs.tensors, buffers | Asserter: sbom-tool"
        " | Method: derived | Technique: tensor-element-sum"
        " | Basis: not-measured | Reason: over-reader-field-limit | Reason-Class: limit"
    )
    [record] = warnings
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert "larger than the 1-entry TFLite-weights cap" in record.getMessage()
    assert "parameter count not recorded" in record.getMessage()


@pytest.mark.parametrize(
    ("data", "match", "cause"),
    [
        (b"", "not a readable TensorFlow Lite model", Malformed),
        (
            b"\x1c\x00\x00\x00TFL3" + bytes(24),
            "vtable of the table at 28 has size 0",
            Malformed,
        ),
        (
            tflite(model([subgraph([])], version=2)),
            "schema version 2 is not 3",
            UnsupportedVersion,
        ),
        (
            offset_buffer(past_end=8),
            "buffer 1 of 40 bytes runs past the end",
            Malformed,
        ),
    ],
    ids=["empty", "zero-vtable", "version", "buffer-past-end"],
)
def test_a_file_that_does_not_parse_is_a_value_error(
    tmp_path: Path, data: bytes, match: str, cause: type[Exception]
) -> None:
    with pytest.raises(ValueError, match=match) as raised:
        read_tflite(_write(tmp_path, data))
    assert isinstance(raised.value.__cause__, cause)


def test_a_file_that_cannot_be_opened_is_a_value_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="^Failed to read TensorFlow Lite file"):
        read_tflite(tmp_path / "absent.tflite")


@pytest.mark.parametrize(
    "error",
    [
        OverflowError("cannot fit 'int' into an index-sized integer"),
        ValueError("empty"),
    ],
    ids=["over-address-space", "emptied"],
)
def test_a_file_that_cannot_be_mapped_is_a_value_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    """A file over 2 GB on a 32-bit Python (``OverflowError``), or one
    emptied after its size was looked at, fails as any read does: only the
    documented exceptions leave the reader."""

    def refuse(*_args: object, **_kwargs: object) -> NoReturn:
        raise error

    monkeypatch.setattr(mapped_file, "mmap", refuse)
    with pytest.raises(
        ValueError, match="^Failed to read TensorFlow Lite file"
    ) as raised:
        read_tflite(_write(tmp_path, shared_buffers()))
    assert raised.value.__cause__ is error


def test_a_fuzz_corpus_raises_only_the_coded_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Seeded mutations of a rich model, read through the adapter: each is
    read, a :class:`ValueError` (``source-malformed`` or
    ``format-unsupported`` for the scanner) or a
    :class:`~pitloom.extract.ai_model.limits.ModelOverCap`; any other
    exception fails the test."""
    monkeypatch.setattr(adapter, "TFLITE_LIMITS", Limits(max_tflite_read_bytes=1 << 18))
    data = rich()
    rng = random.Random("tflite-adapter")
    seen: set[str] = set()
    path = tmp_path / "f.tflite"
    for _ in range(300):
        mutated = bytearray(data)
        for _ in range(rng.randint(1, 6)):
            mutated[rng.randrange(len(mutated))] = rng.randrange(256)
        if rng.random() < 0.3:
            word = rng.choice((0, 1, 0xFFFF_FFFF, 0x7FFF_FFFF, len(data)))
            struct.pack_into("<I", mutated, rng.randrange(len(mutated) - 4), word)
        path.write_bytes(bytes(mutated))
        try:
            meta = read_tflite(path)
        except (ModelOverCap, ValueError) as exc:
            seen.add(type(exc).__name__)
        else:
            seen.add("read")
            assert all(isinstance(v, str) for v in meta.provenance.values())
    assert {"read", "ValueError"} <= seen


def test_a_read_states_its_schema_version_as_the_file_has_it(tmp_path: Path) -> None:
    meta = read_tflite(_write(tmp_path, tflite(model([]))))
    assert meta.format_info.format_version == "3"
    assert meta.provenance["property.schema_version"] == stated("m.tflite", "/version")


def test_long_inputs_are_read_one_past_the_cap_and_cut_by_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The reader builds one input past the entries kept, never all 5,000,
    so the shared cut still sees the list was longer: 1,000 kept, the cut
    said once and on the claim."""
    assert LISTED == MAX_MODEL_ENTRIES + 1
    data = tflite(model([subgraph([tensor([1], name="x")], [0] * 5000, [0])]))
    meta = read_tflite(_write(tmp_path, data))
    assert (len(meta.inputs), len(meta.outputs)) == (LISTED, 1)
    cap_and_warn(meta, AiModelFormat.TFLITE, "m.tflite")
    assert len(meta.inputs) == MAX_MODEL_ENTRIES
    assert meta.provenance["input"].endswith(" | Change: cut")
    [record] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert getattr(record, CODE_ATTR) == "over-cap/reader-field-limit"
    assert "the first 1000 kept in inputs" in record.getMessage()


def test_aliased_signatures_keep_one_total_of_names(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A 5 KB file of 4,096 offsets to one signature of 2 x 1,001 aliased
    maps: 1,000 signatures and 1,000 names kept in all, not 1,000 a list
    (some 8 million), the cut said once and on the claim."""
    meta = read_tflite(_write(tmp_path, aliased_signatures(4096, 1001)))
    text = meta.properties["signature_defs"]
    assert len(text) < 64 * 1024
    found = json.loads(text)
    assert len(found) == MAX_MODEL_ENTRIES
    assert sum(len(s["inputs"]) + len(s["outputs"]) for s in found) == 1000
    assert meta.provenance["property.signature_defs"].endswith(" | Change: cut")
    [record] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert record.getMessage().endswith(
        "the first 1000 kept in property.signature_defs, property.signature_defs.inputs"
    )
