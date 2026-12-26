# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A lone surrogate in a provenance statement of a fragment, JSON in a string
(``"note": "\\ud800"``), is written as text, as one in the fragment's own JSON
is: the merge goes on, and says it once.

See also: tests/assemble/test_fragments_read_stages.py (the fragment's own)
and tests/assemble/test_lone_surrogates.py (the output).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom, generate_model_sbom
from pitloom.assemble.spdx3._fragments_read import _escape_statement, parse_fragment
from pitloom.core.claim import SCHEMA_BASE

pytestmark = pytest.mark.platform  # fragment files on disk

_GGUF = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "aimodels"
    / "gguf"
    / "stories260K.gguf"
)
_LONE = "\ud800"
_AS_TEXT = "\\ud800"

Statement = dict[str, Any]


def _in_default(statement: Statement) -> None:
    next(iter(statement["default"].values()))["note"] = f"seen {_LONE}"


def _in_scope(statement: Statement) -> None:
    statement["scope"].setdefault("element", []).append(f"urn:{_LONE}")


def _in_claim(statement: Statement) -> None:
    next(iter(statement["field"].values()))["note"] = f"seen {_LONE}"


def _in_key(statement: Statement) -> None:
    fields = statement["field"]
    fields[f"zz{_LONE}"] = fields[next(iter(fields))]


def _model(tmp_path: Path) -> dict[str, Any]:
    out = tmp_path / "model.json"
    generate_model_sbom(_GGUF, output_path=out, offline=True)
    document: dict[str, Any] = json.loads(out.read_text(encoding="utf-8"))
    return document


@pytest.mark.parametrize("marked", ["a.json", "z.json"], ids=["first", "last"])
@pytest.mark.parametrize(
    ("kind", "change"),
    [
        pytest.param("run", _in_default, id="run-default"),
        pytest.param("run", _in_scope, id="run-scope"),
        pytest.param("fields", _in_claim, id="claim"),
        pytest.param("fields", _in_key, id="field-name"),
    ],
)
def test_a_merge_writes_it_as_text(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    kind: str,
    change: Callable[[Statement], None],
    marked: str,
) -> None:
    """In either place: the elements of both files are merged."""
    plain = _model(tmp_path)
    folder = tmp_path / "in"
    folder.mkdir()
    (folder / "m.json").write_text(json.dumps(plain), encoding="utf-8")
    note = next(
        e
        for e in plain["@graph"]
        if e["type"] == "Annotation" and f'"kind":"{kind}"' in e["statement"]
    )
    statement = json.loads(note["statement"])
    change(statement)
    note["statement"] = json.dumps(statement)
    assert _AS_TEXT in note["statement"]
    (folder / marked).write_text(json.dumps(plain), encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = json.loads(generate_merged_sbom(folder))["@graph"]
    kinds = {e["type"] for e in graph}
    assert {e["type"] for e in plain["@graph"]} <= kinds
    said = [
        r
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "text-malformed"
    ]
    assert len(said) == 1 and marked in said[0].getMessage()
    if change is not _in_scope:  # an id outside the file is left out of a scope
        read = [json.loads(e["statement"]) for e in graph if e["type"] == "Annotation"]
        assert any(_AS_TEXT in _strings(one) for one in read)


def _strings(value: object) -> str:
    """Every string of *value*, keys too, joined."""
    if isinstance(value, dict):
        return " ".join(k + " " + _strings(v) for k, v in value.items())
    if isinstance(value, list):
        return " ".join(map(_strings, value))
    return str(value)


@pytest.mark.parametrize(
    "statement",
    [
        pytest.param('{"note": "\\ud800"}', id="other-tool"),
        pytest.param('["\\ud800"]', id="list"),
        pytest.param('"\\ud800', id="not-json"),
        pytest.param("[" * 100_000 + '"\\ud800"', id="too-deep"),
        pytest.param("%s", id="pair"),
        pytest.param(None, id="absent"),
    ],
)
def test_any_other_statement_stays_as_written(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, statement: str | None
) -> None:
    """Another tool's JSON, text that is not JSON, and a surrogate pair, which
    is one character."""
    plain = _model(tmp_path)
    note = next(e for e in plain["@graph"] if e["type"] == "Annotation")
    if statement is None:
        del note["statement"]
    else:
        pair = note["statement"].replace("{", '{"note": "\\ud83d\\ude00", ', 1)
        note["statement"] = pair if statement == "%s" else statement
    written = note.get("statement")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        objects = parse_fragment(json.dumps(plain).encode(), file="f.json").objects
    found = objects.find_by_id(note["spdxId"])
    assert isinstance(found, spdx3.Annotation)
    assert found.statement == written
    assert "surrogate" not in caplog.text


@pytest.mark.parametrize(
    ("written", "shown"),
    [
        pytest.param(r"\ud800", r"\\ud800", id="high"),
        pytest.param(r"\uDFFF", r"\\udfff", id="low-upper-case"),
        pytest.param(r"\udc00\ud800", r"\\udc00\\ud800", id="reversed-pair"),
        pytest.param(r"\ud83d\ude00\ud83d", r"\ud83d\ude00\\ud83d", id="after-a-pair"),
        pytest.param(r"\\\ud800", r"\\\\ud800", id="after-a-backslash"),
        pytest.param(r"\\ud800", None, id="text"),
        pytest.param(r"\uD83D\uDE00", None, id="upper-case-pair"),
        pytest.param(r"\ud7ff\ue000", None, id="no-surrogate"),
    ],
)
def test_only_the_escape_changes(written: str, shown: str | None) -> None:
    """The numbers, spacing and key order of the statement stay."""
    form = '{"z": 1.0, "schema": "%s", "a": 12345678901234567890, "n": "%s"}'
    schema = f"{SCHEMA_BASE}fields/2"
    found = _escape_statement(form % (schema, written))
    assert found == (None if shown is None else form % (schema, shown))
    if found is not None:
        json.dumps(json.loads(found), ensure_ascii=False).encode("utf-8")


def test_a_nested_statement_is_changed_too() -> None:
    """Past the depth a copy of the value recurses to; the merge reads it."""
    form = '{"schema": "' + SCHEMA_BASE + 'run/1", "n": ' + "[" * 600 + '"%s"'
    form += "]" * 600 + "}"
    assert _escape_statement(form % r"\ud800") == form % r"\\ud800"


def test_one_in_the_fragment_and_one_in_a_statement(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Both are written as text, and said once."""
    plain = _model(tmp_path)
    note = next(
        e
        for e in plain["@graph"]
        if e["type"] == "Annotation" and '"kind":"run"' in e["statement"]
    )
    statement = json.loads(note["statement"])
    _in_default(statement)
    note["statement"] = json.dumps(statement)
    note["comment"] = _LONE
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        objects = parse_fragment(json.dumps(plain).encode(), file="f.json").objects
    found = objects.find_by_id(note["spdxId"])
    assert isinstance(found, spdx3.Annotation)
    assert found.comment == _AS_TEXT
    assert _AS_TEXT in _strings(json.loads(str(found.statement)))
    assert caplog.text.count("lone surrogates written") == 1
