# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A local model card is read as a file of its model: a card that links
out of the model's directory is not read, said once
(``file-unreadable/outside-model``); a hub cache snapshot's card, a link
into the cache's own ``blobs/``, is read.

See also: test_readme_base_models.py (the card's base models).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path
from unittest import mock

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.enrich import readme
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.extract._beside import LeftFolderError, open_regular
from pitloom.logging_config import CODE_ATTR
from tests._symlink import CAN_SYMLINK

pytestmark = [
    pytest.mark.platform,
    pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege"),
]

_CARD = b"---\nlicense: mit\ndatasets:\n  - org/data\nbase_model: org/base\n---\n"


def _card(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_CARD)
    return path


def test_a_card_that_links_out_is_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "m"
    folder.mkdir()
    (folder / "README.md").symlink_to(_card(tmp_path / "elsewhere" / "README.md"))
    models = [AiModelMetadata(name="a"), AiModelMetadata(name="b")]
    opened = mock.create_autospec(open_regular)
    monkeypatch.setattr(readme, "open_regular", opened)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        results = [ReadmeEnricher().enrich(m, model_dir=folder) for m in models]
    opened.assert_not_called()  # asked before the open
    assert not any(result.fields for result in results)
    assert (models[0].license, models[0].datasets) == (None, [])
    assert not models[0].base_models
    assert [getattr(r, CODE_ATTR, "") for r in caplog.records] == [
        "file-unreadable/outside-model"  # once, for both models
    ]
    assert caplog.messages[0].endswith(
        "README.md: a link out of the model's directory; not read"
    )


def test_a_hub_snapshots_card_is_read(tmp_path: Path) -> None:
    repo = tmp_path / "models--o--m"
    _card(repo / "blobs" / "c4rd")
    snapshot = repo / "snapshots" / "r"
    snapshot.mkdir(parents=True)
    (snapshot / "README.md").symlink_to(Path("..", "..", "blobs", "c4rd"))
    model = AiModelMetadata(name="a")
    ReadmeEnricher().enrich(model, model_dir=snapshot)
    assert model.license == "mit"


def test_a_card_that_leaves_once_opened_is_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A card swapped for a link out between its check and its open: the
    open refuses it, and it is said as a link out, once."""
    folder = tmp_path / "m"
    _card(folder / "README.md")
    left = mock.create_autospec(open_regular, side_effect=LeftFolderError())
    monkeypatch.setattr(readme, "open_regular", left)
    model = AiModelMetadata(name="a")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        result = ReadmeEnricher().enrich(model, model_dir=folder)
    left.assert_called_once_with(folder / "README.md", folder=folder)
    assert (result.fields, model.license) == ([], None)
    assert [getattr(r, CODE_ATTR, "") for r in caplog.records] == [
        "file-unreadable/outside-model"
    ]
