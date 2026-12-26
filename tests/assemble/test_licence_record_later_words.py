# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence record that holds a word of a later Pitloom, through a merge: it
is settled as one with known words is, and the lines name a word as kept only
when the merged document holds it.

See also: test_fragments_later_words.py (any other provenance),
test_fragments_licence_records.py and test_licence_record_written.py (known
words).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from tests._code_records import coded
from tests._license_graph import fragment_graph
from tests._merge_conflicts import annotation, claims_statement, document, element
from tests._merge_conflicts import merge as merge_graphs
from tests.assemble._licence_conflict_records import licence_records
from tests.assemble.fragment_licences_shared import (
    build_sbom,
    concluding,
    merge_files,
    package_of,
)
from tests.assemble.test_fragments_later_words import _RECORD, _said
from tests.assemble.test_fragments_licence_records import _built
from tests.assemble.test_licence_record_written import _APACHE

pytestmark = [pytest.mark.platform, pytest.mark.handed_in_bad_data]

_CODE = "fragment-unsupported/word"
_KEPT = "provenance merged; kept as written"
_GONE = "provenance superseded in the merge;"
_Edit = Callable[[dict[str, Any]], Any]


def _edited(sbom: Path, edit: _Edit) -> str:
    """Have the licence record of *sbom* changed by *edit*; its package."""
    package = package_of(sbom)
    data = json.loads(sbom.read_text(encoding="utf-8"))
    ((ident, record),) = licence_records(data["@graph"], package)
    before = json.dumps(record)
    edit(record)
    assert json.dumps(record) != before
    (note,) = [e for e in data["@graph"] if str(e.get("spdxId")).endswith(f"#{ident}")]
    note["statement"] = json.dumps(record)
    sbom.write_text(json.dumps(data), encoding="utf-8")
    return package


def _merged(
    tmp_path: Path, sbom: Path, package: str, *licences: str
) -> list[dict[str, Any]]:
    """The licence records of *package* once *licences* are concluded."""
    graph = merge_files(tmp_path, [sbom, concluding(tmp_path, package, *licences)])
    return [record for _, record in licence_records(graph, package)]


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    """What the lines on later words say, less the file and the element."""
    said = [text for code, text in coded(caplog) if code == _CODE]
    return [text.split(": ", 2)[2] for text in said]


def _reason_of_later(record: dict[str, Any]) -> None:
    assert record["no_conclusion"] == cm.NO_CONCLUSION_DIFFERS
    record |= {"no_conclusion": "new-reason", "reason_class": "limit"}


