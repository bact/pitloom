# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each hash a loom run writes has its ``verified_using`` entry, on every
element that has a hash: its fragment has no run record, whose default would
say it. The entry names the hashes, so a merge that adds another tool's does
not pass it off as measured.

See also: tests/core/test_loom_content_entries.py (the entry strings),
tests/assemble/test_run_record_write_out.py (the entry a merge writes).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom import loom
from pitloom.assemble import generate_wheel_sbom
from tests.assemble.test_run_record_remerge import (
    _merge,
    _other,
    _reached,
    _vu_entry,
    _wheel,
)
from tests.provenance_helpers import statement_entries

pytestmark = pytest.mark.platform  # paths

_OID = "c" * 64
_POINTER = (
    f"version https://git-lfs.github.com/spec/v1\noid sha256:{_OID}\nsize 9\n"
).encode()


def _entries(graph: list[Any], kind: str) -> dict[str, tuple[Any, dict[str, Any]]]:
    """The one ``verified_using`` entry of each element of *kind* that has
    one, beside the element, by its name."""
    found = {}
    for element in graph:
        if element["type"] != kind:
            continue
        stated = [
            statement_entries(json.loads(note["statement"]))
            for note in graph
            if note["type"] == "Annotation" and note["subject"] == element["spdxId"]
        ]
        held = [e["verified_using"] for e in stated if "verified_using" in e]
        assert len(held) <= 1
        for entry in held:
            found[element["name"]] = (element, entry)
    return found


