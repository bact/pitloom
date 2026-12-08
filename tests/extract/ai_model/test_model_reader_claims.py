# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of the GGUF reader and the archive listing (wiring
step 3, PR 3.1): each site carries the facets of ``claims.md`` while its
entry stays today's string.

The ``*_entries`` tests pin today's strings and read no claim, so they
pass on the tree before the conversion as well; the ``*_facets`` tests
read the claims through a spy (:mod:`tests.extract.ai_model.claim_spy`),
so a wiring slip that keeps the string (a technique or a location
dropped) fails them.

See also: tests/extract/ai_model/test_model_reader_claims_onnx.py (ONNX,
Safetensors).
"""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.ai_model.archive_member import record_archive_contents
from pitloom.extract.ai_model.gguf import read_gguf
from tests.extract.ai_model.claim_spy import spy_claims, written
from tests.extract.ai_model.gguf_builders import (
    STRING,
    UINT32,
    array,
    gguf_file,
    kv,
    string,
)

pytestmark = pytest.mark.platform  # model files written and read

_F = "m.gguf"
_S = f"Source: {_F}"
_AC = "artifact-content"
_ORIGINATOR = ("originator", None, None, "declared", ())


def _text(key: str, value: str) -> bytes:
    return kv(key.encode(), STRING, string(value))


def _number(key: str, value: int) -> bytes:
    return kv(key.encode(), UINT32, struct.pack("<I", value))


def _listed(*names: str) -> bytes:
    payload = b"".join(string(name) for name in names)
    return array(STRING, len(names), payload, key=b"general.datasets")


#: Every field the GGUF reader claims, and four datasets of each spelling.
_FULL = (
    _text("general.name", "N"),
    _text("general.description", "D"),
    _text("general.architecture", "llama"),
    _text("general.version", "1.0"),
    _number("general.file_type", 15),
    _text("general.author", "A"),
    _text("general.organization", "O"),
    _text("general.license", "MIT"),
    _number("llama.context_length", 2048),
    _number("general.dataset.count", 3),
    _text("general.dataset.0.repo_url", "https://huggingface.co/datasets/o/squad"),
    _text("general.dataset.1.name", "My Data"),
    _text("general.dataset.1.repo_url", "https://huggingface.co/owner/my-data"),
    _text("general.dataset.2.name", "plain"),
    _text("general.dataset.2.version", "2"),
    _text("general.dataset.2.author", "Ann"),
    _listed("https://huggingface.co/datasets/x/y", "listed", "https://e.org/d"),
)


def _read(tmp_path: Path, *pairs: bytes) -> AiModelMetadata:
    pytest.importorskip("gguf")
    path = tmp_path / _F
    path.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    return read_gguf(path)


def _field(key: str, method: str = "") -> str:
    entry = f"{_S} | Field: {key}"
    return f"{entry} | Method: {method}" if method else entry


def test_the_gguf_model_entries(tmp_path: Path) -> None:
    """Today's strings of G1 to G4, G6, G7, G9 and L1."""
    provenance = _read(tmp_path, *_FULL).provenance
    expected = {
        "name": _field("general.name"),
        "description": _field("general.description"),
        "architecture": _field("general.architecture"),
        "version": _field("general.version"),
        "quantization": _field("general.file_type"),
        "originators": _field("general.author, general.organization"),
        "license": _field("general.license"),
        "hyperparameters.llama.context_length": _field("llama.context_length"),
        "properties.general.name": _field("general.name"),
        "properties.GGUF.version": _field("GGUF.version"),
        "properties.GGUF.tensor_count": _field("GGUF.tensor_count"),
        "properties.GGUF.kv_count": _field("GGUF.kv_count"),
        "datasets": _field("general.dataset.<id>.*, general.datasets"),
        "format_version": _field("GGUF.version"),
    }
    assert {k: provenance[k] for k in expected} == expected


def test_the_gguf_dataset_entries(tmp_path: Path) -> None:
    """Today's strings of D1 to D4: a Hub page and a ``gguf-py`` id (the
    name ``hub_dataset_id``), a numbered entry, three listed elements."""
    meta = _read(tmp_path, *_FULL)
    url0, url1 = "general.dataset.0.repo_url", "general.dataset.1.repo_url"
    listed = "general.datasets"
    assert [d.metadata.provenance for d in meta.datasets] == [
        {"name": _field(url0, "hub_dataset_id"), "download_url": _field(url0)},
        {
            "name": _field(url1, "hub_dataset_id"),
            "download_url": _field(url1, "hub_dataset_id"),
        },
        {
            "name": _field("general.dataset.2.name"),
            "version": _field("general.dataset.2.version"),
            "creator": _field("general.dataset.2.author"),
        },
        {"name": _field(listed, "hub_dataset_id"), "download_url": _field(listed)},
        {"name": _field(listed)},
        {"name": _field(listed), "download_url": _field(listed)},
    ]


