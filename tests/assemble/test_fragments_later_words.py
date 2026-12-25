# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment of a later Pitloom, holding words this version does not
know: the merge keeps what holds them, unchanged, and says so once for the
fragment.

See also: ``tests/core/claim/test_later_words.py`` (which word, and which
fault still stands).
"""

from __future__ import annotations

import io
import json
import logging
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom, generate_wheel_sbom
from pitloom.assemble.spdx3._fragments_later_words import say_later_words
from pitloom.assemble.spdx3._run_record_check import default_words
from pitloom.assemble.spdx3._run_record_merge import RunReach
from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json
from pitloom.logging_config import CODE_ATTR
from tests._merge_conflicts import (
    annotation,
    claim_line,
    claims_statement,
    document,
    element,
    merge,
)
from tests.assemble.test_run_record_remerge import _wheel

pytestmark = [pytest.mark.platform, pytest.mark.handed_in_bad_data]

_WORD = "fragment-unsupported/word"
_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
_CLAIM = "Source: a.txt | Kind: card | Asserter: originator | Basis: declared"
_OUTCOME = (
    "Source: m.gguf | Kind: artifact-content | Outcome: refused | "
    "Reason: over-new-limit | Reason-Class: limit"
)
_RECORD: dict[str, str] = {
    "asserter": "originator",
    "basis": "declared",
    "kind": "card",
    "source": "a.txt",
    "technique": "new-technique",
}


def _said(caplog: pytest.LogCaptureFixture, code: str = _WORD) -> list[str]:
    return [r.getMessage() for r in caplog.records if getattr(r, CODE_ATTR, "") == code]


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]


def _conflict(status: str, grade: str = "incompatible") -> str:
    candidate = {
        "asserter": "originator",
        "basis": "declared",
        "fragment": "f.json",
        "kind": "card",
        "slot": "version",
        "source": "a.txt",
        "status": "selected",
        "value": "1",
    }
    other = {**candidate, "status": status, "value": "2"}
    del other["slot"]
    return canonical_json(
        {
            "candidate": [candidate, other],
            "field": "license",
            "grade": [{"grade": grade, "pair": [0, 1]}],
            "kind": cm.CONFLICT_KIND,
            "rule": {"version": "new-rule"},
            "schema": cm.CONFLICT_SCHEMA,
        }
    )


def _outcomes(text: str) -> str:
    return canonical_json(
        {"kind": "fields", "schema": cm.FIELDS_SCHEMA_V2, "source_outcome": [text]}
    )


@pytest.mark.parametrize(
    ("statement", "words"),
    [
        (claims_statement(version=_RECORD), ["technique=new-technique"]),
        (_outcomes(_OUTCOME), ["reason=over-new-limit"]),
        (
            _conflict("new-status", "new-grade"),
            ["grade=new-grade", "rule=new-rule", "status=new-status"],
        ),
        (
            canonical_json(
                {
                    "kind": "fields",
                    "schema": cm.FIELDS_SCHEMA_V2,
                    "stand_in": {"version": "new-stand-in"},
                }
            ),
            ["stand_in=new-stand-in"],
        ),
    ],
    ids=["claim", "outcome", "conflict", "stand-in"],
)
def test_the_annotation_is_kept_as_written_and_said_once(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    statement: str,
    words: list[str],
) -> None:
    held = [element(), annotation(statement)]
    with caplog.at_level(logging.INFO):
        merged = merge(tmp_path, document("base"), [("f.json", held)])
    assert statement in merged.statements
    assert not _warnings(caplog)
    (line,) = _said(caplog)
    assert line.startswith("Merge: FILE=f.json ELEMENT=")
    assert line.endswith(
        f"{len(words)} word(s) this version does not know: " + (", ".join(words))
    )


def test_the_comment_claims_of_a_fragment_are_said_in_one_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    comment = "\n".join(
        [
            claim_line("name", f"{_CLAIM} | Method: new-method"),
            f"{_CLAIM} | Reason: over-new-limit",
            f"Source outcome/1: {_OUTCOME}",
        ]
    )
    held = [element(comment=comment)]
    with caplog.at_level(logging.INFO):
        merged = merge(tmp_path, document("base"), [("f.json", held)])
    kept = next(e for e in merged.elements.values() if e.get("name") == "p")
    assert kept["comment"] == comment
    (line,) = _said(caplog)
    assert line.endswith(
        "2 word(s) this version does not know: "
        + ("method=new-method, reason=over-new-limit")
    )


def test_old_new_and_repeated_forms_merge_the_same_every_time(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A legacy entry, a claim with a later word and the same claim again:
    nothing is lost or doubled, and a merge of the merged adds nothing."""
    legacy = "Metadata provenance: name: Source: a.txt"
    new = claim_line("name", f"{_CLAIM} | Method: parsed | Technique: new-technique")
    held = [
        element(comment=f"{legacy}\n{new}"),
        annotation(claims_statement(v=_RECORD)),
    ]
    fragments = [("a.json", held), ("b.json", held)]
    with caplog.at_level(logging.INFO):
        first = merge(tmp_path / "1", document("base"), fragments)
    assert len(_said(caplog)) == 2  # once for each fragment
    assert merge(tmp_path / "2", document("base"), fragments).text == first.text
    kept = next(e for e in first.elements.values() if e.get("name") == "p")
    assert kept["comment"].count("new-technique") == 1
    assert len(first.statements) == 1
    again = merge(tmp_path / "3", document("other"), [("m.json", first)])
    assert len(again.statements) == 1
    assert again.text.count("new-technique") == first.text.count("new-technique")


