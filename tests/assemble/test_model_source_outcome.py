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
import logging
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_merged_sbom, generate_wheel_sbom
from pitloom.assemble.spdx3._provenance_comment import build_provenance_comment
from pitloom.assemble.spdx3._provenance_encoders import PitloomV2Encoder
from pitloom.assemble.spdx3.provenance import emit_provenance
from pitloom.core.claim import SourceOutcome, SourceRef
from pitloom.core.creation import CreationMetadata
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export._spdx3_credentials import GraphFinding, find_graph_credentials
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.logging_config import CODE_ATTR
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.assemble.conftest import _make_ci, _make_subject
from tests.assemble.embed_surfaces_shared import run_cli

pytestmark = pytest.mark.platform  # wheels and fragments on disk

_GGUF = Path(__file__).resolve().parents[1] / "fixtures" / "aimodels" / "gguf"
_FIXED = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
_WHEEL = "demo-1.0.0-py3-none-any.whl"
_HEAD = f"Source: demo/m.gguf | Kind: artifact-content | Container: {_WHEEL}"
_CAPPED = (
    f"{_HEAD} | Outcome: refused | Reason: over-model-extract-size"
    " | Reason-Class: limit"
)
_GATED = f"{_HEAD} | Outcome: refused | Reason: reader-not-run | Reason-Class: policy"


def _named(outcome: str, name: str) -> str:
    """*outcome* of the wheel *name* (``<name>-1.0.0``) holding the model
    as ``<name>/m.gguf``."""
    return outcome.replace("demo", name)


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
    wheel = write_model_wheel(folder, {member: data}, name=name, tags=("py3-none-any",))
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


#: The claim of the format told from the file's bytes, which the wheel
#: holds: its record and its string.
_FORMAT_RECORD = {
    "asserter": "sbom-tool",
    "basis": "measured",
    "container": _WHEEL,
    "kind": "artifact-content",
    "method": "derived",
    "source": "demo/m.gguf",
    "technique": "format-signature",
}
_FORMAT_STRING = (
    f"Source: demo/m.gguf | Kind: artifact-content | Container: {_WHEEL} | "
    "Asserter: sbom-tool | Method: derived | Technique: format-signature | "
    "Basis: measured"
)
#: What follows an outcome's source in its string.
_IN_WHEEL = f"Container: {_WHEEL} | Outcome:"
#: The claim of a name made from the stem of the file's name, which the
#: wheel holds: its record and its string.
_STEM_RECORD = {
    "asserter": "sbom-tool",
    "basis": "inferred",
    "container": _WHEEL,
    "kind": "artifact-name",
    "method": "synthesized",
    "source": "demo/m.gguf",
    "technique": "file-name-stem",
}
_STEM_STRING = (
    f"Source: demo/m.gguf | Kind: artifact-name | Container: {_WHEEL} | "
    "Asserter: sbom-tool | Method: synthesized | Technique: file-name-stem | "
    "Basis: inferred"
)