def test_the_gguf_model_facets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = spy_claims(monkeypatch)
    _read(tmp_path, *_FULL)
    read = ("originator", None, None, "declared", ())
    measured = ("sbom-tool", "derived", "code-lookup", "measured", ())
    keys_read = (
        "general.dataset.0.repo_url",
        "general.dataset.1.repo_url",
        "general.dataset.1.name",
        "general.dataset.2.name",
        "general.dataset.2.version",
        "general.dataset.2.author",
        "general.datasets",
    )
    model = {
        "description": [("description", _F, _AC, "general.description", *read)],
        "architecture": [("architecture", _F, _AC, "general.architecture", *read)],
        "version": [("version", _F, _AC, "general.version", *read)],
        "quantization": [("quantization", _F, _AC, "general.file_type", *measured)],
        "originators": [
            (
                "originators",
                _F,
                _AC,
                ("general.author", "general.organization"),
                *read,
            )
        ],
        "license": [("license", _F, _AC, "general.license", *read)],
        "hyperparameters.llama.context_length": [
            ("hyperparameters.llama.context_length", _F, _AC, "llama.context_length")
            + read
        ],
        "properties.GGUF.kv_count": [
            ("properties.GGUF.kv_count", _F, _AC, "header/kv_count", *read)
        ],
        "properties.GGUF.version": [
            ("properties.GGUF.version", _F, _AC, "header/version", *read)
        ],
        "properties.general.name": [
            ("properties.general.name", _F, _AC, "general.name", *read)
        ],
        "datasets": [("datasets", _F, _AC, keys_read, *read)],
    }
    # The datasets are read first: the model's own claim of a field is the
    # last.
    assert {field: written(seen, field)[-1:] for field in model} == model
    assert written(seen, "name")[-1] == ("name", _F, _AC, "general.name", *read)


def test_the_gguf_dataset_facets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D1's name is picked out of the URL (``parsed``, ``url-path``); every
    other dataset field is read at its key."""
    seen = spy_claims(monkeypatch)
    _read(tmp_path, *_FULL)
    url0, url1 = "general.dataset.0.repo_url", "general.dataset.1.repo_url"
    listed = "general.datasets"
    picked = ("originator", "parsed", "url-path", "declared", ())
    assert written(seen, "name")[:-1] == [
        ("name", _F, _AC, url0, *picked),
        ("name", _F, _AC, url1, *picked),
        ("name", _F, _AC, "general.dataset.2.name", *_ORIGINATOR),
        ("name", _F, _AC, listed, *picked),
        ("name", _F, _AC, listed, *_ORIGINATOR),
        ("name", _F, _AC, listed, *_ORIGINATOR),
    ]
    # url1's download_url is a URL composed from the id: read at repo_url is
    # an interim facet (the "Deferred" table of
    # wiring-step-3/pull-requests.md: Written and Change: respelled, PR 3.3).
    assert written(seen, "download_url") == [
        ("download_url", _F, _AC, location, *_ORIGINATOR)
        for location in (url0, url1, listed, listed)
    ]
    assert written(seen, "creator") == [
        ("creator", _F, _AC, "general.dataset.2.author", *_ORIGINATOR)
    ]


@pytest.mark.parametrize(
    ("pairs", "field", "location"),
    [
        (
            (_text("general.license", "other"), _text("general.license.name", "L")),
            "license",
            "general.license.name",
        ),
        ((_text("general.author", "A"),), "originators", "general.author"),
        ((_number("general.file_type", 9999),), "quantization", "general.file_type"),
        ((_listed("only"),), "datasets", "general.datasets"),
    ],
    ids=["licence-name", "one-author", "unknown-file-type", "one-key"],
)
def test_a_gguf_claim_of_one_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    pairs: tuple[bytes, ...],
    field: str,
    location: str,
) -> None:
    """L2; one author or one dataset key is a string location, not a list;
    a file type the enum does not know is its code, read, not looked up."""
    seen = spy_claims(monkeypatch)
    meta = _read(tmp_path, *pairs)
    assert meta.provenance[field] == _field(location)
    assert written(seen, field) == [(field, _F, _AC, location, *_ORIGINATOR)]


@pytest.mark.parametrize(
    ("count", "text", "kinds"),
    [
        (2, "m0, m1", ()),
        (21, ", ".join(f"m{i}" for i in range(20)) + ", ... (21 total)", ("cut",)),
    ],
    ids=["whole", "cut"],
)
def test_the_archive_listing(
    monkeypatch: pytest.MonkeyPatch, count: int, text: str, kinds: tuple[str, ...]
) -> None:
    """A1: read from the listing, no location, ``Change: cut`` over 20
    names; today's ``Field: ZIP archive structure``."""
    seen = spy_claims(monkeypatch)
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}
    record_archive_contents(
        [f"m{i}" for i in range(count)], "a.pt", properties, provenance
    )
    assert properties["archive_contents"] == text
    expected = "Source: a.pt | Field: ZIP archive structure"
    assert provenance["properties.archive_contents"] == expected
    assert written(seen, "properties.archive_contents") == [
        ("properties.archive_contents", "a.pt", _AC, None, "originator", None, None)
        + ("declared", kinds)
    ]
