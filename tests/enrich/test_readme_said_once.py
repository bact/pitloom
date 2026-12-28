# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A line said once per model card: which cards are one."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.assemble import generate
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import LICENSE_FIELD
from pitloom.core.enrich_config import EnrichConfig
from pitloom.core.legacy_entry import record_claim
from pitloom.enrich import run_enrichers
from pitloom.enrich._readme_claims import card_claim
from pitloom.enrich.readme import MODEL_CARD_MAX_BYTES
from pitloom.extract._model_link_out import say_outside
from pitloom.logging_config import CODE_ATTR

pytestmark = pytest.mark.platform

_PYPROJECT = (
    '[project]\nname = "demo"\nversion = "1"\n'
    '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
)


def _model() -> AiModelMetadata:
    """A model whose file states a licence."""
    model = AiModelMetadata(name="m", license="Apache-2.0")
    claim = card_claim("m.gguf", "#/license", LICENSE_FIELD)
    record_claim(model.provenance, claim)
    return model


@pytest.mark.parametrize(
    ("front", "code"),
    [
        ("datasets: [5, a/b]", "dataset-field-invalid"),
        ("license: 5", "card-malformed"),
        ("license: [5, mit]", "card-malformed"),
        ("license: [other, mit]", "metadata-no-effect/no-license-named"),
        ("base_model: 5", "card-malformed"),
        ("base_model: [5, a/b]", "card-malformed"),
        ("base_model: unknown", "model-field-invalid/base-placeholder"),
        ("base_model_relation: 5", "card-malformed"),
        ("base_model_relation: unknown", "model-field-invalid/base-placeholder"),
        ("license: [", "card-malformed"),
        ("license: mit", "license-conflict/license-file"),
        ("a: " + "x" * MODEL_CARD_MAX_BYTES, "over-cap"),
    ],
    ids=lambda value: value[:40],
)
def test_a_card_is_told_by_its_absolute_path(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    front: str,
    code: str,
) -> None:
    """Two projects, each the current directory in turn, whose cards have
    one relative path: each card's fault is said, by the path as given. The
    second card again, by its absolute path, is one card."""
    said = []
    for project, model in (("one", "m"), ("two", "m"), ("two", tmp_path / "two/m")):
        folder = tmp_path / project / "m"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "README.md").write_text(f"---\n{front}\n---\n", encoding="utf-8")
        monkeypatch.chdir(tmp_path / project)
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="pitloom"):
            run_enrichers(_model(), EnrichConfig(local=True), Path(model))
        said.append(
            [
                record.getMessage()
                for record in caplog.records
                if record.levelno >= logging.INFO
                and getattr(record, CODE_ATTR, None) == code
            ]
        )
    assert [len(lines) for lines in said] == [1, 1, 0]
    # Equal, so neither names its project's directory.
    assert "README.md" in said[0][0] and said[0] == said[1]


def test_a_link_out_of_a_model_is_told_by_its_absolute_path(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    counts = []
    for project, file in (
        ("one", "m/c"),
        ("two", "m/c"),
        ("two", tmp_path / "two/m/c"),
    ):
        (tmp_path / project).mkdir(exist_ok=True)
        monkeypatch.chdir(tmp_path / project)
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="pitloom"):
            say_outside(Path(file), str(file))
        counts.append(len(caplog.records))
    assert counts == [1, 1, 0]


def test_two_projects_each_say_their_link_out(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Named alike in the line, each by its path in its project."""
    weights = tmp_path / "w.safetensors"
    weights.write_bytes(b"")
    for project in ("one", "two"):
        folder = tmp_path / project / "demo"
        folder.mkdir(parents=True)
        (folder / "__init__.py").touch()
        (folder / "k.safetensors").symlink_to(weights)
        (folder.parent / "pyproject.toml").write_text(_PYPROJECT, encoding="utf-8")
        generate(folder.parent)
    lines = [line for line in caplog.messages if "k.safetensors" in line]
    assert len(lines) == 2 and lines[0] == lines[1]
