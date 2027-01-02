# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A run record that holds a default for a field this version knows no
default of, as a fragment of a later Pitloom does (ruled 2026-12-25: step 9,
P7): the merge leaves that default out, keeps the rest of the record and says
one ``INFO:`` line for the fragment.

See also: test_run_record_unknown_setting.py (a setting, kept) and
test_run_record_forged.py (a malformed record, not adopted).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom, generate_wheel_sbom
from pitloom.assemble.spdx3.run_record_check import run_record_is_valid
from pitloom.cli.commands._fragment_claims import warn_unread_claims
from pitloom.logging_config import CODE_ATTR
from tests.assemble.test_run_record_remerge import _wheel

pytestmark = pytest.mark.platform  # fragments on disk

_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
_CODE = "fragment-unsupported/default"
_NEWER = "extra_data.hf.later"
_LATER: dict[str, Any] = {"applies_to": ["dataset"], "technique": "new-technique"}
_HASHED = ("software_File", "ai_AIPackage")
_Graph = list[dict[str, Any]]


@pytest.fixture(name="graph", scope="module")
def _graph(tmp_path_factory: pytest.TempPathFactory) -> _Graph:
    folder = tmp_path_factory.mktemp("run")
    out = folder / "sbom.json"
    generate_wheel_sbom(_wheel(folder / "demo-1.0-py3-none-any.whl"), output_path=out)
    found: _Graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    return found


def _edit(graph: _Graph, edit: Any) -> _Graph:
    """*graph*, its run record's statement changed by *edit*."""
    out: _Graph = json.loads(json.dumps(graph))
    (record,) = [e for e in out if '"kind":"run"' in e.get("statement", "")]
    statement = json.loads(record["statement"])
    edit(statement)
    record["statement"] = json.dumps(statement, sort_keys=True)
    return out


def _with(graph: _Graph, **defaults: Any) -> _Graph:
    return _edit(graph, lambda s: s["default"].update(defaults))


def _write(folder: Path, *graphs: _Graph) -> Path:
    folder.mkdir()
    for index, graph in enumerate(graphs):
        text = json.dumps({"@context": _CONTEXT, "@graph": graph})
        (folder / f"{index}.json").write_text(text, encoding="utf-8")
    return folder


def _merge(folder: Path, *graphs: _Graph) -> str:
    return generate_merged_sbom(_write(folder, *graphs))


def _records(sbom: str) -> list[dict[str, Any]]:
    return [
        json.loads(e["statement"])
        for e in json.loads(sbom)["@graph"]
        if '"kind": "run"' in e.get("statement", "")
        or '"kind":"run"' in e.get("statement", "")
    ]


def _adopted(sbom: str) -> dict[str, Any]:
    """The fragment's record, not the merge's own, which lists limits only."""
    (record,) = [r for r in _records(sbom) if "provenance_detail" in r["setting"]]
    return record


def _said(caplog: pytest.LogCaptureFixture, code: str = _CODE) -> list[str]:
    return [r.getMessage() for r in caplog.records if getattr(r, CODE_ATTR, "") == code]


@pytest.mark.parametrize("also_known", [True, False], ids=["with-known", "alone"])
def test_the_default_is_left_out_and_the_rest_of_the_record_kept(
    graph: _Graph,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    also_known: bool,
) -> None:
    def edit(statement: dict[str, Any]) -> None:
        if not also_known:
            statement["default"].clear()
        statement["default"][_NEWER] = _LATER
        statement["setting"]["a_new_word"] = "off"

    newer = _edit(graph, edit)
    with caplog.at_level(logging.INFO):
        merged = _merge(tmp_path / "m", newer)
    (line,) = _said(caplog)
    (own,) = [e["spdxId"] for e in newer if '"kind": "run"' in e.get("statement", "")]
    assert line.startswith(f"Merge: FILE=0.json ELEMENT={own}: ")
    assert line.endswith(f"1 default(s) this version does not know: {_NEWER}")
    assert _NEWER not in merged
    assert "new-technique" not in merged
    assert not _said(caplog, "fragment-unsupported/word")
    assert bool(_said(caplog, "fragment-invalid/provenance")) is not also_known
    (record,) = [r for r in _records(merged) if "a_new_word" in r["setting"]]
    (own_record,) = _records(json.dumps({"@graph": graph}))
    # Every known default is kept, as written.
    assert record["default"] == (own_record["default"] if also_known else {})
    assert set(own_record["default"]) == {
        "extra_data.hf.url",
        "package_url",
        "verified_using",
    }
    # The known defaults still reach their run's elements.
    assert bool(record["scope"]) is also_known


