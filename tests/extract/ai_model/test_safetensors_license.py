# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The model licence of a Safetensors file: ``modelspec.license`` of its
``__metadata__`` (ModelSpec, as stable-diffusion-xl-base-1.0 and
stable-cascade write it: a licence name, not an SPDX expression), else the
plain ``license`` key (LTX-Video, LTX-2: a name or the licence text).

See also: :mod:`tests.extract.ai_model.test_safetensors`.
"""

from __future__ import annotations

import json
import logging
import struct
from pathlib import Path

import pytest

from pitloom.extract.ai_model.safetensors import read_safetensors


def _file(path: Path, metadata: dict[str, object] | None) -> Path:
    """A valid Safetensors file of one tensor with *metadata*."""
    table: dict[str, object] = (
        {"__metadata__": metadata} if metadata is not None else {}
    )
    table["t"] = {"dtype": "U8", "shape": [1], "data_offsets": [0, 1]}
    header = json.dumps(table).encode()
    path.write_bytes(struct.pack("<Q", len(header)) + header + b"\0")
    return path


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("CreativeML Open RAIL++-M License", "CreativeML Open RAIL++-M License"),
        ("  Apache-2.0\n", "Apache-2.0"),
        ("MIT OR Apache-2.0", "MIT OR Apache-2.0"),
    ],
    ids=["name", "trimmed", "expression"],
)
def test_modelspec_license_is_the_model_licence(
    tmp_path: Path, value: str, expected: str
) -> None:
    meta = read_safetensors(
        _file(tmp_path / "m.safetensors", {"modelspec.license": value})
    )

    assert meta.license == expected
    assert meta.provenance["license"].endswith("Field: __metadata__.modelspec.license")
    # the key stays a property and in the verbatim metadata either way
    assert meta.properties["modelspec.license"] == value


@pytest.mark.parametrize(
    "metadata",
    [
        None,
        {"format": "pt"},
        {"modelspec.license": ""},
        {"modelspec.license": "   "},
        {"licence": "MIT", "modelspec.licence": "MIT"},
        {"modelspec.license": " ", "license": ""},
    ],
    ids=["no-metadata", "no-key", "empty", "blank", "other-keys", "both-blank"],
)
def test_an_absent_or_blank_licence_stays_absent_and_quiet(
    tmp_path: Path, metadata: dict[str, object] | None, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        meta = read_safetensors(_file(tmp_path / "m.safetensors", metadata))

    assert meta.license is None
    assert "license" not in meta.provenance
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_a_licence_name_is_text_without_the_spdx_only_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The key holds free text, so a name that is no SPDX expression is not a
    broken expression (GGUF ``general.license`` is expression-only)."""
    path = _file(tmp_path / "m.safetensors", {"modelspec.license": "Some Terms v2"})

    with caplog.at_level(logging.WARNING):
        meta = read_safetensors(path)

    assert meta.license == "Some Terms v2"
    assert not caplog.records


@pytest.mark.parametrize(
    ("metadata", "expected", "key"),
    [
        ({"license": " Apache License 2.0 "}, "Apache License 2.0", "license"),
        (
            {"license": "  LTX-2 Community License Agreement\n  terms\n"},
            "LTX-2 Community License Agreement\n  terms",
            "license",
        ),
        ({"modelspec.license": "MIT", "license": "BSD-3-Clause"}, "MIT", None),
        ({"modelspec.license": "  ", "license": "MIT"}, "MIT", "license"),
    ],
    ids=["name", "text", "modelspec-first", "blank-gives-way"],
)
def test_the_plain_license_key_is_the_fallback(
    tmp_path: Path, metadata: dict[str, object], expected: str, key: str | None
) -> None:
    meta = read_safetensors(_file(tmp_path / "m.safetensors", metadata))

    assert meta.license == expected
    field = key or "modelspec.license"
    assert meta.provenance["license"].endswith(f"Field: __metadata__.{field}")


@pytest.mark.parametrize(
    ("metadata", "expected", "key"),
    [
        ({"model_version": "2.3.0"}, "2.3.0", "model_version"),
        ({"version": "1", "model_version": "2.3.0"}, "1", "version"),
        ({"version": " ", "model_version": "2.3.rc1"}, "2.3.rc1", "model_version"),
    ],
    ids=["model-version", "version-first", "blank-gives-way"],
)
def test_model_version_is_the_last_version_key(
    tmp_path: Path, metadata: dict[str, object], expected: str, key: str
) -> None:
    """LTX-2 writes its version under ``model_version``, beside ``license``."""
    meta = read_safetensors(_file(tmp_path / "m.safetensors", metadata))

    assert meta.version == expected
    assert meta.provenance["version"] == (
        f"Source: m.safetensors | Field: __metadata__.{key}"
    )


@pytest.mark.parametrize(
    ("metadata", "framework", "key"),
    [
        ({"format": "pt"}, "pytorch", "format"),
        ({"format": " tf "}, "tensorflow", "format"),
        ({"format": "np"}, "numpy", "format"),
        ({"format": "jax"}, "jax", "format"),
        ({"format": "PT"}, "PT", "format"),
        ({"modelspec.implementation": "pt"}, "pt", "modelspec.implementation"),
        (
            {"format": " ", "modelspec.implementation": "sgm"},
            "sgm",
            "modelspec.implementation",
        ),
        ({"format": "  "}, None, None),
    ],
    ids=[
        "format",
        "tf-stripped",
        "np",
        "unknown",
        "case-kept",
        "implementation-kept",
        "blank-gives-way",
        "blank",
    ],
)
def test_the_framework_cites_its_key_and_a_blank_one_is_none(
    tmp_path: Path, metadata: dict[str, object], framework: str | None, key: str | None
) -> None:
    meta = read_safetensors(_file(tmp_path / "m.safetensors", metadata))
    assert meta.format_info.framework == framework
    if key is None:
        assert "framework" not in meta.provenance
    else:
        assert meta.provenance["framework"] == (
            f"Source: m.safetensors | Field: __metadata__.{key}"
        )
