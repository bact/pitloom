# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model entry held under a Hub id in another letter case that records
a SHA-256 (``Org-A/Llama``: what a 0.25.1 ``loom.Run`` wrote for a model
whose file is outside the registry root) is the same model when a loom
run's file has that hash: its id is reused, the registry unchanged, with
one ``INFO:``. Any other such entry is said by what it records: a rename is
advised only where the lookup would then hit.

See also: tests/id_registry/test_hub_model_key_case.py (an entry with no
hash), tests/id_registry/test_hub_model_key_case_surfaces.py (the surfaces
that never reuse one).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

import pytest

from pitloom import loom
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
_NOT_FOUND = "ID registry: model key org-a/llama not found; "
_REUSED = (
    f"{_NOT_FOUND}reused the spdxId held in another letter case as Org-A/Llama, "
    "which records the model's SHA-256"
)
_KEY = (AI_PACKAGE_TYPE, "org-a/llama")
#: What each ``WARNING:`` says after naming the held keys.
_RENAME = (
    ", not looked up; minting a new spdxId; to reuse an id, rename its key "
    "to lower case"
)
_RECORDED = (
    ", not looked up; recorded under the lower-case key with a new spdxId; "
    "to keep an older id, delete the new entry, then rename the older key "
    "to lower case"
)
_PIN = " and record the model's SHA-256 in its entry"


def _held_as(names: str, then: str) -> str:
    return f"{_NOT_FOUND}the registry holds it in another letter case as {names}{then}"


def _changed(names: str) -> tuple[str, str]:
    return (
        f"{_NOT_FOUND}held in another letter case as {names}, with another "
        "SHA-256; minting a new spdxId",
        "registry-hash-conflict",
    )


def _model_lines(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str | None]]:
    """Each line about the model's entry, with its code (not the one of a
    declaration with no ``path=``, of a file outside the root or of the
    calling script)."""
    return [
        (r.getMessage(), getattr(r, CODE_ATTR, None))
        for r in caplog.records
        if r.getMessage().startswith("ID registry: model ")
        and "keyed by its name" not in r.getMessage()
    ]


def _entries(held: dict[str, str | None]) -> Entries:
    """``Org-A/Llama`` holds ``_HELD``; ``ORG-A/llama`` ``_OTHER``."""
    numbers = {"Org-A/Llama": 1, "ORG-A/llama": 2}
    return {
        (AI_PACKAGE_TYPE, key): (
            f"{_NS}#AIPackage-{numbers.get(key, 3 + index)}",
            sha256,
        )
        for index, (key, sha256) in enumerate(held.items())
    }


def _project(tmp_path: Path, entries: Entries) -> tuple[Path, IdRegistry, Path]:
    """A registry of *entries* saved in its root, and a model file outside."""
    root = tmp_path / "proj"
    root.mkdir()
    model = tmp_path / "elsewhere" / "m.bin"
    model.parent.mkdir()
    model.write_bytes(_WEIGHTS)
    return root, make_registry(entries, path=root / "r.json"), model


def _declared(
    root: Path,
    registry: IdRegistry,
    name: str,
    model: Path | None,
    *,
    update: bool = True,
) -> str:
    """The id a loom run gives the model."""
    out = root / "o.json"
    config = PitloomConfig(update_id_registry=update)
    with loom.run(out, id_registry=registry, pitloom_config=config):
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
    entries = _entries({"Org-A/Llama": _SHA})
    root, registry, model = _project(tmp_path, entries)
    caplog.set_level(logging.INFO, logger="pitloom")
    for _ in range(2):
        assert _declared(root, registry, typed, model, update=update) == _HELD
    assert _model_lines(caplog) == [(_REUSED, _CODE)] * 2
    assert {r.levelname for r in caplog.records if r.getMessage() == _REUSED} == {
        "INFO"
    }
    assert "layout alias" not in caplog.text  # not counted as an alias hit
    assert entries_of(IdRegistry.load(root / "r.json")) == entries


