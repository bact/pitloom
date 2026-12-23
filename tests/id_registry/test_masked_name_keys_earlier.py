# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A registry an earlier Pitloom wrote, whose names hold the value of a
``code`` or ``model_key`` parameter: its ids are kept until a newer entry,
under the masked name, takes their place; and a path key is never masked.

See also: test_masked_name_keys.py (the masked name written and looked up).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from pitloom import loom
from pitloom._loom_caller import warn_registry_miss
from pitloom._loom_dataset_keys import info_key
from pitloom.assemble.spdx3._ai_registry_hits import _info_gate_miss
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.config import PitloomConfig
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    DATASET_PACKAGE_TYPE,
    PACKAGE_TYPE,
    IdRegistry,
    IdRegistrySession,
)
from pitloom.id_registry._types import RegistryEntry
from pitloom.id_registry.keys import Alias, LookupKey, alias_candidates
from pitloom.logging_config import configure_logging
from tests._model_fixtures import copy_directory_fixture
from tests.id_registry.surfaces_base import _run_cli

_NS = "https://r.example/x"
_NAME = "acme/m?Model Key=SECRET"
_STATED = "acme/m?Model Key=***"
_OLD, _NEW = f"{_NS}#Old-7", f"{_NS}#New-8"
_HASH, _OTHER = "ab" * 32, "cd" * 32


def _registry(
    *entries: tuple[str, str, str, str | None], path: Path | None = None
) -> IdRegistry:
    registry = IdRegistry(_NS)
    for type_name, name, spdx_id, sha256 in entries:
        registry.elements[type_name, name] = RegistryEntry(spdx_id, sha256)
    if path is not None:
        registry.save(path)
    return registry


def _model(
    out: Path, registry: Path, *, path: Path | None = None, update: bool = True
) -> str:
    config = PitloomConfig(update_id_registry=update)
    with loom.run(out, id_registry=registry, pitloom_config=config):
        loom.set_model(_NAME, path=path)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    return next(str(e["spdxId"]) for e in graph if e["type"] == AI_PACKAGE_TYPE)


@pytest.mark.parametrize("type_name", [AI_PACKAGE_TYPE, DATASET_PACKAGE_TYPE])
@pytest.mark.parametrize("sha256", [None, _HASH], ids=["ungated", "gated"])
def test_a_newer_sbom_s_ids_are_the_ones_used(
    sha256: str | None, type_name: str, tmp_path: Path
) -> None:
    """After ``id import``, over the raw name, also in a display escape."""
    name = f"{_NAME}&a=\u202eb"
    element: dict[str, Any] = {
        "type": type_name,
        "spdxId": _NEW,
        "creationInfo": "_:c",
        "name": f"{_STATED}&a=\\u202eb",
    }
    if sha256:
        method = {"algorithm": "sha256", "hashValue": sha256, "type": "Hash"}
        element["verifiedUsing"] = [method]
    info = {
        "type": "CreationInfo",
        "@id": "_:c",
        "specVersion": "3.0.1",
        "createdBy": [f"{_NS}#A"],
        "created": "2026-01-01T00:00:00Z",
    }
    context = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
    sbom = tmp_path / "a.json"
    sbom.write_text(json.dumps({"@context": context, "@graph": [info, element]}))
    registry = _registry((type_name, name, _OLD, sha256))
    registry.import_sbom(sbom)
    session = IdRegistrySession(registry)
    found = session.lookup_key("c", type_name, LookupKey(name), sha256=sha256)
    assert found == _NEW
    assert registry.elements[type_name, name].spdx_id == _OLD  # nothing deleted


def test_a_retrained_model_outside_the_root_keeps_its_new_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root, weights = tmp_path / "p", tmp_path / "m.bin"
    root.mkdir()
    monkeypatch.chdir(root)
    weights.write_bytes(b"retrained")
    held = root / "r.json"
    _registry((AI_PACKAGE_TYPE, _NAME, _OLD, _HASH), path=held)
    trained = _model(root / "a.json", held, path=weights)
    assert trained != _OLD
    capsys.readouterr()
    assert _model(root / "b.json", held, path=weights, update=False) == trained
    assert "hash-conflict" not in capsys.readouterr().err


