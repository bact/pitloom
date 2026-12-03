# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model entry held under a Hub id in another letter case that records
a SHA-256 (``Org-A/Llama``: what a 0.25.1 ``loom.Run`` wrote for a model
whose file is outside the registry root, or ``id import`` for a model with
no file there) is the same model when a lookup's file has that hash: its id
is reused on every route, the registry unchanged, with one ``INFO:``. Any
other such entry is named by the ``WARNING:`` like one with no hash; a
model file's own key never is.

See also: tests/id_registry/test_hub_model_key_case.py (an entry with no
hash; the lines a loom run says), tests/id_registry/test_session.py.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

import pytest

from pitloom import loom
from pitloom.assemble.spdx3.ai import lookup_model_id
from pitloom.core.config import PitloomConfig
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    DATASET_PACKAGE_TYPE,
    IdRegistry,
    IdRegistrySession,
    LookupKey,
    model_key_case_variants,
)
from pitloom.logging_config import CODE_ATTR
from tests.registry_helpers import Entries, entries_of, make_registry

pytestmark = pytest.mark.platform  # registry paths, a file outside the root

_NS = "https://spdx.org/spdxdocs/test-1"
_HELD = f"{_NS}#AIPackage-1"
_OTHER = f"{_NS}#AIPackage-2"
_CODE = "registry-entry-missing/key-case"
_WEIGHTS = b"weights"
_SHA = hashlib.sha256(_WEIGHTS).hexdigest()
_REUSED = (
    "ID registry: model key org-a/llama not found; reused the spdxId held in "
    "another letter case as Org-A/Llama, which records the model's SHA-256"
)
_NAMED = "the registry holds it in another letter case as "


def _coded(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    """Each key-case line said, with its level."""
    return [
        (r.levelname, r.getMessage())
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == _CODE
    ]


def _model_lines(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str | None]]:
    """Each ``WARNING:`` about the model's entry, with its code (not the one
    of a declaration with no ``path=``, nor of the calling script)."""
    return [
        (r.getMessage(), getattr(r, CODE_ATTR, None))
        for r in caplog.records
        if r.levelno >= logging.WARNING
        and r.getMessage().startswith("ID registry: model ")
    ]


def _project(tmp_path: Path, entries: Entries) -> tuple[Path, IdRegistry, Path]:
    """A registry of *entries* saved in its root, and a model file outside."""
    root = tmp_path / "proj"
    root.mkdir()
    model = tmp_path / "elsewhere" / "m.bin"
    model.parent.mkdir()
    model.write_bytes(_WEIGHTS)
    return root, make_registry(entries, path=root / "r.json"), model


def _declared(root: Path, registry: IdRegistry, name: str, model: Path | None) -> str:
    """The id a loom run that may update *registry* gives the model."""
    out = root / "o.json"
    with loom.run(out, id_registry=registry):
        loom.set_model(name, path=model)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    (spdx_id,) = [e["spdxId"] for e in graph if e["type"] == AI_PACKAGE_TYPE]
    return str(spdx_id)


