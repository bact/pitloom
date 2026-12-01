# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The strict card reader: a card that cannot be read is ``None``, said by
the name given and never by a path; a missing one is quiet.

See also: :mod:`tests.extract.remote.test_huggingface_fetch` (its caller).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.enrich.readme import MODEL_CARD, read_card, read_card_strict
from pitloom.logging_config import CODE_ATTR

pytestmark = pytest.mark.platform  # files


def test_a_card_that_states_nothing_is_not_one_that_cannot_be_read(
    tmp_path: Path,
) -> None:
    card = tmp_path / "README.md"
    card.write_bytes(b"# Title only\n")
    assert read_card_strict(card, MODEL_CARD, name="acme/m") == ("# Title only\n", None)
    assert read_card_strict(card, MODEL_CARD, name="acme/m") == read_card(card)


@pytest.mark.parametrize("kind", ["missing", "directory"])
def test_a_card_that_cannot_be_read_is_none(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, kind: str
) -> None:
    card = tmp_path / "README.md"
    if kind == "directory":
        card.mkdir()  # open fails on every OS, not as a missing file
    with caplog.at_level(logging.WARNING):
        assert read_card_strict(card, MODEL_CARD, name="acme/m") is None
    if kind == "missing":
        assert not caplog.records  # vanished since found: absent, quiet
        return
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "file-unreadable"
    assert "acme/m" in record.getMessage()
    assert str(tmp_path) not in record.getMessage()
