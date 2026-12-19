# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hub dataset page and its id name one dataset, at one location, on each
route that reads a dataset list: a Hub model card, a GGUF file's
``general.datasets`` and a local model card read by enrichment; a dataset
two routes state is one, the later filling what the first left unset; a
local card's bare id is no Hub id and gets no location.

See also: tests/extract/remote/test_huggingface_dataset_locations.py (the
card route's cases).
"""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.provenance import parse_provenance_value
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.extract.ai_model.gguf import read_gguf
from pitloom.extract.remote._hub_claims import HubRepo
from pitloom.extract.remote.huggingface_field import (
    _extract_datasets,
    _parse_info_tags,
)
from tests.extract.ai_model.gguf_builders import (
    STRING,
    UINT32,
    array,
    gguf_file,
    kv,
    string,
)

pytestmark = pytest.mark.platform

_PAGE = "https://huggingface.co/datasets/o/d"
_REPO = "https://huggingface.co/o/m"
_ENTRIES = [_PAGE, "o/d"]


def _gguf_file(tmp_path: Path, *pairs: bytes) -> Path:
    path = tmp_path / "m.gguf"
    path.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    return path


def _listed(entries: list[str]) -> bytes:
    payload = b"".join(string(entry) for entry in entries)
    return array(STRING, len(entries), payload, key=b"general.datasets")


def _gguf(tmp_path: Path, entries: list[str]) -> AiModelMetadata:
    pytest.importorskip("gguf")
    return read_gguf(_gguf_file(tmp_path, _listed(entries)))


def _enriched(
    tmp_path: Path, model: AiModelMetadata, entries: list[str] | None = None
) -> AiModelMetadata:
    lines = "".join(f"  - {entry}\n" for entry in entries or _ENTRIES)
    (tmp_path / "README.md").write_text(f"---\ndatasets:\n{lines}---\n")
    ReadmeEnricher().enrich(model, model_dir=tmp_path)
    return model


def _found(model: AiModelMetadata) -> list[tuple[str, str | None]]:
    return [(r.metadata.name, r.metadata.download_url) for r in model.datasets]


def test_each_route_names_and_locates_a_page_and_its_id_alike(
    tmp_path: Path,
) -> None:
    card = _extract_datasets(
        {"card_data": {"datasets": _ENTRIES}},
        _parse_info_tags([], ""),
        {},
        HubRepo(_REPO),
    )
    enriched = _enriched(tmp_path, AiModelMetadata(name="m"))
    routes = {
        "hub-card": [(r.metadata.name, r.metadata.download_url) for r in card],
        "gguf": _found(_gguf(tmp_path, _ENTRIES)),
        "enrich": _found(enriched),
    }
    assert routes == dict.fromkeys(routes, [("o/d", _PAGE)])
    # Each route records its own provenance: the Hub route in the claim
    # form, the local card route in the older one.
    located = (
        f"Source: README.md | Kind: card | Location: #/datasets/0 | Container: {_REPO}"
    )
    says = " | Asserter: originator"
    assert card[0].metadata.provenance == {
        "name": f"{located}{says} | Method: parsed | Technique: url-path"
        " | Basis: declared",
        "download_url": f"{located}{says} | Basis: declared",
    }
    assert enriched.datasets[0].metadata.provenance == {
        "name": "Source: README.md | Field: model card YAML (datasets)"
        " | Method: hub_dataset_id",
        "download_url": "Source: README.md | Method: yaml_frontmatter",
    }


def test_a_gguf_page_and_the_same_page_in_its_card_are_one_dataset(
    tmp_path: Path,
) -> None:
    model = _enriched(tmp_path, _gguf(tmp_path, [_PAGE]))
    assert _found(model) == [("o/d", _PAGE)]


def test_a_gguf_dataset_takes_the_location_only_its_card_states(
    tmp_path: Path,
) -> None:
    model = _enriched(tmp_path, _gguf(tmp_path, ["O/D"]), ["o/d", _PAGE])
    assert _found(model) == [("O/D", _PAGE)]
    located = model.datasets[0].metadata.provenance["download_url"]
    assert located == "Source: README.md | Method: yaml_frontmatter"


def test_a_later_page_locates_an_earlier_bare_entry_with_its_record(
    tmp_path: Path,
) -> None:
    (ref,) = _enriched(tmp_path, AiModelMetadata(name="m"), ["o/d", _PAGE]).datasets
    assert (ref.metadata.name, ref.metadata.download_url) == ("o/d", _PAGE)
    assert ref.metadata.provenance == {
        "name": "Source: README.md | Method: yaml_frontmatter",
        "download_url": "Source: README.md | Method: yaml_frontmatter",
    }


def _conflicts(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "dataset-conflict"
    ]


@pytest.mark.parametrize(
    "spelling",
    [
        "http://huggingface.co/datasets/o/d/",
        f"{_PAGE}/",
        "http://huggingface.co/datasets/o/d",
        "http://huggingface.co/datasets/O/D/",  # the id in another case too
    ],
)
def test_two_spellings_of_one_hub_page_are_no_conflict(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, spelling: str
) -> None:
    model = _enriched(tmp_path, _gguf(tmp_path, [_PAGE]), [spelling])
    assert _found(model) == [("o/d", _PAGE)] and not _conflicts(caplog)


def test_a_card_page_against_another_location_keeps_the_first(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    pytest.importorskip("gguf")
    entry = [
        kv(b"general.dataset.count", UINT32, struct.pack("<I", 1)),
        kv(b"general.dataset.0.name", STRING, string("o/d")),
        kv(b"general.dataset.0.repo_url", STRING, string("https://example.org/d")),
    ]
    path = _gguf_file(tmp_path, *entry)
    model = _enriched(tmp_path, read_gguf(path), [_PAGE])
    assert _found(model) == [("o/d", "https://example.org/d")]
    # Said of the model by its file, as the GGUF reader says its own.
    assert _conflicts(caplog) == [
        "FILE=m.gguf DATASET='o/d' FIELD=download_url: references differ; "
        "kept the first"
    ]


@pytest.mark.parametrize("name", ["o/d", "my-private-data", "docs", "new"])
def test_a_local_card_s_bare_name_gets_no_location(tmp_path: Path, name: str) -> None:
    model = _enriched(tmp_path, AiModelMetadata(name="m"), [name])
    assert _found(model) == [(name, None)]


def test_a_local_page_entry_has_one_method_per_record(tmp_path: Path) -> None:
    (ref,) = _enriched(tmp_path, AiModelMetadata(name="m"), [_PAGE]).datasets
    named, located = (
        ref.metadata.provenance["name"],
        ref.metadata.provenance["download_url"],
    )
    assert named == (
        "Source: README.md | Field: model card YAML (datasets) | Method: hub_dataset_id"
    )
    assert located == "Source: README.md | Method: yaml_frontmatter"
    for record in (named, located):
        assert record.count("Method:") == 1
    assert parse_provenance_value(named)["method"] == "hub_dataset_id"