def test_a_later_reason_for_no_conclusion_goes_once_one_is_made(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    sbom = _built(tmp_path)
    package = _edited(sbom, _reason_of_later)
    with caplog.at_level(logging.INFO):
        (after,) = _merged(tmp_path, sbom, package, "ISC")
    assert not after.keys() & {"no_conclusion", "reason_class"}
    assert _lines(caplog) == [
        f"{_GONE} 1 word(s) this version does not know went with it: "
        "no_conclusion=new-reason"
    ]


def test_a_later_reason_stays_while_nothing_is_concluded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    sbom = _built(tmp_path)
    package = _edited(sbom, _reason_of_later)
    with caplog.at_level(logging.INFO):
        (after,) = _merged(tmp_path, sbom, package)
    assert after["no_conclusion"] == "new-reason"
    (line,) = _lines(caplog)
    assert line.startswith(f"{_KEPT} 1 ") and line.endswith("=new-reason")


def test_the_rule_of_a_conclusion_replaced_goes_and_another_word_stays(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """One line for the word that went, one for the word still held."""

    def edit(record: dict[str, Any]) -> None:
        record["rule"][cm.LICENSE_CONCLUDED_SLOT] = "new-rule"
        record["rule"][cm.LICENSE_DECLARED_SLOT] = "other-rule"

    sbom = build_sbom(tmp_path, more=_APACHE)
    package = _edited(sbom, edit)
    with caplog.at_level(logging.INFO):
        (after,) = _merged(tmp_path, sbom, package, "ISC")
    slots = {one.get("slot") for one in after["candidate"]}
    assert cm.LICENSE_CONCLUDED_SLOT not in slots
    assert after["rule"] == {cm.LICENSE_DECLARED_SLOT: "other-rule"}
    kept, gone = _lines(caplog)
    assert kept.startswith(f"{_KEPT} 1 ") and kept.endswith(": rule=other-rule")
    assert gone.startswith(f"{_GONE} 1 ") and gone.endswith(": rule=new-rule")


def test_a_declared_licence_of_a_later_kind_is_settled(tmp_path: Path) -> None:
    """The record of a caller's licence, its kind a later word: no reason for
    no conclusion stays beside one, and each ``ref`` names an element."""

    def edit(record: dict[str, Any]) -> None:
        record["candidate"][0] |= {"asserter": cm.SBOM_AUTHOR, "kind": "new-kind"}

    sbom = _built(tmp_path)
    package = _edited(sbom, edit)
    graph = merge_files(
        tmp_path,
        [_built(tmp_path, "other"), sbom, concluding(tmp_path, package, "ISC")],
    )
    ((_, after),) = licence_records(graph, package)
    assert "no_conclusion" not in after
    ids = {e.get("spdxId") for e in graph}
    assert {one["ref"] for one in after["candidate"]} <= ids


def test_a_word_is_kept_or_gone_by_the_element_that_held_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Another package's record with the same reason does not make the one
    that went a word kept as written."""
    first, second = _built(tmp_path), _built(tmp_path, "other")
    package = _edited(first, _reason_of_later)
    _edited(second, _reason_of_later)
    files = [first, second, concluding(tmp_path, package, "ISC")]
    with caplog.at_level(logging.INFO):
        merge_files(tmp_path, files)
    lines = [(line.split(" ")[1], line) for line in _said(caplog)]
    assert [file for file, _ in lines] == ["FILE=0.json", "FILE=1.json"]
    assert _GONE in lines[0][1] and _KEPT in lines[1][1]


def test_one_file_can_keep_a_word_on_one_element_and_not_on_another(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    names = ("demo", "other")
    built = [_built(tmp_path, name) for name in names]
    package = [_edited(sbom, _reason_of_later) for sbom in built][0]
    both = tmp_path / "both.json"
    data = [json.loads(sbom.read_text(encoding="utf-8")) for sbom in built]
    # One graph of the two: each blank node under a name of its own.
    second = json.loads(json.dumps(data[1]["@graph"]).replace('"_:', '"_:x'))
    graph, ids = data[0]["@graph"], {e.get("spdxId") for e in data[0]["@graph"]}
    graph += [
        e
        for e in second
        if e["type"] != "SpdxDocument" and e.get("spdxId", "") not in ids
    ]
    both.write_text(json.dumps(data[0]), encoding="utf-8")
    with caplog.at_level(logging.INFO):
        merge_files(tmp_path, [both, concluding(tmp_path, package, "ISC")])
    kept, gone = _lines(caplog)
    assert kept.startswith(_KEPT) and kept.endswith("no_conclusion=new-reason")
    assert gone.startswith(_GONE) and gone.endswith("no_conclusion=new-reason")


def test_a_word_stays_with_an_element_folded_into_another(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The claims of a file the document holds under another id."""
    digest = {"type": "Hash", "algorithm": "sha256", "hashValue": "a" * 64}
    held = element("software_File", verifiedUsing=[digest])
    base = document("base", [{**held, "spdxId": "https://spdx.org/spdxdocs/base#F"}])
    note = annotation(claims_statement(version=_RECORD))
    comment = "Source: a | Kind: card | Asserter: originator | Basis: new-basis"
    with caplog.at_level(logging.INFO):
        merge_graphs(tmp_path, base, [("f.json", [{**held, "comment": comment}, note])])
    (line,) = _lines(caplog)
    assert line.startswith(f"{_KEPT} 2 ")
    assert line.endswith(": basis=new-basis, technique=new-technique")


def test_a_word_of_an_envelope_is_not_one_the_merge_takes(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    comment = "Source: a | Kind: card | Asserter: originator | Basis: new-basis"
    whole = {"type": "SpdxDocument", "spdxId": "https://e.org/d", "comment": comment}
    path = tmp_path / "f.json"
    path.write_text(json.dumps(fragment_graph([whole, element()])), encoding="utf-8")
    with caplog.at_level(logging.INFO):
        graph = merge_files(tmp_path, [path])
    assert "new-basis" not in json.dumps(graph)
    assert not _lines(caplog)


def test_many_words_that_went_are_counted_and_some_named(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def edit(record: dict[str, Any]) -> None:
        (ours,) = [
            one
            for one in record["candidate"]
            if one.get("slot") == cm.LICENSE_CONCLUDED_SLOT
        ]
        ours["agrees"] = [{"source": "z", "basis": f"new-{i:02}"} for i in range(11)]

    sbom = build_sbom(tmp_path, more=_APACHE)
    package = _edited(sbom, edit)
    with caplog.at_level(logging.INFO):
        _merged(tmp_path, sbom, package, "ISC")
    (line,) = _lines(caplog)
    assert line.startswith(f"{_GONE} 11 word(s)") and "with it, among them: " in line
    assert "basis=new-09" in line and "new-10" not in line
