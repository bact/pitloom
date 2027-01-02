# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment's malformed list of source outcomes is dropped at the merge,
the rest of its statement kept, with one ``fragment-invalid/provenance``
line per fragment; a valid one is kept as it is; the merge and a re-merge
give the same bytes.

See also: tests/assemble/test_model_source_outcome.py (the outcome through
a merge), src/pitloom/assemble/spdx3/_fragments_outcomes.py.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom, generate_wheel_sbom
from pitloom.assemble.spdx3._fragments_comment import said_once
from pitloom.assemble.spdx3._fragments_props import _comment_separator, _joined
from pitloom.assemble.spdx3._provenance_comment import SOURCE_OUTCOME_COMMENT_PREFIX
from pitloom.assemble.spdx3._run_record_write_out import _with_comment_claim
from pitloom.core.creation import CreationMetadata
from pitloom.logging_config import CODE_ATTR
from tests._wheel_models import write_model_wheel

pytestmark = pytest.mark.platform  # wheels and fragments on disk

_GGUF = Path(__file__).resolve().parents[1] / "fixtures" / "aimodels" / "gguf"
_FIXED = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
_GATED = (
    "Source: m.gguf | Kind: artifact-content | Outcome: refused | "
    "Reason: reader-not-run | Reason-Class: policy"
)
_NAME_TECHNIQUE = "file-name-stem"
_CODE = "fragment-invalid/provenance"


