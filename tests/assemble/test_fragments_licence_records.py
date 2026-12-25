# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Pitloom's conflict records of a licence, through a merge: no reason for
having no conclusion beside one, and each ``ref`` an element of the merged
document. A record of another author stays as written.

See also: test_licence_record_written.py (a conclusion of Pitloom's
replaced) and test_fragments_concluded.py (the relationships).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import parse_conflict_statement
from tests._license_graph import fragment_graph
from tests._root_licence import graph_of_sbom, main_package, said
from tests.assemble._licence_conflict_records import licence_records
from tests.assemble.test_fragments_concluded import (
    _NS,
    _concluding,
    _merge,
    _package,
)

pytestmark = pytest.mark.platform

_GPL = 'license = {text = "GPL-2.0-only"}'
_Graph = list[dict[str, Any]]


def _built(
    folder: Path, name: str = "demo", more: str = "", licence: str = _GPL
) -> Path:
    """Pitloom's SBOM of a project that states *licence* and holds an MIT
    file, its settings *more*."""
    root = folder / name
    root.mkdir(parents=True)
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "{name}"\nversion = "1"\n{licence}\n{more}',
        encoding="utf-8",
    )
    (root / "LICENSE").write_bytes(b"MIT\n")
    for fragment in folder.glob("*.spdx3.json"):
        (root / fragment.name).write_bytes(fragment.read_bytes())
    out = folder / f"{name}-out.json"
    generate_project_sbom(root, output_path=out, offline=True)
    return out


def _record(graph: _Graph, package: str) -> dict[str, Any]:
    ((_, record),) = licence_records(graph, package)
    return record


def _by_loom_merge(tmp_path: Path, *licences: str) -> tuple[_Graph, str]:
    sbom = _built(tmp_path)
    package = _package(sbom)
    return _merge(tmp_path, [sbom, _concluding(tmp_path, package, *licences)]), package


def _by_the_project(tmp_path: Path, *licences: str) -> tuple[_Graph, str]:
    package = _package(_built(tmp_path / "first"))
    _concluding(tmp_path, package, *licences)
    files = '[tool.pitloom.fragment]\nfiles = ["f.spdx3.json"]\n'
    sbom = _built(tmp_path, more=files)
    return graph_of_sbom(sbom.read_text(encoding="utf-8")), package


@pytest.mark.parametrize("merge", [_by_loom_merge, _by_the_project])
@pytest.mark.parametrize("licences", [("MIT",), ("ISC", "MIT")], ids=["one", "two"])
def test_a_licence_a_fragment_concludes_leaves_no_reason_for_none(
    merge: Callable[..., tuple[_Graph, str]], licences: tuple[str, ...], tmp_path: Path
) -> None:
    before = graph_of_sbom(_built(tmp_path / "alone").read_text(encoding="utf-8"))
    alone = _record(before, main_package(before))
    assert alone["no_conclusion"] == cm.NO_CONCLUSION_DIFFERS
    graph, package = merge(tmp_path, *licences)
    assert said(graph, package).concluded == sorted(licences)
    after = _record(graph, package)
    assert "no_conclusion" not in after
    assert [c["value"] for c in after["candidate"]] == ["GPL-2.0-only", "MIT"]
    assert parse_conflict_statement(after).usable_record is not None


def test_a_fragment_that_concludes_nothing_leaves_the_reason(tmp_path: Path) -> None:
    graph, package = _by_loom_merge(tmp_path)
    assert _record(graph, package)["no_conclusion"] == cm.NO_CONCLUSION_DIFFERS


def _noting(tmp_path: Path, package: str, record: dict[str, Any]) -> Path:
    """A fragment of another author that holds *record* of *package*."""
    note = {"type": "Annotation", "spdxId": f"{_NS}#Note", "subject": package}
    note |= {"annotationType": "other", "contentType": "application/json"}
    note["statement"] = json.dumps(record)
    parts = [{"type": "software_Package", "spdxId": package, "name": "demo"}, note]
    path = tmp_path / "note.spdx3.json"
    path.write_text(json.dumps(fragment_graph(parts, _NS)), encoding="utf-8")
    return path


