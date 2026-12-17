# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of the GGUF reader and the archive listing (wiring step
3): each site carries the facets of ``claims.md`` and writes them in the
claim form.

The ``*_entries`` tests pin the entries as written; the ``*_facets`` tests
read the claims through a spy (:mod:`tests.extract.ai_model.claim_spy`).
Three kinds of entry keep today's form: a licence's (wiring step 7), one
read at several keys (a claim string holds no list) and a dataset page
composed from a Hub id (no ruling names its tool).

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
from tests.extract.ai_model.entry_text import from_stated, implied, legacy, stated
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


def _at(key: str) -> str:
    return stated(_F, key)


def _hub_name(key: str) -> str:
    """The entry of a dataset's name picked out of the URL at *key*."""
    return (
        f"{_S} | Kind: {_AC} | Location: {key} | Asserter: originator"
        " | Method: parsed | Technique: url-path | Basis: declared"
    )


#: The keys the datasets of :data:`_FULL` are read from, in order.
_KEYS_READ = (
    "general.dataset.0.repo_url",
    "general.dataset.1.repo_url",
    "general.dataset.1.name",
    "general.dataset.2.name",
    "general.dataset.2.version",
    "general.dataset.2.author",
    "general.datasets",
)


def test_the_gguf_model_entries(tmp_path: Path) -> None:
    """The entries of G1 to G4, G6, G7, G9 and L1. A header count is at
    ``header/<field>``; the format version has no entry (the SBOM holds
    none); the licence keeps today's form; a field read at several keys
    is one claim at those keys (joined on this line, a list in the
    record)."""
    provenance = _read(tmp_path, *_FULL).provenance
    expected = {
        "name": _at("general.name"),
        "description": _at("general.description"),
        "architecture": _at("general.architecture"),
        "version": _at("general.version"),
        "quantization": from_stated(_F, "general.file_type", "code-lookup"),
        "originator": _at("general.author, general.organization"),
        "license": legacy(_F, "general.license"),
        "hyperparameter.llama.context_length": _at("llama.context_length"),
        "property.general.name": _at("general.name"),
        "property.GGUF.version": _at("header/version[bytes 4-7]"),
        "property.GGUF.tensor_count": _at("header/tensor_count[bytes 8-15]"),
        "property.GGUF.kv_count": _at("header/kv_count[bytes 16-23]"),
        "dataset": _at(", ".join(_KEYS_READ)),
    }
    assert {k: provenance[k] for k in expected} == expected
    assert "format_version" not in provenance


def test_the_gguf_dataset_entries(tmp_path: Path) -> None:
    """The entries of D1 to D4: a Hub page and a ``gguf-py`` id (the name
    picked out of the URL), a numbered entry, three listed elements. The
    page composed from an id keeps today's form."""
    meta = _read(tmp_path, *_FULL)
    url0, url1 = "general.dataset.0.repo_url", "general.dataset.1.repo_url"
    listed = "general.datasets"
    assert [d.metadata.provenance for d in meta.datasets] == [
        {"name": _hub_name(url0), "download_url": _at(url0)},
        {
            "name": _hub_name(url1),
            "download_url": implied(_F, url1, "identifier-composition"),
        },
        {
            "name": _at("general.dataset.2.name"),
            "version": _at("general.dataset.2.version"),
            "creator": _at("general.dataset.2.author"),
        },
        {"name": _hub_name(listed), "download_url": _at(listed)},
        {"name": _at(listed)},
        {"name": _at(listed), "download_url": _at(listed)},
    ]


def test_the_gguf_model_facets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = spy_claims(monkeypatch)
    _read(tmp_path, *_FULL)
    read = ("originator", None, None, "declared", ())
    looked_up = ("sbom-tool", "derived", "code-lookup", "declared", ())
    keys_read = _KEYS_READ
    model = {
        "description": [("description", _F, _AC, "general.description", *read)],
        "architecture": [("architecture", _F, _AC, "general.architecture", *read)],
        "version": [("version", _F, _AC, "general.version", *read)],
        "quantization": [("quantization", _F, _AC, "general.file_type", *looked_up)],
        "originator": [
            (
                "originator",
                _F,
                _AC,
                ("general.author", "general.organization"),
                *read,
            )
        ],
        "license": [("license", _F, _AC, "general.license", *read)],
        "hyperparameter.llama.context_length": [
            ("hyperparameter.llama.context_length", _F, _AC, "llama.context_length")
            + read
        ],
        "property.GGUF.kv_count": [
            ("property.GGUF.kv_count", _F, _AC, "header/kv_count[bytes 16-23]", *read)
        ],
        "property.GGUF.version": [
            ("property.GGUF.version", _F, _AC, "header/version[bytes 4-7]", *read)
        ],
        "property.general.name": [
            ("property.general.name", _F, _AC, "general.name", *read)
        ],
        "dataset": [("dataset", _F, _AC, keys_read, *read)],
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
    # url1's download_url is the page built from the Hub id at repo_url
    # (synthesized, identifier-composition, no Written); url0's is that
    # page stated: a plain read.
    composed = ("sbom-tool", "synthesized", "identifier-composition", "inferred", ())
    assert written(seen, "download_url") == [
        ("download_url", _F, _AC, url0, *_ORIGINATOR),
        ("download_url", _F, _AC, url1, *composed),
        ("download_url", _F, _AC, listed, *_ORIGINATOR),
        ("download_url", _F, _AC, listed, *_ORIGINATOR),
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
        ((_text("general.author", "A"),), "originator", "general.author"),
        ((_number("general.file_type", 9999),), "quantization", "general.file_type"),
        ((_listed("only"),), "dataset", "general.datasets"),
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
    """L2 (today's form); one author or one dataset key is a string
    location, not a list, so a claim; a file type the enum does not know is
    its code, read, not looked up."""
    seen = spy_claims(monkeypatch)
    meta = _read(tmp_path, *pairs)
    entry = legacy if field == "license" else stated
    assert meta.provenance[field] == entry(_F, location)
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
    names."""
    seen = spy_claims(monkeypatch)
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}
    record_archive_contents(
        [f"m{i}" for i in range(count)], "a.pt", properties, provenance
    )
    assert properties["archive_content"] == text
    expected = stated("a.pt", more=" | Change: cut" if kinds else "")
    assert provenance["property.archive_content"] == expected
    assert written(seen, "property.archive_content") == [
        ("property.archive_content", "a.pt", _AC, None, "originator", None, None)
        + ("declared", kinds)
    ]