@pytest.fixture(name="graph")
def _graph(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """A run in ``proj/work`` that changes directory before it ends: files
    inside and outside it, two of them Git LFS pointers."""
    work = tmp_path / "proj" / "work"
    (work / "data").mkdir(parents=True)
    (work / "tools").mkdir()
    (work / "tools" / "train.py").write_bytes(b"pass\n")
    (work / "data" / "in.csv").write_bytes(b"a,b\n")
    (work.parent / "out.csv").write_bytes(b"c,d\n")
    (work / "m.bin").write_bytes(b"weights")
    for name in ("p.csv", "p.bin"):
        (work / name).write_bytes(_POINTER)
    monkeypatch.chdir(work)
    monkeypatch.setattr(
        "pitloom._loom_active_run._get_caller_script_path",
        lambda: str(work / "tools" / "train.py"),
    )
    with loom.run(tmp_path / "o.json"):
        loom.add_dataset("data/in.csv")
        loom.add_dataset(str(work.parent / "out.csv"))
        loom.add_dataset("p.csv")
        loom.set_model("pointed", path="p.bin")
        loom.set_model("read", path=str(work / "m.bin"))
        monkeypatch.chdir(tmp_path)
    graph: list[Any] = json.loads((tmp_path / "o.json").read_text("utf-8"))["@graph"]
    return graph


def _named(element: dict[str, Any]) -> str:
    return ", ".join(
        sorted(f"{h['algorithm']}:{h['hashValue']}" for h in element["verifiedUsing"])
    )


def test_every_element_with_a_hash_names_its_file_and_its_hashes(
    graph: list[Any], tmp_path: Path
) -> None:
    """The source is the path from the directory of the call, or the bare
    name, never a machine path; a pointer is never said to be measured (its
    file has a comment in the hash, and no entry)."""
    files = _entries(graph, "software_File")
    models = _entries(graph, "ai_AIPackage")
    found = {
        **{f"file {entry['source']}": (e, entry) for e, entry in files.values()},
        **{f"model {entry['source']}": (e, entry) for e, entry in models.values()},
    }
    measured = {
        "file tools/train.py",
        "file data/in.csv",
        "file out.csv",
        "model m.bin",
    }
    pointers = {"model p.bin"}
    assert set(found) == measured | pointers
    for key, (element, entry) in found.items():
        if key in pointers:
            assert (entry["basis"], entry["technique"]) == ("declared", "pointer-oid")
            assert _named(element) == f"sha256:{_OID}"
        else:
            assert (entry["basis"], entry["technique"]) == ("measured", "content-hash")
            assert entry["value"] == _named(element)
        assert tmp_path.name not in json.dumps(entry)


def test_a_hash_another_tool_adds_is_not_said_to_be_measured(
    graph: list[Any], tmp_path: Path
) -> None:
    """Merged with another tool's SHA-1 of one of the files."""
    target = _entries(graph, "software_File")["data/in.csv"][0]["spdxId"]
    merged = _merge(tmp_path / "m", a=graph, b=_other(target))
    (element,) = [e for e in merged if e.get("spdxId") == target]
    entry = _vu_entry(merged, target)
    assert entry is not None
    assert {h["algorithm"] for h in element["verifiedUsing"]} >= {"sha1", "sha256"}
    assert "sha256:" in entry["value"]
    assert "sha1" not in entry["value"]


@pytest.fixture(name="wheel")
def _wheel_graph(tmp_path: Path) -> list[Any]:
    """The SBOM of a wheel, whose run record's default stands for the hashes
    of its files."""
    out = tmp_path / "wheel.json"
    wheel = _wheel(tmp_path / "demo-1.0-py3-none-any.whl")
    generate_wheel_sbom(wheel, output_path=out)
    graph: list[Any] = json.loads(out.read_text("utf-8"))["@graph"]
    return graph


def _loom_of(folder: Path, content: bytes, target: dict[str, Any]) -> list[Any]:
    """A run whose dataset file of *content* has the id and the name of
    *target*, as a shared registry gives it."""
    folder.mkdir()
    (folder / "x.dat").write_bytes(content)
    with loom.run(folder / "o.json"):
        loom.add_dataset(str(folder / "x.dat"))
    graph: list[Any] = json.loads((folder / "o.json").read_text("utf-8"))["@graph"]
    (file,) = [
        e for e in graph if e["type"] == "software_File" and e["name"].endswith("x.dat")
    ]
    file["name"] = target["name"]
    text = json.dumps(graph).replace(file["spdxId"], target["spdxId"])
    renamed: list[Any] = json.loads(text)
    return renamed


def _package_file(wheel: list[Any]) -> dict[str, Any]:
    (file,) = [e for e in wheel if e.get("name") == "demo/__init__.py"]
    found: dict[str, Any] = file
    return found


def test_a_pointer_of_a_run_never_hides_the_measured_hashes(
    wheel: list[Any], tmp_path: Path
) -> None:
    """The run saw the pointer, the wheel holds the pulled file: the entry
    left names what was measured."""
    file = _package_file(wheel)
    (oid,) = [h["hashValue"] for h in file["verifiedUsing"] if "256" in h["algorithm"]]
    pointer = _POINTER.replace(_OID.encode(), oid.encode())
    assert pointer != _POINTER
    pointed = _loom_of(tmp_path / "run", pointer, file)
    merged = _merge(tmp_path / "m", a=wheel, b=pointed)
    (element,) = [e for e in merged if e.get("name") == file["name"]]
    entry = _vu_entry(merged, file["spdxId"])
    assert len(element["verifiedUsing"]) > len(file["verifiedUsing"])
    assert file["spdxId"] not in _reached(merged)
    assert entry is not None
    assert (entry["technique"], entry["basis"]) == ("content-hash", "measured")
    assert entry["value"] == _named(file)


def test_a_merge_of_runs_takes_no_file_out_of_a_scope(
    wheel: list[Any], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Two runs merged, then merged with the wheel: as in one merge. Their
    entries are not taken for one an earlier merge wrote out, and stay."""
    file = _package_file(wheel)
    content = b'"""d"""\n'
    runs = {
        name: _loom_of(tmp_path / name, content, file) for name in ("run-a", "run-b")
    }
    first = _merge(tmp_path / "first", a=runs["run-a"], b=runs["run-b"])
    caplog.clear()
    for step, sides in enumerate([(first, wheel), (wheel, first)]):
        merged = _merge(tmp_path / f"m{step}", a=sides[0], b=sides[1])
        assert file["spdxId"] in _reached(merged)
        entry = _vu_entry(merged, file["spdxId"])
        assert entry is not None
        assert (entry["tool"], entry["value"]) == ("pitloom.loom", _named(file))
    assert "fragment-conflict/run-record" not in caplog.text
    assert "taken out of a scope" not in caplog.text


def _in_form(graph: list[Any], form: str) -> list[Any]:
    """*graph* with its claims in Annotations only, or in comments only."""
    kept = []
    for element in json.loads(json.dumps(graph)):
        if form == "annotation" and "Metadata provenance" in element.get("comment", ""):
            del element["comment"]
        if form == "comment" and '"kind":"fields"' in element.get("statement", ""):
            continue
        kept.append(element)
    return kept


@pytest.mark.parametrize("form", ["annotation", "comment", "both"])
@pytest.mark.parametrize("host", ["a.example", "z.example"])
def test_a_file_of_two_differing_runs_stays_out_of_their_scopes(
    wheel: list[Any], tmp_path: Path, form: str, host: str
) -> None:
    """A loom entry beside it, of a lower or a higher id, never hides that a
    merge took the file out of a scope, nor keeps the merge from saying so."""
    file = _package_file(wheel)
    out = tmp_path / "trusted.json"
    path = tmp_path / "demo-1.0-py3-none-any.whl"
    generate_wheel_sbom(path, output_path=out, trust_model_files=True)
    trusted: list[Any] = json.loads(out.read_text("utf-8"))["@graph"]
    run = _loom_of(tmp_path / "run", b'"""d"""\n', file)
    for element in run:
        if element["type"] == "Annotation":
            element["spdxId"] = element["spdxId"].replace("spdx.org", host)
    sides = [_in_form(graph, form) for graph in (wheel, trusted, run)]
    two = _merge(tmp_path / "two", a=sides[0], b=sides[1])
    merges = {
        "steps": _merge(tmp_path / "steps", a=two, b=sides[2]),
        "once": _merge(tmp_path / "once", a=sides[0], b=sides[1], c=sides[2]),
    }
    for name, merged in merges.items():
        assert file["spdxId"] not in _reached(merged)
        for number, side in enumerate(sides[:2]):
            again = _merge(tmp_path / f"{name}{number}", a=merged, b=side)
            assert file["spdxId"] not in _reached(again), (name, number)
            assert len(_reached(again)) > 0