def test_a_record_of_another_author_stays_as_written(tmp_path: Path) -> None:
    sbom = _built(tmp_path)
    package = _package(sbom)
    ours = _record(graph_of_sbom(sbom.read_text(encoding="utf-8")), package)
    files = [sbom, _concluding(tmp_path, package, "MIT")]
    files.append(_noting(tmp_path, package, ours))
    found = [r for _, r in licence_records(_merge(tmp_path, files), package)]
    assert len(found) == 2 and ours in found
    assert sum("no_conclusion" in one for one in found) == 1


def _split(sbom: Path) -> list[Path]:
    """*sbom* without its licences, then its licences alone."""
    data = json.loads(sbom.read_text(encoding="utf-8"))
    kind = "simplelicensing_LicenseExpression"
    files = []
    for place, licences in enumerate((False, True)):
        graph = [
            one
            for one in data["@graph"]
            if one["type"] == "CreationInfo" or (one["type"] == kind) is licences
        ]
        files.append(sbom.with_name(f"{sbom.name}-{place}.json"))
        files[-1].write_text(json.dumps({**data, "@graph": graph}), encoding="utf-8")
    return files


@pytest.mark.parametrize("split", [False, True], ids=["whole", "licences-last"])
@pytest.mark.parametrize("first", ["demo", "other"])
def test_each_ref_names_the_licence_that_stands_for_it(
    first: str, split: bool, tmp_path: Path
) -> None:
    """The licences of two projects are one element of each once merged; the
    records of both name it, also where a later file brings the licences."""
    names = [first, "other" if first == "demo" else "demo"]
    built = [_built(tmp_path, name) for name in names]
    files = [built[0], *_split(built[1])] if split else built
    graph = _merge(tmp_path, files)
    ids: dict[Any, Any] = {
        e["spdxId"]: e.get("simplelicensing_licenseExpression")
        for e in graph
        if e.get("type") == "simplelicensing_LicenseExpression"
    }
    packages = [e["spdxId"] for e in graph if e.get("name") in names]
    records = [r for p in packages for _, r in licence_records(graph, p)]
    assert sorted(ids.values()) == ["GPL-2.0-only", "MIT"]
    assert len(records) == 2
    for record in records:
        refs = {c["value"]: c["ref"] for c in record["candidate"]}
        assert {ids.get(ref): value for value, ref in refs.items()} == {
            value: value for value in ids.values()
        }


def test_one_project_built_twice_has_one_record(tmp_path: Path) -> None:
    """Two builds of one project say it once, a conclusion beside them."""
    sbom, again = _built(tmp_path), _built(tmp_path / "again")
    package = _package(sbom)
    files = [sbom, _concluding(tmp_path, package, "MIT"), again]
    graph = _merge(tmp_path, files)
    assert "no_conclusion" not in _record(graph, package)


@pytest.mark.parametrize("merged_first", [False, True])
def test_a_project_and_its_merged_sbom_have_one_record(
    merged_first: bool, tmp_path: Path
) -> None:
    """The two records are alike once the reason for no conclusion goes."""
    sbom = _built(tmp_path)
    package = _package(sbom)
    _merge(tmp_path, [sbom, _concluding(tmp_path, package, "MIT")])
    before = tmp_path / "before.spdx3.json"
    (tmp_path / "merged.spdx3.json").rename(before)
    files = [before, sbom] if merged_first else [sbom, before]
    assert "no_conclusion" not in _record(_merge(tmp_path, files), package)


def test_one_record_whatever_the_licences_ids_are(tmp_path: Path) -> None:
    """Two SBOMs of one project that name its licences by other ids: their
    records are one, once the refs of the second name the licences kept."""
    sbom = _built(tmp_path)
    text, package = sbom.read_text(encoding="utf-8"), _package(sbom)
    again = tmp_path / "again.spdx3.json"
    again.write_text(text.replace("#License-", "#License-9"), encoding="utf-8")
    before, other = (
        _record(graph_of_sbom(one.read_text(encoding="utf-8")), package)
        for one in (sbom, again)
    )
    assert before != other
    assert _record(_merge(tmp_path, [sbom, again]), package) == before
