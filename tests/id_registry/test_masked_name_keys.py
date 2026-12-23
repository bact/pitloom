# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An element whose name holds the value of a ``code`` or ``model_key``
parameter keeps its id: the SBOM states the name masked, and the registry
writes and looks it up masked too; a registry an earlier Pitloom wrote, with
the value, still pins it.

See also: test_registry_display_escape.py (a name the SBOM shows escaped) and
:mod:`tests.core.test_unkept_params` (what is masked).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from pitloom import loom
from pitloom.assemble.spdx3._ai_registry_hits import ModelHits
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    DATASET_PACKAGE_TYPE,
    FILE_TYPE,
    PACKAGE_TYPE,
    IdRegistry,
    IdRegistrySession,
)
from pitloom.id_registry.keys import LookupKey
from tests.id_registry.surfaces_base import _run_cli

_NAME = "acme/m?Model Key=SECRET"
_STATED = "acme/m?Model Key=***"
_ID = "https://r.example/x#Held-7"


def _used(out: Path, registry: Path | None, model: str, data: str) -> list[str]:
    """The ids of the model and the dataset a loom run names so."""
    with loom.run(out, id_registry=registry):
        loom.use_model(model)
        loom.add_input_dataset(data)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    assert "SECRET" not in json.dumps(graph)
    return [
        next(e["spdxId"] for e in graph if e["type"] == type_name)
        for type_name in (AI_PACKAGE_TYPE, DATASET_PACKAGE_TYPE)
    ]


def _names(registry: Path) -> dict[tuple[str, str], str]:
    entries = IdRegistry.load(registry).elements
    return {key: entry.spdx_id for key, entry in entries.items()}


def test_an_imported_id_pins_the_name_it_was_masked_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """In a run of another document, so a minted id would differ."""
    monkeypatch.chdir(tmp_path)
    imported = _used(Path("a.json"), None, _NAME, "org/d?code=SECRET")
    assert _run_cli(monkeypatch, ["id", "import", "a.json", "-o", "r.json"]) == 0
    assert "SECRET" not in Path("r.json").read_text(encoding="utf-8")
    held = _names(Path("r.json"))
    assert held[AI_PACKAGE_TYPE, _STATED] == imported[0]
    assert held[DATASET_PACKAGE_TYPE, "org/d?code=***"] == imported[1]
    for number, value in enumerate(("SECRET", "SECRET2")):
        out = Path(f"b{number}.json")
        names = (f"acme/m?Model Key={value}", f"org/d?code={value}")
        assert _used(out, Path("r.json"), *names) == imported
    err = capsys.readouterr().err
    assert "SECRET" not in err


@pytest.mark.parametrize(
    ("type_name", "raw", "stated"),
    [
        (AI_PACKAGE_TYPE, _NAME, _STATED),
        (DATASET_PACKAGE_TYPE, _NAME, _STATED),
        (PACKAGE_TYPE, "acme?code=SECRET@1?code=SECRET", "acme?code=***@1?code=***"),
        (FILE_TYPE, "pkg/m?code=1.gguf", "pkg/m?code=1.gguf"),
    ],
    ids=["model", "dataset", "package", "file"],
)
@pytest.mark.parametrize("held", ["raw", "stated"])
def test_a_registry_that_holds_either_name_still_pins(
    held: str, type_name: str, raw: str, stated: str, tmp_path: Path
) -> None:
    """The raw one is what an earlier Pitloom wrote; the key recorded for a
    harvest is the stated one."""
    text = {
        "schema_version": 4,
        "namespace": "https://r.example/x",
        "elements": {type_name: {raw if held == "raw" else stated: {"spdxId": _ID}}},
    }
    path = tmp_path / "r.json"
    IdRegistry("https://r.example/x").save(path)
    text = {**json.loads(path.read_text("utf-8")), "elements": text["elements"]}
    path.write_text(json.dumps(text), encoding="utf-8")
    session = IdRegistrySession(IdRegistry.load(path))
    if type_name == PACKAGE_TYPE:
        found = session.lookup_package("c", "acme?code=SECRET", "1?code=SECRET")
    else:
        found = session.lookup_key("c", type_name, LookupKey(raw))
    assert found == _ID
    assert dict(session.recorded_keys()) == {_ID: (type_name, stated)}


