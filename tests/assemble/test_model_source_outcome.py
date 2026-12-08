# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model file not read records why, as a source outcome, in the forms
``provenance.format`` asks for and at every ``detail``; the outcome
survives a merge and a re-merge, byte for byte; a hostile file name is
escaped in both forms; the credential scan reads it.

See also: tests/assemble/test_trust_model_files.py and
tests/assemble/test_scan_model_usage_wheel.py (every wheel surface),
tests/extract/scanner/test_scanner_source_outcome.py (the scanner).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom, generate_wheel_sbom
from pitloom.assemble.spdx3.provenance import emit_provenance
from pitloom.core.claim import SourceOutcome, SourceRef
from pitloom.core.creation import CreationMetadata
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export._spdx3_credentials import GraphFinding, find_graph_credentials
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.assemble.conftest import _make_ci, _make_subject

pytestmark = pytest.mark.platform  # wheels and fragments on disk

_GGUF = Path(__file__).resolve().parents[1] / "fixtures" / "aimodels" / "gguf"
_FIXED = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
_CAPPED = (
    "Source: m.gguf | Kind: artifact-content | Outcome: refused | "
    "Reason: over-model-extract-size"
)
_GATED = (
    "Source: m.gguf | Kind: artifact-content | Outcome: refused | "
    "Reason: reader-not-run"
)


def _sbom(
    folder: Path,
    *,
    capped: bool,
    member: str = "demo/m.gguf",
    name: str = "demo",
    **kw: Any,
) -> str:
    """The SBOM of a wheel *name* holding the GGUF fixture as *member*:
    over a one-byte cap (read trusted), or gated (the default readers)."""
    data = (_GGUF / "stories260K.gguf").read_bytes()
    wheel = write_model_wheel(folder, {member: data}, name=name)
    return generate_wheel_sbom(
        wheel,
        offline=True,
        creation_metadata=_FIXED,
        trust_model_files=capped,
        max_model_extract_bytes=1 if capped else None,
        **kw,
    )


def _one(findings: list[GraphFinding]) -> GraphFinding:
    """The one finding of *findings*."""
    assert len(findings) == 1, findings
    return findings[0]


def _graph(sbom: str) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return graph


def _model(sbom: str) -> dict[str, Any]:
    (model,) = [e for e in _graph(sbom) if e["type"] == "ai_AIPackage"]
    return model


def _statement(sbom: str) -> dict[str, Any]:
    """The model's ``fields`` statement (there is one)."""
    model = _model(sbom)["spdxId"]
    (found,) = [
        json.loads(e["statement"])
        for e in _graph(sbom)
        if e["type"] == "Annotation"
        and e["subject"] == model
        and '"kind":"fields"' in e["statement"]
    ]
    statement: dict[str, Any] = found
    return statement


@pytest.mark.parametrize(
    ("capped", "outcome"), [(True, _CAPPED), (False, _GATED)], ids=["cap", "gate"]
)
def test_the_record_is_written_in_both_forms(
    tmp_path: Path, capped: bool, outcome: str
) -> None:
    """The literal record: one string of the list ``source_outcome``, beside
    the name's ``legacy`` entry, and one entry of the ``/2`` comment line."""
    sbom = _sbom(tmp_path, capped=capped)
    assert _statement(sbom) == {
        "kind": "fields",
        "legacy": {"name": {"method": "file_name_stem", "source": "Pitloom generator"}},
        "schema": "https://bact.github.io/pitloom/provenance/fields/2",
        "source_outcome": [outcome],
    }
    assert _model(sbom)["comment"] == (
        "Metadata provenance: name: Source: Pitloom generator | "
        "Method: file_name_stem\n"
        f"Metadata provenance/2: source_outcome: {outcome}"
    )


@pytest.mark.parametrize(
    ("fmt", "detail", "in_statement", "in_comment"),
    [
        ("both", "minimal", True, True),
        ("annotation", "full", True, False),
        ("comment", "minimal", False, True),
    ],
)
def test_the_forms_and_detail_levels_keep_it(
    tmp_path: Path, fmt: str, detail: str, in_statement: bool, in_comment: bool
) -> None:
    """Every form ``provenance.format`` asks for holds it; ``minimal`` drops
    no outcome."""
    config = ProvenanceConfig(format=fmt, detail=detail)
    sbom = _sbom(tmp_path, capped=False, provenance=config)
    statements = [e["statement"] for e in _graph(sbom) if e["type"] == "Annotation"]
    assert any(_GATED in s for s in statements) == in_statement
    assert (_GATED in _model(sbom).get("comment", "")) == in_comment


