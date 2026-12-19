# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a Hub model card's dataset is located: a Hub dataset id at its
dataset page, a Hub dataset page by its id, any other text (a plain name, a
reserved owner, another URL) nowhere, and only an id is looked up; on every
surface that reads a Hub model.

See also: tests/extract/remote/test_huggingface_dataset.py (the lookup) and
tests/extract/remote/test_huggingface_field_datasets.py (the card's shapes).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast
from unittest.mock import patch

import pytest

from pitloom.assemble import generate
from pitloom.core.hub_dataset_id import hub_dataset_page, is_hub_dataset_id
from pitloom.extract.remote import huggingface_dataset as hub_dataset
from pitloom.extract.remote import read_huggingface
from pitloom.extract.remote._hub_claims import HubRepo
from pitloom.extract.remote.huggingface_field import (
    _extract_datasets,
    _parse_info_tags,
)
from tests._author_routes import CREATED
from tests.conformance.g7ai_shared import without_licence_database
from tests.conformance.g7ai_surfaces import MODEL_SURFACES
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
)

_DS = "https://huggingface.co/datasets/"
_REPO = "https://huggingface.co/o/m"
_CARD = f"Source: README.md | Kind: card | Location: #/datasets/0 | Container: {_REPO}"
_SAYS = " | Asserter: originator"

#: Card entry -> (name, download location, name's provenance technique).
_CASES = {
    "o/d": ("o/d", f"{_DS}o/d", None),
    "squad": ("squad", f"{_DS}squad", None),  # a legacy id has no owner
    f"{_DS}o/e": ("o/e", f"{_DS}o/e", "url-path"),
    " http://huggingface.co/datasets/o/f/ ": (
        "o/f",
        "http://huggingface.co/datasets/o/f/",
        "url-path",
    ),
    # every Hub host, in any case, names the dataset
    "https://hf.co/datasets/o/g": (
        "o/g",
        "https://hf.co/datasets/o/g",
        "url-path",
    ),
    "HTTPS://WWW.HuggingFace.CO/datasets/o/h": (
        "o/h",
        "HTTPS://WWW.HuggingFace.CO/datasets/o/h",
        "url-path",
    ),
    "https://hf.co.example/datasets/o/d": (
        "https://hf.co.example/datasets/o/d",
        None,
        None,
    ),
    "https://u@hf.co/datasets/o/d": ("https://u@hf.co/datasets/o/d", None, None),
    # a Unicode lookalike of the host (U+0131, U+0130 fold to i) is none
    **{
        url: (url, None, None)
        for url in (
            "https://hugg\u0131ngface.co/datasets/o/d",
            "https://HUGG\u0130NGFACE.CO/datasets/o/d",
        )
    },
    "wikipedia + bookcorpus": ("wikipedia + bookcorpus", None, None),
    "Models/y": ("Models/y", None, None),  # a reserved owner, any case
    "docs/x": ("docs/x", None, None),
    f"{_DS}docs/x": (f"{_DS}docs/x", None, None),
    f"{_DS}o/d/tree/main": (f"{_DS}o/d/tree/main", None, None),
    "https://example.org/o/g": ("https://example.org/o/g", None, None),
    "http://[::1": ("http://[::1", None, None),  # urlsplit refuses it
    # urlsplit drops a tab or a newline: no page, whatever it reads as
    f"{_DS}o/\td": (f"{_DS}o/\td", None, None),
    f"{_DS}o/d\n": ("o/d", f"{_DS}o/d", "url-path"),  # stripped
    f"{_DS}o\n/d": (f"{_DS}o\n/d", None, None),
    "https://u:t@huggingface.co/datasets/o/d": (
        "https://u:t@huggingface.co/datasets/o/d",
        None,
        None,
    ),
    "https://huggingface.co:443/datasets/o/d": (
        "https://huggingface.co:443/datasets/o/d",
        None,
        None,
    ),
    "ftp://huggingface.co/datasets/o/d": (
        "ftp://huggingface.co/datasets/o/d",
        None,
        None,
    ),
}


@pytest.mark.parametrize("entry", list(_CASES), ids=range(len(_CASES)))
def test_only_a_hub_dataset_id_is_located(entry: str) -> None:
    name, location, method = _CASES[entry]
    (ref,) = _extract_datasets(
        {"card_data": {"datasets": [entry]}},
        _parse_info_tags([], ""),
        {},
        HubRepo(_REPO),
    )
    meta = ref.metadata
    assert (meta.name, meta.download_url) == (name, location)
    if method:
        assert meta.provenance["name"] == (
            f"{_CARD}{_SAYS} | Method: parsed | Technique: {method} | Basis: declared"
        )
        assert meta.provenance["download_url"] == f"{_CARD}{_SAYS} | Basis: declared"
    else:
        assert meta.provenance["name"] == f"{_CARD}{_SAYS} | Basis: declared"
        assert "download_url" not in meta.provenance


@pytest.mark.parametrize(
    "page", [_DS, "https://hf.co/datasets/", "http://www.HF.co/datasets/"]
)
def test_a_page_and_its_id_are_one_dataset_located_by_the_first(page: str) -> None:
    card = {"card_data": {"datasets": [f"{page}o/d", "O/D"]}}
    (ref,) = _extract_datasets(card, _parse_info_tags([], ""), {}, HubRepo(_REPO))
    assert (ref.metadata.name, ref.metadata.download_url) == ("o/d", f"{page}o/d")


@pytest.mark.parametrize(
    ("name", "expected"),
    [("o/d", True), ("squad", True), ("docs", True), ("Docs/x", False)],
)
def test_a_reserved_owner_is_no_dataset_id(name: str, expected: bool) -> None:
    assert is_hub_dataset_id(name) is expected
    assert (hub_dataset_page(f"{_DS}{name}") == name) is expected


def test_only_a_dataset_id_is_looked_up() -> None:
    card = _make_card_data(datasets=[*_CASES, "o/d"])
    with (
        _patch_hf_calls(card_data=card),
        patch.object(hub_dataset, "_load_dataset_info", return_value=None) as info,
    ):
        read_huggingface("acme/model")
    asked = [c.args[0] for c in info.call_args_list]
    assert asked == ["o/d", "squad", "o/e", "o/f", "o/g", "o/h"]


def _locations(sbom: str) -> dict[str, tuple[str | None, str | None]]:
    """Each dataset package of *sbom*: its location and package URL."""
    return {
        e["name"]: (e.get("software_downloadLocation"), e.get("software_packageUrl"))
        for e in json.loads(sbom)["@graph"]
        if e["type"] == "dataset_DatasetPackage"
    }


def _generate(source: Path, _scratch: Path, _mp: pytest.MonkeyPatch) -> str:
    with without_licence_database():
        return generate(source, creation_metadata=CREATED)


@pytest.mark.parametrize("surface", [*MODEL_SURFACES, "generate"])
def test_each_surface_writes_no_made_up_location(
    surface: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)  # "acme/model" must not name a local path
    card = _make_card_data(datasets=["docs/x", "a + b", f"{_DS}o/e", "o/d"])
    run = MODEL_SURFACES.get(surface, _generate)
    with _patch_hf_calls(card_data=card):
        sbom = run(cast(Path, "acme/model"), tmp_path, monkeypatch)
    found = _locations(sbom)
    assert found["docs/x"] == found["a + b"] == (None, None)
    for hub_id in ("o/d", "o/e"):
        assert found[hub_id][0] == f"{_DS}{hub_id}"
    assert "datasets/docs" not in sbom and "a + b" in sbom
