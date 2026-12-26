# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model entry an ID registry holds under a Hub id in another letter case
(``Org-A/Llama``: written before model keys were folded, or by
``IdRegistry.register()`` with the name as given) is never reused nor moved:
a loom lookup by name that misses says so once per key in a run
(``registry-entry-missing/key-case``) and mints, never as a name held under
another type; ``-e`` pins the key it is given beside it. A path key (a real
model file's) is never taken for one. A run that records the model under
its key says that instead of the advice to rename onto it.

See also: tests/id_registry/test_hub_model_identity.py (the folded key on
every surface), tests/id_registry/test_loom_miss_warnings.py (a miss),
tests/id_registry/test_hub_model_key_case_hashed.py (an entry recording
the model's SHA-256 is reused).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import json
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
    IdRegistry,
    IdRegistrySession,
)
from pitloom.logging_config import CODE_ATTR
from tests._symlink import case_sensitive
from tests.id_registry.surfaces_base import _run_cli
from tests.registry_helpers import entries_of, make_registry

pytestmark = pytest.mark.platform  # registry paths and a case-variant file

_NS = "https://spdx.org/spdxdocs/test-1"
_HELD = f"{_NS}#AIPackage-1"
_CODE = "registry-entry-missing/key-case"


def _line(held: str, *, recorded: bool = False, pin: bool = False) -> str:
    """The line of a run that records nothing under the key, or *recorded*;
    with *pin*, of a hashed model and an entry with no SHA-256, which a
    rename alone never makes a hit."""
    did = (
        "recorded under the lower-case key with a new spdxId; to keep an older "
        "id, delete the new entry, then rename the older key to lower case"
        if recorded
        else "minting a new spdxId; to reuse an id, rename its key to lower case"
    )
    if pin:
        held += " with no SHA-256"
        did += " and record the model's SHA-256 in its entry"
    return (
        "ID registry: model key org-a/llama not found; the registry holds it in "
        f"another letter case as {held}, not looked up; {did}"
    )


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str | None]]:
    return [
        (r.getMessage(), getattr(r, CODE_ATTR, None))
        for r in caplog.records
        if (
            r.levelno >= logging.WARNING
            or getattr(r, CODE_ATTR, None) == "registry-entry-missing"
        )
        and "has no path=" not in r.getMessage()
    ]


def _model_ids(out: Path) -> list[str]:
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    return [e["spdxId"] for e in graph if e["type"] == AI_PACKAGE_TYPE]