@pytest.mark.parametrize(
    ("stated", "raw", "wanted", "pin", "found"),
    [
        (_HASH, _OTHER, _OTHER, False, _OLD),
        (_HASH, _OTHER, _HASH, False, _NEW),
        (_HASH, _HASH, _HASH, False, _NEW),
        (_HASH, _OTHER, None, False, _NEW),
        (None, _HASH, _HASH, False, _OLD),
        (None, _HASH, _HASH, True, _NEW),
        (_OTHER, _OTHER, _HASH, True, None),
    ],
)
def test_the_entry_whose_hash_matches_wins(
    stated: str | None, raw: str | None, wanted: str | None, pin: bool, found: str
) -> None:
    registry = _registry(
        (AI_PACKAGE_TYPE, _NAME, _OLD, raw), (AI_PACKAGE_TYPE, _STATED, _NEW, stated)
    )
    got = registry.lookup(AI_PACKAGE_TYPE, [_NAME], sha256=wanted, pin_without_hash=pin)
    assert got == found
    if wanted in (stated, raw) and wanted is not None and found == _OLD:
        if stated is not None:
            assert registry.register(AI_PACKAGE_TYPE, _NAME, sha256=wanted) == _OLD
    entry = registry.get(AI_PACKAGE_TYPE, _NAME)
    assert entry is not None and entry.spdx_id == _NEW


@pytest.mark.parametrize(
    ("type_name", "name", "key"),
    [
        (AI_PACKAGE_TYPE, _NAME, _STATED),
        (DATASET_PACKAGE_TYPE, _NAME, _STATED),
        (PACKAGE_TYPE, "acme?code=s@1?code=S", "acme?code=***@1?code=***"),
    ],
    ids=["model", "dataset", "package"],
)
def test_register_stores_the_masked_name(type_name: str, name: str, key: str) -> None:
    registry = IdRegistry(_NS)
    spdx_id = registry.register(type_name, name)
    assert list(registry.elements) == [(type_name, key)]
    assert registry.register(type_name, key) == spdx_id
    # A registry with the raw name only: its id, and no new entry.
    earlier = _registry((type_name, name, _OLD, _HASH))
    assert earlier.register(type_name, name) == _OLD
    assert earlier.register(type_name, name, sha256=_HASH) == _OLD
    assert list(earlier.elements) == [(type_name, name)]
    # Other content: a new entry beside it, whose id is the one then found.
    changed = earlier.register(type_name, name, sha256=_OTHER)
    assert changed != _OLD or type_name == DATASET_PACKAGE_TYPE
    assert list(earlier.elements) == [(type_name, name), (type_name, key)]
    assert earlier.register(type_name, name, sha256=_OTHER) == changed


def test_an_import_keeps_the_hash_the_raw_name_records(tmp_path: Path) -> None:
    """A dataset a run found by its raw name is written back hashless, also
    when the masked name holds another id."""
    held, out = tmp_path / "r.json", tmp_path / "a.json"
    raw = (DATASET_PACKAGE_TYPE, "org/d?code=SECRET", _OLD, _HASH)
    _registry(raw, path=held)
    with loom.run(out, id_registry=held):
        loom.add_input_dataset("org/d?code=SECRET")
    for others in ([], [(DATASET_PACKAGE_TYPE, "org/d?code=***", _NEW, _OTHER)]):
        registry = _registry(raw, *others)
        before = dict(registry.elements)
        registry.import_sbom(out)
        assert before.items() <= registry.elements.items()
        got = registry.lookup(DATASET_PACKAGE_TYPE, [raw[1]], sha256=_HASH)
        assert got == _OLD


