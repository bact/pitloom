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
from tests.assemble.test_run_record_remerge import _merge, _other, _vu_entry
from tests.provenance_helpers import statement_entries

pytestmark = pytest.mark.platform  # paths

_OID = "c" * 64
_POINTER = (
    f"version https://git-lfs.github.com/spec/v1\noid sha256:{_OID}\nsize 9\n"
).encode()


def _entries(graph: list[Any], kind: str) -> dict[str, tuple[Any, dict[str, Any]]]:
    """The one ``verified_using`` entry of each element of *kind*, beside the
    element, by its name."""
    found = {}
    for element in graph:
        if element["type"] != kind:
            continue
        stated = [
            statement_entries(json.loads(note["statement"]))
            for note in graph
            if note["type"] == "Annotation" and note["subject"] == element["spdxId"]
        ]
        (entry,) = [e["verified_using"] for e in stated if "verified_using" in e]
        found[element["name"]] = (element, entry)
    return found


@pytest.fixture(name="graph")
def _graph(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """A run in ``proj/work`` that changes directory before it ends: files
    inside and outside it, two of them Git LFS pointers."""
    work = tmp_path / "proj" / "work"
    (work / "data").mkdir(parents=True)
    (work / "train.py").write_bytes(b"pass\n")
    (work / "data" / "in.csv").write_bytes(b"a,b\n")
    (work.parent / "out.csv").write_bytes(b"c,d\n")
    (work / "m.bin").write_bytes(b"weights")
    for name in ("p.csv", "p.bin"):
        (work / name).write_bytes(_POINTER)
    monkeypatch.chdir(work)
    monkeypatch.setattr(
        "pitloom._loom_active_run._get_caller_script_path",
        lambda: str(work / "train.py"),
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
    name, never a machine path; a pointer is never said to be measured."""
    files = _entries(graph, "software_File")
    models = _entries(graph, "ai_AIPackage")
    found = {
        **{f"file {entry['source']}": (e, entry) for e, entry in files.values()},
        **{f"model {entry['source']}": (e, entry) for e, entry in models.values()},
    }
    measured = {"file train.py", "file data/in.csv", "file out.csv", "model m.bin"}
    pointers = {"file p.csv", "model p.bin"}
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