@pytest.mark.parametrize("update", [True, False], ids=["update", "no-update"])
@pytest.mark.parametrize("typed", ["Org-A/Llama", "org-a/LLAMA"])
def test_a_loom_run_keeps_the_id_of_the_entry_recording_its_hash(
    typed: str, update: bool, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The entry 0.25.1 wrote for ``set_model(name, path=<outside root>)``:
    the same id on every run, nothing added, no ``WARNING:``."""
    entries = {(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, _SHA)}
    root, registry, model = _project(tmp_path, entries)
    caplog.set_level(logging.INFO, logger="pitloom")
    config = PitloomConfig(update_id_registry=update)
    for _ in range(2):
        out = root / "o.json"
        with loom.run(out, id_registry=registry, pitloom_config=config):
            loom.set_model(typed, path=model)
        assert _HELD in out.read_text(encoding="utf-8")
    assert _coded(caplog) == [("INFO", _REUSED)] * 2
    assert not _model_lines(caplog)
    assert entries_of(IdRegistry.load(root / "r.json")) == entries


@pytest.mark.parametrize(
    ("held", "on_disk", "named"),
    [
        ({"Org-A/Llama": "0" * 64}, False, "Org-A/Llama"),  # other content
        ({"Org-A/Llama": _SHA, "ORG-A/llama": _SHA}, False, "ORG-A/llama, Org-A/Llama"),
        ({"Org-A/Llama": _SHA, "ORG-A/llama": None}, False, None),  # one proved
        ({"Org-A/Llama": _SHA}, True, ""),  # a model file's own key
        ({"Org-A/Llama-2": _SHA}, False, ""),  # another model
    ],
    ids=["changed", "two-proved", "one-proved", "path-key", "other-model"],
)
def test_only_the_one_entry_proved_by_content_is_reused(
    held: dict[str, str | None],
    on_disk: bool,
    named: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """*named*: the keys the ``WARNING:`` names (``""``: none said, a plain
    new entry); ``None``: reused."""
    entries = {
        (AI_PACKAGE_TYPE, key): (f"{_NS}#AIPackage-{number}", sha256)
        for number, (key, sha256) in enumerate(sorted(held.items(), reverse=True), 1)
    }
    assert entries.get((AI_PACKAGE_TYPE, "Org-A/Llama"), (_HELD,))[0] == _HELD
    root, registry, model = _project(tmp_path, entries)
    if on_disk:
        (root / "Org-A").mkdir()
        (root / "Org-A" / "Llama").write_bytes(_WEIGHTS)
    caplog.set_level(logging.INFO, logger="pitloom")
    spdx_id = _declared(root, registry, "org-a/llama", model)
    assert (spdx_id == _HELD) == (named is None)
    if named is None:
        assert _coded(caplog) == [("INFO", _REUSED)]
        assert entries_of(registry) == entries
        return
    assert spdx_id not in {held_id for held_id, _ in entries.values()}
    assert entries_of(registry)[(AI_PACKAGE_TYPE, "org-a/llama")] == (spdx_id, _SHA)
    said = [(level, text.partition(_NAMED)[2]) for level, text in _coded(caplog)]
    recorded = (
        ", not looked up; recorded under the lower-case key with a new spdxId; "
        "to keep an older id, delete the new entry, then rename the older key "
        "to lower case"
    )
    assert said == ([("WARNING", named + recorded)] if named else [])


def test_every_route_reuses_it_and_none_without_the_content(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The lookup every generating surface makes and a loom run agree; an
    ungated lookup, a path key and another type prove nothing."""
    entries: Entries = {
        (AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, _SHA),
        (DATASET_PACKAGE_TYPE, "Org-A/Data"): (_OTHER, _SHA),
    }
    root, registry, model = _project(tmp_path, entries)
    caplog.set_level(logging.INFO, logger="pitloom")
    key = LookupKey("org-a/llama")
    missed: list[str] = []

    session = IdRegistrySession(registry)
    assert lookup_model_id(session, "m", key, None) is None
    for lookup, type_name in (
        (LookupKey("org-a/llama", path=True), AI_PACKAGE_TYPE),
        (LookupKey("org-a/data"), DATASET_PACKAGE_TYPE),
    ):
        found = session.lookup_key(
            "m", type_name, lookup, sha256=_SHA, on_miss=lambda: missed.append("miss")
        )
        assert found is None
    assert missed == ["miss", "miss"] and not _coded(caplog)

    assert lookup_model_id(session, "m", key, _SHA) == _HELD
    # Harvested under the key that holds it: a saving run adds no entry.
    assert session.recorded_keys() == {_HELD: (AI_PACKAGE_TYPE, "Org-A/Llama")}
    assert _coded(caplog) == [("INFO", _REUSED)]
    # A second claimant in the document mints: no miss, not said again.
    assert session.lookup_key("n", AI_PACKAGE_TYPE, key, sha256=_SHA) is None
    assert len(_coded(caplog)) == 1

    assert _declared(root, registry, "Org-A/Llama", model) == _HELD
    assert entries_of(registry) == entries


def test_an_unreadable_root_proves_no_variant(monkeypatch: pytest.MonkeyPatch) -> None:
    """Where the root cannot be read, the held key could be a file's."""
    registry = make_registry({(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, _SHA)})
    assert model_key_case_variants(registry, "org-a/llama") == ["Org-A/Llama"]
    assert model_key_case_variants(registry, "org-a/llama", sha256=_SHA.upper())
    assert not model_key_case_variants(registry, "org-a/llama", sha256="0" * 64)

    def gone() -> Path:
        raise FileNotFoundError("cwd deleted")

    monkeypatch.setattr(registry, "root_dir", gone)
    assert not model_key_case_variants(registry, "org-a/llama", sha256=_SHA)
    session = IdRegistrySession(registry)
    assert lookup_model_id(session, "m", LookupKey("org-a/llama"), _SHA) is None


@pytest.mark.parametrize(
    ("typed", "code", "said"),
    [
        (
            "Org-A/Llama",
            "registry-hash-missing",
            "ID registry: model Org-A/Llama: the entry records a SHA-256 but no "
            "content was hashed; minting a new spdxId",
        ),
        (
            "org-a/llama",
            _CODE,
            "ID registry: model key org-a/llama not found; the registry holds it "
            "in another letter case as Org-A/Llama, not looked up; minting a new "
            "spdxId; to reuse an id, rename its key to lower case",
        ),
    ],
    ids=["as-held", "lower"],
)
def test_a_pathless_lookup_says_why_the_hashed_entry_is_not_used(
    typed: str,
    code: str,
    said: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No content, no proof: never reused, and the line is the cause's."""
    entries = {(AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, _SHA)}
    root, registry, _ = _project(tmp_path, entries)
    caplog.set_level(logging.WARNING, logger="pitloom")
    assert _declared(root, registry, typed, None) != _HELD
    assert _model_lines(caplog) == [(said, code)]
    assert entries_of(registry) == entries
