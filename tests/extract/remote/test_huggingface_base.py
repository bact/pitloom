# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The datasets a base model's own Hub card states are read once per base
model, as the base model's, with the base model's card as their source;
nothing is asked for a base the Hub does not know by id, offline, or with the
Hub refused; a failed request is one coded ``WARNING:``.

See also: tests/enrich/test_base_datasets.py (the enrichment gate) and
tests/assemble/test_ai_lineage_datasets.py (the SBOM).
"""

# pylint: disable=missing-function-docstring,redefined-outer-name

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any, NamedTuple
from unittest.mock import MagicMock, create_autospec, patch

import pytest

from pitloom.core.base_model import BaseModelReference
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.evidence import DECLARED
from pitloom.core.provenance import parse_provenance_value
from pitloom.extract.remote import huggingface_base as base
from pitloom.extract.remote._hub_files import HubFiles
from pitloom.extract.remote.huggingface_base import (
    MAX_HUB_BASE_LOOKUPS,
    add_base_model_datasets,
)
from pitloom.logging_config import CODE_ATTR
from pitloom.messages.network import DOWNLOAD_FAILED
from tests.extract.remote.hf_patches._hf_patches_base import fake_hub

_MODULE = "pitloom.extract.remote.huggingface_base"
_SHA = "0123456789abcdef0123456789abcdef01234567"


class _Seams(NamedTuple):
    """The two requests of a base model and the dataset lookup, patched."""

    info: MagicMock
    card: MagicMock
    lookup: MagicMock


@pytest.fixture
def seams() -> Iterator[_Seams]:
    info = MagicMock(return_value={"sha": _SHA, "tags": []})
    card = MagicMock(return_value={})
    lookup = MagicMock()
    with (
        patch.object(base, "_base_info", info),
        patch.object(base, "read_base_card", card),
        patch.object(base, "add_hub_dataset_metadata", lookup),
    ):
        yield _Seams(info, card, lookup)


def _names(reference: BaseModelReference) -> list[str] | None:
    if reference.datasets is None:
        return None
    return [d.metadata.name for d in reference.datasets]


def _read(*references: BaseModelReference, **kw: Any) -> list[BaseModelReference]:
    return add_base_model_datasets(list(references), "model.gguf", fake_hub(), **kw)


def test_the_datasets_of_a_base_card_are_the_base_models_own(seams: _Seams) -> None:
    seams.card.return_value = {
        "datasets": ["o/d", "o/e"],
        "base_model": "org/grand-base",
    }
    reference = BaseModelReference("org/base", relation="finetune")
    assert _read(reference) == [reference]
    assert _names(reference) == ["o/d", "o/e"]
    for dataset in reference.datasets or []:
        # Its role: trainedOn, never the scanned model's finetunedOn.
        assert dataset.role == "trainedOn"
        stated = parse_provenance_value(dataset.metadata.provenance["name"])
        assert stated["source"] == "Hugging Face Hub"
        assert "base model org/base" in stated["location"]  # its card, named
        assert stated["evidence"] == DECLARED
    assert (
        reference.provenance["datasets"]
        == (
            reference.datasets[0].metadata.provenance["name"]  # type: ignore[index]
        )
    )
    # The revision the Hub states pins the card; one level only.
    seams.card.assert_called_once()
    assert seams.card.call_args.args[1:] == ("org/base", _SHA)
    seams.info.assert_called_once()
    assert seams.info.call_args.args[0].hub_id == "org/base"


def test_a_card_without_datasets_falls_back_to_the_dataset_tags(
    seams: _Seams,
) -> None:
    seams.info.return_value = {"sha": None, "tags": ["dataset:o/t", "arxiv:1"]}
    reference = BaseModelReference("org/base")
    _read(reference)
    assert _names(reference) == ["o/t"]
    assert "model_info tags" in reference.provenance["datasets"]


@pytest.mark.parametrize(
    "card",
    [{}, {"datasets": []}, {"datasets": None}, {"license": "mit"}],
    ids=["no-card", "empty-list", "null", "no-key"],
)
def test_a_card_that_states_none_is_empty_not_unread(
    seams: _Seams, card: dict[str, Any]
) -> None:
    seams.card.return_value = card
    reference = BaseModelReference("org/base")
    assert _read(reference) == [reference]
    assert reference.datasets == []  # read, states none; not None
    assert "datasets" not in reference.provenance


@pytest.mark.parametrize(
    "model_id",
    [
        "my base model",
        "https://example.org/models/base",
        "https://huggingface.co/datasets/o/d",
        "a/b/c",
        "",
    ],
    ids=["name", "other-host", "hub-dataset-page", "three-parts", "blank"],
)
def test_a_base_not_known_by_a_hub_id_is_not_asked_for(
    seams: _Seams, model_id: str
) -> None:
    reference = BaseModelReference(model_id)
    assert not _read(reference)
    assert reference.datasets is None
    seams.info.assert_not_called()
    seams.card.assert_not_called()


@pytest.mark.parametrize(
    ("reference", "asked"),
    [
        (BaseModelReference("https://huggingface.co/org/base"), "org/base"),
        (
            BaseModelReference("gguf-name", repo_url="https://huggingface.co/o/gg"),
            "o/gg",
        ),
        (BaseModelReference("gpt2"), "gpt2"),
    ],
    ids=["page-url", "repo-url", "legacy-one-part-id"],
)
def test_a_hub_page_or_id_is_asked_for_by_its_id(
    seams: _Seams, reference: BaseModelReference, asked: str
) -> None:
    _read(reference)
    (asked_for,) = seams.info.call_args.args
    assert asked_for.hub_id == asked
    assert reference.datasets == []


def test_a_base_is_asked_once_per_run_in_any_letter_case(seams: _Seams) -> None:
    seams.card.return_value = {"datasets": ["o/d"]}
    cache: base.BaseCardCache = {}
    first = BaseModelReference("Org/Base")
    second = BaseModelReference("org/base", version="2")
    other_model = BaseModelReference("https://huggingface.co/org/base")
    _read(first, second, cache=cache)
    _read(other_model, cache=cache)
    seams.info.assert_called_once()
    assert [_names(r) for r in (first, second, other_model)] == [["o/d"]] * 3
    # copies: one reference's list is not another's
    assert first.datasets is not second.datasets


def test_a_failed_read_is_asked_once_too(seams: _Seams) -> None:
    seams.info.return_value = None
    cache: base.BaseCardCache = {}
    _read(BaseModelReference("org/base"), cache=cache)
    _read(BaseModelReference("org/base"), cache=cache)
    seams.info.assert_called_once()
    seams.card.assert_not_called()


def test_datasets_already_held_are_not_replaced(seams: _Seams) -> None:
    held = [DatasetReference("trainedOn", DatasetMetadata("o/held"))]
    reference = BaseModelReference("org/base", datasets=held)
    assert not _read(reference)
    assert reference.datasets is held
    seams.card.assert_not_called()


def test_with_the_hub_refused_nothing_is_asked(seams: _Seams) -> None:
    hub = create_autospec(HubFiles, instance=True)
    hub.asks_hub = False
    reference = BaseModelReference("org/base")
    assert not add_base_model_datasets([reference], "m", hub)
    assert not add_base_model_datasets(None, "m", fake_hub())
    seams.info.assert_not_called()


def test_a_dataset_the_model_lists_is_not_looked_up_again(seams: _Seams) -> None:
    seams.card.return_value = {"datasets": ["O/Own", "o/new"]}
    own = [DatasetReference("trainedOn", DatasetMetadata("o/own"))]
    _read(BaseModelReference("org/base"), own_datasets=own)
    (looked_up,) = seams.lookup.call_args.args[0]
    assert looked_up.metadata.name == "o/new"


@pytest.mark.usefixtures("seams")
def test_the_lookups_are_capped_with_one_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    refs = [BaseModelReference(f"org/b{i:02}") for i in range(MAX_HUB_BASE_LOOKUPS + 2)]
    with caplog.at_level(logging.WARNING):
        asked = _read(*refs)
    assert len(asked) == MAX_HUB_BASE_LOOKUPS
    assert [r.datasets for r in refs[-2:]] == [None, None]
    (record,) = [r for r in caplog.records if r.levelno >= logging.WARNING]
    message = record.getMessage()
    assert "model.gguf" in message
    assert message.endswith(f"the first {MAX_HUB_BASE_LOOKUPS} looked up, 2 not")


def test_a_failed_model_info_is_one_coded_warning_and_stays_unread(
    caplog: pytest.LogCaptureFixture,
) -> None:
    reference = BaseModelReference("org/base")
    with (
        patch("huggingface_hub.model_info", side_effect=OSError("timed out")),
        patch.object(base, "read_base_card") as card,
        caplog.at_level(logging.WARNING),
    ):
        assert not _read(reference)
    assert reference.datasets is None
    card.assert_not_called()  # its revision is not known
    (record,) = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert getattr(record, CODE_ATTR) == DOWNLOAD_FAILED.code
    message = record.getMessage()
    assert message.startswith("URL=https://huggingface.co/org/base: timed out")
    assert message.endswith(base.BASE_INFO_OUTCOME)


@pytest.mark.parametrize(
    ("tags", "names"),
    [(["dataset:o/t", "arxiv:1"], ["o/t"]), (None, [])],
    ids=["tags", "none-stated"],
)
def test_the_revision_and_tags_the_hub_states_are_what_the_base_is_read_at(
    tags: list[str] | None, names: list[str]
) -> None:
    """``model_info()``'s answer, unpatched but for the request itself: its
    ``sha`` pins the card, and its ``tags`` (``None``: none) stand when the
    card names no dataset."""
    reference = BaseModelReference("org/base")
    answer = MagicMock(sha=_SHA, tags=tags)
    with (
        patch("huggingface_hub.model_info", return_value=answer) as asked,
        patch.object(base, "read_base_card", return_value={}) as card,
        patch.object(base, "add_hub_dataset_metadata"),
    ):
        _read(reference)
    assert asked.call_args.args == ("org/base",)
    assert card.call_args.args[1:] == ("org/base", _SHA)
    assert _names(reference) == names
