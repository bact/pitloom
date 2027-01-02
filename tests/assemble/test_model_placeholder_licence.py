# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model card whose ``license`` says nothing of a licence gives way to the files of
the model: what they state, or a text in words of its own.

See also: tests/assemble/test_model_own_words.py (such a text beside a licence).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.extract._license_value_names import names_no_licence_value
from tests._root_licence import MIT_TEXT, Said, graph_of_sbom, said
from tests._wheel_models import safetensors_bytes

pytestmark = pytest.mark.platform  # files written and read

_OWN = "Acme model terms. You may use this model for tea only.\n" * 3
_NOTHING = (
    "TBD|-|?|...|undefined|Unspecified|see LICENSE|See LICENSE.md file|license|LICENSE"
    "|not specified|null|custom|todo|other|unknown"
).split("|")


def _said(folder: Path, card: str, text: bytes) -> Said:
    """What the SBOM of a model folder says, with a *card* and a LICENSE *text*."""
    (folder / "m.safetensors").write_bytes(safetensors_bytes())
    (folder / "README.md").write_text(f"---\n{card}\n---\n", encoding="utf-8")
    (folder / "LICENSE").write_bytes(text)
    graph = graph_of_sbom(generate_model_sbom(folder, enrich=True))
    (package,) = (e["spdxId"] for e in graph if e["type"] == "ai_AIPackage")
    return said(graph, package)


@pytest.mark.parametrize("value", _NOTHING)
def test_a_value_that_says_nothing(tmp_path: Path, value: str) -> None:
    card = f"license: {json.dumps(value)}"
    assert _said(tmp_path, card, _OWN.encode()).declared == [_OWN.strip()]
    found = _said(tmp_path, card, MIT_TEXT)
    assert (found.declared, found.concluded) == (["MIT"], ["MIT"])


@pytest.mark.parametrize(
    "value",
    ["", "none", "None", "free", "Dual", "proprietary", "MIT", "see the Acme licence"]
    + ["see LICENSE, for research", "llama3", "no licence", "license " * 11],
)
def test_a_value_that_says_something(value: str) -> None:
    assert not names_no_licence_value(value)