@pytest.mark.parametrize("typed", ["Org-A/Llama", "org-a/LLAMA"])
def test_a_loom_run_says_an_entry_held_in_another_letter_case_once(
    typed: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Said once per key in a run, then as any miss: never reused, never
    ``registry-conflict/type``, the registry unchanged."""
    entries = {(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, None)}
    registry = make_registry(entries)
    caplog.set_level(logging.INFO, logger="pitloom")
    out = tmp_path / "o.json"
    with loom.run(out, id_registry=registry):
        loom.set_model(typed)
        loom.use_model(typed)
    assert _HELD not in _model_ids(out)
    assert entries_of(registry) == entries
    found = f"ID registry: model {typed} not found; minting a new spdxId"
    assert [said for said in _said(caplog) if "ID registry: model" in said[0]] == [
        (_line("Org-A/Llama"), _CODE),
        (found, "registry-entry-missing"),
    ]


@pytest.mark.parametrize("saved", [True, False], ids=["file", "no-file"])
@pytest.mark.parametrize("update", [True, False], ids=["update", "no-update"])
@pytest.mark.parametrize("hashed", [True, False], ids=["hashed", "unhashed"])
def test_every_loom_declaration_path_says_once_what_it_did(
    hashed: bool,
    update: bool,
    saved: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A hashed model whose file is outside the registry root is keyed by
    its name and registered on update: still said once, entry untouched.
    Only the run that records the lower-case key says so, with advice that
    holds once that key is there; a registry with no file records nothing."""
    root = tmp_path / "proj"
    root.mkdir()
    model = tmp_path / "elsewhere" / "m.bin"
    model.parent.mkdir()
    model.write_bytes(b"weights")
    entries = {(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, None)}
    registry = make_registry(entries, path=root / "r.json" if saved else None)
    caplog.set_level(logging.INFO, logger="pitloom")
    config = PitloomConfig(update_id_registry=update)
    with loom.run(root / "o.json", id_registry=registry, pitloom_config=config):
        loom.set_model("org-a/llama", path=model if hashed else None)
        loom.use_model("org-a/llama")
    recorded = hashed and update and saved
    assert [said for said in _said(caplog) if said[1] == _CODE] == [
        (_line("Org-A/Llama", recorded=recorded, pin=hashed), _CODE)
    ]
    assert entries.items() <= entries_of(registry).items()
    assert ((AI_PACKAGE_TYPE, "org-a/llama") in entries_of(registry)) == recorded


def test_a_recording_run_says_so_after_a_lookup_that_recorded_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Each line is said once of its own: the pathless miss mints, the
    hashed one then records the key the first line advised renaming to."""
    model = tmp_path / "elsewhere" / "m.bin"
    model.parent.mkdir()
    model.write_bytes(b"weights")
    entries = {(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, None)}
    (tmp_path / "proj").mkdir()
    registry = make_registry(entries, path=tmp_path / "proj" / "r.json")
    caplog.set_level(logging.INFO, logger="pitloom")
    with loom.run(tmp_path / "proj" / "o.json", id_registry=registry):
        loom.use_model("org-a/llama")
        loom.set_model("org-a/llama", path=model)
    assert [said[0] for said in _said(caplog) if said[1] == _CODE] == [
        _line("Org-A/Llama"),
        _line("Org-A/Llama", recorded=True, pin=True),
    ]


def test_a_model_keyed_by_its_path_has_no_key_in_another_letter_case(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A path key is no Hub name: a run that registers ``weights/foo.gguf``
    says nothing of a pin under that text in another letter case."""
    model = tmp_path / "weights" / "foo.gguf"
    model.parent.mkdir()
    model.write_bytes(b"weights")
    entries = {
        (AI_PACKAGE_TYPE, "Weights/Foo.gguf"): (_HELD, None),
        # Its content, where the file system tells the two spellings apart.
        (AI_PACKAGE_TYPE, "WEIGHTS/foo.gguf"): (
            f"{_NS}#AIPackage-2",
            hashlib.sha256(b"weights").hexdigest(),
        ),
    }
    registry = make_registry(entries, path=tmp_path / "r.json")
    caplog.set_level(logging.INFO, logger="pitloom")
    # Not vacuous: by that text as a name, the pin is one in another case.
    warn_registry_miss(registry, AI_PACKAGE_TYPE, "weights/foo.gguf")
    assert [said[1] for said in _said(caplog)] == [_CODE]
    caplog.clear()
    with loom.run(tmp_path / "o.json", id_registry=registry):
        loom.set_model("m", path=model)
    added = entries_of(registry)[(AI_PACKAGE_TYPE, "weights/foo.gguf")]
    assert added[0] not in {spdx_id for spdx_id, _ in entries.values()}
    assert not [said for said in _said(caplog) if said[1] == _CODE]


def test_every_variant_is_named_in_a_stable_order(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Each session says it once; with no session, each miss says it."""
    registry = make_registry(
        {
            (AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, None),
            (AI_PACKAGE_TYPE, "ORG-A/llama"): (f"{_NS}#AIPackage-2", None),
            (AI_PACKAGE_TYPE, "Org-A/Llama-2"): (f"{_NS}#AIPackage-3", None),
        }
    )
    caplog.set_level(logging.INFO, logger="pitloom")
    sessions = [IdRegistrySession(registry), IdRegistrySession(registry), None]
    for session in (*sessions, *sessions):
        warn_registry_miss(registry, AI_PACKAGE_TYPE, "Org-A/Llama", session=session)
    case = (_line("ORG-A/llama, Org-A/Llama"), _CODE)
    other = (
        "ID registry: model Org-A/Llama not found; minting a new spdxId",
        "registry-entry-missing",
    )
    assert _said(caplog) == [case, case, case, other, other, case]


@pytest.mark.parametrize(
    ("entries", "on_disk"),
    [
        ({(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, "0" * 64)}, True),  # a file's
        ({(AI_PACKAGE_TYPE, "Org-A/Llama-2"): (_HELD, None)}, False),  # another
        ({(DATASET_PACKAGE_TYPE, "ORG-A/LLAMA"): (_HELD, None)}, False),
    ],
    ids=["hashed-path", "other-model", "other-type"],
)
def test_a_key_that_is_no_name_of_the_model_is_not_named(
    entries: dict[tuple[str, str], tuple[str, str | None]],
    on_disk: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    registry = make_registry(entries, project_root=tmp_path)
    if on_disk:
        (tmp_path / "Org-A").mkdir()
        (tmp_path / "Org-A" / "Llama").write_bytes(b"weights")
    caplog.set_level(logging.INFO, logger="pitloom")
    warn_registry_miss(registry, AI_PACKAGE_TYPE, "org-a/llama")
    assert [code for _, code in _said(caplog)] == ["registry-entry-missing"]


def test_a_pin_with_no_hash_is_named_though_a_file_has_its_path(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """No indexing of a file writes an entry with no SHA-256: it is a pin
    by name, which a release that did not fold the key looked up."""
    registry = make_registry(
        {(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, None)}, project_root=tmp_path
    )
    (tmp_path / "Org-A").mkdir()
    (tmp_path / "Org-A" / "Llama").write_bytes(b"weights")
    caplog.set_level(logging.INFO, logger="pitloom")
    warn_registry_miss(registry, AI_PACKAGE_TYPE, "org-a/llama", unhashed=True)
    assert _said(caplog) == [(_line("Org-A/Llama"), _CODE)]


def test_an_unreadable_root_names_no_variant(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Where the root cannot be read, a variant could be a file's key."""
    registry = make_registry({(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, None)})

    def gone() -> Path:
        raise FileNotFoundError("cwd deleted")

    monkeypatch.setattr(registry, "root_dir", gone)
    caplog.set_level(logging.INFO, logger="pitloom")
    warn_registry_miss(registry, AI_PACKAGE_TYPE, "org-a/llama")
    assert [code for _, code in _said(caplog)] == ["registry-entry-missing"]


def test_id_generate_pins_the_key_given_beside_one_in_another_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing is moved: ``-e`` adds the folded key with its own id."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "src").mkdir()
    pins = tmp_path / "pins.json"
    make_registry({(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, None)}, path=pins)
    argv = ["id", "generate", "-o", str(pins), "src", "-e", "ORG-A/llama:ai_AIPackage"]
    assert _run_cli(monkeypatch, argv) == 0
    held = {
        key: entry.spdx_id
        for (type_name, key), entry in IdRegistry.load(pins).elements.items()
        if type_name == AI_PACKAGE_TYPE
    }
    assert held.pop("Org-A/Llama") == _HELD
    assert list(held) == ["org-a/llama"] and held["org-a/llama"] != _HELD


def test_a_case_typo_of_a_model_files_path_never_takes_its_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """``-e models/foo.gguf`` names no file where ``models/Foo.gguf`` is
    one: a separate pin, the file's entries untouched; nor is the file's key
    a case variant of a loom lookup by that name."""
    if not case_sensitive(tmp_path):
        pytest.skip("the file system folds letter case: the typo names the file")
    monkeypatch.chdir(tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "Foo.gguf").write_bytes(b"GGUF weights")
    pins = tmp_path / "pins.json"
    argv = ["id", "generate", "-o", str(pins), "src", "models"]
    assert _run_cli(monkeypatch, ["id", "generate", "-o", str(pins), "src"]) == 0
    assert _run_cli(monkeypatch, [*argv, "-e", "models/Foo.gguf:ai_AIPackage"]) == 0
    before = entries_of(IdRegistry.load(pins))
    assert {key for key in before if key[1] == "models/Foo.gguf"} == {
        (AI_PACKAGE_TYPE, "models/Foo.gguf"),
        (FILE_TYPE, "models/Foo.gguf"),
    }
    caplog.set_level(logging.INFO, logger="pitloom")
    with loom.run(tmp_path / "o.json", id_registry=pins):
        loom.use_model("models/foo.gguf")
    assert ("registry-entry-missing" in {code for _, code in _said(caplog)}) and (
        _CODE not in {code for _, code in _said(caplog)}
    )
    assert _run_cli(monkeypatch, [*argv, "-e", "models/foo.gguf:ai_AIPackage"]) == 0
    after = entries_of(IdRegistry.load(pins))
    typo = after.pop((AI_PACKAGE_TYPE, "models/foo.gguf"))
    assert after == before and typo[1] is None
    assert typo[0] not in {spdx_id for spdx_id, _ in before.values()}
