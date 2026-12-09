# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The SBOM of a Hugging Face Hub model with its provenance in the claim
form: valid SPDX 3, the same bytes on a second run, and no text of the
target's query, fragment or user information.

See also: test_hub_route_claims.py (each entry), test_hub_outcomes.py (a
source that gave nothing).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.extract.remote._hub_outcomes import api_outcome
from tests._spdx3_validate import assert_spdx3_valid
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
)

_CREATION = CreationMetadata(creation_datetime="2026-11-10T00:00:00Z")
_INFO = {"id": "o/m", "author": "o", "sha": "1", "tags": ["doi:10.1/x"]}
_CARD = _make_card_data(datasets=["o/d", "o/bad"], tags=["translation"])
_DATASETS = {
    "o/d": {"info": {"author": "o", "sha": "2"}, "card_text": "---\n---\n\nData."},
    "o/bad": {"info": {"failure": api_outcome("over-hub-timeout")}},
}


def _generate(target: str = "o/m", **changes: Any) -> str:
    served: dict[str, Any] = {
        "hub_info": _INFO,
        "card_data": _CARD,
        "datasets": _DATASETS,
        **changes,
    }
    with _patch_hf_calls(**served):
        return generate_model_sbom(target, creation_metadata=_CREATION)


def _statements(sbom: str) -> list[dict[str, Any]]:
    return [
        json.loads(element["statement"])
        for element in json.loads(sbom)["@graph"]
        if element.get("type") == "Annotation"
    ]


def test_the_sbom_is_valid_and_the_same_on_a_second_run(tmp_path: Path) -> None:
    """Claims of the API, the card and a file, a dataset's and a source
    outcome: schema and SHACL valid, byte for byte the same again."""
    first = _generate()
    entries = [
        entry
        for statement in _statements(first)
        for entry in statement.get("field", {}).values()
    ]
    assert {entry["kind"] for entry in entries} >= {"registry", "card"}
    assert any("source_outcome" in s for s in _statements(first))
    assert _generate() == first
    out = tmp_path / "hub.spdx3.json"
    out.write_bytes(first.encode("utf-8"))
    assert_spdx3_valid(out)


@pytest.mark.parametrize(
    "target",
    [
        "https://huggingface.co/o/m?token=hunter2secret",
        "https://huggingface.co/o/m#hunter2secret",
        "https://huggingface.co/o/m/tree/main?token=hunter2secret",
    ],
    ids=["query", "fragment", "tree-query"],
)
def test_no_text_of_the_targets_query_or_fragment_is_written(target: str) -> None:
    """The container of a card's or a file's claim is the repository's page,
    composed from its id: the same SBOM as for the bare id."""
    sbom = _generate(target)
    assert "hunter2secret" not in sbom
    assert sbom == _generate("o/m")
    assert '"container":"https://huggingface.co/o/m"' in sbom.replace("\\", "")


def test_a_target_with_user_information_is_refused_masked() -> None:
    with pytest.raises(ValueError) as caught:
        _generate("https://user:hunter2secret@huggingface.co/o/m")
    assert "hunter2secret" not in str(caught.value)
    assert "***:***@" in str(caught.value)
