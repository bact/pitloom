# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the display escape of a provenance or enrichment Annotation
statement: a key read from a model is escaped in the statement only, and
the readers of a ``fields`` statement still find it by its name as read.

See also: test_annotation_provenance_core.py (the encoder),
test_annotation_provenance_annotations.py (the builders),
test_display_text_escape.py (the display properties),
tests/test_statement_escape_surfaces.py (the warning on each surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom import __main__
from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3._fragments_model_names import (
    drop_annotation_provenance,
)
from pitloom.assemble.spdx3._provenance_encoders import (
    PitloomV2Encoder,
    fields_statement_key,
)
from pitloom.assemble.spdx3.creation_info import build_enrichment_elements
from pitloom.assemble.spdx3.provenance import (
    EnrichedFieldEntry,
    annotation_fields_statement,
    build_enrichment_annotation,
    build_provenance_annotation,
)
from pitloom.core.model_name_cap import (
    MAX_MODEL_NAME_CHARS,
    cap_model_name,
)
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.untrusted_text import DISPLAY_CONTROLS
from pitloom.enrich.base import EnrichedField, EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests.warning_helpers import logged_warnings

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

_SOURCE = "Source: m.gguf"
_SUBJECT = "urn:example#Package-1"

# (key as read, key as the statement shows it)
_KEYS = {
    "rlo": ("lr\u202etxt", "lr\\u202etxt"),
    "isolates": ("\u2066a\u2067b\u2068c\u2069", "\\u2066a\\u2067b\\u2068c\\u2069"),
    "marks": ("a\u200eb\u200f", "a\\u200eb\\u200f"),
    "zero-width": ("a\u200b\u200c\u200d\ufeffb", "a\\u200b\\u200c\\u200d\\ufeffb"),
    "esc": ("a\x1b[2Jb", "a\\u001b[2Jb"),
    "only-a-control": ("\u202e", "\\u202e"),
    "tag": ("a\U000e0041", "a\\udb40\\udc41"),
}


def _has_control(text: str) -> bool:
    return any(char in DISPLAY_CONTROLS for char in text)


def _annotation(provenance: dict[str, str]) -> spdx3.Annotation:
    annotation = build_provenance_annotation(
        subject_spdx_id=_SUBJECT,
        provenance=provenance,
        creation_info=_make_ci(),
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
    )
    assert annotation is not None
    return annotation


def _decoded(annotation: spdx3.Annotation) -> Any:
    """The statement of *annotation*, which holds no control: not as itself,
    not as JSON's own escape of one."""
    statement = annotation.statement or ""
    assert not _has_control(statement)
    decoded = json.loads(statement)
    assert not _has_control(json.dumps(decoded, ensure_ascii=False))
    return decoded


@pytest.mark.parametrize(("key", "shown"), _KEYS.values(), ids=list(_KEYS))
def test_a_fields_key_is_escaped_and_still_found(key: str, shown: str) -> None:
    assert _has_control(key)
    field = f"hyperparameters.{key}"
    annotation = _annotation({field: _SOURCE, "name": _SOURCE})
    assert set(_decoded(annotation)["legacy"]) == {f"hyperparameters.{shown}", "name"}
    assert fields_statement_key(field) == f"hyperparameters.{shown}"
    # Read back, the entry is dropped by its name as read; the other stays.
    emptied: set[spdx3.Annotation] = set()
    assert drop_annotation_provenance([annotation], _SUBJECT, field, emptied)
    parsed = annotation_fields_statement(annotation)
    assert parsed is not None and set(parsed.entries()) == {"name"} and not emptied
    assert not drop_annotation_provenance([annotation], _SUBJECT, field, emptied)
    assert drop_annotation_provenance([annotation], _SUBJECT, "name", emptied)
    assert emptied == {annotation}


def test_a_statement_without_a_control_is_unchanged() -> None:
    provenance = {"hyperparameters.a\\u202e": _SOURCE, "na\u00efve": _SOURCE}
    statement = PitloomV2Encoder().encode(provenance)
    assert set(json.loads(statement)["legacy"]) == set(provenance)


@pytest.mark.parametrize("order", [(0, 1), (1, 0)], ids=["read-first", "read-last"])
@pytest.mark.parametrize(
    ("control", "shown", "kept"),
    [("\u202e", "\\u202e", "control"), ("\x1b", "\\u001b", "literal")],
    ids=["rlo", "esc"],
)
def test_two_keys_escaping_alike_are_one_entry_in_any_order(
    control: str, shown: str, kept: str, order: tuple[int, int]
) -> None:
    items = [("a" + control, "Source: control"), ("a" + shown, "Source: literal")]
    provenance = dict(items[index] for index in order)
    assert len(provenance) == 2
    fields = json.loads(PitloomV2Encoder().encode(provenance))["legacy"]
    # The later in RFC 8785 key order stays, whatever the order read: the
    # key with U+202E sorts after a backslash, the one with a C0 control
    # before it. Silent: an open known-bugs entry.
    assert fields == {"a" + shown: {"source": kept}}


def test_an_enrichment_statement_is_escaped() -> None:
    change = EnrichedFieldEntry(
        field="datasets:o/d\u202es",
        before=None,
        after="o/d\u202es",
        role="detected",
        source=_SOURCE,
    )
    annotation = build_enrichment_annotation(
        _SUBJECT, [change], _make_ci(), "urn:example#Annotation-1"
    )
    (shown,) = _decoded(annotation)["changes"]
    assert (shown["field"], shown["after"]) == ("datasets:o/d\\u202es", "o/d\\u202es")


@pytest.mark.parametrize(
    "name",
    ["o/d\u202es", "\u202e" + "n" * MAX_MODEL_NAME_CHARS],
    ids=["short", "over-the-name-cap"],
)
def test_an_enriched_dataset_is_named_as_its_package(name: str) -> None:
    result = EnrichmentResult(
        source_name="readme",
        fields=[
            EnrichedField(f"datasets:{name}", None, name, "detected", _SOURCE),
            EnrichedField("license", None, "x" * 2000, "declared", _SOURCE),
        ],
    )
    by_name, ((_, (dataset, licence)),) = build_enrichment_elements(
        [result], _make_ci(), _DOC_NAME, _DOC_UUID, Spdx3JsonExporter()
    )
    assert list(by_name) == [name]  # the lookup key stays as read
    capped = cap_model_name(name)
    assert (capped != name) == (len(name) > MAX_MODEL_NAME_CHARS)
    assert (dataset["field"], dataset["after"]) == (f"datasets:{capped}", capped)
    assert licence["after"] == "x" * 2000  # a name cap, for dataset names only


def test_an_enriched_dataset_value_other_than_text_is_kept() -> None:
    """Only a name is capped: a dataset entry whose value is not text keeps
    it as it is; its field still names the capped name."""
    name = "n" * (MAX_MODEL_NAME_CHARS + 1)
    after = {"name": name}
    result = EnrichmentResult(
        source_name="readme",
        fields=[EnrichedField(f"datasets:{name}", None, after, "detected", _SOURCE)],
    )
    _, ((_, (dataset,)),) = build_enrichment_elements(
        [result], _make_ci(), _DOC_NAME, _DOC_UUID, Spdx3JsonExporter()
    )
    assert dataset["field"] == f"datasets:{cap_model_name(name)}"
    assert dataset["after"] == after


@pytest.mark.platform
def test_loom_enrich_writes_no_control_from_a_card(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    model = tmp_path / "m.gguf"
    model.write_bytes(b"GGUF" + (3).to_bytes(4, "little") + bytes(16))
    (tmp_path / "README.md").write_text(
        '---\ndatasets: ["o/d\\u202Es"]\n---\n', encoding="utf-8"
    )
    out = tmp_path / "f.json"
    monkeypatch.setattr("sys.argv", ["loom", "enrich", str(model), "-o", str(out)])
    assert __main__.main() == 0
    statements = [
        element["statement"]
        for element in json.loads(out.read_bytes())["@graph"]
        if "provenance/enrichment/" in element.get("statement", "")
    ]
    (change,) = [c for s in statements for c in json.loads(s)["changes"]]
    assert change["field"] == "datasets:o/d\\u202es"
    assert not any(_has_control(statement) for statement in statements)
    named = [m.rsplit(" in ", 1)[1] for m in logged_warnings(caplog) if "bidi" in m]
    assert named == ["dataset name, statement"]


def _safetensors_with_key(path: Path, key: str) -> Path:
    header = {
        "__metadata__": {key: "v", "modelspec.title": "m"},
        "t": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]},
    }
    blob = json.dumps(header).encode()
    path.write_bytes(struct.pack("<Q", len(blob)) + blob + bytes(4))
    return path


@pytest.mark.platform
@pytest.mark.parametrize(
    ("form", "named"),
    [
        ("annotation", "statement"),
        ("comment", "comment"),
        ("both", "comment, statement"),
    ],
)
def test_a_statement_escape_is_named_in_each_provenance_format(
    form: str, named: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    pytest.importorskip("safetensors")
    model = _safetensors_with_key(tmp_path / "m.safetensors", "k\u202ex")
    sbom = generate_model_sbom(
        model,
        provenance=ProvenanceConfig(format=form),
        creation_metadata=None,
    )
    statements = [
        e["statement"]
        for e in json.loads(sbom)["@graph"]
        if "provenance/fields/" in e.get("statement", "")
    ]
    assert bool(statements) == (form != "comment")
    assert all("\\u202e" in s and not _has_control(s) for s in statements)
    messages = [m for m in logged_warnings(caplog) if "bidi control" in m]
    assert [m.rsplit(" in ", 1)[1] for m in messages] == [named]
