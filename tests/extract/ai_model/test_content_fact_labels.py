# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance entry of each content fact a model reader derives (a
parameter count, an array length, an archive's member count) for a file
of a hostile name, pinned whole.

The name is the entry's ``Source`` label, taken from the path: the entry
is its sanitised text, whichever way the reader builds it. Two names: one
every file system takes (spaces, a ``%``, a non-ASCII letter and U+202E,
which the sanitiser escapes), run everywhere; and one with a ``|``, a
newline and a backslash, which Windows cannot name (a backslash is its
separator), skipped there only.

See also: tests/extract/ai_model/test_provenance_golden.py (the fixtures'
own names), tests/core/test_legacy_entry.py (the claim form of each shape).
"""

from __future__ import annotations

import shutil
import struct
import sys
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.ai_model import _gguf_bounds, read_ai_model
from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.gguf import read_gguf
from tests.extract.ai_model.gguf_builders import (
    STRING,
    UINT8,
    array,
    gguf_with_tensors,
    kv,
    string,
    tensor_info,
)

pytestmark = pytest.mark.platform  # files, a memory map

#: Windows has no file name with a pipe, a newline or a backslash.
_NO_POSIX_NAMES = sys.platform == "win32"

_ROOT = Path(__file__).parents[2] / "fixtures" / "aimodels"
#: (file name stem, the label the entries carry): U+202E and the newline
#: are escaped, the backslash doubled, the pipe becomes a slash.
_NAMES = [
    pytest.param(
        "a b%c" + chr(0xE9) + chr(0x202E) + "d",
        "a b%c" + chr(0xE9) + "\\u202ed",
        id="portable",
    ),
    pytest.param(
        "a|b\nc\\d",
        "a\\u007cb\\u000ac\\\\d",
        id="posix",
        marks=pytest.mark.skipif(_NO_POSIX_NAMES, reason="no such name on Windows"),
    ),
]
_COUNT = "Method: derived | Technique: element-count | Basis: measured"
#: A count a header states, the entries not read.
_STATED_COUNT = "Method: derived | Technique: element-count | Basis: declared"
_SUM = "Method: derived | Technique: tensor-element-sum | Basis: declared"
_KIND = "Kind: artifact-content"
_ARCHIVE = f"{_KIND} | Asserter: sbom-tool | {_COUNT}"

#: (fixture, library it needs, provenance key, rest of the entry after the
#: ``Source`` segment): one per writer of a content fact and per caller.
_CASES = [
    (
        "crfsuite/complete.crfsuite",
        "",
        "parameter_count",
        f"{_KIND} | Location: FEAT.num | Asserter: sbom-tool | {_STATED_COUNT}",
    ),
    (
        "onnx/light-inception-v2.onnx",
        "onnx",
        "parameter_count",
        f"{_KIND} | Location: graph.initializer, graph.sparse_initializer | "
        f"Asserter: sbom-tool | {_SUM}",
    ),
    (
        "safetensors/phi-tiny-random.safetensors",
        "safetensors",
        "parameter_count",
        f"{_KIND} | Location: tensor shapes | Asserter: sbom-tool | {_SUM}",
    ),
    (
        "gguf/stories260K.gguf",
        "gguf",
        "parameter_count",
        f"{_KIND} | Location: tensor_infos | Asserter: sbom-tool | {_SUM}",
    ),
    (
        "gguf/stories260K.gguf",
        "gguf",
        "property.tokenizer.ggml.tokens.length",
        f"{_KIND} | Location: tokenizer.ggml.tokens | Asserter: sbom-tool | {_COUNT}",
    ),
    (
        "pytorch_pt2/example-model.pt2",
        "",
        "parameter_count",
        f"{_KIND} | Location: data/weights/model_weights_config.json "
        f"tensor_meta.sizes | Asserter: sbom-tool | {_SUM}",
    ),
    ("pytorch_pt2/example-model.pt2", "", "property.archive_member_count", _ARCHIVE),
    ("pytorch/example-model.pt", "", "property.archive_member_count", _ARCHIVE),
    ("keras/example-model.keras", "", "property.archive_member_count", _ARCHIVE),
]
_IDS = [
    f"{Path(rel).suffix[1:]}-{key.rsplit('.', maxsplit=1)[-1]}"
    for rel, _, key, _ in _CASES
]


@pytest.mark.parametrize(("stem", "label"), _NAMES)
@pytest.mark.parametrize(("rel", "library", "key", "rest"), _CASES, ids=_IDS)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_content_fact_of_a_hostile_file_name(
    tmp_path: Path, rel: str, library: str, key: str, rest: str, stem: str, label: str
) -> None:
    if library:
        pytest.importorskip(library)
    path = tmp_path / (stem + Path(rel).suffix)
    shutil.copy(_ROOT / rel, path)
    provenance = read_ai_model(path).provenance
    suffix = Path(rel).suffix
    assert provenance[key] == f"Source: {label}{suffix} | {rest}"


def _bounded(tmp_path: Path, stem: str) -> AiModelMetadata:
    """An array of two strings the bound cuts short, in a file named
    *stem*."""
    pytest.importorskip("gguf")
    empty = struct.pack("<Q", 0)
    body = (
        kv(b"general.name", STRING, string("m"))
        + array(STRING, 2, empty * 2, key=b"a")
        + array(STRING, 2, empty * 2, key=b"s")
        + kv(b"later", UINT8, b"\0")
    )
    path = tmp_path / (stem + ".gguf")
    path.write_bytes(gguf_with_tensors([tensor_info("t", (2,))], 4, body, data_bytes=8))
    return read_gguf(path)


@pytest.mark.parametrize(("stem", "label"), _NAMES)
def test_a_declared_array_length_of_a_hostile_file_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stem: str, label: str
) -> None:
    limits = Limits(max_gguf_skipped_elements=3, max_gguf_parsed=40)
    monkeypatch.setattr(_gguf_bounds, "GGUF_LIMITS", limits)
    provenance = _bounded(tmp_path, stem).provenance
    assert provenance["property.s.length"] == (
        f"Source: {label}.gguf | {_KIND} | Location: s | Asserter: originator | "
        "Technique: stated-length | Basis: declared"
    )
    assert provenance["property.a.length"] == (
        f"Source: {label}.gguf | {_KIND} | Location: a | Asserter: sbom-tool | {_COUNT}"
    )
