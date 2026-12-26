# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One model card read for each model beside it: each line about the card is
said once per card and cap, not once per model; another card's is said too.

See also: tests/enrich/test_readme_base_models.py (what the lines say).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core import base_model_card
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.enrich import _readme_base_models, _readme_datasets
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.extract.dataset.croissant import read_croissant
from pitloom.messages.files import Cap
from tests._code_records import coded
from tests._unreadable import refused

pytestmark = pytest.mark.platform

_CARD = (
    "---\nbase_model_relation: longer than the cap\n"
    "base_model: [o/a, o/b]\n"
    'datasets: ["o/c", "o/d", "\\ud800"]\n---\n'
)


def _enrich_twice(folder: Path) -> list[AiModelMetadata]:
    models = [AiModelMetadata(name=name) for name in "ab"]
    for model in models:
        ReadmeEnricher().enrich(model, model_dir=folder)
    return models


def _cards(tmp_path: Path, text: str) -> list[Path]:
    folders = [tmp_path / name for name in "mn"]
    for folder in folders:
        folder.mkdir()
        (folder / "README.md").write_text(text, encoding="utf-8")
    return folders


def test_each_cap_and_the_bad_text_are_said_once_per_card(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Both models are cut alike, whichever read said it."""
    cap = Cap(1, "entry", "model-card-base-models")
    monkeypatch.setattr(_readme_base_models, "CARD_BASE_MODELS_CAP", cap)
    monkeypatch.setattr(
        _readme_datasets, "CARD_DATASETS_CAP", Cap(1, "dataset", "model-card-datasets")
    )
    monkeypatch.setattr(base_model_card, "cap_model_name", lambda text: text[:9])
    folders = _cards(tmp_path, _CARD)
    with caplog.at_level(logging.WARNING):
        for folder in folders:
            first, second = _enrich_twice(folder)
            assert first.base_models == second.base_models == ["o/a"]
            assert first.datasets and len(first.datasets) == len(second.datasets) == 1
    said = coded(caplog)
    for folder in folders:
        of_card = [code for code, text in said if str(folder) in text]
        assert sorted(filter(None, of_card)) == ["over-cap"] * 3 + ["text-malformed"]


def test_a_card_the_system_refuses_is_said_once_per_card(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    for folder in _cards(tmp_path, _CARD):
        with refused(folder / "README.md", monkeypatch):
            _enrich_twice(folder)
    assert [code for code, _ in coded(caplog)] == ["file-unreadable"] * 2


@pytest.mark.parametrize(
    ("datasets", "said"),
    [
        ("5", 1),
        ("false", 1),
        ("{a: 1}", 1),
        ("o/d", 1),
        ("null", 0),
        ("[]", 0),
        ("[o/d]", 0),
    ],
)
def test_datasets_that_is_no_list_is_said_once_per_card(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, datasets: str, said: int
) -> None:
    """A local card's ``tags`` are not read at all, so not said."""
    folders = _cards(tmp_path, f"---\ndatasets: {datasets}\ntags: 5\n---\n")
    for folder in folders:
        for model in _enrich_twice(folder):
            assert len(model.datasets) == (datasets == "[o/d]")
    assert coded(caplog) == [
        (
            "card-malformed",
            f"FILE={folder / 'README.md'}: model card datasets is not a list; "
            "no dataset read from it",
        )
        for folder in folders * said
    ]


def test_a_croissant_document_read_twice_says_its_bad_text_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    for name in ("a.json", "b.json"):
        (tmp_path / name).write_text(
            '{"@type": "sc:Dataset", "name": "d\\ud800"}', encoding="utf-8"
        )
        for _ in range(2):
            read_croissant(tmp_path / name)
    assert [code for code, _ in coded(caplog)].count("text-malformed") == 2


def test_a_file_of_the_same_relative_path_elsewhere_is_said_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A process that changes its directory names two files alike."""
    monkeypatch.setattr(base_model_card, "cap_model_name", lambda text: text[:9])
    said = []
    for folder in _cards(tmp_path, _CARD):
        (folder / "d.json").write_text(
            '{"@type": "sc:Dataset", "name": "d\\ud800"}', encoding="utf-8"
        )
        monkeypatch.chdir(folder)
        caplog.clear()
        for _ in range(2):
            read_croissant(Path("d.json"))
            _enrich_twice(Path())
        with refused(folder / "README.md", monkeypatch):
            _enrich_twice(Path())
        said.append(coded(caplog))
    assert said[0] == said[1]
    codes = sorted(str(code) for code, _ in said[0])
    assert codes == ["file-unreadable", "over-cap", "text-malformed", "text-malformed"]