@pytest.mark.parametrize(
    ("name", "value", "valid"),
    [
        ("a" * 64, {}, True),
        ("a1.b_c", {"applies_to": 5}, True),
        ("a" * 65, {}, False),
        ("", {}, False),
        ("A", {}, False),
        ("a-b", {}, False),
        ("a..b", {}, False),
        ("a__b", {}, False),
        ("a.", {}, False),
        ("a\n", {}, False),
        ("1a", {}, False),
        ("a|b", {}, False),
        ("name", "measured", False),
        ("name", [], False),
        ("name", None, False),
    ],
    ids=[
        "longest",
        "parts",
        "too-long",
        "empty",
        "capital",
        "hyphen",
        "two-dots",
        "two-underscores",
        "last-dot",
        "newline",
        "digit-first",
        "bar",
        "text",
        "list",
        "null",
    ],
)
def test_the_shape_of_an_unknown_default(
    graph: _Graph, name: str, value: Any, valid: bool
) -> None:
    (statement,) = _records(json.dumps({"@graph": graph}))
    statement["default"][name] = value
    assert run_record_is_valid(statement) is valid


@pytest.mark.parametrize(
    ("name", "known"),
    [
        ("verified_using", {}),
        ("verified_using", {"applies_to": ["file"]}),
        ("verified_using", "measured"),
        ("package_url", {"applies_to": ["file"]}),
        ("extra_data.hf.url", {"applies_to": ["package"]}),
    ],
    ids=["empty", "no-claim", "not-a-map", "package-url-kind", "hub-url-kind"],
)
def test_a_bad_known_default_refuses_the_record_beside_an_unknown_one(
    graph: _Graph,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    name: str,
    known: Any,
) -> None:
    def edit(statement: dict[str, Any]) -> None:
        default = statement["default"]
        # A map with "applies_to" alone keeps the claim of the default it forges.
        forge = isinstance(known, dict) and name != "verified_using"
        default[name] = {**default[name], **known} if forge else known
        default[_NEWER] = _LATER

    forged = _edit(graph, edit)
    with caplog.at_level(logging.INFO):
        merged = _merge(tmp_path / "m", forged)
    assert len(_said(caplog, "fragment-invalid/provenance")) == 1
    assert not _said(caplog)
    assert _NEWER not in merged


