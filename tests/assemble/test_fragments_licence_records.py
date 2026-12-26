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
from tests.assemble.fragment_licences_shared import (
    NS,
    concluding,
    merge_files,
    package_of,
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
    package = package_of(sbom)
    return merge_files(
        tmp_path, [sbom, concluding(tmp_path, package, *licences)]
    ), package


def _by_the_project(tmp_path: Path, *licences: str) -> tuple[_Graph, str]:
    package = package_of(_built(tmp_path / "first"))
    concluding(tmp_path, package, *licences)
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
    note = {"type": "Annotation", "spdxId": f"{NS}#Note", "subject": package}
    note |= {"annotationType": "other", "contentType": "application/json"}
    note["statement"] = json.dumps(record)
    parts = [{"type": "software_Package", "spdxId": package, "name": "demo"}, note]
    path = tmp_path / "note.spdx3.json"
    path.write_text(json.dumps(fragment_graph(parts, NS)), encoding="utf-8")
    return path


def test_a_record_of_another_author_stays_as_written(tmp_path: Path) -> None:
    sbom = _built(tmp_path)
    package = package_of(sbom)
    ours = _record(graph_of_sbom(sbom.read_text(encoding="utf-8")), package)
    files = [sbom, concluding(tmp_path, package, "MIT")]
    files.append(_noting(tmp_path, package, ours))
    found = [r for _, r in licence_records(merge_files(tmp_path, files), package)]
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
    graph = merge_files(tmp_path, files)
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
    package = package_of(sbom)
    files = [sbom, concluding(tmp_path, package, "MIT"), again]
    graph = merge_files(tmp_path, files)
    assert "no_conclusion" not in _record(graph, package)


@pytest.mark.parametrize("merged_first", [False, True])
def test_a_project_and_its_merged_sbom_have_one_record(
    merged_first: bool, tmp_path: Path
) -> None:
    """The two records are alike once the reason for no conclusion goes."""
    sbom = _built(tmp_path)
    package = package_of(sbom)
    merge_files(tmp_path, [sbom, concluding(tmp_path, package, "MIT")])
    before = tmp_path / "before.spdx3.json"
    (tmp_path / "merged.spdx3.json").rename(before)
    files = [before, sbom] if merged_first else [sbom, before]
    assert "no_conclusion" not in _record(merge_files(tmp_path, files), package)


def _respelled(sbom: Path, *swaps: tuple[str, str]) -> Path:
    """*sbom* with each of *swaps*, an id and another, made."""
    text = sbom.read_text(encoding="utf-8")
    for old, new in swaps:
        assert old in text
        text = text.replace(old, new)
    again = sbom.with_name("again.spdx3.json")
    again.write_text(text, encoding="utf-8")
    return again


@pytest.mark.parametrize(
    "swap",
    [("#License-", "#License-9"), ("#Annotation-conflict-1", "#Annotation-conflict-7")],
    ids=["the-licences", "the-record"],
)
def test_one_record_whatever_the_ids_are(swap: tuple[str, str], tmp_path: Path) -> None:
    """Two SBOMs of one project that differ by an id: their records are one,
    once the refs of the second name the licences kept."""
    sbom = _built(tmp_path)
    package = package_of(sbom)
    before = _record(graph_of_sbom(sbom.read_text(encoding="utf-8")), package)
    assert (
        _record(merge_files(tmp_path, [sbom, _respelled(sbom, swap)]), package)
        == before
    )


def test_a_record_the_merge_makes_unusable_stays(tmp_path: Path) -> None:
    """A changed SBOM names one licence by two elements, a candidate each.
    Merged, they are one element and one candidate said twice, which is no
    record to settle; Pitloom's own beside it is settled."""
    sbom = _built(tmp_path)
    package = package_of(sbom)
    data = json.loads(sbom.read_text(encoding="utf-8"))
    graph = data["@graph"]
    ((_, record),) = licence_records(graph, package)
    candidate = record["candidate"][1]
    licence = next(e for e in graph if e.get("spdxId") == candidate["ref"])
    twin = {**licence, "spdxId": candidate["ref"] + "9"}
    record["candidate"].append({**candidate, "ref": twin["spdxId"]})
    assert parse_conflict_statement(record).usable_record is not None
    note = next(e for e in graph if e.get("statement", "").find('"conflict"') > 0)
    note["statement"] = json.dumps(record)
    changed = tmp_path / "changed.spdx3.json"
    changed.write_text(json.dumps({**data, "@graph": [*graph, twin]}), encoding="utf-8")
    files = [sbom, changed, concluding(tmp_path, package, "MIT")]
    found = [r for _, r in licence_records(merge_files(tmp_path, files), package)]
    settled, left = sorted(found, key=lambda one: len(one["candidate"]))
    assert "no_conclusion" not in settled
    assert left == {**record, "candidate": [*settled["candidate"], candidate]}


def test_builds_of_different_inputs_keep_a_record_each(tmp_path: Path) -> None:
    files = [_built(tmp_path)]
    apache = 'license = {text = "Apache-2.0"}'
    files.append(_built(tmp_path / "other", licence=apache))
    package = package_of(files[0])
    records = [r for _, r in licence_records(merge_files(tmp_path, files), package)]
    values = [[one["value"] for one in r["candidate"]] for r in records]
    assert sorted(values) == [["Apache-2.0", "MIT"], ["GPL-2.0-only", "MIT"]]


def test_a_ref_is_not_of_an_id_that_a_later_sbom_has_too(tmp_path: Path) -> None:
    """The licences of the second SBOM become the first's; the third then has
    a licence of its own under the id one of them had."""
    sbom = _built(tmp_path)
    package = package_of(sbom)
    before = _record(graph_of_sbom(sbom.read_text(encoding="utf-8")), package)
    swap = ("#License-", "#License-9")
    again = _respelled(sbom, swap)
    taken = before["candidate"][0]["ref"].replace(*swap)
    licence = {"type": "simplelicensing_LicenseExpression", "spdxId": taken}
    zlib = {**licence, "simplelicensing_licenseExpression": "Zlib"}
    other = tmp_path / "zlib.spdx3.json"
    other.write_text(json.dumps(fragment_graph([zlib], NS)), encoding="utf-8")
    graph = merge_files(tmp_path, [sbom, again, other])
    assert taken in [e.get("spdxId") for e in graph]
    assert _record(graph, package) == before


def test_a_ref_follows_a_licence_whose_id_another_element_has(tmp_path: Path) -> None:
    """The licence is kept under an id of its own."""
    other = _built(tmp_path, "other")
    taken = package_of(other)
    sbom = _built(tmp_path, licence='license = {text = "Apache-2.0"}')
    package = package_of(sbom)
    text = sbom.read_text(encoding="utf-8")
    first = _record(graph_of_sbom(text), package)["candidate"][0]["ref"]
    graph = merge_files(
        tmp_path,
        [
            other,
            _respelled(
                sbom, (f'"{first}"', f'"{taken}"'), (f'\\"{first}\\"', f'\\"{taken}\\"')
            ),
        ],
    )
    named = {
        e["spdxId"]: e.get("simplelicensing_licenseExpression")
        for e in graph
        if "spdxId" in e
    }
    found = _record(graph, package)["candidate"][0]
    assert found["ref"] != taken and named[found["ref"]] == found["value"]