@pytest.mark.parametrize(
    ("held", "typed", "reused"),
    [
        ({"Org-A/Llama": _SHA, "ORG-A/llama": None, "Org-A/LLAMA": "0" * 64}, "x", 1),
        # Several record it: the one spelt as the name given, as 0.25.1 read.
        ({"Org-A/Llama": _SHA, "ORG-A/llama": _SHA}, "Org-A/Llama", 1),
        ({"Org-A/Llama": _SHA, "ORG-A/llama": _SHA}, "ORG-A/llama", 2),
    ],
    ids=["one-proved", "as-given-first", "as-given-second"],
)
def test_of_several_entries_the_one_proved_or_spelt_as_given_is_reused(
    held: dict[str, str | None],
    typed: str,
    reused: int,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    entries = _entries(held)
    root, registry, model = _project(tmp_path, entries)
    typed = "org-a/llama" if typed == "x" else typed
    caplog.set_level(logging.INFO, logger="pitloom")
    assert _declared(root, registry, typed, model) == f"{_NS}#AIPackage-{reused}"
    key = "Org-A/Llama" if reused == 1 else "ORG-A/llama"
    assert _model_lines(caplog) == [(_REUSED.replace("Org-A/Llama", key), _CODE)]
    assert entries_of(registry) == entries


@pytest.mark.parametrize("update", [True, False], ids=["update", "no-update"])
@pytest.mark.parametrize(
    ("held", "on_disk", "said"),
    [
        # Another SHA-256: content changed, as 0.25.1 said; no rename helps.
        ({"Org-A/Llama": "0" * 64}, False, _changed("Org-A/Llama")),
        (
            {"Org-A/Llama": "0" * 64, "ORG-A/llama": "1" * 64},
            False,
            _changed("ORG-A/llama, Org-A/Llama"),
        ),
        # Two record it, neither spelt as given: a rename of one hits (and
        # of the pin beside them would not).
        (
            {"Org-A/Llama": _SHA, "ORG-A/llama": _SHA, "Org-A/LLAMA": None},
            False,
            (_held_as("ORG-A/llama, Org-A/Llama", "{did}"), _CODE),
        ),
        # A pin beside another SHA-256: only the pin can be made to hit.
        (
            {"Org-A/Llama": None, "ORG-A/llama": "0" * 64},
            False,
            (_held_as("Org-A/Llama with no SHA-256", "{did}" + _PIN), _CODE),
        ),
        ({"Org-A/Llama": _SHA}, True, None),  # a model file's own key
        ({"Org-A/Llama-2": _SHA}, False, None),  # another model
    ],
    ids=["changed", "two-changed", "two-proved", "pin", "path-key", "other-model"],
)
def test_an_entry_not_proved_by_content_is_said_by_what_it_records(
    held: dict[str, str | None],
    on_disk: bool,
    said: tuple[str, str] | None,
    update: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Never reused; the advice is one that makes the next lookup a hit,
    and of a run that records the lower-case key it says so. *said*
    ``None``: no entry in another letter case, a plain miss."""
    entries = _entries(held)
    root, registry, model = _project(tmp_path, entries)
    if on_disk:
        (root / "Org-A").mkdir()
        (root / "Org-A" / "Llama").write_bytes(_WEIGHTS)
    caplog.set_level(logging.WARNING, logger="pitloom")
    spdx_id = _declared(root, registry, "org-a/llama", model, update=update)
    assert spdx_id not in {held_id for held_id, _ in entries.values()}
    assert entries.items() <= entries_of(registry).items()
    assert (entries_of(registry).get(_KEY) == (spdx_id, _SHA)) == update
    plain = (f"{_NOT_FOUND[:-2]}; minting a new spdxId", "registry-entry-missing")
    plain = (plain[0].replace("model key", "model"), plain[1])
    if said is None:
        assert _model_lines(caplog) == ([] if update else [plain])
        return
    did = _RECORDED if update else _RENAME
    assert _model_lines(caplog) == [(said[0].replace("{did}", did), said[1])]


_REUSED_HELD = (
    "ID registry: model key org-a/llama has no entry recording the model's "
    "SHA-256; reused the spdxId held in another letter case as Org-A/Llama, "
    "which records it"
)


@pytest.mark.parametrize("update", [True, False], ids=["update", "no-update"])
@pytest.mark.parametrize("exact", ["0" * 64, None], ids=["other-sha", "pin"])
def test_the_entry_proved_by_content_is_reused_though_the_key_itself_is_held(
    exact: str | None,
    update: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The lower-case key holds other content, or a pin with no hash (what
    ``-e Org-A/Llama`` adds beside an older entry): the model keeps the id
    0.25.1 gave it on every run, and the lower-case entry is left as it is,
    never replaced, with no ``content changed``."""
    entries = {_KEY: (_OTHER, exact), **_entries({"Org-A/Llama": _SHA})}
    root, registry, model = _project(tmp_path, entries)
    assert model_key_case_variants(registry, "org-a/llama") == {"Org-A/Llama": _SHA}
    caplog.set_level(logging.INFO, logger="pitloom")
    for typed in ("Org-A/Llama", "org-a/llama", "Org-A/Llama"):
        assert _declared(root, registry, typed, model, update=update) == _HELD
    assert _model_lines(caplog) == [(_REUSED_HELD, _CODE)] * 3
    assert "content changed" not in caplog.text
    assert entries_of(IdRegistry.load(root / "r.json")) == entries


def test_two_scripts_of_two_models_under_one_name_alternate_with_stable_ids(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """One script's model is the mixed-case entry's content, the other's
    the lower-case entry's: each keeps its id run after run, no entry
    replaced, no id minted."""
    entries = {_KEY: (_OTHER, None), **_entries({"Org-A/Llama": _SHA})}
    root, registry, model = _project(tmp_path, entries)
    other = model.with_name("other.bin")
    other.write_bytes(b"other weights")
    assert _declared(root, registry, "org-a/llama", other) not in (_HELD, _OTHER)
    held = entries_of(registry)  # the pin's content changed: recorded, once
    caplog.set_level(logging.INFO, logger="pitloom")
    caplog.clear()
    ids = [
        _declared(root, registry, "Org-A/Llama", path)
        for path in (model, other, model, other)
    ]
    assert ids == [_HELD, held[_KEY][0], _HELD, held[_KEY][0]]
    assert entries_of(IdRegistry.load(root / "r.json")) == held
    assert "content changed" not in caplog.text


@pytest.mark.parametrize("update", [True, False], ids=["update", "no-update"])
def test_a_miss_of_a_held_key_is_that_entrys_not_a_key_in_another_case(
    update: bool, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """No entry records the content: said as changed content of the model's
    own key, as 0.25.1 said (by the registration, in a run that records
    it), never as a key not found."""
    entries = {_KEY: (_OTHER, "0" * 64), **_entries({"Org-A/Llama": "1" * 64})}
    root, registry, model = _project(tmp_path, entries)
    caplog.set_level(logging.INFO, logger="pitloom")
    spdx_id = _declared(root, registry, "Org-A/Llama", model, update=update)
    assert spdx_id not in (_HELD, _OTHER)
    changed = (
        "ID registry: model Org-A/Llama: its SHA-256 no longer matches the "
        "entry; minting a new spdxId",
        "registry-hash-conflict",
    )
    assert _model_lines(caplog) == ([] if update else [changed])
    assert ("content changed for org-a/llama" in caplog.text) == update


def test_a_lookup_reuses_it_only_for_a_models_name_and_content(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Only a key the caller says is the model's name key, with a SHA-256:
    a key built any other way (a path as read) is no Hub name."""
    entries: Entries = {
        (AI_PACKAGE_TYPE, "Org-A/Llama"): (_HELD, _SHA),
        (DATASET_PACKAGE_TYPE, "Org-A/Llama"): (_OTHER, _SHA),
    }
    registry = make_registry(entries, project_root=tmp_path)
    caplog.set_level(logging.INFO, logger="pitloom")
    key = LookupKey("org-a/llama")
    missed: list[str] = []

    def miss() -> None:
        missed.append("miss")

    session = IdRegistrySession(registry)
    for type_name, sha256, name in (
        (AI_PACKAGE_TYPE, _SHA, None),  # not said to be a model's name key
        (AI_PACKAGE_TYPE, None, "Org-A/Llama"),  # no content
        (AI_PACKAGE_TYPE, "0" * 64, "Org-A/Llama"),  # other content
        (DATASET_PACKAGE_TYPE, _SHA, None),
    ):
        found = session.lookup_key(
            "m", type_name, key, sha256=sha256, model_name=name, on_miss=miss
        )
        assert found is None
    assert len(missed) == 4 and not _model_lines(caplog)

    found = session.lookup_key(
        "m", AI_PACKAGE_TYPE, key, sha256=_SHA.upper(), model_name="x", on_miss=miss
    )
    assert found == _HELD and len(missed) == 4
    # Harvested under the key that holds it: a saving run adds no entry.
    assert session.recorded_keys() == {_HELD: (AI_PACKAGE_TYPE, "Org-A/Llama")}
    assert _model_lines(caplog) == [(_REUSED, _CODE)]
    session.info_layout_alias_hits()  # no layout alias was used
    assert [r.getMessage() for r in caplog.records] == [_REUSED]
    # A second claimant in the document mints: no miss, not said again.
    again = session.lookup_key(
        "n", AI_PACKAGE_TYPE, key, sha256=_SHA, model_name="x", on_miss=miss
    )
    assert again is None and len(missed) == 4
    assert len(_model_lines(caplog)) == 1


def test_an_unreadable_root_proves_no_variant(monkeypatch: pytest.MonkeyPatch) -> None:
    """Where the root cannot be read, the held key could be a file's."""
    registry = make_registry(_entries({"Org-A/Llama": _SHA, "ORG-A/llama": None}))
    assert model_key_case_variants(registry, "org-a/llama") == {
        "ORG-A/llama": None,
        "Org-A/Llama": _SHA,
    }

    def gone() -> Path:
        raise FileNotFoundError("cwd deleted")

    monkeypatch.setattr(registry, "root_dir", gone)
    assert not model_key_case_variants(registry, "org-a/llama")
    found = IdRegistrySession(registry).lookup_key(
        "m", AI_PACKAGE_TYPE, LookupKey("org-a/llama"), sha256=_SHA, model_name="x"
    )
    assert found is None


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
            "registry-hash-missing",
            f"{_NOT_FOUND}held in another letter case as ORG-A/llama, "
            "Org-A/Llama, with a SHA-256, but no content was hashed; minting a "
            "new spdxId",
        ),
    ],
    ids=["as-held", "lower"],
)
def test_a_pathless_lookup_says_the_hashed_entry_cannot_be_vouched_for(
    typed: str,
    code: str,
    said: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No content, no proof, and no rename would make it a hit: said as
    the missing hash, naming the held key."""
    entries = _entries({"Org-A/Llama": _SHA, "ORG-A/llama": "0" * 64})
    root, registry, _ = _project(tmp_path, entries)
    caplog.set_level(logging.WARNING, logger="pitloom")
    assert _declared(root, registry, typed, None) not in (_HELD, _OTHER)
    assert _model_lines(caplog) == [(said, code)]
    assert entries_of(registry) == entries


def test_a_hashed_lookup_of_the_name_as_held_says_content_changed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The entry under the name as given records another SHA-256, and the
    model's content was hashed: never said as content that was not."""
    entries = _entries({"Org-A/Llama": "0" * 64})
    root, registry, model = _project(tmp_path, entries)
    caplog.set_level(logging.WARNING, logger="pitloom")
    assert _declared(root, registry, "Org-A/Llama", model, update=False) != _HELD
    assert _model_lines(caplog) == [_changed("Org-A/Llama")]
