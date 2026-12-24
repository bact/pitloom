# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An element of a merged document is in one run record's scope at most:
one that records which differ reach leaves the scope of each, and the
entry of its hashes is written on it, with one
``fragment-conflict/run-record`` line per merge.

See also: tests/assemble/test_run_record_invariant.py (the same over
combinations) and tests/assemble/test_run_record_write_out.py (the entry).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.logging_config import CODE_ATTR
from tests._author_routes import CREATED, isolate
from tests.assemble.test_run_record_remerge import (
    _merge,
    _other,
    _reached,
    _records,
    _runs,
    _vu_entry,
)

pytestmark = pytest.mark.platform  # wheels and fragments on disk

#: The ``safe`` and ``all`` runs of one wheel (one document id).
runs = _runs

_Graph = list[Any]
_CODE = "fragment-conflict/run-record"
_KINDS = ("software_File", "ai_AIPackage")


def _hashed(graph: _Graph) -> dict[str, str]:
    """Each hashed file and model: its id to the entry's text of its
    hashes."""
    return {
        e["spdxId"]: ", ".join(
            sorted(f"{h['algorithm']}:{h['hashValue']}" for h in e["verifiedUsing"])
        )
        for e in graph
        if e.get("type") in _KINDS and e.get("verifiedUsing")
    }


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    found = [r for r in caplog.records if getattr(r, CODE_ATTR, None) == _CODE]
    assert all(r.levelno == logging.INFO for r in found)
    return [r.getMessage() for r in found]


def _edit_record(graph: _Graph, edit: Callable[[dict[str, Any]], object]) -> _Graph:
    """*graph* with the statement of its run record changed by *edit*."""
    out: _Graph = json.loads(json.dumps(graph))
    for element in out:
        if '"kind":"run"' in element.get("statement", ""):
            statement = json.loads(element["statement"])
            edit(statement)
            element["statement"] = json.dumps(
                statement, sort_keys=True, separators=(",", ":")
            )
    return out


