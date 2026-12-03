# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Only a ``loom.Run`` reuses a model entry held in another letter case by
its SHA-256: it alone hashes a model it keys by a name. ``project``,
``model``, ``enrich`` and ``id import`` never do, nor say the key-case
line: a file's path as read, the key of a project outside the registry's
root, is no Hub name, whatever its shape.

See also: tests/id_registry/test_hub_model_key_case_hashed.py (the loom
run), tests/id_registry/_surfaces_path_keys_shared.py (the project).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

import pytest

from pitloom import loom
from pitloom.id_registry import AI_PACKAGE_TYPE, FILE_TYPE, IdRegistry
from pitloom.logging_config import CODE_ATTR
from tests._symlink import case_sensitive
from tests.id_registry._surfaces_path_keys_shared import (
    MODEL,
    MODEL_BYTES,
    model_ids,
    src_project,
)
from tests.id_registry.surfaces_base import _run_cli
from tests.registry_helpers import entries_of, make_registry

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("fixed_epoch")]

_NS = "https://spdx.org/spdxdocs/test-1"
_HELD = f"{_NS}#AIPackage-1"
_SHA = hashlib.sha256(MODEL_BYTES).hexdigest()
#: The model's path as read, and that text in another letter case: the
#: shape of a Hub id, the key of no model here.
_HELD_KEY = "Demo/M.gguf"
_ENTRIES = {
    (AI_PACKAGE_TYPE, _HELD_KEY): (_HELD, _SHA),
    (FILE_TYPE, _HELD_KEY): (f"{_NS}#File-1", _SHA),
}


def _key_case_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "registry-entry-missing/key-case"
    ]


def _conflicts(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Each line of two elements wanting one id, or one key (any
    ``registry-conflict`` code)."""
    return [
        r.getMessage()
        for r in caplog.records
        if str(getattr(r, CODE_ATTR, "")).startswith("registry-conflict")
    ]


def _outside(tmp_path: Path) -> tuple[Path, Path]:
    """A flat project (its model at ``demo/m.gguf``) and a registry in an
    unrelated directory holding :data:`_ENTRIES`."""
    assert MODEL == _HELD_KEY.lower()
    project = src_project(tmp_path / "proj", flat=True)
    registry = tmp_path / "elsewhere" / "ids.json"
    registry.parent.mkdir()
    make_registry(_ENTRIES, path=registry)
    return project, registry


@pytest.mark.parametrize("command", ["project", "model", "enrich"])
def test_a_generating_command_never_reuses_a_key_in_another_letter_case(
    command: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``project`` keys the model by its path as read (``demo/m.gguf``),
    ``model`` and ``enrich`` by its name: none is the held key, and a run
    that updates the registry leaves the held entries as they are."""
    project, registry = _outside(tmp_path)
    target = project if command == "project" else project / MODEL
    out = tmp_path / "out.json"
    argv = [command, str(target), "--id-registry", str(registry), "-o", str(out)]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _run_cli(monkeypatch, argv) == 0
    assert _HELD not in out.read_text(encoding="utf-8")
    assert not _key_case_lines(caplog)
    assert not _conflicts(caplog)
    assert _ENTRIES.items() <= entries_of(IdRegistry.load(registry)).items()


def test_two_spellings_of_one_model_file_never_claim_one_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The project also holds the model under the held key's own spelling,
    with the same bytes: that file takes the held id by its own key, and
    the other spelling is another model with another id, never a second
    claimant of it."""
    if not case_sensitive(tmp_path):
        pytest.skip("the file system folds letter case: one file, one spelling")
    project, registry = _outside(tmp_path)
    twin = "demo/M.gguf"  # in the package, so the project lists it
    (project / twin).write_bytes(MODEL_BYTES)
    make_registry({(AI_PACKAGE_TYPE, twin): (_HELD, _SHA)}, path=registry)
    out = tmp_path / "out.json"
    argv = ["project", str(project), "--id-registry", str(registry), "-o", str(out)]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert _run_cli(monkeypatch, argv) == 0
    found = model_ids(out.read_text(encoding="utf-8"))
    assert len(found) == 2 and found.count(_HELD) == 1
    assert not _key_case_lines(caplog) and not _conflicts(caplog)


def test_id_import_says_no_key_case_line_and_keeps_the_held_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A loom run reuses the id (the one surface that does); importing its
    fragment leaves the held entry as it is, with no key-case line of its
    own."""
    model = tmp_path / "elsewhere" / "m.gguf"
    model.parent.mkdir()
    model.write_bytes(MODEL_BYTES)
    root = tmp_path / "proj"
    root.mkdir()
    held = {(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, _SHA)}
    registry = make_registry(held, path=root / "ids.json")
    fragment = root / "fragment.json"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        with loom.run(fragment, id_registry=registry):
            loom.set_model("Org-A/Llama", path=model)
        assert model_ids(fragment.read_text(encoding="utf-8")) == [_HELD]
        assert len(_key_case_lines(caplog)) == 1  # the loom run's INFO
        argv = ["id", "import", str(fragment), "-o", str(root / "ids.json")]
        assert _run_cli(monkeypatch, argv) == 0
    assert len(_key_case_lines(caplog)) == 1
    assert held.items() <= entries_of(IdRegistry.load(root / "ids.json")).items()
