# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``loom enrich --project-dir`` of one of several models of one name: the
fragment names the model the project's SBOM lists the file as.

See also: tests/assemble/test_fragments_same_name.py (the merge).
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import enrich_model, generate_project_sbom
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.id_registry import AI_PACKAGE_TYPE, IdRegistry, RegistryEntry
from pitloom.logging_config import configure_logging, unsaid_lines
from pitloom.messages import CodedFileNotFoundError, code_of
from pitloom.messages.fragments import warn_reference_not_found
from tests._model_fixtures import unread_files

pytestmark = pytest.mark.platform  # files written, linked and compared

log = logging.getLogger("pitloom.test_model_in_project")

_CARD = "---\ndatasets:\n- org/{}\n---\n"


def _safetensors(path: Path, mark: str) -> None:
    header = json.dumps({"__metadata__": {"mark": mark}}).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(len(header).to_bytes(8, "little") + header)


def _project(root: Path, *folders: str) -> Path:
    """A project with a model ``m`` and its card in each of *folders*."""
    for folder in folders:
        _safetensors(root / "demo" / folder / "m.safetensors", folder)
        card = root / "demo" / folder / "README.md"
        card.write_bytes(_CARD.format(folder).encode())
    (root / "demo" / "__init__.py").write_bytes(b"")
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        b'[project]\nname = "demo"\nversion = "1.0"\n'
    )
    return root


def _models(project: Path, **options: Any) -> dict[str, str]:
    """Each model's id in the project's SBOM, by the path of its file; the
    registry stays without the ids the run adds."""
    registry = options.get("id_registry")
    before = registry.read_bytes() if registry else b""
    graph = json.loads(generate_project_sbom(project, **options))["@graph"]
    if registry:
        registry.write_bytes(before)
    held = {e["spdxId"]: e for e in graph if "spdxId" in e}
    return {
        held[to]["name"]: held[e["from"]]["spdxId"]
        for e in graph
        if e["type"] == "Relationship"
        and held.get(e["from"], {}).get("type") == "ai_AIPackage"
        for to in e["to"]
        if held.get(to, {}).get("type") == "software_File"
    }


def _subject(model: Path, project: Path, **options: Any) -> str:
    """The id a fragment of *model* is about."""
    graph = json.loads(enrich_model(model, project_target=project, **options))["@graph"]
    (subject,) = {
        e["subject"]
        for e in graph
        if e["type"] == "Annotation" and '"enrichment"' in e["statement"]
    }
    return str(subject)


@pytest.mark.parametrize("held", ["no-registry", "none-held", "first-held"])
def test_each_file_has_the_id_of_the_projects_sbom(tmp_path: Path, held: str) -> None:
    project = _project(tmp_path / "p", "a", "b", "c")
    options: dict[str, Any] = {}
    if held != "no-registry":
        path = tmp_path / "ids.json"  # its root holds the project
        registry = IdRegistry("https://example.org/ids", path=path)
        if held == "first-held":
            registry.generate([project / "demo" / "a"], tmp_path)
        registry.save()
        options["id_registry"] = path
    ids = _models(project, **options)
    numbers = sorted(spdx_id.rpartition("-")[2] for spdx_id in ids.values())
    assert numbers == (["1", "1", "2"] if held == "first-held" else ["1", "2", "3"])
    for folder in "abc":
        name = f"demo/{folder}/m.safetensors"
        assert _subject(project / name, project, **options) == ids[name]


def test_a_model_of_a_format_with_no_reader(tmp_path: Path) -> None:
    """Alone in its folder it is a model, numbered after every one that is
    read; beside a read one, it is that model."""
    project = _project(tmp_path / "p", "b")
    flax = unread_files(AiModelFormat.FLAX)["flax_model.msgpack"]
    for folder in ("a", "d"):
        copied = project / "demo" / folder / flax.name
        copied.parent.mkdir(exist_ok=True)
        copied.write_bytes(flax.read_bytes())
    (project / "demo" / "a" / "README.md").write_bytes(_CARD.format("a").encode())
    _safetensors(project / "demo" / "c" / f"{flax.stem}.safetensors", "c")
    (project / "demo" / "c" / "README.md").write_bytes(_CARD.format("c").encode())
    _safetensors(project / "demo" / "d" / "model.safetensors", "d")
    (project / "demo" / "d" / "README.md").write_bytes(_CARD.format("d").encode())
    (project / "demo" / "d" / "config.json").write_bytes(b'{"model_type": "bert"}')
    ids = _models(project)
    alone, read = f"demo/a/{flax.name}", f"demo/c/{flax.stem}.safetensors"
    assert (ids[alone][-2:], ids[read][-2:]) == ("-2", "-1")
    assert _subject(project / alone, project) == ids[alone]
    assert _subject(project / read, project) == ids[read]
    beside = _subject(project / "demo" / "d" / flax.name, project)
    assert beside == ids["demo/d/model.safetensors"]