@pytest.fixture(name="fragment", scope="module")
def _fragment(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """A gated wheel's SBOM, as JSON."""
    folder = tmp_path_factory.mktemp("wheel")
    data = (_GGUF / "stories260K.gguf").read_bytes()
    wheel = write_model_wheel(folder, {"demo/m.gguf": data}, tags=("py3-none-any",))
    sbom = generate_wheel_sbom(wheel, offline=True, creation_metadata=_FIXED)
    loaded: dict[str, Any] = json.loads(sbom)
    return loaded


def _model_statement(graph: list[dict[str, Any]]) -> dict[str, Any]:
    """The statement of the model's ``fields`` Annotation of *graph*."""
    (model,) = [e["spdxId"] for e in graph if e["type"] == "ai_AIPackage"]
    found = [e for e in graph if e["type"] == "Annotation" and e["subject"] == model]
    found.sort(key=lambda e: str(e["spdxId"]))
    statement: dict[str, Any] = json.loads(found[0]["statement"])
    return statement


def _with(
    fragment: dict[str, Any], value: object, folder: Path, extra: object = None
) -> Path:
    """*fragment* with *value* as its model's ``source_outcome``, written
    alone in *folder*, with two more Annotations on the model: one whose
    statement is no JSON, one whose ``source_outcome`` is *extra* (none:
    without the key)."""
    copy = json.loads(json.dumps(fragment))
    graph = copy["@graph"]
    (model,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    (own,) = [e for e in graph if e.get("subject") == model["spdxId"]]
    statement = json.loads(own["statement"])
    other = dict(statement)
    statement["source_outcome"] = value
    own["statement"] = json.dumps(statement, sort_keys=True)
    if extra is not None:
        other["source_outcome"] = extra
    ids = own["spdxId"].split("#")[0] + "#Annotation-fields-9"
    graph.append({**own, "spdxId": f"{ids}0", "statement": "x"})
    text = json.dumps(other, sort_keys=True)
    graph.append({**own, "spdxId": f"{ids}1", "statement": text})
    folder.mkdir()
    (folder / "f.json").write_text(json.dumps(copy), encoding="utf-8")
    return folder


def _merge(folder: Path, caplog: pytest.LogCaptureFixture) -> tuple[str, list[str]]:
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        merged = generate_merged_sbom(folder)
    lines = [
        r.getMessage() for r in caplog.records if getattr(r, CODE_ATTR, None) == _CODE
    ]
    return merged, lines


_MISSING_KIND = (
    "Source: m.gguf | Outcome: refused | Reason: reader-not-run | Reason-Class: policy"
)


@pytest.mark.parametrize(
    "value",
    [
        _GATED,
        5,
        {"a": _GATED},
        [],
        [1],
        [_GATED, _GATED],
        [_GATED.replace("reader-not-run", "over_cap")],
        [_GATED.replace("refused", "used")],
        [_MISSING_KIND],
        [_GATED + " | Basis: measured"],
        ["Source: m.gguf"],
    ],
    ids=[
        "string",
        "number",
        "object",
        "empty",
        "not-strings",
        "duplicate",
        "unknown-reason",
        "used-with-reason",
        "no-kind",
        "claim-key",
        "no-outcome",
    ],
)
def test_a_malformed_list_is_dropped_once_per_fragment(
    fragment: dict[str, Any],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    value: object,
) -> None:
    """The list goes, the name's entry stays; one line names the
    Annotation; the merge and a re-merge are stable."""
    merged, lines = _merge(_with(fragment, value, tmp_path / "in"), caplog)
    graph = json.loads(merged)["@graph"]
    statement = _model_statement(graph)
    assert "source_outcome" not in statement
    assert statement["field"]["name"]["technique"] == _NAME_TECHNIQUE
    (line,) = lines
    assert line.startswith("Merge: FILE=f.json ELEMENT=https://spdx.org/spdxdocs/")
    assert line.endswith(
        # Annotation-fields-1 is the package's own: its METADATA claims, kept at minimal
        "#Annotation-fields-2: source outcomes malformed in 1 provenance statement(s) "
        "of the fragment; dropped from each, the rest kept"
    )
    assert merged == _merge(tmp_path / "in", caplog)[0]
    again = tmp_path / "again"
    again.mkdir()
    (again / "m.json").write_text(merged, encoding="utf-8")
    remerged, relines = _merge(again, caplog)
    assert remerged == _merge(again, caplog)[0]
    assert not [line for line in relines if "source outcomes" in line]
    assert "source_outcome" not in _model_statement(json.loads(remerged)["@graph"])


def test_a_valid_list_is_kept_as_it_is(
    fragment: dict[str, Any], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    merged, lines = _merge(_with(fragment, [_GATED], tmp_path / "in"), caplog)
    assert lines == []
    statement = _model_statement(json.loads(merged)["@graph"])
    assert statement["source_outcome"] == [_GATED]


def test_two_malformed_lists_of_a_fragment_are_said_once(
    fragment: dict[str, Any], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = _with(fragment, 5, tmp_path / "in", extra=[1])
    merged, lines = _merge(folder, caplog)
    (line,) = lines
    assert "#Annotation-fields-2: source outcomes malformed in 2 provenance" in line
    statements = [
        e["statement"]
        for e in json.loads(merged)["@graph"]
        if e["type"] == "Annotation"
    ]
    # Both lists go from the statements; the comment is not checked.
    assert not [s for s in statements if "source_outcome" in s]


def test_a_written_out_hash_goes_before_the_outcomes() -> None:
    """The merge's written-out ``verified_using`` claim is on a claims line
    of its own, before the source outcomes' lines, the writer's order
    (fields lines, then outcomes); with none, last."""
    outcome = f"Source outcome/1: {_GATED}"
    line = "Metadata provenance/1: a: Source: x"
    found = _with_comment_claim(f"{line}\n{outcome}", "verified_using", "Source: y")
    assert found == (
        f"{line}\nMetadata provenance/1: verified_using: Source: y\n{outcome}"
    )
    old = "Metadata provenance: b: Source: z"
    added = _with_comment_claim(
        f"{old}\n{outcome}\n{outcome}", "verified_using", "Source: y"
    )
    assert added == (
        f"{old}\nMetadata provenance/1: verified_using: Source: y\n{outcome}\n{outcome}"
    )
    assert _with_comment_claim(old, "verified_using", "Source: y") == (
        f"{old}\nMetadata provenance/1: verified_using: Source: y"
    )


def test_a_comment_line_is_kept_as_read(
    fragment: dict[str, Any], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The comment form is not checked at a merge, its outcomes as its
    claims: a malformed source outcome's line, like a malformed claim
    entry, is copied as read, with no line (an open point)."""
    copy = json.loads(json.dumps(fragment))
    (model,) = [e for e in copy["@graph"] if e["type"] == "ai_AIPackage"]
    model["comment"] = (
        "Metadata provenance/1: parameter_count: Source: x | Basis: nonsense\n"
        "Source outcome/1: Source: m.gguf | Outcome: used | Reason: reader-not-run"
        " | Reason-Class: policy"
    )
    folder = tmp_path / "in"
    folder.mkdir()
    (folder / "f.json").write_text(json.dumps(copy), encoding="utf-8")
    merged, lines = _merge(folder, caplog)
    (out,) = [e for e in json.loads(merged)["@graph"] if e["type"] == "ai_AIPackage"]
    assert out["comment"] == model["comment"]
    assert lines == []


def test_a_merged_comment_keeps_one_of_each_outcome_line() -> None:
    """Two comments joined keep a source outcome's line whole: the join is
    a line break after or before one; an outcome line given twice is kept
    once, another kept, in order."""
    one = f"Source outcome/1: {_GATED}"
    two = "Source outcome/1: " + _GATED.replace("reader-not-run", "access-denied")
    assert _comment_separator(f"prose\n{one}", "more prose") == "\n"
    assert _comment_separator("prose", one) == "\n"
    assert _comment_separator("prose", "more prose") == "; "
    joined = f"{one}\nprose\n{one}\n{two}"
    assert said_once(joined) == f"{one}\nprose\n{two}"


def test_an_outcome_line_is_merged_whole() -> None:
    """A ``"; "`` in its note parts nothing: two lines that differ after it
    are both kept as written, the same one once."""
    one, two = (
        f"{SOURCE_OUTCOME_COMMENT_PREFIX}{_GATED} | Note: scan; {count} more files"
        for count in (2, 15)
    )
    both = f"{one}\n{two}"
    assert one != two and "; " in one
    assert _joined(one, two) == both
    assert _joined(both, two) == both
    assert _joined("a; b", f"b; c\n{one}") == f"a; b; c\n{one}"
