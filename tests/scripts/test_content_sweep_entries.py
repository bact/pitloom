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

from pitloom.assemble.spdx3._provenance_comment import build_provenance_comment
from pitloom.core.claim import ClaimText
from tests._claim_entries import file_entry
from tests.provenance_helpers import old_comment

pytestmark = pytest.mark.platform

MODEL = "https://x/d#M-1"
DATA = "https://x/d#D-1"
READ = {"method": "read", "source": "m.h5"}
_COMPACT: dict[str, Any] = {"sort_keys": True, "separators": (",", ":")}
COMMENT = (
    "A note.\n"
    "Metadata provenance: name: Source: m.h5 | Field: a\\u003b b; "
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
    assert texts[("comment", "name")] == "Source: m.h5 | Field: a\\u003b b"
    assert texts[("comment/2", "name")] == "Source: m.h5 | Kind: artifact-content"
    assert texts[("fields", "name")] == '{"method":"read","source":"m.h5"}'
    version_2 = entries.entries_of("r", _sbom(field={"a": READ}, legacy={"a": READ}))
    forms = [(e.form, e.key) for e in version_2 if e.form in ("field", "legacy")]
    assert forms == [("field", "a"), ("legacy", "a")]


def _line(*parts: str) -> str:
    return "Metadata provenance: " + "; ".join(parts)


@pytest.mark.parametrize(
    ("comment", "expected"),
    [
        (_line("hyperparameters.a/b~c: Source: m"), [("hyperparameters.a/b~c", 0)]),
        (
            _line("properties.learning rate: Source: m", "name: Source: n"),
            [("properties.learning rate", 0), ("name", 0)],
        ),
        (
            _line("name: Source: m", "properties.a b: Source: n"),
            [("name", 0), ("properties.a b", 0)],
        ),
        (_line("name: Source: m", "name: Source: n"), [("name", 0), ("name", 1)]),
        (_line("name: Source: m", "no text"), [("name", 0), ("no text", 0)]),
    ],
    ids=["only-odd-key", "odd-key-first", "odd-key-later", "repeated", "no-text"],
)
def test_a_comment_line_is_read_as_it_is_written(
    entries: ModuleType, comment: str, expected: list[tuple[str, int]]
) -> None:
    sbom = {"@graph": [{"type": "ai_AIPackage", "spdxId": MODEL, "comment": comment}]}
    found = entries.entries_of("r", sbom)
    assert sorted((e.key, e.index) for e in found) == sorted(expected)
    assert {e.form for e in found} == {"comment"}
    texts = {(e.key, e.index): e.text for e in found}
    assert texts[expected[0]] == "Source: m"
    assert texts[expected[-1]] in ("Source: m", "Source: n", "")
    assert len(expected) == 1 or texts[expected[-1]] != "Source: m"


def test_a_change_in_the_second_of_a_repeated_key_is_seen(
    entries: ModuleType,
) -> None:
    def read(second: str) -> list[Any]:
        comment = _line("name: Source: m", f"name: Source: {second}")
        element = {"type": "ai_AIPackage", "spdxId": MODEL, "comment": comment}
        return list(entries.entries_of("r", {"@graph": [element]}))

    moves = entries.compare(read("n"), read("other"))
    assert [(m.kind, m.entry.key, m.entry.index) for m in moves] == [
        ("entry-changed", "name", 1)
    ]
    assert " INDEX=1 " in entries.move_line(moves[0])


def test_the_reader_agrees_with_the_writer_of_the_comment(
    entries: ModuleType,
) -> None:
    provenance = {
        "name": file_entry("m.h5", "a; b"),
        "hyperparameters.learning rate": file_entry("m.h5"),
        "properties.a/b~c: d; e": file_entry("m.h5", note="x: y"),
        "version": ClaimText("Source: m.h5 | Kind: artifact-content"),
    }
    found = entries.comment_line_entries(build_provenance_comment(provenance))
    assert [(form, key) for form, key, _ in found] == [
        ("comment/2", "name"),
        ("comment/2", "hyperparameters.learning rate"),
        ("comment/2", "properties.a/b~c\\u003a d\\u003b e"),
        ("comment/2", "version"),
    ]
    said = " | Asserter: originator | Basis: declared"
    assert [text for _, _, text in found] == [
        f"Source: m.h5 | Kind: package-file | Location: a\\u003b b{said}",
        f"Source: m.h5 | Kind: package-file{said}",
        f"Source: m.h5 | Kind: package-file{said} | Note: x: y",
        "Source: m.h5 | Kind: artifact-content",
    ]


@pytest.mark.parametrize(
    "boundary", ["\x0b", "\x0c", "\x1c", "\x85", "\u2028", "\u2029"], ids=ascii
)
def test_only_a_line_feed_ends_a_comment_line(
    entries: ModuleType, boundary: str
) -> None:
    """A line boundary of ``str.splitlines`` other than a line feed may be
    in an entry's text (the older writer escaped CR and LF only): the entry is
    whole and the entries after it are kept."""
    provenance = {"name": f"Source: a{boundary}b", "version": "Source: m"}
    comment = old_comment(provenance)
    assert boundary in comment
    assert entries.comment_line_entries("A note.\n" + comment) == [
        ("comment", "name", f"Source: a{boundary}b"),
        ("comment", "version", "Source: m"),
    ]


def _two_statements(first: Any, second: Any, subject: str = MODEL) -> dict[str, Any]:
    element = {"type": "ai_AIPackage", "spdxId": MODEL}
    notes = [
        _note(subject, json.dumps({"kind": "fields", "fields": {"name": entry}}))
        for entry in (first, second)
    ]
    return {"@graph": [element, *notes]}


def test_a_key_of_two_annotations_of_one_element_is_two_entries(
    entries: ModuleType,
) -> None:
    other = {"method": "read", "source": "other"}
    base = entries.entries_of("r", _two_statements(READ, READ))
    assert [(e.key, e.index) for e in base] == [("name", 0), ("name", 1)]
    head = entries.entries_of("r", _two_statements(other, READ))
    moves = entries.compare(base, head)
    assert [(m.kind, m.entry.index) for m in moves] == [("entry-changed", 0)]


def test_an_annotation_of_no_element_keeps_its_entries(entries: ModuleType) -> None:
    orphan = "https://x/d#gone"
    base = entries.entries_of("r", _two_statements(READ, READ, subject=orphan))
    assert [(e.element, e.type, e.index) for e in base] == [
        (orphan, "-", 0),
        (orphan, "-", 1),
    ]
    head = entries.entries_of("r", {"@graph": [{"type": "x", "spdxId": MODEL}]})
    moves = entries.compare(base, head)
    assert [(m.kind, m.entry.element) for m in moves] == [("entry-lost", orphan)] * 2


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
        'FORM=fields KEY="kept" INDEX=0 '
        f"BASE={json.dumps(json.dumps(READ, **_COMPACT))} "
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
