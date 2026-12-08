# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry reader of the content-facts sweep
(``scripts/content_sweep/_cs_entries.py``): every provenance entry of
every element, by form, and what moved between two trees.

See also: ``test_content_sweep_claims.py`` (the content facts in the
claim form).
"""

import importlib
import json
import runpy
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform

MODEL = "https://x/d#M-1"
DATA = "https://x/d#D-1"
READ = {"method": "read", "source": "m.h5"}
_COMPACT: dict[str, Any] = {"sort_keys": True, "separators": (",", ":")}
COMMENT = (
    "A note.\n"
    "Metadata provenance: name: Source: m.h5 | Field: a; b; "
    "properties.backend: Source: m.h5\n"
    "Metadata provenance/2: name: Source: m.h5 | Kind: artifact-content"
)


@pytest.fixture(name="entries")
def entries_fixture(content_sweep: dict[str, ModuleType]) -> ModuleType:
    """The module, loaded as its siblings are (their folder on the path)."""
    assert "_cs_facts" in content_sweep
    return importlib.import_module("_cs_entries")


def _note(subject: Any, statement: Any) -> dict[str, Any]:
    return {"type": "Annotation", "subject": subject, "statement": statement}


def _sbom(**maps: Any) -> dict[str, Any]:
    """A model with a comment and a fields statement of *maps*, a dataset
    with one entry, and statements that are not fields statements."""
    fields = {"kind": "fields", **maps}
    return {
        "@graph": [
            {"type": "ai_AIPackage", "spdxId": MODEL, "comment": COMMENT},
            {"type": "dataset_DatasetPackage", "spdxId": DATA, "comment": 3},
            {"type": "software_File", "spdxId": 7},
            "not an object",
            _note(MODEL, json.dumps(fields)),
            _note(DATA, json.dumps({"kind": "fields", "fields": {"size": READ}})),
            _note(MODEL, json.dumps({"kind": "run", "fields": {"x": READ}})),
            _note(MODEL, json.dumps({"kind": "fields", "fields": ["no map"]})),
            _note(MODEL, "{not json"),
            _note(MODEL, json.dumps(["a list"])),
            _note(MODEL, None),
        ]
    }


def _save(out: Path, side: str, run: str, sbom: Any) -> None:
    folder = out / side / run / "both-full"
    folder.mkdir(parents=True)
    (folder / "sbom.json").write_bytes(json.dumps(sbom).encode("utf-8"))


def test_every_entry_is_read_by_form(entries: ModuleType) -> None:
    sbom = _sbom(fields={"name": READ, "format_version": READ})
    found = entries.entries_of("r", sbom)
    assert [(e.type, e.form, e.key) for e in found] == [
        ("dataset_DatasetPackage", "fields", "size"),
        ("ai_AIPackage", "comment", "name"),
        ("ai_AIPackage", "comment", "properties.backend"),
        ("ai_AIPackage", "comment/2", "name"),
        ("ai_AIPackage", "fields", "format_version"),
        ("ai_AIPackage", "fields", "name"),
    ]
    assert {e.run for e in found} == {"r"}
    texts = {(e.form, e.key): e.text for e in found if e.element == MODEL}
    assert texts[("comment", "name")] == "Source: m.h5 | Field: a; b"
    assert texts[("comment/2", "name")] == "Source: m.h5 | Kind: artifact-content"
    assert texts[("fields", "name")] == '{"method":"read","source":"m.h5"}'
    version_2 = entries.entries_of("r", _sbom(field={"a": READ}, legacy={"a": READ}))
    forms = [(e.form, e.key) for e in version_2 if e.form in ("field", "legacy")]
    assert forms == [("field", "a"), ("legacy", "a")]


@pytest.mark.parametrize("sbom", [None, [], {}, {"@graph": {}}], ids=repr)
def test_what_is_not_a_graph_has_no_entry(entries: ModuleType, sbom: Any) -> None:
    assert entries.entries_of("r", sbom) == []


def test_an_entry_changed_lost_or_added_is_a_move(entries: ModuleType) -> None:
    base = entries.entries_of("r", _sbom(fields={"gone": READ, "kept": READ}))
    changed = {"method": "read", "source": "other"}
    head = entries.entries_of("r", _sbom(fields={"kept": changed, "new": READ}))
    assert base != head  # the input did change
    moves = entries.compare(base, head)
    assert [(m.kind, m.entry.key) for m in moves] == [
        ("entry-lost", "gone"),
        ("entry-changed", "kept"),
        ("entry-added", "new"),
    ]
    assert entries.compare(base, base) == []
    assert entries.move_line(moves[1]) == (
        'CHANGE=entry-changed RUN=r ELEMENT="https://x/d#M-1" TYPE=ai_AIPackage '
        f'FORM=fields KEY="kept" BASE={json.dumps(json.dumps(READ, **_COMPACT))} '
        f"HEAD={json.dumps(json.dumps(changed, **_COMPACT))}"
    )
    assert entries.move_line(moves[0]).endswith("HEAD=null")
    assert " BASE=null " in entries.move_line(moves[2])


def test_an_entry_that_leaves_one_form_only_is_lost(entries: ModuleType) -> None:
    base = entries.entries_of("r", _sbom(fields={"name": READ}))
    head = entries.entries_of("r", _sbom(fields={}))
    moves = entries.compare(base, head)
    assert [(m.kind, m.entry.form, m.entry.key) for m in moves] == [
        ("entry-lost", "fields", "name")
    ]


def test_main_same_trees(
    entries: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sbom = _sbom(fields={"name": READ})
    for side in ("base", "head"):
        _save(tmp_path, side, "model-a", sbom)
        _save(tmp_path, side, "model-b", {"@graph": []})  # not usable: not a run
    assert entries.main([str(tmp_path)]) == 0
    out, err = capsys.readouterr()
    assert out == ""
    assert "INFO: entries: base: RUNS=1\n" in err
    assert "INFO: entries: head: TYPE=ai_AIPackage FORM=comment COUNT=2\n" in err
    assert "INFO: entries: entry-lost: COUNT=0\n" in err


def test_main_reports_a_seeded_loss_and_change(
    entries: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _save(tmp_path, "base", "model-a", _sbom(fields={"name": READ, "x": READ}))
    _save(tmp_path, "head", "model-a", _sbom(fields={"name": {"method": "other"}}))
    assert entries.main([str(tmp_path)]) == 1
    out, err = capsys.readouterr()
    lines = out.splitlines()
    assert [line.split(" ")[0] for line in lines] == [
        "CHANGE=entry-lost",
        "CHANGE=entry-changed",
    ]
    assert "RUN=model-a/both-full" in lines[0] and 'KEY="x"' in lines[0]
    assert "INFO: entries: entry-changed: COUNT=1\n" in err
    assert entries.main([str(tmp_path), "--expect-diff"]) == 0


@pytest.mark.parametrize(
    ("sides", "message"),
    [
        ((), "ERROR: entries: base: no saved run with an SBOM\n"),
        (("base",), "ERROR: entries: head: no saved run with an SBOM\n"),
    ],
    ids=["no-base", "no-head"],
)
def test_main_fails_without_a_saved_run(
    entries: ModuleType,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    sides: tuple[str, ...],
    message: str,
) -> None:
    for side in sides:
        _save(tmp_path, side, "model-a", _sbom(fields={"name": READ}))
    assert entries.main([str(tmp_path)]) == 2
    assert capsys.readouterr().err.endswith(message)


def test_main_fails_when_the_base_has_no_entry(
    entries: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bare = {"@graph": [{"type": "ai_AIPackage", "spdxId": MODEL}]}
    for side in ("base", "head"):
        _save(tmp_path, side, "model-a", bare)
    assert entries.main([str(tmp_path)]) == 2
    assert capsys.readouterr().err.endswith(
        "ERROR: entries: base: no entry to compare\n"
    )


def test_it_runs_as_a_file(
    entries: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for side in ("base", "head"):
        _save(tmp_path, side, "model-a", _sbom(fields={"name": READ}))
    monkeypatch.setattr(sys, "argv", ["_cs_entries.py", str(tmp_path)])
    with pytest.raises(SystemExit) as stopped:
        runpy.run_path(str(entries.__file__), run_name="__main__")
    assert stopped.value.code == 0
    assert capsys.readouterr().out == ""
