# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ids of a model file's own SBOM, and of its enrichment fragment, are made
from the file's SHA-256 too: two files of one name are two models.

See also: tests/assemble/test_model_generator_doc_identity.py (the ids of a
fragment for a project's SBOM).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.assemble import (
    FragmentMergeError,
    enrich_model,
    generate_merged_sbom,
    generate_model_sbom,
)
from tests._wheel_fixtures import run_cli
from tests._wheel_models import safetensors_bytes

pytestmark = pytest.mark.platform

_CARD = "---\nlicense: mit\ndatasets:\n- org/d\n---\n# m\n"


def _model(directory: Path, extra: int) -> Path:
    directory.mkdir(parents=True)
    (directory / "README.md").write_bytes(_CARD.encode())
    path = directory / "m.safetensors"
    path.write_bytes(safetensors_bytes(extra))
    return path


def _ids(sbom: str) -> set[str]:
    return {e["spdxId"] for e in json.loads(sbom)["@graph"] if "spdxId" in e}


def _subjects(fragment: str) -> set[str]:
    """The model ids *fragment*'s annotations are about."""
    graph: list[dict[str, Any]] = json.loads(fragment)["@graph"]
    subjects = {e["subject"] for e in graph if e["type"] == "Annotation"}
    return {one for one in subjects if "#AIPackage" in one}


def test_two_files_of_one_name_share_no_id(tmp_path: Path) -> None:
    one, other = _model(tmp_path / "a", 1), _model(tmp_path / "b", 2)
    copied = tmp_path / "c" / one.name
    copied.parent.mkdir()
    shutil.copy(one, copied)
    ids = _ids(generate_model_sbom(one))
    assert ids and not ids & _ids(generate_model_sbom(other))
    # Of the content, not of the path.
    assert ids == _ids(generate_model_sbom(copied))
    fragment = _ids(enrich_model(one))
    assert fragment and not fragment & _ids(enrich_model(other))


def test_a_fragment_merges_onto_its_own_model_only(tmp_path: Path) -> None:
    one, other = _model(tmp_path / "a", 1), _model(tmp_path / "b", 2)
    base = generate_model_sbom(one)
    for name, source in (("own", one), ("other", other)):
        parts = tmp_path / name
        parts.mkdir()
        (parts / "base.json").write_text(base, encoding="utf-8")
        fragment = enrich_model(source)
        assert _subjects(fragment)
        (parts / "enrich.json").write_text(fragment, encoding="utf-8")
    assert _subjects(enrich_model(one)) <= _ids(base)
    merged = _ids(generate_merged_sbom(tmp_path / "own"))
    assert _subjects(base) <= merged
    with pytest.raises(FragmentMergeError, match="not in the merged document"):
        generate_merged_sbom(tmp_path / "other")


def test_a_registry_entry_of_the_model_keeps_its_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An id pinned by path stays the model's while the file does, in the SBOM
    and in the fragment."""
    model = _model(tmp_path / "a", 1)
    registry = tmp_path / "ids.json"
    root = model.parent
    done = run_cli(
        *(monkeypatch, capsys, "id", "generate", root),
        *("--project-dir", root, "-o", registry),
    )
    assert done.status == 0, done.err
    entries = json.loads(registry.read_text(encoding="utf-8"))["elements"]
    pinned = entries["ai_AIPackage"]["m.safetensors"]["spdxId"]
    assert pinned in _ids(generate_model_sbom(model, id_registry=registry))
    assert _subjects(enrich_model(model, id_registry=registry)) == {pinned}
    model.write_bytes(safetensors_bytes(3))
    assert pinned not in _ids(generate_model_sbom(model, id_registry=registry))


def test_an_unreadable_file_leaves_the_name_and_says_so_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The hash is read once for the registry lookup and the ids."""
    model = _model(tmp_path / "a", 1)
    registry = tmp_path / "ids.json"
    registry.write_text(
        json.dumps(
            {"version": 4, "namespace": "https://e.org/n", "project_root": "a"}
            | {"elements": {}, "id_counters": {}}
        ),
        encoding="utf-8",
    )
    with patch(
        "pitloom.assemble._model_local.sha256_digest",
        side_effect=PermissionError(13, "Permission denied"),
    ) as read:
        fragment = enrich_model(model, id_registry=registry)
    assert read.call_count == 1
    assert len([m for m in caplog.messages if "for the model hash" in m]) == 1
    assert _subjects(fragment)
    assert not _subjects(fragment) & _ids(generate_model_sbom(model))
