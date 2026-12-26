# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model card's ``datasets``, read as a local card and as a Hub card: the
same names, the same line for a value that is no text.

See also: :mod:`tests.extract.remote.test_huggingface_dataset` (a Hub
dataset's own card).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
import yaml

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.enrich_config import EnrichConfig
from pitloom.enrich import run_enrichers
from pitloom.extract.remote import read_huggingface
from pitloom.logging_config import CODE_ATTR
from pitloom.messages._field_writers import quoted_name_text
from tests._assembling import build_model
from tests._author_routes import CREATED
from tests.conformance.g7ai_shared import without_licence_database
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
)

pytestmark = pytest.mark.platform

_CODE = "dataset-field-invalid"


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Each ``dataset-field-invalid`` line since the last call."""
    lines = [
        r.getMessage()
        for r in caplog.records
        if r.levelno >= logging.WARNING and getattr(r, CODE_ATTR, None) == _CODE
    ]
    caplog.clear()
    return lines


def _local(folder: Path, value: str, *own: DatasetMetadata) -> AiModelMetadata:
    (folder / "README.md").write_text(
        f"---\ndatasets: {value}\n---\n", encoding="utf-8"
    )
    datasets = [DatasetReference("trainedOn", one) for one in own]
    model = AiModelMetadata(name="m", datasets=datasets)
    run_enrichers(model, EnrichConfig(local=True), folder)
    return model


@pytest.mark.parametrize(
    ("value", "names", "at", "refused"),
    [
        ("[5, a/b, [x, y]]", ["a/b"], "#/datasets/1", "int"),
        ("[[x, y], a/b, 5]", ["a/b"], "#/datasets/1", "list"),
        ("a/b", ["a/b"], "#/datasets", None),
        ('[a/b, {"@id": c/d}]', ["a/b", "c/d"], "#/datasets/0", None),
        ("5", [], None, "int"),
        ("{x: y}", [], None, "dict"),
        ("[&x a/b, *x, null, '']", ["a/b"], "#/datasets/0", None),
        ("''", [], None, None),
        ("null", [], None, None),
        ("[!!binary aGk=, a/b]", ["a/b"], "#/datasets/1", "bytes"),
    ],
    ids=[
        "number-first", "list-first", "bare", "node", "number", "mapping",
        "repeat-null-blank", "blank", "null", "bytes",
    ],
)  # fmt: skip
def test_a_local_and_a_hub_card_agree(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    value: str,
    names: list[str],
    at: str | None,
    refused: str | None,
) -> None:
    """One card, both routes: the names, the place cited for the first, and
    one line naming the type of the first value refused, each route its own
    source."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        local = _local(tmp_path, value)
        said = _said(caplog)
        card = _make_card_data(datasets=yaml.safe_load(value))
        with _patch_hf_calls(card_data=card), without_licence_database():
            hub = read_huggingface("acme/model")
        hub_said = _said(caplog)

    for model in (local, hub):
        assert [d.metadata.name for d in model.datasets] == names
        if at is not None:
            claim = model.datasets[0].metadata.provenance["name"]
            assert f"| Location: {at} |" in claim
    sources = (str(tmp_path / "README.md"), "Hugging Face model card")
    for lines, source in zip((said, hub_said), sources, strict=True):
        expected = [
            f"dataset metadata: SOURCE={quoted_name_text(source)} "
            f"FIELD=datasets: a value of type {refused}, not text; skipped"
        ]
        assert lines == (expected if refused else [])


def test_a_card_several_models_share_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Each model reads the card in its folder; the card has one fault."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        for _ in range(2):
            model = _local(tmp_path, "[5, a/b]")
            assert [d.metadata.name for d in model.datasets] == ["a/b"]
    assert len(_said(caplog)) == 1


def test_a_relative_card_path_is_said_once_for_each_folder(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two projects, each the current directory in turn, whose cards have
    one relative path: each card's fault is said, by the path as given."""
    said = []
    for project in ("one", "two", "two"):
        (tmp_path / project / "m").mkdir(parents=True, exist_ok=True)
        monkeypatch.chdir(tmp_path / project)
        with caplog.at_level(logging.WARNING, logger="pitloom"):
            _local(Path("m"), "[5, a/b]")
        said.append(_said(caplog))
    assert [len(lines) for lines in said] == [1, 1, 0]
    source = quoted_name_text(str(Path("m") / "README.md"))
    assert f"SOURCE={source} " in said[0][0] and said[0] == said[1]


@pytest.mark.parametrize(
    ("field", "value"),
    [("download_url", "nope"), ("croissant_url", "nope"), ("download_url", " ")],
)
def test_a_card_fills_a_url_the_caller_did_not_state_well(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, field: str, value: str
) -> None:
    """A caller's URL that is none is left out before the card is merged:
    its one line, no conflict, and the card's page written."""
    page = "https://huggingface.co/datasets/a/b"
    own = DatasetMetadata("a/b", **{field: value})  # type: ignore[arg-type]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        model = _local(tmp_path, f"[{page}]", own)
        graph = json.loads(build_model(model, CREATED).to_json())["@graph"]
        codes = [getattr(r, CODE_ATTR, None) for r in caplog.records]
        lines = _said(caplog)
    assert getattr(own, field) == value
    (written,) = [e for e in graph if e["type"] == "dataset_DatasetPackage"]
    assert written["software_downloadLocation"] == page
    assert "dataset-conflict" not in codes
    assert [f"FIELD={field}: not a URL" in line for line in lines] == (
        [True] if value.strip() else []
    )
