# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model entry an ID registry holds under a Hub id in another letter case
(``Org-A/Llama``: written before model keys were folded, or by
``IdRegistry.register()`` with the name as given) is still the model's: a
lookup by name reuses its id, said once
(:func:`~pitloom.id_registry.keys.held_model_spelling`), and ``-e`` moves it
to the folded key.

See also: tests/id_registry/test_hub_model_identity.py (the folded key on
every surface), tests/id_registry/test_loom_miss_warnings.py (a miss).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from pitloom import loom
from pitloom.assemble.spdx3._document_model import _unlooked_keys
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    DATASET_PACKAGE_TYPE,
    IdRegistry,
    held_model_spelling,
)
from pitloom.logging_config import CODE_ATTR
from tests.id_registry.surfaces_base import _run_cli
from tests.registry_helpers import make_registry

_NS = "https://spdx.org/spdxdocs/test-1"
_HELD = f"{_NS}#AIPackage-1"
_MOVED_LINE = (
    "ID registry: model key org-a/llama matched the key Org-A/Llama, held in "
    "another letter case; its id is reused"
)


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str | None]]:
    return [
        (r.getMessage(), getattr(r, CODE_ATTR, None))
        for r in caplog.records
        if r.levelno >= logging.INFO and r.name.startswith("pitloom.id_registry")
    ]


@pytest.mark.parametrize("verb", ["set_model", "use_model"])
@pytest.mark.parametrize("typed", ["Org-A/Llama", "org-a/LLAMA"])
def test_a_loom_run_reuses_an_entry_held_in_another_letter_case(
    verb: str, typed: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    registry = make_registry({(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, None)})
    caplog.set_level(logging.INFO, logger="pitloom")
    with loom.run(tmp_path / "o.json", id_registry=registry):
        getattr(loom, verb)(typed)
    graph = json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))["@graph"]
    ids = [e["spdxId"] for e in graph if e["type"] == AI_PACKAGE_TYPE]
    assert ids == [_HELD]
    assert (_MOVED_LINE, "registry-key-moved") in _said(caplog)
    codes = {getattr(r, CODE_ATTR, None) for r in caplog.records}
    assert "registry-conflict/type" not in codes


@pytest.mark.parametrize(
    ("entries", "found"),
    [
        ({"org-a/llama": "1", "Org-A/Llama": "2"}, None),  # held as it is
        ({"Org-A/Llama": "1", "ORG-A/llama": "2"}, "ORG-A/llama"),  # sorted
        ({"Org-A/Llama-2": "1", "org-b/llama": "2"}, None),
        ({"Llama": "1"}, None),
    ],
    ids=["as-is", "first-sorted", "other-models", "no-owner"],
)
def test_the_held_spelling_is_one_stable_key(
    entries: dict[str, str], found: str | None
) -> None:
    registry = make_registry(
        {
            (AI_PACKAGE_TYPE, k): (f"{_NS}#AIPackage-{v}", None)
            for k, v in entries.items()
        }
        | {(DATASET_PACKAGE_TYPE, "ORG-A/LLAMA"): (f"{_NS}#DatasetPackage-1", None)}
    )
    assert held_model_spelling(registry, "org-a/llama") == found


def test_a_hashed_entry_in_another_case_is_its_hash_miss(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A lookup with no content misses a hashed entry: said as that entry's
    miss, never as a name held under another type nor as reused."""
    registry = make_registry({(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, "0" * 64)})
    caplog.set_level(logging.INFO, logger="pitloom")
    with loom.run(tmp_path / "o.json", id_registry=registry):
        loom.use_model("org-a/llama")
    graph = json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))["@graph"]
    assert _HELD not in [e.get("spdxId") for e in graph]
    said = _said(caplog)
    assert "registry-key-moved" not in {code for _, code in said}
    codes = [getattr(r, CODE_ATTR, None) for r in caplog.records]
    assert "registry-conflict/type" not in codes
    assert (
        "ID registry: model org-a/llama: the entry records a SHA-256 but no "
        "content was hashed; minting a new spdxId",
        "registry-hash-missing",
    ) in [(r.getMessage(), getattr(r, CODE_ATTR, None)) for r in caplog.records]


def test_id_generate_moves_the_entry_to_the_folded_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "src").mkdir()
    pins = tmp_path / "pins.json"
    make_registry({(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, None)}, path=pins)
    caplog.set_level(logging.INFO, logger="pitloom")
    argv = ["id", "generate", "-o", str(pins), "src", "-e", "ORG-A/llama:ai_AIPackage"]
    assert _run_cli(monkeypatch, argv) == 0
    held = {
        key: entry.spdx_id
        for (type_name, key), entry in IdRegistry.load(pins).elements.items()
        if type_name == AI_PACKAGE_TYPE
    }
    assert held == {"org-a/llama": _HELD}
    assert (_MOVED_LINE, "registry-key-moved") in _said(caplog)


def test_the_held_spelling_is_the_documents_own_id() -> None:
    """``loom model``'s model id is never reserved away from it."""
    model = AiModelMetadata(name="Org-A/Llama")
    held = make_registry({(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, None)})
    assert (AI_PACKAGE_TYPE, "Org-A/Llama") in _unlooked_keys(model, held)
    assert _unlooked_keys(model, None) == ((AI_PACKAGE_TYPE, "org-a/llama"),)
