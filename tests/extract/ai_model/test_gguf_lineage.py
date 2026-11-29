# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""GGUF lineage: llama.cpp's numbered ``general.base_model.<id>.*`` entries,
``general.basename`` (the model family) and ``general.source.*`` (the model
the file was converted from).

See also: :mod:`tests.extract.ai_model.test_gguf_datasets` (the sibling
numbered entries) and :mod:`tests.core.test_base_model` (the record).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.ai_model import _gguf_lineage
from pitloom.extract.ai_model.gguf import read_gguf
from pitloom.messages.files import Cap
from tests.extract.ai_model.gguf_builders import (
    BOOL,
    STRING,
    UINT64,
    gguf_file,
    kv,
    string,
)
from tests.warning_helpers import logged_warnings

pytestmark = pytest.mark.platform

_FIXTURE = (
    Path(__file__).parents[2]
    / "fixtures"
    / "aimodels"
    / "gguf-lineage"
    / "lineage-metadata-only.gguf"
)
_SOURCE = "Source: m.gguf"


def _text(key: str, value: str) -> bytes:
    return kv(key.encode(), STRING, string(value))


def _count(value: int, vtype: int = UINT64) -> bytes:
    packed = struct.pack("<?" if vtype == BOOL else "<Q", value)
    return kv(b"general.base_model.count", vtype, packed)


def _read(tmp_path: Path, *pairs: bytes) -> AiModelMetadata:
    pytest.importorskip("gguf")
    path = tmp_path / "m.gguf"
    path.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    return read_gguf(path)


def _ids(meta: AiModelMetadata) -> list[str] | None:
    return None if meta.base_models is None else [r.model_id for r in meta.base_models]


def test_the_fixture_states_two_base_models_in_index_order() -> None:
    pytest.importorskip("gguf")
    meta = read_gguf(_FIXTURE)
    source = f"Source: {_FIXTURE.name}"
    assert meta.base_models is not None
    first, second = meta.base_models
    assert (first.model_id, first.version, first.relation) == (
        "distilbert/distilgpt2",
        "1.0",
        None,  # GGUF states no derivation kind
    )
    assert first.repo_url == "https://huggingface.co/distilbert/distilgpt2"
    assert first.provenance["model_id"] == (
        f"{source} | Field: general.base_model.0.repo_url | Method: hub_model_id"
    )
    assert first.provenance["version"] == (
        f"{source} | Field: general.base_model.0.version"
    )
    assert second.model_id == "openai-community/gpt2"
    assert meta.provenance["base_models"] == (
        f"{source} | Field: general.base_model.<id>.*"
    )
    # general.source.* is the model it was converted from, not its own page
    assert meta.url is None
    assert meta.converted_from is not None
    assert (meta.converted_from.model_id, meta.converted_from.url) == (
        "example/lineage-fixture",
        "https://huggingface.co/example/lineage-fixture",
    )
    assert meta.converted_from.repo_url == meta.converted_from.url
    assert meta.model_family is None  # no general.basename
    # the keys stay properties too
    assert meta.properties["general.base_model.count"] == "2"


def test_an_entry_without_a_hub_page_is_named_by_its_name(tmp_path: Path) -> None:
    meta = _read(
        tmp_path,
        _count(3),
        _text("general.base_model.0.name", "Local Base"),
        _text("general.base_model.0.organization", "Org"),
        _text("general.base_model.0.url", "https://example.org/paper"),
        _text("general.base_model.1.organization", "Org"),  # no name, no link
        _text("general.base_model.2.repo_url", "https://example.org/repo"),
    )
    assert _ids(meta) == ["Local Base", "https://example.org/repo"]
    assert meta.base_models is not None
    assert (meta.base_models[0].organization, meta.base_models[0].url) == (
        "Org",
        "https://example.org/paper",
    )
    assert meta.base_models[0].provenance["model_id"] == (
        "Source: m.gguf | Field: general.base_model.0.name"
    )
    assert meta.base_models[0].provenance["organization"] == (
        "Source: m.gguf | Field: general.base_model.0.organization"
    )


@pytest.mark.parametrize(
    ("pairs", "expected"),
    [
        ((), None),  # no count: nothing stated
        ((_count(0),), []),  # a count of 0 states there is none
        ((_count(2),), None),  # named, never stated: absent, silently
        ((_count(1, BOOL), _text("general.base_model.0.name", "x")), None),
        ((kv(b"general.base_model.count", STRING, string("1")),), None),
    ],
    ids=["absent", "zero", "unstated-entries", "bool-count", "text-count"],
)
def test_the_count_keeps_absent_and_none_apart(
    tmp_path: Path, pairs: tuple[bytes, ...], expected: list[str] | None
) -> None:
    assert _ids(_read(tmp_path, *pairs)) == expected


def test_a_hostile_count_reads_no_more_than_the_file_states(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A count of 2**63 costs no more than the keys the file has; past the
    cap one ``WARNING:`` and the first ones kept."""
    monkeypatch.setattr(_gguf_lineage, "BASE_MODELS_CAP", Cap(2, "item", "base-models"))
    names = [_text(f"general.base_model.{i}.name", f"base-{i}") for i in range(4)]
    meta = _read(tmp_path, _count(2**63), *names)
    assert _ids(meta) == ["base-0", "base-1"]
    (line,) = logged_warnings(caplog)
    assert "base-models" in line


def test_basename_is_the_declared_model_family(tmp_path: Path) -> None:
    meta = _read(tmp_path, _text("general.basename", "Llama-3.2"))
    assert meta.model_family == "Llama-3.2"
    assert meta.provenance["model_family"] == (
        "Source: m.gguf | Field: general.basename"
    )


_CONV = "Source: m.gguf | Field: general.source"
_NO_PROVENANCE: dict[str, str] = {}


@pytest.mark.parametrize(
    ("pairs", "expected", "provenance", "meta_provenance"),
    [
        ((_text("general.source.url", "not a link"),), None, _NO_PROVENANCE, None),
        (
            (_text("general.source.url", "https://a.example/x y"),),
            None,
            _NO_PROVENANCE,
            None,
        ),
        (
            (_text("general.source.repo_url", "https://github.com/o/r"),),
            ("https://github.com/o/r", None, "https://github.com/o/r"),
            {
                "model_id": f"{_CONV}.repo_url",
                "repo_url": f"{_CONV}.repo_url",
            },
            f"{_CONV}.*",
        ),
        (
            (
                _text("general.source.url", "https://example.org/paper"),
                _text("general.source.repo_url", "https://huggingface.co/o/m"),
            ),
            ("o/m", "https://example.org/paper", "https://huggingface.co/o/m"),
            {
                "model_id": f"{_CONV}.repo_url | Method: hub_model_id",
                "url": f"{_CONV}.url",
                "repo_url": f"{_CONV}.repo_url",
            },
            f"{_CONV}.*",
        ),
    ],
    ids=["no-link", "space", "repo-only", "hub-repo"],
)
def test_the_converted_from_model_keeps_each_link_as_written(
    tmp_path: Path,
    pairs: tuple[bytes, ...],
    expected: tuple[str, str | None, str | None] | None,
    provenance: dict[str, str],
    meta_provenance: str | None,
) -> None:
    meta = _read(tmp_path, *pairs)
    source = meta.converted_from
    got = None if source is None else (source.model_id, source.url, source.repo_url)
    assert got == expected
    assert (None if source is None else source.provenance) == (provenance or None)
    assert meta.provenance.get("converted_from") == meta_provenance