def test_a_number_the_registry_holds_is_skipped(tmp_path: Path) -> None:
    project = _project(tmp_path / "p", "a", "b")
    plain = _models(project)
    registry = IdRegistry("https://example.org/ids", path=tmp_path / "ids.json")
    held = plain["demo/a/m.safetensors"]
    entry = RegistryEntry(held, "0" * 64)
    registry.elements[AI_PACKAGE_TYPE, "p/gone.safetensors"] = entry
    registry.save()
    ids = _models(project, id_registry=registry.path)
    name = "demo/b/m.safetensors"
    assert ids[name] != plain[name] and ids[name].endswith("-3")
    assert _subject(project / name, project, id_registry=registry.path) == ids[name]


@pytest.mark.parametrize("linked", [False, True], ids=["equal-bytes", "hard-link"])
def test_two_models_of_the_same_bytes(tmp_path: Path, linked: bool) -> None:
    """Told apart by the path given; a link to one is that one."""
    project = _project(tmp_path / "p", "a", "b")
    first, second = (project / "demo" / f / "m.safetensors" for f in "ab")
    second.unlink()
    if linked:
        os.link(first, second)
    else:
        second.write_bytes(first.read_bytes())
    ids = _models(project)
    want = ids["demo/b/m.safetensors"]
    assert ids["demo/a/m.safetensors"] != want
    assert _subject(second, project) == want
    if not linked:
        away = tmp_path / "away"
        away.mkdir()
        (away / "README.md").write_bytes(_CARD.format("x").encode())
        os.link(second, away / "m.safetensors")
        assert _subject(away / "m.safetensors", project) == want


def test_a_link_and_a_copy_are_the_model_of_their_content(tmp_path: Path) -> None:
    project = _project(tmp_path / "p", "a", "b")
    want = _models(project)["demo/b/m.safetensors"]
    model = project / "demo" / "b" / "m.safetensors"
    away = tmp_path / "away"
    away.mkdir()
    (away / "README.md").write_bytes(_CARD.format("x").encode())
    (away / "m.safetensors").write_bytes(model.read_bytes())
    assert _subject(away / "m.safetensors", project) == want
    (away / "m.safetensors").unlink()
    os.link(model, away / "m.safetensors")
    assert _subject(away / "m.safetensors", project) == want


@pytest.mark.parametrize("folders", [("a",), ("a", "b")], ids=["one", "two"])
def test_a_file_that_is_no_model_of_the_project_is_refused(
    tmp_path: Path, folders: tuple[str, ...]
) -> None:
    project = _project(tmp_path / "p", *folders)
    other = tmp_path / "m.safetensors"
    _safetensors(other, "other")
    with pytest.raises(CodedFileNotFoundError) as raised:
        enrich_model(other, project_target=project)
    assert code_of(raised.value) == "input-not-found/project-model"
    assert "FILE=demo/a/m.safetensors" in str(raised.value)


def test_a_file_of_a_name_the_project_has_not_is_not_refused(tmp_path: Path) -> None:
    project = _project(tmp_path / "p", "a")
    other = tmp_path / "n.safetensors"
    _safetensors(other, "other")
    (tmp_path / "README.md").write_bytes(_CARD.format("x").encode())
    assert _subject(other, project).endswith("#AIPackage-n-1")


def test_the_models_beside_it_are_read_in_silence(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    project = _project(tmp_path / "p", "a", "b")
    (project / "demo" / "a" / "bad.safetensors").write_bytes(b"\x02" + bytes(7) + b"{x")
    generate_project_sbom(project)
    assert "bad.safetensors" in capfd.readouterr().err  # the project's run says it
    enrich_model(project / "demo" / "b" / "m.safetensors", project_target=project)
    assert "bad.safetensors" not in capfd.readouterr().err


def test_lines_are_written_again_after_the_block(
    capfd: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    with pytest.raises(ValueError, match="stop"), unsaid_lines():
        warn_reference_not_found(log, spdx_id="u#1", prop="to", reference="u#2")
        raise ValueError("stop")
    assert capfd.readouterr().err == ""
    warn_reference_not_found(log, spdx_id="u#1", prop="to", reference="u#2")
    assert "ELEMENT=u#1" in capfd.readouterr().err
