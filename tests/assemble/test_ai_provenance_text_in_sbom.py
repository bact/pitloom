# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance strings of a local Hugging Face-style model folder, as
written in the emitted SBOM text: one literal per family (sidecar config,
tokenizer, card lineage, dataset role). A central writer may replace the
producers; the strings the SBOM carries must not change.

See also: tests/extract/test_hf_sidecar.py, tests/extract/test_tokenizer_facts.py
and tests/assemble/test_enrich_readme_lineage.py (the same strings, unit level).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom
from tests._author_routes import CREATED
from tests._model_fixtures import make_hf_folder

pytestmark = pytest.mark.platform

_CARD = (
    "---\nbase_model: distilbert/distilgpt2\nbase_model_relation: finetune\n"
    "datasets:\n  - wikitext\n---\n# Card\n"
)
_FOLDER = "Source: Hugging Face model folder"


@pytest.mark.parametrize(
    "literal",
    [
        pytest.param(
            f"{_FOLDER} | File: config.json | Field: model_type | Evidence: declared",
            id="sidecar-config",
        ),
        pytest.param(
            f"{_FOLDER} | File: tokenizer.json | Field: model.vocab"
            " | Method: entry_count",
            id="tokenizer",
        ),
        pytest.param(
            "Source: README.md | Field: base_model | Method: yaml_frontmatter",
            id="card-base-model",
        ),
        pytest.param(
            "Source: README.md | Field: base_model_relation"
            " | Method: dataset_role_from_base_model_relation",
            id="dataset-role",
        ),
    ],
)
def test_the_provenance_strings_reach_the_emitted_sbom_verbatim(
    tmp_path: Path, literal: str
) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    (folder / "README.md").write_bytes(_CARD.encode("utf-8"))
    sbom = generate_model_sbom(
        folder / "model.safetensors",
        offline=True,
        enrich=True,
        creation_metadata=CREATED,
    )
    assert literal in sbom
    assert str(tmp_path) not in sbom  # no absolute path in the text