@pytest.mark.parametrize(
    ("type_name", "folder"),
    [
        (AI_PACKAGE_TYPE, False),
        (DATASET_PACKAGE_TYPE, False),
        (DATASET_PACKAGE_TYPE, True),
    ],
    ids=["model", "dataset", "folder"],
)
def test_an_import_keeps_a_path_that_reads_as_the_stated_name(
    type_name: str, folder: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The SBOM states ``m;code=***``; the file is ``m;code=1.bin``."""
    monkeypatch.chdir(tmp_path)
    name, held = "m;code=1.bin", tmp_path / "r.json"
    if folder:
        (tmp_path / name).mkdir()
    data = tmp_path / name / "x" if folder else tmp_path / name
    for file in (data, tmp_path / "twin"):
        file.write_bytes(b"x")
    (tmp_path / "other").write_bytes(b"y")
    argv = ["id", "generate", "other", "-e", f"{name}:{type_name}", "-o", "r.json"]
    assert _run_cli(monkeypatch, argv) == 0
    before = IdRegistry.load(held).elements[type_name, name]
    for out in ("a.json", "b.json"):
        with loom.run(tmp_path / out, id_registry=held):
            if type_name == AI_PACKAGE_TYPE:
                loom.set_model(name, path=name)
            else:
                loom.add_input_dataset(name)
                loom.add_input_dataset("twin")
        graph = json.loads((tmp_path / out).read_text(encoding="utf-8"))["@graph"]
        ids = {e.get("name"): e["spdxId"] for e in graph if e["type"] == type_name}
        assert before.spdx_id in ids.values()
        argv = ["id", "import", out, "--id-registry", "r.json"]
        assert _run_cli(monkeypatch, argv) == 0
        elements = IdRegistry.load(held).elements
        assert elements[type_name, name].spdx_id == before.spdx_id


def test_an_import_of_one_raw_name_leaves_the_other_its_id(tmp_path: Path) -> None:
    held, out = tmp_path / "r.json", tmp_path / "a.json"
    names = ("org/d?code=A", "org/d?code=B")
    ids = (_OLD, _NEW)
    entries = [
        (DATASET_PACKAGE_TYPE, n, i, None) for n, i in zip(names, ids, strict=True)
    ]
    _registry(*entries, path=held)
    with loom.run(out, id_registry=held):
        loom.add_input_dataset(names[0])
    registry = _registry(*entries)
    registry.import_sbom(out)
    for name, spdx_id in zip(names, ids, strict=True):
        assert registry.lookup(DATASET_PACKAGE_TYPE, [name]) == spdx_id


def test_an_entity_keeps_the_id_its_raw_name_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    _registry((AI_PACKAGE_TYPE, _NAME, _OLD, None), path=tmp_path / "r.json")
    argv = ["id", "generate", "-e", f"{_NAME}:{AI_PACKAGE_TYPE}", "-o", "r.json"]
    assert _run_cli(monkeypatch, argv) == 0
    entries = IdRegistry.load(tmp_path / "r.json").elements.values()
    assert [entry.spdx_id for entry in entries] == [_OLD]


def test_a_path_key_is_never_read_as_a_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two files that differ in what would be masked, and a name held that
    either would read as."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pkg").mkdir()
    names = ["pkg/m;code=1.bin", "pkg/m;code=2.bin"]
    for name in names:
        (tmp_path / name).write_bytes(name.encode())
    held = tmp_path / "r.json"
    named = (DATASET_PACKAGE_TYPE, "pkg/m;code=***", _OLD, None)
    _registry(named, path=held)
    argv = ["id", "generate", "pkg", "-o", "r.json"]
    for name in names:
        argv += ["-e", f"{name}:{DATASET_PACKAGE_TYPE}"]
    assert _run_cli(monkeypatch, argv) == 0
    elements = IdRegistry.load(held).elements
    ids = [elements[DATASET_PACKAGE_TYPE, name].spdx_id for name in names]
    assert len({_OLD, *ids}) == 3
    session = IdRegistrySession(IdRegistry.load(held))
    path = LookupKey("pkg/m;code=3.bin", path=True)
    assert session.lookup_key("c", DATASET_PACKAGE_TYPE, path) is None


def test_generate_registers_a_model_under_its_own_path(tmp_path: Path) -> None:
    """A name that reads as the model file's path, or as its model
    directory's, is held, of the same content: neither takes its id."""
    source = tmp_path / "src/demo"
    source.mkdir(parents=True)
    data = b"GGUF\x03" + b"\x00" * 15
    (source / "m;code=1.gguf").write_bytes(data)
    (source / "n;code=1.gguf").write_bytes(data + b"\x00")
    copy_directory_fixture(AiModelFormat.COREML_PACKAGE, source)
    (source / "tiny.mlpackage").rename(source / "d;code=1.mlpackage")
    digest = hashlib.sha256(data).hexdigest()
    names = {"src/demo/m;code=***", "src/demo/d;code=***", "demo/m;code=***"}
    registry = _registry(*((AI_PACKAGE_TYPE, name, _OLD, digest) for name in names))
    # The alias' entry moves over the path's, of other content.
    alias, own = "demo/m;code=1.gguf", "src/demo/m;code=1.gguf"
    registry.elements[AI_PACKAGE_TYPE, alias] = RegistryEntry(_NEW, digest)
    registry.generate([tmp_path / "src"], tmp_path)
    held = {k: e.spdx_id for (t, k), e in registry.elements.items()}
    assert held[own] == _NEW and alias not in held
    models = {k for t, k in registry.elements if t == AI_PACKAGE_TYPE}
    assert models == names | {
        own,
        "src/demo/n;code=1.gguf",
        "src/demo/d;code=1.mlpackage",
    }
    assert held["src/demo/d;code=1.mlpackage"] != _OLD


def test_no_lookup_of_a_path_reads_a_held_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging()
    monkeypatch.chdir(tmp_path)
    path = LookupKey("src/demo/m;code=1", Alias.CANONICAL, path=True)
    types = (AI_PACKAGE_TYPE, DATASET_PACKAGE_TYPE)
    names = ("demo/m;code=***", "src/demo/m;code=***")
    for type_name in types:
        entries = ((type_name, name, _OLD, _HASH) for name in names)
        registry = _registry(*entries)
        assert not alias_candidates(registry, type_name, path.key, _HASH)
        session = IdRegistrySession(registry)
        assert session.lookup_key("c", type_name, path, sha256=_HASH) is None
        info_key(registry, "c", path, _HASH, _OLD)
        assert "[registry-hash-missing]" in capsys.readouterr().err
        assert session.register_id("d", type_name, path, sha256=_HASH) != _OLD
        assert (type_name, path.key) in registry.elements
        # The alias' own key is held: its entry, not the name's.
        registry = _registry(
            (type_name, "demo/m;code=***", _OLD, _HASH),
            (type_name, "demo/m;code=1", _NEW, _HASH),
        )
        session = IdRegistrySession(registry)
        assert session.lookup_key("c", type_name, path, sha256=_HASH) == _NEW


def test_a_second_spelling_of_a_path_is_no_conflict_with_a_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Of a dataset whose path reads as a held name when masked."""
    monkeypatch.chdir(tmp_path)
    held = tmp_path / "r.json"
    _registry((DATASET_PACKAGE_TYPE, "d;code=***", _OLD, None), path=held)
    (tmp_path / "d;code=1").write_bytes(b"x")
    with loom.run(tmp_path / "a.json", id_registry=held):
        loom.add_input_dataset("d;code=1")
        loom.add_input_dataset("./d;code=1")
    err = capsys.readouterr().err
    assert "[dataset-conflict/spelling]" in err and "[registry-conflict" not in err


def test_a_path_with_a_held_name_is_an_entry_missing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    registry = _registry((AI_PACKAGE_TYPE, "m;code=***", _OLD, _HASH))
    for unhashed in (False, True):
        warn_registry_miss(
            registry, AI_PACKAGE_TYPE, "m;code=1", by_path=True, unhashed=unhashed
        )
        assert "[registry-entry-missing]" in capsys.readouterr().err
    _info_gate_miss(registry, "c", LookupKey("m;code=1", path=True))
    assert not capsys.readouterr().err
    _info_gate_miss(registry, "c", LookupKey("m;code=1"))
    assert "[registry-hash-conflict" in capsys.readouterr().err
