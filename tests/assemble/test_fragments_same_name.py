# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""An enrichment fragment of one of several models of one name: its base
models are drawn on that one.

See also: tests/assemble/test_fragments_base_stubs.py (one model of a name).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path, PurePosixPath

import pytest

from tests._author_routes import isolate
from tests._spdx3_validate import assert_spdx3_valid

from ._base_model_projects import (
    HF,
    Model,
    edges,
    graph_of,
    merge_all,
)

pytestmark = pytest.mark.platform  # files written, read and merged

_CODE = "field-not-recordable/fragment-merge"
_CARD = "base_model: org/{}\nbase_model_relation: {}\ndatasets: [org/d]\n"


def _named(first: str, second: str) -> list[Model]:
    """Two models, one of a GGUF base model and one of a card's."""
    entry = {"name": "A", "organization": "Org", "repo_url": f"{HF}/org/a"}
    return [
        Model(first, [entry], _CARD.format("a", "finetune")),
        Model(second, [], _CARD.format("b", "adapter")),
    ]


def _bases_by_file(path: Path) -> dict[str, list[str]]:
    """The base models of the model of each file: both have one name."""
    graph = graph_of(path)
    held = {e["spdxId"]: e for e in graph if "spdxId" in e}
    pairs = [(e, held[to]) for e in graph if "relationshipType" in e for to in e["to"]]
    return {
        PurePosixPath(file["name"]).name: sorted(
            base["name"]
            for other, base in pairs
            if other["relationshipType"] == "descendantOf"
            and other["from"] == edge["from"]
        )
        for edge, file in pairs
        if file["type"] == "software_File"
        and held[edge["from"]]["type"] == "ai_AIPackage"
    }


def _warned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", "") == _CODE
    ]


@pytest.fixture(name="here")
def _here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    pytest.importorskip("gguf")
    isolate(tmp_path, monkeypatch)
    return tmp_path


@pytest.mark.parametrize(
    ("names", "registry"),
    [(("m", "m"), False), (("m", "m"), True), (("m", "m-2"), False)],
    ids=str,
)
def test_each_model_has_its_own_base_models(
    here: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    names: tuple[str, str],
    registry: bool,
) -> None:
    ids = ("--id-registry", here / "ids.json") if registry else ()
    _, merges = merge_all(here, monkeypatch, _named(*names), [0, 1], *ids)
    for merged in merges:
        assert _bases_by_file(merged) == {"f0.gguf": ["org/a"], "f1.gguf": ["org/b"]}
        assert edges(merged) == [
            (names[0], "org/a", "", "derivation: finetune"),
            (names[1], "org/b", "", "derivation: adapter"),
        ], merged.name
    assert _warned(caplog) == []
    assert_spdx3_valid(merges[0])
