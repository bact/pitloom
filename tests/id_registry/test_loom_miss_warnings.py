# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Loom's model registry-miss ``WARNING:`` lines read the one typed table:
a model name held under another type is ``registry-conflict/type``,
anything else ``registry-entry-missing``. A model declared without
``path=`` says so first; one named like its file's path is told of that
file's entry, whatever its letter case.

See also: tests/core/test_loom_caller.py and tests/core/test_loom_registry.py
(loom's registry use at large).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom import loom
from pitloom._loom_caller import warn_registry_miss
from pitloom.core.config import PitloomConfig
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    DATASET_PACKAGE_TYPE,
    FILE_TYPE,
    PACKAGE_TYPE,
    IdRegistry,
    IdRegistrySession,
)
from pitloom.logging_config import CODE_ATTR
from tests.id_registry.surfaces_base import _run_cli
from tests.registry_helpers import make_registry

_NS = "https://spdx.org/spdxdocs/test-1"


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The warnings, and the ``INFO:`` of a name the registry has no entry for."""
    return [
        r.getMessage()
        for r in caplog.records
        if r.levelno == logging.WARNING
        or getattr(r, CODE_ATTR, None) == "registry-entry-missing"
    ]


_DATASET = (f"{_NS}#DatasetPackage-1", None)


@pytest.mark.parametrize(
    ("entries", "name", "code"),
    [
        (
            {(PACKAGE_TYPE, "My_Model"): (f"{_NS}#Package-1", None)},
            "my_model",
            "registry-conflict/type",
        ),
        (
            {(FILE_TYPE, "my-model"): (f"{_NS}#File-1", "0" * 64)},
            "my-model",
            "registry-conflict/type",
        ),
        ({}, "my_model", "registry-entry-missing"),
        # A Hub id is looked up in lower case, and looked for under another
        # type as given (a dataset key keeps its case) and in lower case.
        (
            {(DATASET_PACKAGE_TYPE, "Org-A/Llama"): _DATASET},
            "Org-A/Llama",
            "registry-conflict/type",
        ),
        (
            {(DATASET_PACKAGE_TYPE, "org-a/llama"): _DATASET},
            "Org-A/Llama",
            "registry-conflict/type",
        ),
        ({}, "Org-A/Llama", "registry-entry-missing"),
    ],
    ids=["package", "file", "absent", "hub-as-given", "hub-key", "hub-absent"],
)
def test_model_miss_warning(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    entries: dict[tuple[str, str], tuple[str, str | None]],
    name: str,
    code: str,
) -> None:
    registry = make_registry(entries)

    with caplog.at_level(logging.INFO, logger="pitloom.loom"):
        with loom.run(tmp_path / "out.spdx3.json", id_registry=registry) as run:
            run.set_model(name)

    # Declared without path=: the no-path warning, then the name lookup's.
    no_path, warning = [w for w in _warnings(caplog) if name in w]
    assert "has no path=" in no_path
    (coded,) = [r for r in caplog.records if r.getMessage() == warning]
    assert getattr(coded, CODE_ATTR) == code
    expected = {
        "registry-conflict/type": f"ID registry: {name} is held under another type",
        "registry-entry-missing": f"ID registry: model {name} not found",
    }[code]
    assert warning == f"{expected}; minting a new spdxId"


def test_a_hashed_model_keyed_by_its_name_names_it_as_given(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A file outside the root is looked up by its name, gated; with
    ``update-id-registry = false`` the miss is said of the name as given."""
    model = tmp_path / "elsewhere" / "m.bin"
    model.parent.mkdir()
    model.write_bytes(b"weights")
    root = tmp_path / "proj"
    root.mkdir()
    registry = make_registry(
        {(DATASET_PACKAGE_TYPE, "Org-A/Llama"): _DATASET}, path=root / "r.json"
    )
    config = PitloomConfig(update_id_registry=False)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        with loom.run(root / "o.json", id_registry=registry, pitloom_config=config):
            loom.set_model("Org-A/Llama", path=model)
    conflict = [
        r
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "registry-conflict/type"
    ]
    assert [r.getMessage() for r in conflict] == [
        "ID registry: Org-A/Llama is held under another type; minting a new spdxId"
    ]


