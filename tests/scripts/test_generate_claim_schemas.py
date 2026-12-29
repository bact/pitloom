# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The schema files and term pages under
``working-docs/design/provenance-taxonomy/generated/`` are generated from
:mod:`pitloom.core.claim` by ``scripts/generate_claim_schemas.py``: the
files hold exactly what the script renders (bytes, LF, ASCII), ``--check``
says each stale, oversize or orphan file in one ``ERROR:`` line, and the
script stops when the code holds a key or a problem code it does not know.

See also: ``tests/scripts/test_claim_schemas_records.py`` (what the
schemas accept) and ``tests/scripts/test_claim_schemas_rules.py``.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
import re
import runpy
import subprocess  # nosec B404
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import CANDIDATE_OWN_KEYS
from tests.scripts import _claim_schemas as cs
from tests.scripts._json_schema_subset import keywords

pytestmark = pytest.mark.platform  # paths, line ends, a subprocess

gen = cs.gen
_FILES: dict[str, bytes] = gen.expected_files()
_STALE = "ERROR: {}: stale; run 'python scripts/generate_claim_schemas.py'"


def _lines(capsys: pytest.CaptureFixture[str]) -> list[str]:
    captured = capsys.readouterr()
    assert captured.out == ""
    return captured.err.splitlines()