def test_an_outcome_alone_is_written(tmp_path: Path) -> None:
    """An element with no other provenance entry still records its
    outcome, in both forms; with neither, nothing is written."""
    del tmp_path
    outcome = SourceOutcome(
        source=SourceRef(label="m.gguf", kind="artifact-content"),
        outcome="refused",
        reason="reader-not-run",
    )
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    package = _make_subject(exporter, ci)
    assert emit_provenance(package, {}, ci, "d", "u", exporter) is None
    annotation = emit_provenance(
        package, {}, ci, "d", "u", exporter, source_outcome=[outcome]
    )
    assert annotation is not None
    assert json.loads(str(annotation.statement))["source_outcome"] == [_GATED]
    assert package.comment == f"Metadata provenance/2: source_outcome: {_GATED}"


def test_a_hostile_member_name_is_escaped_in_both_forms(tmp_path: Path) -> None:
    """A ``|`` cannot forge a segment, a ``;`` an entry, a bidi control
    reorder the line: each is written as its escape or ``/``."""
    sbom = _sbom(tmp_path, capped=False, member="demo/a|b;c\u202e.gguf")
    (text,) = _statement(sbom)["source_outcome"]
    assert text == (
        "Source: a/b;c\\u202e.gguf | Kind: artifact-content | Outcome: refused | "
        "Reason: reader-not-run"
    )
    comment = _model(sbom)["comment"]
    assert comment.endswith(
        "source_outcome: Source: a/b\\u003bc\\u202e.gguf | Kind: artifact-content "
        "| Outcome: refused | Reason: reader-not-run"
    )
    assert "\u202e" not in comment + text


def test_a_merge_and_a_re_merge_keep_both_outcomes(tmp_path: Path) -> None:
    """Two wheels' SBOMs merged keep each model's outcome, in both forms;
    the merged SBOM merged again with one of its inputs keeps them once;
    the same inputs give the same bytes; every SBOM validates (schema and
    SHACL, offline)."""
    first, second = tmp_path / "f1", tmp_path / "f2"
    first.mkdir()
    (first / "a.json").write_text(
        _sbom(tmp_path / "a", capped=True, name="alpha"), encoding="utf-8"
    )
    (first / "b.json").write_text(
        _sbom(tmp_path / "b", capped=False, name="beta"), encoding="utf-8"
    )
    merged = generate_merged_sbom(first)
    assert merged == generate_merged_sbom(first)
    for outcome in (_CAPPED, _GATED):
        assert merged.count(outcome) == 2, outcome
    second.mkdir()
    (second / "merged.json").write_text(merged, encoding="utf-8")
    shutil.copy(first / "a.json", second / "again.json")
    again = generate_merged_sbom(second)
    for outcome in (_CAPPED, _GATED):
        assert again.count(outcome) == 2, outcome
    (tmp_path / "again.json").write_text(again, encoding="utf-8")
    assert_spdx3_valid(
        first / "a.json",
        first / "b.json",
        second / "merged.json",
        tmp_path / "again.json",
    )


def test_the_credential_scan_reads_both_forms_alike(tmp_path: Path) -> None:
    """A credential in an outcome's source is found in the statement and
    in the comment as the same value (one fingerprint); a hand-written
    outcome string that does not read is read whole."""
    sbom = _sbom(tmp_path, capped=False)
    secret = "https://user:hunter2@example.org/m.gguf"
    graph = json.loads(sbom.replace("Source: m.gguf", f"Source: {secret}"))["@graph"]
    findings = find_graph_credentials(graph)
    assert [f.value for f in findings] == [secret]
    (model,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    model.pop("comment")
    pointers = [f.pointer for f in find_graph_credentials(graph)]
    assert pointers == ["/statement/source_outcome/0/source"]
    broken = json.loads(sbom.replace("Source: m.gguf |", f"Note: {secret} |"))
    found = _one(find_graph_credentials(broken["@graph"]))
    assert (found.pointer, found.value) == ("/comment/source_outcome/note", secret)
    # The comment's entry is read as an outcome, ``Outcome`` included,
    # not as a claim (which has no such key): the comment form alone.
    odd = json.loads(sbom.replace("Outcome: refused", f"Outcome: {secret}"))
    graph = [e for e in odd["@graph"] if e["type"] != "Annotation"]
    found = _one(find_graph_credentials(graph))
    assert found.pointer == "/comment/source_outcome/outcome"
    # A segment with no key, in the statement alone, is read at the item.
    bare = json.loads(sbom.replace(_GATED, secret))
    graph = [e for e in bare["@graph"] if e["type"] != "ai_AIPackage"]
    found = _one(find_graph_credentials(graph))
    assert (found.pointer, found.value) == ("/statement/source_outcome/0", secret)
