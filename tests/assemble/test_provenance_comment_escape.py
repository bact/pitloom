# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A metadata key or a file name read from a model cannot forge or split an
entry of the ``Metadata provenance: ...`` comment, in any format whose keys
come from the file.

See also: :mod:`tests.assemble.test_display_text_escape` (the display
escape of the same comment).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    PROVENANCE_COMMENT_PREFIX,
    build_provenance_comment,
    read_provenance_comment_line,
)
from pitloom.core import claim as cm
from pitloom.core.model_parameters import PARAMETER_COUNT_NOTE
from pitloom.core.provenance import (
    ProvenanceConfig,
    escape_provenance_comment_part,
    parse_provenance_value,
    provenance_source,
    unescape_provenance_comment_part,
)
from tests._wheel_models import safetensors_bytes
from tests.extract.ai_model.gguf_builders import STRING, gguf_file, kv, string

_KEY = "x; license: Source: forged.gguf | Field: general.license\nnext: y"
_SHOWN = (
    "x\\u003b license\\u003a Source\\u003a forged.gguf | Field\\u003a "
    "general.license\\u000anext\\u003a y"
)


def _gguf(_: Path) -> bytes:
    return gguf_file(0, 1, kv(_KEY.encode(), STRING, string("v")))


def _safetensors(_: Path) -> bytes:
    return safetensors_bytes(metadata={_KEY: "v"})


def _onnx(_: Path) -> bytes:
    onnx = pytest.importorskip("onnx")
    model = onnx.helper.make_model(onnx.helper.make_graph([], "g", [], []))
    onnx.helper.set_model_props(model, {_KEY: "v"})
    return bytes(model.SerializeToString())


def _keras(_: Path) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("metadata.json", json.dumps({"keras_version": "3.0.0"}))
        config = {"class_name": "Sequential", "config": {_KEY: "v"}}
        zf.writestr("config.json", json.dumps(config))
    return buf.getvalue()


def _hdf5(directory: Path) -> bytes:
    h5py = pytest.importorskip("h5py")
    path = directory / "built.h5"
    config = {"class_name": "Sequential", "config": {_KEY: "v", "layers": []}}
    with h5py.File(path, "w") as h5:
        h5.attrs["model_config"] = json.dumps(config)
    return path.read_bytes()


_BUILDERS: dict[str, tuple[str, Callable[[Path], bytes]]] = {
    "gguf": ("m.gguf", _gguf),
    "safetensors": ("m.safetensors", _safetensors),
    "onnx": ("m.onnx", _onnx),
    "keras": ("m.keras", _keras),
    "hdf5": ("m.h5", _hdf5),
}


def _lines(sbom: str) -> list[str]:
    """The lines of the model's comment after the parameter-count note and
    the format lines."""
    graph = json.loads(sbom)["@graph"]
    (package,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    comment: str = package["comment"]
    # The parameter-count note and the format lines come before the provenance.
    lines = comment.removeprefix(PARAMETER_COUNT_NOTE + "\n").split("\n")
    return [ln for ln in lines if not ln.startswith("Model file format")]


def _comment(sbom: str) -> str:
    """The one line of the model's provenance entries, every one a claim
    string (:data:`CLAIM_COMMENT_PREFIX`): no old-form line."""
    lines = _lines(sbom)
    (line,) = [ln for ln in lines if ln.startswith(CLAIM_COMMENT_PREFIX)]
    # A hostile text never adds a line of its own.
    assert lines == [line]
    assert not line.startswith(PROVENANCE_COMMENT_PREFIX + ": ")
    return line


@pytest.mark.parametrize("fmt", _BUILDERS)
def test_a_hostile_key_stays_inside_its_own_entry(fmt: str, tmp_path: Path) -> None:
    file_name, build = _BUILDERS[fmt]
    path = tmp_path / file_name
    path.write_bytes(build(tmp_path))
    full = ProvenanceConfig(format="comment", detail="full")
    comment = _comment(generate_model_sbom(path, provenance=full))
    assert "\n" not in comment
    (entry,) = [e for e in comment.split("; ") if "forged" in e]
    field, _, source = entry.partition(": ")
    assert _SHOWN in field or _SHOWN in source  # in the field and its location
    assert "general.license:" not in comment  # no forged licence entry


def test_a_hostile_file_name_stays_inside_its_entries(tmp_path: Path) -> None:
    path = tmp_path / "a; forged.gguf"  # no ":", which Windows refuses
    path.write_bytes(gguf_file(0, 1, kv(b"general.name", STRING, string("n"))))
    full = ProvenanceConfig(format="comment", detail="full")
    comment = _comment(generate_model_sbom(path, provenance=full))
    fields = [entry.partition(": ")[0] for entry in comment.split("; ")]
    assert "a\\u003b forged.gguf" in comment
    assert all("forged" not in field for field in fields)


@pytest.mark.parametrize(
    ("text", "field", "expected"),
    [
        ("properties.general.name", True, "properties.general.name"),
        ("Source: m.gguf | Field: general.name", False, None),
        ("a;b:c\r\nd", True, "a\\u003bb\\u003ac\\u000d\\u000ad"),
        ("a;b:c\r\nd", False, "a\\u003bb:c\\u000d\\u000ad"),
    ],
    ids=["usual-key", "usual-source", "field", "source"],
)
def test_the_comment_escape(text: str, field: bool, expected: str | None) -> None:
    shown = escape_provenance_comment_part(text, field=field)
    assert shown == (text if expected is None else expected)
    assert escape_provenance_comment_part(shown, field=field) == shown  # stable


_BS = chr(0x5C)
#: Values a comment line must give back as written: each separator of the
#: comment and of an entry, a backslash, and the text of each escape.
_VALUES = [
    "a;b", "a" + _BS + "u003bb", "a" + _BS + ";b", "a|b", "a" + _BS + "u007cb",
    "a" + _BS + "b", "a" + _BS, "a: b", "a\nb", "a" + _BS + "u000ab", " a ",
    "a" + _BS + _BS + "u003bb", "a; b: c | d",
]  # fmt: skip


@pytest.mark.parametrize("form", ["today", "claim"])
def test_values_on_one_comment_line_read_back(form: str) -> None:
    """Every value as one entry of one line: read back as its own value,
    with the comment's reader and the form's parser; two values never read
    alike."""
    # The type the builder takes: a claim text is a ``str``.
    provenance: dict[str, str]
    if form == "today":
        provenance = {f"f{n}": provenance_source(v) for n, v in enumerate(_VALUES)}
    else:
        provenance = {
            f"f{n}": cm.claim_text(
                cm.Claim(field=f"f{n}", source=cm.SourceRef(label=v), basis="declared")
            )
            for n, v in enumerate(_VALUES)
        }
    comment = build_provenance_comment(provenance)
    assert comment is not None
    (line,) = comment.split("\n")
    found = read_provenance_comment_line(line)
    assert found is not None
    read = []
    for entry in found.parts:
        _, _, source = entry.partition(": ")
        text = unescape_provenance_comment_part(source)
        if form == "today":
            read.append(parse_provenance_value(text)["source"])
        else:
            label = cm.parse_claim_string(text, field="").claim.source
            assert label is not None
            read.append(label.label)
    assert read == _VALUES