def test_the_files_hold_what_the_script_renders(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert gen.run(gen.OUTPUT, check=True) == 0
    assert _lines(capsys) == []
    for name, wanted in _FILES.items():
        assert gen.OUTPUT.joinpath(*name.split("/")).read_bytes() == wanted, name


@pytest.mark.parametrize("seed", ["0", "4321"])
def test_check_passes_from_the_command_line_whatever_the_hash_seed(seed: str) -> None:
    done = subprocess.run(  # nosec B603
        [sys.executable, str(cs.SCRIPT), "--check"],
        cwd=cs.ROOT,
        # The checkout's own code, not an install of another checkout.
        env={
            **os.environ,
            "PYTHONHASHSEED": seed,
            "PYTHONPATH": str(cs.ROOT / "src"),
        },
        capture_output=True,
        check=False,
    )
    assert (done.returncode, done.stdout, done.stderr) == (0, b"", b"")


def test_a_file_is_ascii_with_lf_one_final_newline_and_no_date() -> None:
    assert len(_FILES) > 20
    for name, data in _FILES.items():
        text = data.decode("ascii")
        assert "\r" not in text and text.endswith("\n"), name
        assert not text.endswith("\n\n"), name
        assert gen.too_big(name, data) is None
        assert not re.search(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text), name
        if name.endswith(".md"):
            starts = [line for line in text.splitlines() if line.startswith("<")]
            assert len(starts) == 1 and starts[0].startswith("<!-- Generated"), name
            prose = [line for line in text.splitlines() if not line.startswith("|")]
            assert max(map(len, prose)) <= 80, name


def test_two_runs_give_the_same_bytes() -> None:
    assert gen.expected_files() == _FILES
    assert list(gen.expected_files()) == sorted(_FILES)


def test_write_then_check_then_stale_then_orphan(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "generated"
    assert gen.run(out, check=True) == 1  # nothing is there yet
    assert _lines(capsys) == [_STALE.format(name) for name in _FILES]
    assert not out.exists()

    assert gen.run(out, check=False) == 0
    assert _lines(capsys) == [f"INFO: {name}: updated" for name in _FILES]
    assert gen.run(out, check=False) == 0 and gen.run(out, check=True) == 0
    assert _lines(capsys) == []

    page = out / "terms" / "basis.md"
    page.write_bytes(page.read_bytes().replace(b"\n", b"\r\n"))
    (out / "terms" / "old.md").write_bytes(b"left over\n")
    assert gen.run(out, check=True) == 1
    orphan = "ERROR: terms/old.md: the script does not produce it; remove it"
    assert _lines(capsys) == [_STALE.format("terms/basis.md"), orphan]

    assert gen.run(out, check=False) == 1  # the orphan stays: no file is deleted
    assert _lines(capsys) == ["INFO: terms/basis.md: updated", orphan]
    assert page.read_bytes() == _FILES["terms/basis.md"]
    assert (out / "terms" / "old.md").is_file()


def test_an_oversize_file_is_refused_and_not_written(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    lines = {name: data.count(b"\n") for name, data in _FILES.items()}
    largest = max(lines, key=lambda name: lines[name])
    assert largest == cs.CONFLICT
    monkeypatch.setattr(gen, "MAX_LINES", lines[largest] - 1)
    assert gen.run(tmp_path, check=False) == 1
    (line,) = [line for line in _lines(capsys) if line.startswith("ERROR: ")]
    assert line.startswith(f"ERROR: {largest}: ") and "over" in line
    assert not (tmp_path / largest).exists()
    assert (tmp_path / "fields-1.schema.json").is_file()
    monkeypatch.setattr(gen, "MAX_LINES", 500)
    monkeypatch.setattr(gen, "MAX_BYTES", 14_000)
    assert gen.too_big("a", b"x" * 14_001) and gen.too_big("a", b"x" * 14_000) is None


def test_main_writes_by_default_and_checks_on_request(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gen, "OUTPUT", tmp_path / "out")
    monkeypatch.setattr(gen, "PUBLISHED", tmp_path / "site")
    every = len(_FILES) + len(gen.published_files())
    assert gen.main(["--check"]) == 1
    assert len(_lines(capsys)) == every
    assert gen.main([]) == 0 and gen.main(["--write"]) == 0
    assert gen.main(["--check"]) == 0
    assert len(_lines(capsys)) == every
    with pytest.raises(SystemExit):
        gen.main(["--check", "--write"])
    capsys.readouterr()


@pytest.mark.parametrize(
    ("folder", "name", "label"),
    [("out", "terms/basis.md", ""), ("site", "index.md", "docs/provenance/")],
    ids=["internal", "site"],
)
def test_main_says_what_is_wrong_in_either_folder(
    folder: str,
    name: str,
    label: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One folder alone being stale, or holding a file of any kind the script
    does not produce, fails the run; a line of the site's names it so."""
    monkeypatch.setattr(gen, "OUTPUT", tmp_path / "out")
    monkeypatch.setattr(gen, "PUBLISHED", tmp_path / "site")
    assert gen.main([]) == 0
    capsys.readouterr()

    page = tmp_path / folder / name
    wanted = page.read_bytes()
    page.write_bytes(b"old\n")
    assert gen.main(["--check"]) == 1
    assert _lines(capsys) == [_STALE.format(label + name)]
    page.write_bytes(wanted)

    left = tmp_path / folder / "old" / "1" / "schema.json"
    left.parent.mkdir(parents=True)
    left.write_bytes(b"{}\n")
    assert gen.main(["--check"]) == 1
    assert _lines(capsys) == [
        f"ERROR: {label}old/1/schema.json: the script does not produce it; remove it"
    ]
    left.unlink()

    monkeypatch.setattr(gen, "MAX_BYTES", 0)
    assert gen.main(["--check"]) == 1
    assert any(
        line.startswith(f"ERROR: {label}{name}: {len(wanted)} bytes")
        for line in _lines(capsys)
    )


def _technique(monkeypatch: pytest.MonkeyPatch, definition: str) -> None:
    """Give the first technique *definition*."""
    first = replace(cm.TECHNIQUES[0], definition=definition)
    monkeypatch.setattr(cm, "TECHNIQUES_BY_NAME", {first.name: first})


def test_a_character_outside_ascii_stops_the_script(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _technique(monkeypatch, "caf\u00e9")
    monkeypatch.setattr(gen, "OUTPUT", tmp_path)
    monkeypatch.setattr(gen, "PUBLISHED", tmp_path)
    assert gen.main([]) == 2
    (line,) = _lines(capsys)
    assert line.startswith("ERROR: terms/technique.md: a character outside ASCII")
    assert not list(tmp_path.iterdir())


def test_only_a_provisional_term_is_marked(monkeypatch: pytest.MonkeyPatch) -> None:
    path = "terms/change-kind.md"
    assert b"provisional" not in gen.expected_files()[path]
    monkeypatch.setattr(cm, "PROVISIONAL", frozenset({"split"}))
    page = gen.expected_files()[path].decode("ascii")
    rows = [row for row in page.splitlines() if row.startswith("| `")]
    marked = [row.split("`")[1] for row in rows if "| provisional |" in row]
    assert marked == ["split"] and len(rows) == len(cm.CHANGE_KINDS)


def test_a_definition_is_one_table_cell(monkeypatch: pytest.MonkeyPatch) -> None:
    _technique(monkeypatch, "a | b\nc")
    page = gen.expected_files()["terms/technique.md"].decode("ascii")
    name = cm.TECHNIQUES[0].name
    assert f"| `{name}` | `read` | a \\| b c |" in page


@pytest.mark.parametrize(
    ("name", "value", "said"),
    [
        (
            "FIELDS_STATEMENT_KEYS",
            cm.FIELDS_STATEMENT_KEYS | {"more"},
            "fields statement",
        ),
        ("OUTCOME_KEY_ORDER", (*cm.OUTCOME_KEY_ORDER, "More"), "source outcome"),
        ("KEY_ORDER", (*cm.KEY_ORDER, "More"), "claim record"),
        ("PROBLEM_CODES", {**cm.PROBLEM_CODES, "more": "R1"}, "problem code more"),
    ],
    ids=["key", "outcome-key", "claim-key", "code"],
)
def test_a_name_the_generator_does_not_know_stops_the_script(
    name: str,
    value: object,
    said: str,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cm, name, value)
    assert gen.main(["--check"]) == 2
    (line,) = _lines(capsys)
    assert line.startswith(f"ERROR: {said}") and "more" in line.lower()


def test_same_keys_says_a_key_only_one_side_has() -> None:
    parts = cs.part("parts")
    parts.same_keys("a record", ["a", "b"], {"b", "a"})
    with pytest.raises(ValueError, match="a record: .* disagree on b, c$"):
        parts.same_keys("a record", ["a", "b"], ["a", "c"])


def test_the_script_puts_the_repository_root_on_the_path_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = str(cs.ROOT)
    monkeypatch.setattr(sys, "path", [entry for entry in sys.path if entry != root])
    monkeypatch.setitem(sys.modules, "generate_claim_schemas", gen)
    assert cs.load().ROOT == cs.ROOT and sys.path[0] == root
    assert cs.load().ROOT == cs.ROOT and sys.path.count(root) == 1


_NAMED = ("properties", "$defs", "dependentRequired")


def _all_keywords(schema: object) -> set[str]:
    found: set[str] = set()
    if isinstance(schema, dict):
        for key, value in schema.items():
            inner = value.values() if key in _NAMED else [value]
            found |= {key} | {word for item in inner for word in _all_keywords(item)}
    elif isinstance(schema, list):
        found |= {word for item in schema for word in _all_keywords(item)}
    return found


def test_a_schema_names_its_draft_its_address_and_only_known_keywords() -> None:
    markers = {
        cs.FIELDS: cm.FIELDS_SCHEMA,
        cs.RUN: cm.RUN_SCHEMA,
        cs.CONFLICT: cm.CONFLICT_SCHEMA,
        cs.UNIFICATION: cm.SCHEMA_BASE + "unification/1",
        cs.ENRICHMENT: cm.SCHEMA_BASE + "enrichment/1",
        cs.ARTIFACT_METADATA: cm.SCHEMA_BASE + "artifact-metadata/1",
    }
    names = {name for name in _FILES if name.endswith(".json")}
    assert names == {*markers, cs.OUTCOME}
    for name in sorted(names):
        schema: dict[str, Any] = json.loads(_FILES[name])
        assert schema == cs.schema(name)
        assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
        assert "do not edit" in schema["$comment"]
        marker = markers.get(name)
        assert schema.get("$id") == (marker and marker + "/schema.json")
        assert name == cs.OUTCOME or schema["properties"]["schema"]["const"] == marker
        assert _all_keywords(schema) <= keywords()


def test_a_key_refuses_the_known_words_that_are_another_keys() -> None:
    claim = cs.schema(cs.FIELDS)["$defs"]["claim"]
    held = claim["properties"]
    reasons = {
        *cm.REASONS,
        *cm.VOCABULARIES["reason"],
        *cm.NO_CLAIM_REASONS,
        *cm.NO_CONCLUSION_REASONS,
    }
    word = {"$ref": "#/$defs/word"}
    for key in ("asserter", "basis", "kind"):
        assert held[key] == word, key
    (shut_out,) = cm.ELIGIBILITY_RULES
    assert held["rule"] == {**word, "not": {"const": shut_out}}
    assert held["change"]["items"] == word
    assert held["method"] == {**word, "not": {"const": cm.READ}}
    assert held["technique"] == {**word, "not": {"enum": [*cm.STAND_IN_TECHNIQUES]}}
    assert set(held["reason"]["not"]["enum"]) == reasons - set(cm.REASONS)
    assert set(held) == {key.lower().replace("-", "_") for key in cm.KEY_ORDER}
    assert claim["required"] == ["asserter", "basis"]
    assert claim["additionalProperties"] is False
    default = cs.schema(cs.RUN)["$defs"]["default"]
    assert default["required"] == ["applies_to", "asserter", "basis"]
    conflict = cs.schema(cs.CONFLICT)
    candidate = conflict["$defs"]["candidate"]["properties"]
    assert candidate["status"] == word
    assert candidate["eligibility_rule"]["not"]["enum"] == [
        *cm.SELECTION_RULES,
        *cm.CONCLUSION_RULES,
    ]
    assert set(candidate) == CANDIDATE_OWN_KEYS | set(claim["properties"])
    # Each key of the claim as in a claim, but the reasons a candidate has.
    own = {*CANDIDATE_OWN_KEYS, "reason"}
    assert {k: v for k, v in candidate.items() if k not in own} == {
        k: v for k, v in claim["properties"].items() if k not in own
    }
    naming = set(cm.NAMING_NO_CLAIM_REASONS)
    assert set(candidate["reason"]["not"]["enum"]) == reasons - naming
    nothing = conflict["properties"]["no_conclusion"]["not"]["enum"]
    assert set(nothing) == reasons - set(cm.NO_CONCLUSION_REASONS)


def test_an_outcome_is_refused_only_what_the_check_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    outcome = cs.part("outcome")
    # The patterns of Reason-Class have their own test
    # (tests/core/claim/test_reason_class_written.py).
    monkeypatch.setattr(outcome, "_wrong_class", list)
    assert len(outcome.source_outcome()["not"]["anyOf"]) > len(cm.OUTCOMES)
    monkeypatch.setattr(cm, "outcome_problems", lambda _outcome: ())
    # A line break is refused whatever the check says.
    assert outcome.source_outcome()["not"] == {"anyOf": [{"pattern": "[\\n\\r]"}]}


def test_no_term_is_left_with_no_definition() -> None:
    terms = cs.part("terms")
    found = terms.vocabularies()
    assert terms.undefined() == []
    total = sum(len(vocabulary.terms) for vocabulary in found)
    page = _FILES["terms/README.md"].decode("ascii")
    assert f"{total} terms of {len(found)} vocabularies" in page
    front = _FILES["README.md"].decode("ascii")
    assert f"{total} terms; 0 with no definition in the code." in front


def test_a_term_with_no_definition_is_counted(monkeypatch: pytest.MonkeyPatch) -> None:
    terms = cs.part("terms")
    monkeypatch.setattr(terms, "DEFINITIONS", {})
    missing = terms.undefined()
    found = terms.vocabularies()
    assert len(missing) == sum(len(vocabulary.undefined) for vocabulary in found)
    assert {name for name, _ in missing}.isdisjoint({"technique"})
    assert ("basis", cm.BASES[0]) in missing
    page = gen.expected_files()["terms/basis.md"].decode("ascii")
    assert f"{len(cm.BASES)} with no definition in the code." in " ".join(page.split())


def test_the_script_runs_as_a_program(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "argv", [str(cs.SCRIPT), "--check"])
    with pytest.raises(SystemExit) as stopped:
        runpy.run_path(str(cs.SCRIPT), run_name="__main__")
    assert stopped.value.code == 0 and _lines(capsys) == []
