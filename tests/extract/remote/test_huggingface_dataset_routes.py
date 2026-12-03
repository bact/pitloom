# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hub dataset page and its id name one dataset, at one location, on each
route that reads a dataset list: a Hub model card, a GGUF file's
``general.datasets`` and a local model card read by enrichment; and a
dataset two routes state is one.

See also: tests/extract/remote/test_huggingface_dataset_locations.py (the
card route's cases).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.extract.ai_model.gguf import read_gguf
from pitloom.extract.remote.huggingface_field import _extract_datasets
from tests.extract.ai_model.gguf_builders import STRING, array, gguf_file, string

_PAGE = "https://huggingface.co/datasets/o/d"
_ENTRIES = [_PAGE, "o/d"]


def _gguf(tmp_path: Path, entries: list[str]) -> AiModelMetadata:
    pytest.importorskip("gguf")
    payload = b"".join(string(entry) for entry in entries)
    listed = array(STRING, len(entries), payload, key=b"general.datasets")
    path = tmp_path / "m.gguf"
    path.write_bytes(gguf_file(0, 1, listed))
    return read_gguf(path)


def _enriched(tmp_path: Path, model: AiModelMetadata) -> AiModelMetadata:
    lines = "".join(f"  - {entry}\n" for entry in _ENTRIES)
    (tmp_path / "README.md").write_text(f"---\ndatasets:\n{lines}---\n")
    ReadmeEnricher().enrich(model, model_dir=tmp_path)
    return model


def _found(model: AiModelMetadata) -> list[tuple[str, str | None]]:
    return [(r.metadata.name, r.metadata.download_url) for r in model.datasets]


def test_each_route_names_and_locates_a_page_and_its_id_alike(
    tmp_path: Path,
) -> None:
    card = _extract_datasets({"card_data": {"datasets": _ENTRIES}}, [], {}, "m")
    routes = {
        "hub-card": [(r.metadata.name, r.metadata.download_url) for r in card],
        "gguf": _found(_gguf(tmp_path, _ENTRIES)),
        "enrich": _found(_enriched(tmp_path, AiModelMetadata(name="m"))),
    }
    assert routes == dict.fromkeys(routes, [("o/d", _PAGE)])


def test_a_gguf_page_and_the_same_page_in_its_card_are_one_dataset(
    tmp_path: Path,
) -> None:
    model = _enriched(tmp_path, _gguf(tmp_path, [_PAGE]))
    assert _found(model) == [("o/d", _PAGE)]
