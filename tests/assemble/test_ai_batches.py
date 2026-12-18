# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model of a format with no reader, and a member file of a model, move
no other element's id: such models are built after every other element
(:mod:`pitloom.assemble.spdx3._ai_batches`), and the files listed under a
read model and the files minted have their own series
(:mod:`pitloom.assemble.spdx3._ai_member_files`). With them patched out,
every element left has the id and content it has with them.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.assemble.spdx3 import _document_model
from pitloom.assemble.spdx3._ai_batches import is_unread
from pitloom.assemble.spdx3._ai_member_files import (
    add_member_files,
    member_comment,
)
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.model_member import (
    SERIALISATION_ROLE,
    WEIGHTS_ROLE,
    MemberFile,
    Serialisation,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract import scanner
from pitloom.extract._model_grouping_attach import GROUPED_FIELD
from tests._model_fixtures import copy_directory_fixture, write_model_project
from tests.extract.model_grouping._grouping_fixtures import (
    hf_folder,
    put_read,
    put_unread,
)

pytestmark = pytest.mark.platform

_F = AiModelFormat


def _by_id(path: Path) -> dict[str, dict[str, Any]]:
    graph = json.loads(path.read_text(encoding="utf-8"))["@graph"]
    return {e.get("spdxId") or json.dumps(e, sort_keys=True): e for e in graph}


def _gained_grouping(key: str, value: object, after: object) -> bool:
    """Whether the text *value* of *key* differs from *after* by the claim
    that a primary's other serialisations are its model's."""
    return (
        key in {"comment", "statement"}
        and GROUPED_FIELD in str(after)
        and GROUPED_FIELD not in str(value)
    )


def _kept(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """What of *before* (an element) *after* lacks or changed: a list may
    grow, a file element may gain a ``comment``, and a primary's provenance
    (its package's ``comment``, its annotation's ``statement``) may gain the
    grouping claim."""
    problems = [
        key
        for key, value in before.items()
        if not (
            after.get(key) == value
            or (
                isinstance(value, list)
                and isinstance(after.get(key), list)
                and all(v in after[key] for v in value)
            )
            or _gained_grouping(key, value, after.get(key))
        )
    ]
    allowed = {"comment"} if before.get("type") == "software_File" else set()
    return problems + sorted(set(after) - set(before) - allowed)


def _assert_only_added(before: Path, after: Path) -> int:
    """Every element of *before* is in *after* by id, as it was; the number
    *after* adds."""
    old, new = _by_id(before), _by_id(after)
    assert {k: _kept(v, new[k]) for k, v in old.items() if k in new} == dict.fromkeys(
        [k for k in old if k in new], []
    )
    assert sorted(set(old) - set(new)) == []
    return len(new) - len(old)


def _project(tmp_path: Path) -> Path:
    """A project whose models are, by path: ``a/model.xml`` (an OpenVINO
    IR, no reader: its name ``model`` is the read ones'), ``b/tiny.mlpackage`` (a
    model directory) and ``m/`` (``model.safetensors``, its tokenizer files
    and a Flax file beside a Hugging Face config), then ``z/model.onnx``."""
    project = write_model_project(tmp_path / "proj", [])
    demo = project / "demo"
    put_unread(_F.OPENVINO, demo / "a").rename(demo / "a" / "model.xml")
    (demo / "a" / "openvino_model.bin").rename(demo / "a" / "model.bin")
    copy_directory_fixture(_F.COREML_PACKAGE, demo / "b")
    hf_folder(demo / "m", _F.FLAX)
    put_read(_F.ONNX, demo / "z", "model.onnx")
    return project


def _read_models_only(patched: pytest.MonkeyPatch) -> None:
    """Patch out of a project's SBOM the files listed under a read model,
    and the models of a format with no reader."""
    found = scanner.discover_ai_models

    def read_only(*args: Any, **kwargs: Any) -> list[AiModelMetadata]:
        return [m for m in found(*args, **kwargs) if not is_unread(m)]

    patched.setattr(scanner, "attach_planned", lambda *_: None)
    patched.setattr(scanner, "discover_ai_models", read_only)


def test_a_project_keeps_every_id_of_its_read_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    project = _project(tmp_path)
    after, before = tmp_path / "after.json", tmp_path / "before.json"
    generate_project_sbom(project, output_path=after, offline=True)
    with monkeypatch.context() as patched:
        _read_models_only(patched)
        generate_project_sbom(project, output_path=before, offline=True)
    added = _assert_only_added(before, after)
    names = {e.get("name") for e in _by_id(after).values()}
    assert {"tiny", "model"} <= names and added > 4  # the input really differs
    kinds = {e.get("type") for k, e in _by_id(after).items() if k not in _by_id(before)}
    assert "ai_AIPackage" in kinds and "Relationship" in kinds


def test_loom_model_keeps_every_id_but_those_of_its_member_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``loom model model.safetensors`` beside its tokenizer files, a Flax
    file and a Core ML package: the files it mints for them, and their
    ``contains``, are in their own series."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    folder = hf_folder(tmp_path / "hf", _F.FLAX)
    copy_directory_fixture(_F.COREML_PACKAGE, folder)
    after, before = tmp_path / "after.json", tmp_path / "before.json"
    generate_model_sbom(folder / "model.safetensors", output_path=after)
    with monkeypatch.context() as patched:
        patched.setattr(_document_model, "add_member_files", lambda *_, **__: None)
        generate_model_sbom(folder / "model.safetensors", output_path=before)
    assert _assert_only_added(before, after) >= 4  # files and one relationship


def test_a_project_lists_no_member_file_it_does_not_hold(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A member file of a model that is no file of the project gets no
    element and is in no ``contains``: a project's document claims only
    its own files (``loom model`` mints one, the test above)."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    project = _project(tmp_path)
    found = scanner.discover_ai_models
    plain, out = tmp_path / "plain.json", tmp_path / "o.json"
    generate_project_sbom(project, output_path=plain, offline=True)

    def with_ghost(*args: Any, **kwargs: Any) -> list[AiModelMetadata]:
        """Each model with a ghost of a role it has, else of a role alone."""
        models = found(*args, **kwargs)
        assert {bool(model.member_files) for model in models} == {True, False}
        for model in models:
            roles = [f.role for f in model.member_files[:1]] or [WEIGHTS_ROLE]
            model.member_files.append(MemberFile("ghost.bin", roles[0], "0" * 64))
        return models

    monkeypatch.setattr(scanner, "discover_ai_models", with_ghost)
    generate_project_sbom(project, output_path=out, offline=True)
    # Nor a relationship or an id: a role of ghosts only adds nothing.
    assert out.read_bytes() == plain.read_bytes()
    elements = _by_id(out).values()
    files = [str(e.get("name")) for e in elements if e["type"] == "software_File"]
    assert any(n.endswith("flax_model.msgpack") for n in files)  # members listed
    assert any("tiny.mlpackage/" in n for n in files)
    assert [n for n in files if n.endswith("ghost.bin")] == []


def test_a_file_element_listed_twice_keeps_the_comment_it_has() -> None:
    """One file name under two roles is one element, in each role's
    ``contains``; the comment the first gave it stays."""
    files = [
        MemberFile("w.bin", SERIALISATION_ROLE, serialisation=Serialisation("flax")),
        MemberFile("w.bin", WEIGHTS_ROLE, unmeasured="dangling symbolic link"),
    ]
    first, second = (member_comment(file) for file in files)
    assert first and second and first != second  # each would set its own
    model = AiModelMetadata(name="m", member_files=list(files))
    created = datetime(2026, 1, 1, tzinfo=timezone.utc)
    doc = (
        spdx3.CreationInfo(specVersion="3.0.1", created=created, createdBy=["urn:a"]),
        "member-files",
        "0" * 8,
    )
    exporter = Spdx3JsonExporter()
    ids: dict[str, str] = {}
    add_member_files(model, "urn:model", ids, doc, exporter, mint=True)
    relationships = [
        e for e in exporter.object_set.objects if isinstance(e, spdx3.Relationship)
    ]
    assert [r.to for r in relationships] == [[ids["w.bin"]], [ids["w.bin"]]]
    [element] = [
        e for e in exporter.object_set.objects if isinstance(e, spdx3.software_File)
    ]
    assert element.comment == first