@pytest.mark.parametrize(
    ("capped", "outcome"), [(True, _CAPPED), (False, _GATED)], ids=["cap", "gate"]
)
def test_the_record_is_written_in_both_forms(
    tmp_path: Path, capped: bool, outcome: str
) -> None:
    """The literal record: one string of the list ``source_outcome``, beside
    the claims of the format and of the name made from the file's name, and
    one entry of the ``/2`` comment line."""
    sbom = _sbom(tmp_path, capped=capped)
    assert _statement(sbom) == {
        "field": {"model_format": _FORMAT_RECORD, "name": _STEM_RECORD},
        "kind": "fields",
        "schema": "https://bact.github.io/pitloom/provenance/fields/2",
        "source_outcome": [outcome],
    }
    assert _model(sbom)["comment"] == (
        "Model file format: gguf\nMetadata provenance/2: "
        f"name: {_STEM_STRING}; model_format: {_FORMAT_STRING}\n"
        f"Source outcome/1: {outcome}"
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
    text = "Source: m.gguf | Kind: artifact-content | Outcome: refused | "
    text += "Reason: reader-not-run | Reason-Class: policy"
    assert json.loads(str(annotation.statement))["source_outcome"] == [text]
    assert package.comment == f"Source outcome/1: {text}"


def test_a_hostile_member_name_is_escaped_in_both_forms(tmp_path: Path) -> None:
    """A ``|`` cannot forge a segment, a ``;`` an entry, a bidi control
    reorder the line: each is written as its escape or ``/``."""
    sbom = _sbom(tmp_path, capped=False, member="demo/a|b;c\u202e.gguf")
    (text,) = _statement(sbom)["source_outcome"]
    tail = f"Kind: artifact-content | Container: {_WHEEL} | Outcome: refused | "
    tail += "Reason: reader-not-run | Reason-Class: policy"
    assert text == f"Source: demo/a\\u007cb;c\\u202e.gguf | {tail}"
    comment = _model(sbom)["comment"]
    # One line of its own: a ``;`` separates nothing there.
    assert comment.endswith(
        f"\nSource outcome/1: Source: demo/a\\u007cb;c\\u202e.gguf | {tail}"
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
        _sbom(tmp_path / "a", capped=True, name="alpha", member="alpha/m.gguf"),
        encoding="utf-8",
    )
    (first / "b.json").write_text(
        _sbom(tmp_path / "b", capped=False, name="beta", member="beta/m.gguf"),
        encoding="utf-8",
    )
    outcomes = (_named(_CAPPED, "alpha"), _named(_GATED, "beta"))
    merged = generate_merged_sbom(first)
    assert merged == generate_merged_sbom(first)
    for outcome in outcomes:
        assert merged.count(outcome) == 2, outcome
    second.mkdir()
    (second / "merged.json").write_text(merged, encoding="utf-8")
    shutil.copy(first / "a.json", second / "again.json")
    again = generate_merged_sbom(second)
    for outcome in outcomes:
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
    graph = json.loads(sbom.replace("Source: demo/m.gguf", f"Source: {secret}"))[
        "@graph"
    ]
    findings = find_graph_credentials(graph)
    assert [f.value for f in findings] == [secret]
    (model,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    model.pop("comment")
    pointers = [f.pointer for f in find_graph_credentials(graph)]
    assert pointers == ["/statement/source_outcome/0/source"]
    outcome_source = f"Source: demo/m.gguf | Kind: artifact-content | {_IN_WHEEL}"
    noted = f"Note: {secret} | Kind: artifact-content | {_IN_WHEEL}"
    broken = json.loads(sbom.replace(outcome_source, noted))
    found = _one(find_graph_credentials(broken["@graph"]))
    assert (found.pointer, found.value) == ("/comment/source_outcome/0/note", secret)
    # The comment's entry is read as an outcome, ``Outcome`` included,
    # not as a claim (which has no such key): the comment form alone.
    odd = json.loads(sbom.replace("Outcome: refused", f"Outcome: {secret}"))
    graph = [e for e in odd["@graph"] if e["type"] != "Annotation"]
    found = _one(find_graph_credentials(graph))
    assert found.pointer == "/comment/source_outcome/0/outcome"
    # A segment with no key, in the statement alone, is read at the item.
    bare = json.loads(sbom.replace(_GATED, secret))
    graph = [e for e in bare["@graph"] if e["type"] != "ai_AIPackage"]
    found = _one(find_graph_credentials(graph))
    assert (found.pointer, found.value) == ("/statement/source_outcome/0", secret)


def test_both_forms_number_their_outcomes_alike(tmp_path: Path) -> None:
    """Two outcomes, a credential in the first's ``Container`` and in the
    second's ``Source``: the statement and the comment give the same
    pointers below their own, ``/source_outcome/0/...`` and ``/1/...``."""
    sbom = _sbom(tmp_path, capped=False)
    one = _GATED.replace(_WHEEL, "https://u:secret1@example.org/w.whl")
    two = _GATED.replace("demo/m.gguf", "https://u:secret2@example.org/m.gguf")
    graph = json.loads(sbom)["@graph"]
    (model,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    (own,) = [e for e in graph if e.get("subject") == model["spdxId"]]
    statement = json.loads(own["statement"])
    statement["source_outcome"] = [one, two]
    own["statement"] = json.dumps(statement)
    model["comment"] = f"Source outcome/1: {one}\nSource outcome/1: {two}"
    tails = ["/source_outcome/0/container", "/source_outcome/1/source"]
    in_statement = [e for e in graph if e is not model]
    in_comment = [e for e in graph if e is not own]
    assert [f.pointer for f in find_graph_credentials(in_statement)] == [
        f"/statement{tail}" for tail in tails
    ]
    assert [f.pointer for f in find_graph_credentials(in_comment)] == [
        f"/comment{tail}" for tail in tails
    ]


def test_the_container_is_the_wheel_s_name_from_any_directory(tmp_path: Path) -> None:
    """The same wheel in two directories gives the same bytes: the
    container is the wheel's file name, never a local path."""
    one = _sbom(tmp_path / "one", capped=True)
    two = _sbom(tmp_path / "two" / "deeper", capped=True)
    assert one == two
    assert str(tmp_path) not in one
    assert one.count(_CAPPED) == 2


def _differing(one: str, two: str) -> set[tuple[str, str]]:
    """``(id suffix, key)`` of each value the two SBOMs hold differently."""
    pairs = zip(json.loads(one)["@graph"], json.loads(two)["@graph"], strict=True)
    return {
        (str(a.get("spdxId", "")).rpartition("#")[2], key)
        for a, b in pairs
        for key in set(a) | set(b)
        if a.get(key) != b.get(key)
    }


def _run(surface: str, path: Path, fmt: str, mp: pytest.MonkeyPatch) -> str:
    """The SBOM of the wheel *path* through *surface*, in the format *fmt*."""
    if surface == "library":
        config = ProvenanceConfig(format=fmt, detail="full")
        return generate_wheel_sbom(
            path, offline=True, creation_metadata=_FIXED, provenance=config
        )
    out = path.with_suffix(".json")
    config_file = path.with_suffix(".toml")
    config_file.write_text(
        f'[tool.pitloom.provenance]\nformat = "{fmt}"\ndetail = "full"\n',
        encoding="utf-8",
    )
    argv = ["wheel", str(path), "--config", str(config_file), "--offline"]
    run_cli([*argv, "-o", str(out)], mp)
    return out.read_text(encoding="utf-8")


@pytest.mark.parametrize("fmt", ["annotation", "comment"])
@pytest.mark.parametrize("surface", ["library", "cli"])
def test_a_renamed_wheel_names_its_container_alike(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    fmt: str,
    surface: str,
) -> None:
    """The same wheel as ``demo-1.0.0-py3-none-any.whl`` and as ``x.whl``:
    the model and its source outcome are byte-identical (the container is
    the name the metadata gives), and one ``INFO:`` says so for the renamed
    one. The package's own claims and licence entries name it so too
    (step 4's PR 4.2): the two SBOMs are byte-identical."""
    data = (_GGUF / "stories260K.gguf").read_bytes()
    wheel = write_model_wheel(
        tmp_path / "a", {"demo/m.gguf": data}, tags=("py3-none-any",)
    )
    renamed = tmp_path / "b" / "x.whl"
    renamed.parent.mkdir()
    shutil.copy(wheel, renamed)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")
    sboms = []
    for path in (wheel, renamed):
        caplog.clear()
        caplog.set_level(logging.INFO)
        sboms.append(_run(surface, path, fmt, monkeypatch))
        said = [
            r
            for r in caplog.records
            if getattr(r, CODE_ATTR, None) == "wheel-name-conflict"
            and r.levelno == logging.INFO
        ]
        assert len(said) == int(path == renamed)
    assert _GATED in sboms[1]
    assert sboms[0] == sboms[1]


def test_each_outcome_is_a_comment_line_of_its_own() -> None:
    """The comment form: one ``Source outcome/1:`` line per outcome, in
    order, after the fields lines; a ``|`` in a value is ``/`` and a line
    break its escape, so each outcome stays one line."""
    hostile = SourceOutcome(
        source=SourceRef(label="a|b\nc.gguf", kind="artifact-content"),
        outcome="refused",
        reason="reader-not-run",
    )
    plain = SourceOutcome(
        source=SourceRef(label="z.gguf", kind="artifact-content"),
        outcome="refused",
        reason="over-model-extract-size",
    )
    provenance = {"name": "Source: Pitloom generator | Method: file_name_stem"}
    comment = build_provenance_comment(provenance, [hostile, plain])
    assert comment == (
        "Metadata provenance: name: Source: Pitloom generator | "
        "Method: file_name_stem\n"
        "Source outcome/1: Source: a\\u007cb\\u000ac.gguf | Kind: artifact-content | "
        "Outcome: refused | Reason: reader-not-run | Reason-Class: policy\n"
        "Source outcome/1: Source: z.gguf | Kind: artifact-content | "
        "Outcome: refused | Reason: over-model-extract-size | Reason-Class: limit"
    )
    assert build_provenance_comment({}, [plain]) == (
        "Source outcome/1: Source: z.gguf | Kind: artifact-content | "
        "Outcome: refused | Reason: over-model-extract-size | Reason-Class: limit"
    )
    assert build_provenance_comment({}) is None


def test_a_control_or_a_lone_surrogate_is_escaped_in_both_forms() -> None:
    """A bidi control and a lone surrogate in an outcome's ``Source``, an
    invisible one in its ``Reason``: each is written as its escape in the
    statement and in the comment, and the statement says it escaped one."""
    outcome = SourceOutcome(
        source=SourceRef(label="a\u202eb\ud800.gguf", kind="artifact-content"),
        outcome="refused",
        reason="reader-not-run\u200b",
    )
    shown = PitloomV2Encoder().encode_display({}, [outcome])
    (text,) = json.loads(shown.text)["source_outcome"]
    comment = build_provenance_comment({}, [outcome])
    assert comment is not None
    for written in (text, comment):
        assert "Source: a\\u202eb\\ud800.gguf" in written
        assert written.endswith("Reason: reader-not-run\\u200b")
        assert not {"\u202e", "\u200b"} & set(written)
    assert "\ud800" not in shown.text + comment
    assert shown.escaped