def test_many_words_are_counted_and_some_named(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    records = {f"f{i}": {**_RECORD, "technique": f"new-{i:02}"} for i in range(11)}
    held = [element(), annotation(claims_statement(**records))]
    with caplog.at_level(logging.INFO):
        merge(tmp_path, document("base"), [("f.json", held)])
    (line,) = _said(caplog)
    assert "11 word(s) this version does not know, among them: " in line
    assert "technique=new-09" in line and "new-10" not in line


@pytest.mark.parametrize(
    ("text", "dropped"),
    [
        (_OUTCOME.replace("over-new-limit", "over_new_limit"), True),
        (_OUTCOME.replace("over-new-limit", "several-texts"), True),
        (_OUTCOME.replace("artifact-content", "Card"), True),
        (_OUTCOME + " | Basis: measured", True),
    ],
    ids=["misspelt", "known-elsewhere", "bad-kind", "second-fault"],
)
def test_a_dropped_list_is_not_called_kept(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, text: str, dropped: bool
) -> None:
    held = [element(), annotation(_outcomes(text))]
    with caplog.at_level(logging.INFO):
        merged = merge(tmp_path, document("base"), [("f.json", held)])
    assert dropped == ("source_outcome" not in "".join(merged.statements))
    assert _said(caplog, "fragment-invalid/provenance")
    assert not _said(caplog)


def _with_default(graph: list[Any], **changed: Any) -> list[Any]:
    out: list[Any] = json.loads(json.dumps(graph))
    (record,) = [e for e in out if '"kind":"run"' in e.get("statement", "")]
    statement = json.loads(record["statement"])
    statement["default"]["verified_using"].update(changed)
    record["statement"] = canonical_json(statement)
    return out


def _write(folder: Path, *graphs: list[Any]) -> Path:
    folder.mkdir()
    for index, graph in enumerate(graphs):
        text = json.dumps({"@context": _CONTEXT, "@graph": graph})
        (folder / f"{index}.json").write_text(text, encoding="utf-8")
    return folder


@pytest.mark.parametrize(
    ("changed", "word", "written_out"),
    [
        ({"technique": "new-technique"}, "technique=new-technique", False),
        ({"basis": "new-basis"}, "basis=new-basis", False),
        ({"applies_to": ["file", "model", "new-kind"]}, "applies_to=new-kind", True),
    ],
    ids=["technique", "basis", "applies-to"],
)
def test_a_default_with_a_later_word_is_adopted_and_never_restated(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    changed: dict[str, Any],
    word: str,
    written_out: bool,
) -> None:
    """Two records of one run differ, so the elements leave both scopes and
    their hashes are written out: not those a default this version cannot
    read stood for."""
    out = tmp_path / "sbom.json"
    generate_wheel_sbom(_wheel(tmp_path / "d-1.0-py3-none-any.whl"), output_path=out)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    other = _with_default(graph, **changed)
    folder = _write(tmp_path / "in", graph, other)
    with caplog.at_level(logging.INFO):
        merged = generate_merged_sbom(folder)
    assert not _said(caplog, "fragment-invalid/provenance")
    (line,) = _said(caplog)
    assert line.endswith(f"does not know: {word}")
    assert next(iter(changed)) in merged
    records = [
        e["statement"]
        for e in json.loads(merged)["@graph"]
        if '"field":{"verified_using"' in e.get("statement", "")
    ]
    assert bool(records) is written_out
    assert generate_merged_sbom(folder) == merged


def test_a_statement_that_holds_no_word_says_nothing(
    caplog: pytest.LogCaptureFixture,
) -> None:
    known = canonical_json(
        {
            "schema": cm.FIELDS_SCHEMA_V2,
            "stand_in": {"v": "file-name-stem"},
            "source_outcome": [1],
        }
    )
    held = [spdx3.Annotation(statement=text) for text in (known, "[1]", "x")]
    with caplog.at_level(logging.INFO):
        say_later_words(held, "f.json")
    assert not caplog.records
    assert not default_words({"default": {"a": "x"}})
    assert not default_words({"default": []})


@pytest.mark.parametrize(
    ("technique", "unread"), [("new-technique", True), ("content-hash", False)]
)
def test_a_default_the_merged_document_already_holds_is_marked(
    tmp_path: Path, technique: str, unread: bool
) -> None:
    out = tmp_path / "sbom.json"
    generate_wheel_sbom(_wheel(tmp_path / "d-1.0-py3-none-any.whl"), output_path=out)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    graph = _with_default(graph, technique=technique)
    text = json.dumps({"@context": _CONTEXT, "@graph": graph}).encode()
    objects = spdx3.SHACLObjectSet()
    spdx3.JSONLDDeserializer().read(io.BytesIO(text), objects)
    reach = RunReach(objects.objects, None)
    assert bool(reach.unread) is unread
