# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The model card of a Hub model, as ``_load_model_card`` reads it: the text
whole, the frontmatter as the file states it, and what is said of the rest.

See also: tests/extract/remote/test_huggingface_fetch.py (the other raw
fetch helpers) and tests/extract/remote/test_card_description.py.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from unittest.mock import create_autospec

import pytest

from pitloom.enrich.readme import MODEL_CARD_CAP
from pitloom.extract.remote._card_description import card_description
from pitloom.extract.remote._hub_files import FileKind, HubFiles
from pitloom.extract.remote._hub_outcomes import FileOutcomes
from pitloom.extract.remote.huggingface_fetch import _load_model_card
from pitloom.logging_config import CODE_ATTR


def _card(tmp_path: Path, text: bytes) -> tuple[str | None, dict[str, Any]]:
    """:func:`_load_model_card` of a downloaded card holding *text*."""
    card = tmp_path / "README.md"
    card.write_bytes(text)
    hub = create_autospec(HubFiles, instance=True)
    hub.outcomes = FileOutcomes()
    hub.read.return_value = card
    got = _load_model_card(hub, "org/model", "1")
    hub.read.assert_called_once_with(
        "org/model",
        "README.md",
        revision="1",
        kind=FileKind(MODEL_CARD_CAP, "model card not read", "card"),
    )
    return got


def test_load_model_card_returns_the_whole_card_so_a_description_is_found(
    tmp_path: Path,
) -> None:
    """The whole card, front matter included, as the file holds it (a BOM
    dropped); the description helper still finds a description."""
    raw = b"\xef\xbb\xbf---\nlicense: mit\n---\n\n# Title\n\nA small test model.\n"
    text, data = _card(tmp_path, raw)
    assert text is not None and text == raw[3:].decode()
    assert data == {"license": "mit"}
    assert card_description(text) == "A small test model."


@pytest.mark.parametrize(
    ("raw", "data"),
    [
        (b"", {}),
        (b"# Card\n", {}),
        (b"---\n- a list\n---\nx\n", {}),
        (b"---\ntags: one\n---\n", {"tags": ["one"]}),
        (b"---\ntags: [a, b, a, 3, 3]\n---\n", {"tags": ["a", "b", 3]}),
        (b"---\ntags: {a: 1}\n---\n", {"tags": {"a": 1}}),
        # As the file states it: ``huggingface_hub``'s card data rebuilt the
        # model-index (and refused the whole card for a malformed one).
        (b"---\nmodel-index: [{x: 1}]\n---\n", {"model-index": [{"x": 1}]}),
    ],
    ids=["empty", "no-frontmatter", "no-mapping", "tag", "tags", "odd-tags", "index"],
)
def test_a_model_card_s_frontmatter_is_as_the_file_states_it(
    tmp_path: Path, raw: bytes, data: dict[str, Any]
) -> None:
    text, got = _card(tmp_path, raw)
    assert got == data
    assert text == (raw.decode() or None)


@pytest.mark.parametrize("tags", ["5", "true", "2024-01-01"])
def test_a_model_card_s_tags_that_hold_no_tag_are_left_out_and_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, tags: str
) -> None:
    """The readers of the tags went over the number, which failed the run."""
    raw = f"---\nlicense: mit\ntags: {tags}\n---\n".encode()
    with caplog.at_level(logging.WARNING):
        text, data = _card(tmp_path, raw)
    assert text is not None and data == {"license": "mit"}
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "card-malformed"
    assert record.getMessage().endswith(
        ": model card tags is neither a text nor a list; no tag read from it"
    )


def test_a_model_card_with_malformed_yaml_keeps_its_text(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """One ``card-malformed`` ``WARNING:`` naming the model; the card's text
    (and so its description) is kept."""
    text, data = _card(tmp_path, b"---\nlicense: [\n---\n\nA model.\n")
    assert not data and text is not None and card_description(text) == "A model."
    (record,) = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert record.getMessage().startswith(
        "FILE=org/model: model card frontmatter is not valid YAML; "
    )


def test_a_model_card_absent_or_not_fetched_is_empty() -> None:
    hub = create_autospec(HubFiles, instance=True)
    hub.read.return_value = None
    assert _load_model_card(hub, "org/model") == (None, {})
