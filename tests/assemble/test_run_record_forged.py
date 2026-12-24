# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A run record or a ``fields/2`` statement a fragment carries is read
back with its own rules (third review of the run record): a scope reaches
only its own fragment's elements; a forged default, a hostile setting, an
old plural key make the record malformed (not adopted, said once); a
setting a later Pitloom added does not (test_run_record_unknown_setting.py); a
statement with a key its schema has not is not read; the written-out entry
follows the form the element's provenance takes (``format = "comment"``
adds no Annotation); of two ``fields`` Annotations of one element, the
first by id takes it.

See also: tests/assemble/test_run_record_remerge.py (the merge table).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom, generate_wheel_sbom
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core.config import FragmentConfig
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.logging_config import CODE_ATTR
from tests.assemble.test_run_record_remerge import _other, _wheel

pytestmark = pytest.mark.platform  # fragments on disk

_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
_CODE = "fragment-invalid/provenance"


@pytest.fixture(name="runs", scope="module")
def _runs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, list[Any]]:
    folder = tmp_path_factory.mktemp("runs")
    wheel = _wheel(folder / "demo-1.0-py3-none-any.whl")
    found = {}
    for name, fmt in (("both", "both"), ("comment", "comment")):
        out = folder / f"{name}.json"
        generate_wheel_sbom(
            wheel, output_path=out, provenance=ProvenanceConfig(format=fmt)
        )
        found[name] = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    return found


def _merge(folder: Path, *graphs: list[Any]) -> list[Any]:
    folder.mkdir()
    for index, graph in enumerate(graphs):
        text = json.dumps({"@context": _CONTEXT, "@graph": graph})
        (folder / f"{index}.json").write_text(text, encoding="utf-8")
    merged: list[Any] = json.loads(generate_merged_sbom(folder))["@graph"]
    return merged


def _edit_record(graph: list[Any], edit: Any) -> list[Any]:
    """*graph* with its run record's statement changed by *edit*."""
    out: list[Any] = json.loads(json.dumps(graph))
    for element in out:
        if '"kind":"run"' in element.get("statement", ""):
            statement = json.loads(element["statement"])
            edit(statement)
            element["statement"] = json.dumps(statement, sort_keys=True)
    return out


def _records(graph: list[Any]) -> list[dict[str, Any]]:
    return [
        json.loads(e["statement"])
        for e in graph
        if '"kind":"run"' in e.get("statement", "")
    ]


def _reached(graph: list[Any]) -> set[str]:
    ids = {e["spdxId"] for e in graph if "spdxId" in e}
    found: set[str] = set()
    for record in _records(graph):
        scope = record.get("scope", {})
        namespace = scope.get("namespace", "\0")
        found |= {i for i in ids if i == namespace or i.startswith(namespace + "#")}
        found |= set(scope.get("element", ()))
    return found


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [getattr(r, CODE_ATTR, "") for r in caplog.records]