@pytest.mark.parametrize(
    ("type_name", "word"),
    [(AI_PACKAGE_TYPE, "model"), (PACKAGE_TYPE, "entity")],
    ids=["model", "other-type"],
)
def test_changed_content_warning_names_the_element_type(
    caplog: pytest.LogCaptureFixture, type_name: str, word: str
) -> None:
    registry = make_registry({(type_name, "m"): (f"{_NS}#X-1", "0" * 64)})

    with caplog.at_level(logging.WARNING, logger="pitloom.loom"):
        warn_registry_miss(registry, type_name, "m")

    (warning,) = _warnings(caplog)
    assert warning == (
        f"ID registry: {word} m: its SHA-256 no longer matches the entry; "
        "minting a new spdxId"
    )


@pytest.mark.platform
@pytest.mark.parametrize("files", [True, False], ids=["file-and-model", "model-only"])
def test_a_pathless_model_named_like_its_path_is_told_of_the_files_entry(
    files: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``id generate`` keys a model file by its path, with its hash, beside
    its ``software_File``. Named by that path with no ``path=``, the entry
    cannot be vouched for: said so for every letter case, under a first
    part the Hub reserves (``models/``, never folded) or not (``weights/``,
    folded: the entry is read under the name as given)."""
    monkeypatch.chdir(tmp_path)
    names = ["models/Foo.gguf", "models/bar.gguf", "weights/Foo.gguf"]
    for name in names:
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(f"GGUF {name}".encode())
    pins = tmp_path / "pins.json"
    assert _run_cli(monkeypatch, ["id", "generate", "-o", str(pins), "."]) == 0
    registry = IdRegistry.load(pins)
    held = {(AI_PACKAGE_TYPE, name) for name in names}
    assert held | {(FILE_TYPE, name) for name in names} <= set(registry.elements)
    if not files:
        registry.elements = {k: registry.elements[k] for k in held}
    with caplog.at_level(logging.WARNING, logger="pitloom.loom"):
        for name in names:
            with loom.run(tmp_path / "o.json", id_registry=registry):
                loom.use_model(name)
    said = [
        (r.getMessage(), getattr(r, CODE_ATTR, None))
        for r in caplog.records
        # Not the declaration's own line, nor the calling script's.
        if r.levelno == logging.WARNING
        and "has no path=" not in r.getMessage()
        and "outside the project root" not in r.getMessage()
    ]
    assert said == [
        (
            f"ID registry: model {name}: the entry records a SHA-256 but no "
            "content was hashed; minting a new spdxId",
            "registry-hash-missing",
        )
        for name in names
    ]


@pytest.mark.platform
@pytest.mark.parametrize("on_disk", [True, False], ids=["a-file", "no-file"])
def test_a_pin_under_a_path_shaped_name_is_named_as_held_in_another_case(
    on_disk: bool, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A pin with no hash under a path-shaped name is not looked up by the
    folded key: said as a key in another letter case, with the rename that
    makes it a hit again, whether or not a file has that path; a later miss
    in the run is a plain one, never ``held under another type`` for the
    ``software_File`` beside it."""
    name = "weights/Foo.gguf"
    registry = make_registry(
        {
            (AI_PACKAGE_TYPE, name): (f"{_NS}#AIPackage-1", None),
            (FILE_TYPE, name): (f"{_NS}#File-1", "0" * 64),
        },
        project_root=tmp_path,
    )
    if on_disk:
        (tmp_path / "weights").mkdir()
        (tmp_path / name).write_bytes(b"GGUF")
    session = IdRegistrySession(registry)
    with caplog.at_level(logging.INFO, logger="pitloom.loom"):
        for _ in range(2):
            warn_registry_miss(
                registry, AI_PACKAGE_TYPE, name, unhashed=True, session=session
            )
    assert [(r.getMessage(), getattr(r, CODE_ATTR)) for r in caplog.records] == [
        (
            "ID registry: model key weights/foo.gguf not found; the registry "
            f"holds it in another letter case as {name}, not looked up; minting "
            "a new spdxId; to reuse an id, rename its key to lower case",
            "registry-entry-missing/key-case",
        ),
        (
            f"ID registry: model {name} not found; minting a new spdxId",
            "registry-entry-missing",
        ),
    ]
