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
from pitloom.assemble.spdx3._fragments_later_words import LaterWords
from pitloom.assemble.spdx3._run_record_check import default_words
from pitloom.assemble.spdx3._run_record_merge import RunReach
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json
from pitloom.core.config import FragmentConfig
from pitloom.logging_config import CODE_ATTR
from tests._license_graph import fragment_graph, write_fragment
from tests._merge_conflicts import (
    ELEMENT,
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


def _about(obj: spdx3.SHACLObject) -> str:
    return str(getattr(obj, "subject", None) or getattr(obj, "spdxId", None))


def _say_words(*held: spdx3.SHACLObject) -> None:
    """The lines on *held*, a fragment merged as it is."""
    words = LaterWords()
    words.open_fragment(held, "f.json", {})
    words.say(held, _about, Path())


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
        second = merge(tmp_path / "2", document("base"), fragments)
    assert second.text == first.text
    assert len(_said(caplog)) == 4  # another folder's are other fragments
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
    "text",
    [
        _OUTCOME.replace("over-new-limit", "over_new_limit"),
        _OUTCOME.replace("over-new-limit", "several-texts"),
        _OUTCOME.replace("artifact-content", "Card"),
        _OUTCOME + " | Basis: measured",
    ],
    ids=["misspelt", "known-elsewhere", "bad-kind", "second-fault"],
)
def test_a_dropped_list_is_not_called_kept(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, text: str
) -> None:
    held = [element(), annotation(_outcomes(text))]
    with caplog.at_level(logging.INFO):
        merged = merge(tmp_path, document("base"), [("f.json", held)])
    assert "source_outcome" not in "".join(merged.statements)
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


def _written_out(merged: str) -> list[str]:
    return [
        e["statement"]
        for e in json.loads(merged)["@graph"]
        if '"field":{"verified_using"' in e.get("statement", "")
    ]


def _sbom(tmp_path: Path) -> list[Any]:
    out = tmp_path / "sbom.json"
    generate_wheel_sbom(_wheel(tmp_path / "d-1.0-py3-none-any.whl"), output_path=out)
    graph: list[Any] = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    return graph


_UNWRITTEN = "no entry written for some of their values"
_HAS_ENTRY = "any value a default stood for has an entry of its own"


@pytest.mark.parametrize(
    ("changed", "word"),
    [
        ({"technique": "new-technique"}, "technique=new-technique"),
        ({"basis": "new-basis"}, "basis=new-basis"),
        ({"applies_to": ["file", "model", "new-kind"]}, "applies_to=new-kind"),
    ],
    ids=["technique", "basis", "applies-to"],
)
def test_a_default_with_a_later_word_leaves_what_a_readable_one_covers(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    changed: dict[str, Any],
    word: str,
) -> None:
    """Two records of one run differ, so the elements leave both scopes and
    the hashes the readable default stood for are written out."""
    graph = _sbom(tmp_path)
    folder = _write(tmp_path / "in", graph, _with_default(graph, **changed))
    with caplog.at_level(logging.INFO):
        merged = generate_merged_sbom(folder)
    assert not _said(caplog, "fragment-invalid/provenance")
    (line,) = _said(caplog)
    assert line.endswith(f"does not know: {word}")
    # The line names the record by the id the fragment gives it.
    (given,) = [e["spdxId"] for e in graph if '"kind":"run"' in e.get("statement", "")]
    assert f"ELEMENT={given}:" in line
    assert word.partition("=")[2] in merged
    (differ,) = _said(caplog, "fragment-conflict/run-record")
    assert _HAS_ENTRY in differ
    records = _written_out(merged)
    assert records
    assert all("content-hash" in one for one in records)
    assert generate_merged_sbom(folder) == merged


def test_hashes_only_unread_defaults_stood_for_are_not_restated(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    graph = _with_default(_sbom(tmp_path), technique="new-technique")
    other = _with_default(graph, technique="other-technique")
    folder = _write(tmp_path / "in", graph, other)
    with caplog.at_level(logging.INFO):
        merged = generate_merged_sbom(folder)
    # The wheel's own entry, and no other.
    stated = _written_out(json.dumps({"@graph": graph}))
    assert _written_out(merged) == stated and len(stated) == 1
    # One line for the element that has an entry of its own, one for the rest.
    entered, unwritten = _said(caplog, "fragment-conflict/run-record")
    assert _HAS_ENTRY in entered and "#File-" in entered
    assert _UNWRITTEN in unwritten and _HAS_ENTRY not in unwritten


def _run_of(technique: str) -> dict[str, Any]:
    statement = {
        "schema": cm.RUN_SCHEMA,
        "kind": "run",
        "setting": {},
        "scope": {"element": [ELEMENT]},
        "default": {
            "verified_using": {
                "applies_to": ["file"],
                "asserter": "sbom-tool",
                "basis": "measured",
                "method": "derived",
                "technique": technique,
            }
        },
    }
    return annotation(canonical_json(statement), name=f"R-{technique}")


@pytest.mark.parametrize("first", ["content-hash", "new-technique"])
def test_a_fold_writes_out_the_hash_the_readable_default_stood_for(
    tmp_path: Path, first: str
) -> None:
    held = {
        "content-hash": ("sha256", "a" * 64),
        "new-technique": ("sha512", "b" * 128),
    }
    order = [first, *(set(held) - {first})]
    fragments = []
    for technique in order:
        algorithm, value = held[technique]
        digest = {"type": "Hash", "algorithm": algorithm, "hashValue": value}
        held_file = element("software_File", verifiedUsing=[digest])
        fragments.append((f"{technique}.json", [held_file, _run_of(technique)]))
    merged = merge(tmp_path, document("base"), fragments)
    (written,) = _written_out(merged.text)
    assert "a" * 64 in written
    assert "b" * 128 not in written


@pytest.mark.parametrize("key", ["asserter", "basis", "kind", "method"])
def test_a_record_with_a_later_word_in_agrees_is_not_written_anew(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, key: str
) -> None:
    first = {
        "asserter": "originator",
        "basis": "declared",
        "fragment": "x.json",
        "kind": "card",
        "slot": "version",
        "source": "a.txt",
        "status": "selected",
        "value": "1",
    }
    second = {**first, "source": "b.txt", "status": "passed-over", "value": "2"}
    del second["slot"]
    first["agrees"] = [{"source": "z", key: "new-word"}]  # type: ignore[assignment]
    statement = canonical_json(
        {
            "candidate": [first, second],
            "field": "version",
            "kind": cm.CONFLICT_KIND,
            "rule": {"version": "source-order"},
            "schema": cm.CONFLICT_SCHEMA,
        }
    )
    held = [element(software_packageVersion="1"), annotation(statement)]
    write_fragment(tmp_path / "f.json", fragment_graph(held))
    held = [element(software_packageVersion="3")]
    write_fragment(tmp_path / "g.json", fragment_graph(held))
    base = document("base")
    with caplog.at_level(logging.INFO):
        configs = [FragmentConfig(path=name) for name in ("f.json", "g.json")]
        merge_fragments(tmp_path, configs, base)
    # Kept as it is, beside the record of this merge.
    graph = json.loads(base.to_json())["@graph"]
    assert statement in [e.get("statement") for e in graph]
    assert not _said(caplog, "claim-invalid/agreeing-source")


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
        _say_words(*held)
    assert not caplog.records
    assert not default_words({"default": {"package_url": "x"}}, "package_url")
    assert not default_words({"default": []}, "package_url")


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
    fields = {field for _, field in reach.covered}
    assert ("verified_using" in fields) is not unread
    assert "package_url" in fields  # its default is read whole