def test_a_scope_naming_another_fragment_reaches_none_of_it(
    runs: dict[str, list[Any]], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """MF2 (h1, h4): a namespace or ids of another fragment, hand-written."""
    other = _other()
    foreign = [e["spdxId"] for e in other if e["type"] == "software_File"]
    forged = _edit_record(
        runs["both"],
        lambda s: s.update(
            scope={
                "namespace": "https://example.org/othertool/doc1",
                "element": foreign,
            }
        ),
    )
    with caplog.at_level(logging.WARNING):
        merged = _merge(tmp_path / "m", forged, other)
    assert not set(foreign) & _reached(merged)
    # One for the names outside, one for its own hashes left unreached.
    assert _codes(caplog).count(_CODE) == 2


@pytest.mark.parametrize(
    "edit",
    [
        lambda s: s["default"].update(
            license_concluded={**s["default"]["verified_using"]}
        ),
        lambda s: s["setting"].update(model_reader='a|b\n"c"\u202e' + "x" * 2_000_000),
        lambda s: s.update(settings=s.pop("setting")),
        lambda s: s.update(defaults=s.pop("default")),
        lambda s: s["scope"].update(elements=[]),
        lambda s: s["setting"].update({"a-setting": "off"}),
        lambda s: s["setting"].update({"a" * 65: "off"}),
        lambda s: s["setting"].update({"a_setting\n": "off"}),
        lambda s: s["setting"].update({"dataset_hash_size\n": "1 B"}),
        lambda s: s["setting"].update(a__b="off"),
        lambda s: s["setting"].update(a_="off"),
        lambda s: s["setting"].update(a_setting=""),
        lambda s: s["setting"].update(a_setting="off\nERROR: forged"),
        lambda s: s["setting"].update(a_setting="x" * 2049),
        lambda s: s["setting"].update(a_setting=["off"]),
        lambda s: s.pop("scope"),
        lambda s: s.update(setting=["model_reader"]),
        lambda s: s["default"]["verified_using"].update(applies_to=[]),
        lambda s: s.update(scope=[]),
        lambda s: s["scope"].update(namespace=""),
    ],
    ids=[
        "forged-default",
        "hostile-setting",
        "settings",
        "defaults",
        "elements",
        "name",
        "name-long",
        "name-newline",
        "known-name-newline",
        "name-two-underscores",
        "name-last-underscore",
        "unknown-setting-empty",
        "unknown-setting-hostile",
        "unknown-setting-long",
        "unknown-setting-not-text",
        "no-scope",
        "setting-not-a-map",
        "default-applies-to-nothing",
        "scope-not-a-map",
        "empty-namespace",
    ],
)
def test_a_malformed_record_is_not_adopted_and_said_once(
    runs: dict[str, list[Any]],
    edit: Any,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    forged = _edit_record(runs["both"], edit)
    with caplog.at_level(logging.WARNING):
        merged = _merge(tmp_path / "m", forged)
    assert _codes(caplog).count(_CODE) == 1
    text = json.dumps(merged)
    assert "x" * 1000 not in text
    # No forged default is adopted; the root's own conclusion is an entry.
    assert not any(
        "license_concluded" in record.get("default", {}) for record in _records(merged)
    )
    package = next(e["spdxId"] for e in merged if e["type"] == "ai_AIPackage")
    assert package not in _reached(merged)


def test_a_statement_with_an_old_plural_key_is_said_and_not_read(
    runs: dict[str, list[Any]], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    graph = json.loads(json.dumps(runs["both"]))
    edited = 0
    for element in graph:
        statement = element.get("statement", "")
        if "/fields/2" in statement:
            found = json.loads(statement)
            found["fields"] = found.pop("field", {"name": {"source": "x"}})
            element["statement"] = json.dumps(found, sort_keys=True)
            edited += 1
    assert edited
    with caplog.at_level(logging.WARNING):
        _merge(tmp_path / "m", graph)
    assert _CODE in _codes(caplog)


def test_comment_format_gets_its_entry_in_the_comment_only(
    runs: dict[str, list[Any]], tmp_path: Path
) -> None:
    """Should-fix 3: no Annotation added under ``format = "comment"``."""
    hashed = next(
        e
        for e in runs["comment"]
        if e["type"] == "software_File" and e.get("verifiedUsing")
    )
    merged = _merge(tmp_path / "m", runs["comment"], _other(hashed["spdxId"]))
    element = next(e for e in merged if e.get("spdxId") == hashed["spdxId"])
    assert "Metadata provenance/2: verified_using: " in element["comment"]
    subjects = {
        e["subject"]
        for e in merged
        if e.get("type") == "Annotation" and '"kind":"fields"' in e["statement"]
    }
    assert hashed["spdxId"] not in subjects


def test_of_two_fields_annotations_the_first_by_id_gets_the_entry(
    runs: dict[str, list[Any]], tmp_path: Path
) -> None:
    """Should-fix 6: the choice does not depend on the set's order."""
    hashed = next(
        e
        for e in runs["both"]
        if e["type"] == "software_File" and e.get("verifiedUsing")
    )
    graph = json.loads(json.dumps(runs["both"]))
    namespace = hashed["spdxId"].split("#")[0]
    for name in ("Annotation-zz", "Annotation-aa"):
        graph.append(
            {
                "type": "Annotation",
                "spdxId": f"{namespace}#{name}",
                "annotationType": "other",
                "contentType": "application/json",
                "creationInfo": hashed["creationInfo"],
                "subject": hashed["spdxId"],
                "statement": json.dumps(
                    {
                        "kind": "fields",
                        "legacy": {"name": {"source": name}},
                        "schema": "https://bact.github.io/pitloom/provenance/fields/2",
                    },
                    sort_keys=True,
                ),
            }
        )
    for _ in range(2):  # the same both times, whatever the set's order
        merged = _merge(tmp_path / f"m{_}", graph, _other(hashed["spdxId"]))
        written = [
            e["spdxId"].rsplit("#", 1)[1]
            for e in merged
            if e.get("subject") == hashed["spdxId"]
            and '"verified_using"' in e["statement"]
        ]
        assert written == ["Annotation-aa"] or written[0] < "Annotation-zz"


def _hashed_ids(graph: list[Any]) -> set[str]:
    return {
        e["spdxId"]
        for e in graph
        if e.get("type") in ("software_File", "ai_AIPackage") and e.get("verifiedUsing")
    }


@pytest.mark.parametrize("scope", [{}, "packages"], ids=["empty", "packages-only"])
def test_a_scope_reaching_no_hashed_element_is_said_once(
    runs: dict[str, list[Any]],
    scope: Any,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Must-fix of the fourth review: valid, but its run's hashes get no
    default: the WARNING says so, with the fragment's file."""
    packages = [e["spdxId"] for e in runs["both"] if e["type"] == "software_Package"]
    value = {"element": packages} if scope == "packages" else scope
    forged = _edit_record(runs["both"], lambda s: s.update(scope=value))
    with caplog.at_level(logging.WARNING):
        merged = _merge(tmp_path / "m", forged)
    assert _codes(caplog).count(_CODE) == 1
    assert "FILE=0.json" in caplog.text and "reaches none" in caplog.text
    assert not _hashed_ids(runs["both"]) & _reached(merged)


def test_every_record_written_carries_its_scope(
    runs: dict[str, list[Any]], tmp_path: Path
) -> None:
    """O-18: the build's record and a merge's own, an empty one when it
    reaches nothing (another tool's fragment alone)."""
    assert all("scope" in r for r in _records(runs["both"]))
    merged = _merge(tmp_path / "m", _other())
    records = _records(merged)
    assert records and all("scope" in r for r in records)
    assert records[0]["scope"] == {}


def test_a_merge_into_an_exporter_with_no_document_keeps_the_record_as_it_is(
    runs: dict[str, list[Any]], tmp_path: Path
) -> None:
    """With no document to put the record on, its id and subject stay the
    fragment's (here the subject is a file, the fragment having no document)."""
    graph = json.loads(
        json.dumps([e for e in runs["both"] if e["type"] != "SpdxDocument"])
    )
    subject = next(e["spdxId"] for e in graph if e["type"] == "software_File")
    (record,) = [e for e in graph if '"kind":"run"' in e.get("statement", "")]
    record["subject"] = subject
    text = json.dumps({"@context": _CONTEXT, "@graph": graph})
    (tmp_path / "0.json").write_text(text, encoding="utf-8")
    exporter = Spdx3JsonExporter()
    merged = merge_fragments(tmp_path, [FragmentConfig(path="0.json")], exporter)
    found = [
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Annotation) and '"kind":"run"' in str(o.statement)
    ]
    assert merged == 1
    assert [(str(o.spdxId), str(o.subject)) for o in found] == [
        (record["spdxId"], subject)
    ]