def test_a_path_key_is_recorded_as_it_is() -> None:
    registry = IdRegistry("https://r.example/x")
    path = "models/m?code=1.gguf"
    spdx_id = registry.register(AI_PACKAGE_TYPE, path, path=True, sha256="ab" * 32)
    session = IdRegistrySession(registry)
    lookup = LookupKey(path, path=True)
    assert session.lookup_key("c", AI_PACKAGE_TYPE, lookup) == spdx_id
    assert dict(session.recorded_keys()) == {spdx_id: (AI_PACKAGE_TYPE, path)}


def test_a_run_registers_the_stated_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A loom run's model of a file outside the root; a document's model."""
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "p"
    root.mkdir()
    (tmp_path / "m.bin").write_bytes(b"weights")
    IdRegistry("https://r.example/x").save(root / "r.json")
    with loom.run(root / "a.json", id_registry=root / "r.json"):
        loom.set_model(_NAME, path=tmp_path / "m.bin")
    assert (AI_PACKAGE_TYPE, _STATED) in _names(root / "r.json")
    session = IdRegistrySession(IdRegistry("https://r.example/x"))
    ModelHits(session, [None], [LookupKey(_NAME)]).record([_ID])
    assert dict(session.recorded_keys()) == {_ID: (AI_PACKAGE_TYPE, _STATED)}


def _sbom(path: Path, *names: str, type_name: str = AI_PACKAGE_TYPE) -> None:
    info = {
        "type": "CreationInfo",
        "@id": "_:c",
        "specVersion": "3.0.1",
        "createdBy": ["https://r.example/x#A"],
        "created": "2026-01-01T00:00:00Z",
    }
    graph = [info] + [
        {
            "type": type_name,
            "spdxId": f"https://r.example/x#M-{number}",
            "creationInfo": "_:c",
            "name": name,
        }
        for number, name in enumerate(names)
    ]
    context = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
    path.write_text(json.dumps({"@context": context, "@graph": graph}), "utf-8")


@pytest.mark.parametrize("type_name", [AI_PACKAGE_TYPE, DATASET_PACKAGE_TYPE])
def test_an_import_keeps_the_raw_name_that_holds_its_id(
    type_name: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Nothing on the entry says whether it is a name or a file's path."""
    registry = IdRegistry("https://r.example/x")
    _sbom(tmp_path / "a.json", _NAME, type_name=type_name)
    registry.import_sbom(tmp_path / "a.json")
    ((key, entry),) = registry.elements.items()
    assert key == (type_name, _STATED)
    registry.elements.clear()
    registry.elements[type_name, _NAME] = entry
    with caplog.at_level(logging.INFO, logger="pitloom"):
        registry.import_sbom(tmp_path / "a.json")
    assert registry.elements == {(type_name, _NAME): entry}
    assert "SECRET" not in caplog.text and "is held under" not in caplog.text
    assert registry.lookup(type_name, [_NAME]) == entry.spdx_id


def test_names_masked_alike_are_said_once_and_none_is_imported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    _sbom(Path("a.json"), "acme/m?code=S1", "acme/m?code=S2", "acme/n")
    assert _run_cli(monkeypatch, ["id", "import", "a.json", "-o", "r.json"]) == 0
    assert list(_names(Path("r.json"))) == [(AI_PACKAGE_TYPE, "acme/n")]
    said = [m for m in capsys.readouterr().err.splitlines() if "acme/m" in m]
    assert len(said) == 1 and "code=***" in said[0]


@pytest.mark.parametrize(
    ("name", "type_name", "key"),
    [
        (_NAME, AI_PACKAGE_TYPE, _STATED),
        (_NAME, DATASET_PACKAGE_TYPE, _STATED),
        ("acme@1?code=SECRET", PACKAGE_TYPE, "acme@1?code=***"),
    ],
    ids=["model", "dataset", "package"],
)
def test_an_entity_is_generated_under_the_stated_name(
    name: str,
    type_name: str,
    key: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    argv = ["id", "generate", "-e", f"{name}:{type_name}", "-o", "r.json"]
    assert _run_cli(monkeypatch, argv) == 0
    assert (type_name, key) in _names(Path("r.json"))
    assert "SECRET" not in capsys.readouterr().err