def test_records_alike_but_for_it_fold_and_each_fragment_is_said_once(
    graph: _Graph, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    newer = _with(graph, **{_NEWER: _LATER})
    other = _with(graph, another={}, **{_NEWER: {}})
    with caplog.at_level(logging.INFO):
        merged = _merge(tmp_path / "m", newer, other)
    first, second = _said(caplog)
    assert "FILE=0.json" in first and first.endswith(_NEWER)
    assert "FILE=1.json" in second and second.endswith(f"another, {_NEWER}")
    assert not _said(caplog, "fragment-conflict/run-record")
    assert _adopted(merged)["scope"]
    assert generate_merged_sbom(tmp_path / "m") == merged


@pytest.mark.parametrize("first", [True, False], ids=["plain-first", "newer-first"])
def test_it_folds_with_the_same_record_without_it(
    graph: _Graph,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    first: bool,
) -> None:
    pair = [graph, _with(graph, **{_NEWER: _LATER})]
    alone = _adopted(_merge(tmp_path / "a", graph))
    with caplog.at_level(logging.INFO):
        merged = _merge(tmp_path / "m", *(pair if first else pair[::-1]))
    assert len(_said(caplog)) == 1
    assert not _said(caplog, "fragment-conflict/run-record")
    assert _adopted(merged) == alone


def test_two_records_of_one_fragment_are_said_in_one_line(
    graph: _Graph, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    names = [f"f{i:02}" for i in range(11)]
    newer = _with(graph, **{name: {} for name in names})
    (record,) = [e for e in newer if '"kind": "run"' in e.get("statement", "")]
    second = {**record, "spdxId": record["spdxId"] + "-2"}
    second["statement"] = record["statement"].replace('"f00"', '"z"')
    with caplog.at_level(logging.INFO):
        merged = _merge(tmp_path / "m", [*newer, second])
    (line,) = _said(caplog)
    assert f"ELEMENT={record['spdxId']}: " in line
    assert "12 default(s) this version does not know, among them: f00, " in line
    assert "f09" in line and "f10" not in line
    assert _adopted(merged)["scope"]


def test_ten_names_are_all_listed(
    graph: _Graph, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    names = [f"f{i:02}" for i in range(10)]
    with caplog.at_level(logging.INFO):
        _merge(tmp_path / "m", _with(graph, **{name: {} for name in names}))
    (line,) = _said(caplog)
    assert "among them" not in line
    listed = ", ".join(names)
    assert line.endswith(f"10 default(s) this version does not know: {listed}")


def test_the_first_record_by_id_is_named(
    graph: _Graph, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    newer = _with(graph, **{_NEWER: _LATER})
    (record,) = [e for e in newer if '"kind": "run"' in e.get("statement", "")]
    second = {**record, "spdxId": record["spdxId"] + "-2"}
    with caplog.at_level(logging.INFO):
        _merge(tmp_path / "m", [second, *newer])
    (line,) = _said(caplog)
    assert f"ELEMENT={record['spdxId']}: " in line


def test_a_merged_document_merges_again_with_no_line(
    graph: _Graph, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    merged = _merge(tmp_path / "a", _with(graph, **{_NEWER: _LATER}))
    caplog.clear()
    with caplog.at_level(logging.INFO):
        again = _merge(tmp_path / "b", json.loads(merged)["@graph"])
    assert not _said(caplog)
    assert _adopted(again) == _adopted(merged)


@pytest.mark.parametrize(
    ("known", "no_hash", "warned"),
    [(False, False, True), (True, False, False), (False, True, False)],
    ids=["lost", "still-there", "no-hash"],
)
def test_the_loss_of_the_default_of_hashes_is_a_warning(
    graph: _Graph,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    known: bool,
    no_hash: bool,
    warned: bool,
) -> None:
    """A misspelt ``verified_using`` is an unknown default too."""

    def edit(statement: dict[str, Any]) -> None:
        default = statement["default"]["verified_using"]
        statement["default"]["verified_usng"] = default
        if not known:
            del statement["default"]["verified_using"]

    newer = _edit(graph, edit)
    hashed = [e for e in newer if e.get("verifiedUsing") and e["type"] in _HASHED]
    assert hashed
    if no_hash:
        for element in hashed:
            del element["verifiedUsing"]
    with caplog.at_level(logging.INFO):
        _merge(tmp_path / "m", newer)
    assert len(_said(caplog)) == 1
    lines = _said(caplog, "fragment-invalid/provenance")
    assert [f"none of its fragment's {len(hashed)} hashed" in x for x in lines] == (
        [True] if warned else []
    )


def test_validate_says_nothing_of_it(
    graph: _Graph, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``loom fragment validate`` reads no run record."""
    folder = _write(tmp_path / "m", _with(graph, **{_NEWER: _LATER}))
    with caplog.at_level(logging.INFO):
        warn_unread_claims(folder / "0.json", (folder / "0.json").read_bytes())
    assert not caplog.records