def test_two_runs_that_differ_reach_no_element_both_wrote(
    runs: dict[str, _Graph], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """In either order of the fragments the SBOM says the same (the model's
    id apart: the two runs name it differently, and the first is kept)."""
    caplog.set_level(logging.INFO)
    says = []
    for name, order in (("ab", ("safe", "all")), ("ba", ("all", "safe"))):
        caplog.clear()
        merged = _merge(tmp_path / name, a=runs[order[0]], b=runs[order[1]])
        hashed = _hashed(merged)
        both = [e["spdxId"] for e in merged if e.get("type") in _KINDS]
        assert len(both) > len(hashed) > 1
        assert not set(hashed) & _reached(merged)
        entries = {i: _vu_entry(merged, i) for i in hashed}
        assert {i: e and e["value"] for i, e in entries.items()} == hashed
        assert _lines(caplog) == [
            f"Merge: ELEMENT={min(both)}: one of {len(both)} element(s) in the "
            "scopes of run records that differ; now in no scope, any hash given "
            "an entry of its own"
        ]
        says.append(
            (
                {i: e for i, e in entries.items() if "#File-" in i},
                sorted(json.dumps(r, sort_keys=True) for r in _records(merged)),
            )
        )
    assert says[0] == says[1]


@pytest.mark.parametrize(
    "edit",
    [
        lambda s: s["setting"].update(provenance_detail="full"),
        lambda s: s["default"]["verified_using"].update(
            applies_to=["file", "model", "package"]
        ),
        lambda s: s.update(asked={"target": "https://example.org/demo"}),
        lambda s: s["scope"].update(element=["https://example.org/doc#File-9"]),
    ],
    ids=["setting", "default", "asked", "scope"],
)
def test_only_the_scope_may_differ_between_records_that_share_an_element(
    edit: Callable[[dict[str, Any]], object],
    request: pytest.FixtureRequest,
    runs: dict[str, _Graph],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    other = _edit_record(runs["safe"], edit)
    assert other != runs["safe"]
    merged = _merge(tmp_path / "m", a=runs["safe"], b=other)
    apart = request.node.callspec.id != "scope"
    assert bool(_lines(caplog)) == apart
    for spdx_id in _hashed(merged):
        assert (spdx_id in _reached(merged)) != apart
        assert (_vu_entry(merged, spdx_id) is not None) == apart


def test_an_element_only_one_of_two_runs_wrote_stays_in_its_scope(
    runs: dict[str, _Graph], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    files = [e for e in runs["all"] if e.get("type") == "software_File"]
    alone, *_ = sorted(e["spdxId"] for e in files if e.get("verifiedUsing"))
    less = [
        e
        for e in runs["all"]
        if alone not in (e.get("spdxId"), e.get("subject"), e.get("from"))
        and alone not in e.get("to", ())
    ]
    merged = _merge(tmp_path / "m", a=runs["safe"], b=less)
    assert alone in _reached(merged) and _vu_entry(merged, alone) is None
    shared = {e["spdxId"] for e in merged if e.get("type") in _KINDS} - {alone}
    assert shared and not shared & _reached(merged)
    (line,) = _lines(caplog)
    assert f"ELEMENT={min(shared)}: one of {len(shared)} element(s)" in line


@pytest.mark.parametrize("folded", [False, True], ids=["kept", "folded"])
def test_two_records_of_one_fragment_that_overlap(
    folded: bool,
    runs: dict[str, _Graph],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Also when the fragment's elements fold into those of an earlier one:
    the folded ones are not counted, nor written of."""
    caplog.set_level(logging.INFO)
    (record,) = [e for e in runs["safe"] if '"kind":"run"' in str(e.get("statement"))]
    second = _edit_record(
        [{**record, "spdxId": record["spdxId"] + "-b"}],
        lambda s: s["setting"].update(provenance_detail="full"),
    )
    parts = {"b": [*runs["safe"], *second]}
    if folded:
        parts["a"] = runs["all"]
    merged = _merge(tmp_path / "m", **parts)
    assert len(_records(merged)) == 3 + folded  # with the merge's own
    assert not set(_hashed(merged)) & _reached(merged)
    (line,) = _lines(caplog)
    kinds = [e for e in merged if e.get("type") in _KINDS]
    assert f"one of {len(kinds)} element(s)" in line


def test_a_touched_element_of_two_records_is_written_of_once(
    runs: dict[str, _Graph], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Another tool's SHA-1 took it out of every scope already: the entry
    names the hashes measured, and the line does not count it."""
    caplog.set_level(logging.INFO)
    target = min(i for i in _hashed(runs["safe"]) if "#File-" in i)
    merged = _merge(tmp_path / "m", a=runs["safe"], b=runs["all"], c=_other(target))
    entries = [
        json.loads(e["statement"])["field"]["verified_using"]["value"]
        for e in merged
        if e.get("subject") == target and "verified_using" in e["statement"]
    ]
    assert entries == [_hashed(runs["safe"])[target]]
    rest = [
        e for e in merged if e.get("type") in _KINDS and "othertool" not in e["spdxId"]
    ]
    (line,) = _lines(caplog)
    assert f"one of {len(rest) - 1} element(s)" in line


def test_a_merge_with_one_of_its_fragments_restates_nothing(
    runs: dict[str, _Graph], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The entry stands apart from what each run wrote, so that folds again:
    no Annotation twice, no part of a comment line on a line of its own."""
    merged = _merge(tmp_path / "m", a=runs["safe"], b=runs["all"])
    caplog.clear()
    again = _merge(tmp_path / "again", m=merged, s=runs["safe"])
    for spdx_id in _hashed(merged):
        about = [
            sorted(
                e["statement"]
                for e in graph
                if e.get("subject") == spdx_id and "unification" not in e["statement"]
            )
            for graph in (merged, again)
        ]
        assert about[0] and about[0] == about[1]
        comments = [
            next(e for e in graph if e.get("spdxId") == spdx_id).get("comment")
            for graph in (merged, again)
        ]
        assert comments[0] and comments[0] == comments[1]
    assert "run record" not in caplog.text


@pytest.mark.parametrize("order", ["none-run-sha1", "run-none-sha1", "sha1-none-run"])
def test_a_hash_a_run_measured_is_named_whatever_the_order(
    order: str, runs: dict[str, _Graph], tmp_path: Path
) -> None:
    """A fragment with no record carries the same file, another adds a
    SHA-1: the hashes the run measured get their entry in every order."""
    target = min(i for i in _hashed(runs["safe"]) if "#File-" in i)
    parts = {
        "none": [e for e in runs["safe"] if '"kind":"run"' not in str(e)],
        "run": runs["safe"],
        "sha1": _other(target),
    }
    assert len(parts["none"]) == len(parts["run"]) - 1
    folded = {f"f{n}": parts[name] for n, name in enumerate(order.split("-"), start=1)}
    merged = _merge(tmp_path / "m", **folded)
    assert target not in _reached(merged)
    entry = _vu_entry(merged, target)
    assert entry is not None
    assert entry["value"] == _hashed(runs["safe"])[target]


@pytest.mark.parametrize("detail", ["minimal", "full"])
def test_a_project_and_its_fragment(
    detail: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The project's own record is one of the two: a fragment written by the
    same project with the same settings keeps its files in scope."""
    isolate(tmp_path, monkeypatch)
    project = tmp_path / "demo"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_bytes(b"x = 1\n")
    base = (
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1.0"\n'
        "[tool.pitloom.provenance]\ndetail = "
    )
    pyproject = project / "pyproject.toml"
    pyproject.write_text(f'{base}"{detail}"\n', encoding="utf-8")
    fragment = generate_project_sbom(project, creation_metadata=CREATED, offline=True)
    graph = json.loads(fragment.replace("spdxdocs/demo-", "spdxdocs/other-"))
    (project / "part.json").write_text(json.dumps(graph), encoding="utf-8")
    pyproject.write_text(
        f'{base}"minimal"\n[tool.pitloom.fragment]\nfiles = ["part.json"]\n',
        encoding="utf-8",
    )
    caplog.set_level(logging.INFO)
    sbom = generate_project_sbom(project, creation_metadata=CREATED, offline=True)
    merged = json.loads(sbom)["@graph"]
    (spdx_id,) = _hashed(merged)
    apart = detail == "full"
    assert (spdx_id in _reached(merged)) != apart
    assert (_vu_entry(merged, spdx_id) is not None) == apart
    assert len(_lines(caplog)) == apart
