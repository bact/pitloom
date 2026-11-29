# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a base model's Hub read ends when not everything answers: a card that
is there but was not read leaves the datasets unread (``None``), an absent one
falls back to the tags; a one-part name the Hub knows no repository for is
silent, a stated Hub id or page is one ``input-not-found/hub`` warning; the
revision read is in the provenance; a cap warning names the base, so two
bases over a cap are two lines.

See also: tests/extract/remote/test_huggingface_base.py (the read itself).
"""

# pylint: disable=missing-function-docstring,redefined-outer-name

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from pitloom.core.base_model import BaseModelReference
from pitloom.core.dataset_names import MAX_CARD_DATASETS
from pitloom.extract.remote import huggingface_base as base
from pitloom.extract.remote.huggingface_base import add_base_model_datasets
from pitloom.logging_config import CODE_ATTR
from pitloom.messages.files import OVER_CAP
from pitloom.messages.network import DOWNLOAD_FAILED
from pitloom.messages.targets import INPUT_NOT_FOUND_HUB
from pitloom.messages.text import CARD_MALFORMED
from tests.extract.remote.hf_patches._hf_patches_base import fake_hub, hub_api_error

_SHA = "0123456789abcdef0123456789abcdef01234567"


def _warnings(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.levelno >= logging.WARNING]


@pytest.fixture
def info() -> Iterator[MagicMock]:
    """``model_info()`` of every base: a revision and one ``dataset:`` tag;
    no dataset is looked up."""
    stated = MagicMock(return_value={"sha": _SHA, "tags": ["dataset:o/tag"]})
    with (
        patch.object(base, "_base_info", stated),
        patch.object(base, "add_hub_dataset_metadata"),
    ):
        yield stated


def _hub_with_card(answer: tuple[Path | None, bool]) -> Any:
    hub = fake_hub()
    hub.read_checked.return_value = answer
    return hub


@pytest.mark.usefixtures("info")
@pytest.mark.parametrize(
    ("answer", "names"),
    [
        pytest.param((None, False), ["o/tag"], id="absent-card-falls-back-to-tags"),
        pytest.param((None, True), None, id="failed-download-is-unread"),
    ],
)
def test_a_card_download_that_failed_is_not_a_card_that_states_none(
    answer: tuple[Path | None, bool], names: list[str] | None
) -> None:
    cache: base.BaseCardCache = {}
    reference = BaseModelReference("org/base")
    hub = _hub_with_card(answer)
    add_base_model_datasets([reference], "m", hub, cache=cache)
    shown = None if reference.datasets is None else reference.datasets
    assert (None if shown is None else [d.metadata.name for d in shown]) == names
    if names is None:
        # cached as unread: a second model naming it asks nothing again
        assert cache == {"org/base": None}
        again = BaseModelReference("org/base")
        add_base_model_datasets([again], "m2", hub, cache=cache)
        assert again.datasets is None
        hub.read_checked.assert_called_once()


@pytest.mark.usefixtures("info")
def test_a_card_whose_yaml_does_not_parse_is_unread_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    card = tmp_path / "README.md"
    card.write_bytes(b"---\ndatasets: [o/d\n---\nText\n")
    cache: base.BaseCardCache = {}
    hub = _hub_with_card((card, False))
    references = [BaseModelReference("org/base"), BaseModelReference("Org/Base")]
    with caplog.at_level(logging.WARNING):
        add_base_model_datasets(references[:1], "m", hub, cache=cache)
        add_base_model_datasets(references[1:], "m2", hub, cache=cache)
    assert [r.datasets for r in references] == [None, None]  # not []
    (record,) = _warnings(caplog)
    assert getattr(record, CODE_ATTR) == CARD_MALFORMED.code


@pytest.mark.parametrize(
    ("model_id", "status", "headers", "code"),
    [
        pytest.param(
            "llama-2", 404, {"X-Error-Code": "RepoNotFound"}, None, id="guess"
        ),
        pytest.param(
            "org/base",
            404,
            {"X-Error-Code": "RepoNotFound"},
            INPUT_NOT_FOUND_HUB.code,
            id="two-part",
        ),
        pytest.param(
            "https://huggingface.co/gpt9",
            404,
            {"X-Error-Code": "RepoNotFound"},
            INPUT_NOT_FOUND_HUB.code,
            id="hub-page",
        ),
        pytest.param(
            "org/base",
            401,
            {"X-Error-Code": "GatedRepo"},
            DOWNLOAD_FAILED.code,
            id="gated",
        ),
        pytest.param("org/base", 403, {}, DOWNLOAD_FAILED.code, id="forbidden"),
    ],
)
def test_a_base_the_hub_does_not_know_is_silent_only_when_its_id_was_guessed(
    model_id: str,
    status: int,
    headers: dict[str, str],
    code: str | None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def model_info(repo_id: str, **_kwargs: object) -> Any:
        raise hub_api_error(repo_id, status, headers)

    reference = BaseModelReference(model_id)
    with (
        patch("huggingface_hub.model_info", model_info),
        patch.object(base, "read_base_card") as card,
        caplog.at_level(logging.DEBUG),
    ):
        assert not add_base_model_datasets([reference], "m", fake_hub())
    assert reference.datasets is None
    card.assert_not_called()
    said = _warnings(caplog)
    if code is None:
        assert not said
        assert any(
            r.levelno == logging.DEBUG and "llama-2" in r.getMessage()
            for r in caplog.records
        )
        return
    (record,) = said
    assert getattr(record, CODE_ATTR) == code
    assert record.getMessage().endswith(base.BASE_INFO_OUTCOME)
    if code == INPUT_NOT_FOUND_HUB.code:
        assert (
            record.getMessage().startswith("URL=https://huggingface.co/")
            and "knows no such model" in record.getMessage()
        )


def test_the_revision_read_is_in_the_provenance_of_the_datasets() -> None:
    stated_info = MagicMock(return_value={"sha": _SHA, "tags": []})
    reference = BaseModelReference("org/base")
    unpinned = BaseModelReference("org/other")
    with (
        patch.object(base, "_base_info", stated_info),
        patch.object(base, "read_base_card", return_value={"datasets": ["o/d"]}),
        patch.object(base, "add_hub_dataset_metadata"),
    ):
        add_base_model_datasets([reference], "m", fake_hub())
        stated_info.return_value = {"sha": None, "tags": []}
        add_base_model_datasets([unpinned], "m", fake_hub())
    assert reference.provenance["datasets"] == (
        "Source: Hugging Face Hub | Field: base model org/base model card YAML"
        " (datasets) | Value: model_info sha"
        " 0123456789abcdef0123456789abcdef01234567 | Evidence: declared"
    )
    assert unpinned.provenance["datasets"] == (
        "Source: Hugging Face Hub | Field: base model org/other model card YAML"
        " (datasets) | Evidence: declared"
    )


def test_two_bases_over_a_cap_are_two_distinct_lines(
    caplog: pytest.LogCaptureFixture,
) -> None:
    many = {"datasets": [f"o/d{i}" for i in range(MAX_CARD_DATASETS + 1)]}
    references = [BaseModelReference("org/a"), BaseModelReference("org/b")]
    with (
        patch.object(base, "_base_info", return_value={"sha": _SHA, "tags": []}),
        patch.object(base, "read_base_card", return_value=many),
        patch("pitloom.extract.remote.huggingface_dataset._look_up"),
        caplog.at_level(logging.WARNING),
    ):
        add_base_model_datasets(references, "model.gguf", fake_hub())
    lines = [r.getMessage() for r in _warnings(caplog)]
    assert lines  # not a vacuous pass
    assert all(getattr(r, CODE_ATTR) == OVER_CAP.code for r in _warnings(caplog))
    assert len(set(lines)) == len(lines)
    for page in ("https://huggingface.co/org/a", "https://huggingface.co/org/b"):
        assert any(page in line for line in lines)
    assert not any("model.gguf" in line for line in lines)
