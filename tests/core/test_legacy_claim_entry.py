# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for typed claims written as the old provenance entries
(:func:`pitloom.core.legacy_entry.legacy_claim_entry`).

Each shape of the writers W1 to W9 (wiring-step-2/typed-claims.md) is
written from its claim and :class:`LegacyForm` and compared with the
string the writer gave before it built claims: the old builders
(``provenance_source``, ``provenance_segment``, ``evidence_segment``)
called exactly as that writer called them, never a function that goes
through :func:`legacy_claim_entry` (each names the writer's function it
mirrors). Every label also goes through empty, blank and hostile text.

See also: tests/core/test_legacy_entry.py (the claim form printer),
tests/core/claim/test_text.py (the claim string marker),
tests/assemble/test_generate_pypi_provenance.py (W9's exact pin).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable

import pytest

from pitloom.core import claim as cm
from pitloom.core.evidence import Fact, evidence_segment, record_fact
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import (
    NO_FIELD,
    LegacyForm,
    LegacySource,
    legacy_claim_entry,
    record_legacy_claim,
)
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.extract.ai_model._content_claims import (
    array_length_claim,
    content_source,
)

pytestmark = pytest.mark.platform  # lone surrogates and file-name text

#: Labels as a reader gets them: plain, and each kind of hostile text.
_LABELS = (
    "",
    " ",
    "model.gguf",
    "a | Evidence: not_measured",
    "a\nSource: b",
    "a" + chr(0x202E) + "b",
    "a" + chr(0xDCFF) + "b",
    "a\\b",
)
_LABEL_IDS = ("empty", "blank", "plain", "pipe", "lf", "bidi", "surrogate", "backslash")
_HEX = "ab" * 32


def _content(label: str, location: str | None = None) -> cm.SourceRef:
    return cm.SourceRef(label=label, kind=cm.KIND_ARTIFACT_CONTENT, location=location)


def _measured(
    field: str, source: cm.SourceRef, technique: str, value: str | None = None
) -> cm.Claim:
    """A claim Pitloom measured: ``sbom-tool``, ``derived``, ``measured``."""
    return cm.Claim(
        field=field,
        source=source,
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=technique,
        basis=cm.MEASURED,
        value=value,
    )


def _from_stated(field: str, source: cm.SourceRef, technique: str) -> cm.Claim:
    """A claim Pitloom worked out from what the file states: ``sbom-tool``,
    ``derived``, ``declared``."""
    return dataclasses.replace(_measured(field, source, technique), basis=cm.DECLARED)


def _field_method(label: str, field: str, method: str) -> str:
    """``Source | Field | Method``, as every model reader and the Hub
    reader built it: ``provenance_segment(provenance_segment(source,
    "Field", field), "Method", method)``."""
    source = provenance_source(label)
    return provenance_segment(
        provenance_segment(source, "Field", field), "Method", method
    )


def _w1(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W1, a Safetensors file: ``parameter_count.derived_parameter_count``
    with the ``Field`` text ``safetensors._read_header`` gave it."""
    found = _from_stated(
        "parameter_count",
        _content(label, "tensor shapes"),
        cm.TECHNIQUE_TENSOR_ELEMENT_SUM,
    )
    form = LegacyForm(method="tensor_element_sum", field="tensor shapes (header only)")
    expected = _field_method(label, "tensor shapes (header only)", "tensor_element_sum")
    return found, form, expected


def _w2(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W2: ``crfsuite.read_crfsuite``."""
    location = _content(label, "FEAT.num")
    found = cm.Claim(
        field="parameter_count",
        source=location,
        asserter=cm.ORIGINATOR,
        technique=cm.TECHNIQUE_STATED_COUNT,
        basis=cm.DECLARED,
    )
    expected = _field_method(label, "FEAT.num", "one_weight_per_feature")
    return found, LegacyForm(method="one_weight_per_feature"), expected


def _w3_whole(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W3, a whole array: ``gguf._categorize_gguf_fields``; the array's key
    is read from the file, so it carries the hostile label too."""
    key = "tokenizer." + label
    found = _measured(
        "properties.x.length", _content(label, key), cm.TECHNIQUE_ELEMENT_COUNT
    )
    expected = _field_method(label, key, "array_length")
    return found, LegacyForm(method="array_length"), expected


def _w3_bounded(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W3, the length the header states: ``gguf._categorize_gguf_fields``,
    the ``Evidence`` segment appended by an f-string."""
    key = "tokenizer." + label
    found = cm.Claim(
        field="properties.x.length",
        source=_content(label, key),
        asserter=cm.ORIGINATOR,
        technique=cm.TECHNIQUE_STATED_COUNT,
        basis=cm.DECLARED,
    )
    base = _field_method(label, key, "array_length")
    expected = f"{base} | {evidence_segment('declared')}"
    return found, LegacyForm(method="array_length", evidence="declared"), expected


def _w4(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W4: ``archive_member.record_archive_contents``; no location, the old
    ``Field`` from the form."""
    found = _measured(
        "properties.archive_member_count",
        _content(label),
        cm.TECHNIQUE_ELEMENT_COUNT,
    )
    expected = _field_method(label, "ZIP archive structure", "member_count")
    form = LegacyForm(method="member_count", field="ZIP archive structure")
    return found, form, expected


def _w5(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W5: ``huggingface_hub_info.hub_producer_and_count``; the label is
    fixed, the location carries the hostile text."""
    location = "model_info " + label
    found = cm.Claim(
        field="parameter_count",
        source=cm.SourceRef(
            label="Hugging Face Hub", kind=cm.KIND_REGISTRY, location=location
        ),
        asserter=cm.OTHER_PARTY,
        basis=cm.DETECTED,
    )
    expected = _field_method("Hugging Face Hub", location, "tensor_element_sum")
    return found, LegacyForm(method="tensor_element_sum"), expected


def _pointer_claim(label: str, field: str) -> cm.Claim:
    return cm.Claim(
        field=field,
        source=cm.SourceRef(label=label, kind=cm.KIND_POINTER, location="oid"),
        asserter=cm.ORIGINATOR,
        technique=cm.TECHNIQUE_POINTER_OID,
        basis=cm.DECLARED,
    )


def _w6_w7(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W6 and W7 (and W8's pointer hash): ``_loom_caller.pointer_provenance``
    and ``_document_files._emit_file_header_metadata``, each
    ``provenance_segment(provenance_source(label), "Method",
    LFS_POINTER_METHOD)``."""
    form = LegacyForm(method="lfs_pointer", field=NO_FIELD)
    expected = provenance_segment(provenance_source(label), "Method", "lfs_pointer")
    return _pointer_claim(label, "verified_using"), form, expected


def _unread(label: str, technique: str, reason: str) -> cm.Claim:
    return cm.Claim(
        field="verified_using",
        source=_content(label),
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=technique,
        basis=cm.NOT_MEASURED,
        reason=reason,
    )


def _fact_entry(label: str, level: str, reason: str | None = None) -> str:
    """W8's entries: ``_loom_dataset_keys.DigestEvidence.hash_provenance``
    and ``size_provenance`` through ``evidence.Fact.provenance``, which
    wrote ``f"{provenance_source(source)} | {evidence_segment(...)}"``."""
    return f"{provenance_source(label)} | {evidence_segment(level, reason)}"


def _w8_hash(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W8, a hash not measured."""
    expected = _fact_entry(label, "not_measured", "over-dataset-hash-size")
    found = _unread(label, cm.TECHNIQUE_CONTENT_HASH, cm.REASON_OVER_DATASET_HASH_SIZE)
    return found, LegacyForm(evidence="not_measured"), expected


def _w8_dir(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W8, a directory not listed (kind ``artifact-content``)."""
    expected = _fact_entry(label, "not_measured", "dir-unlistable")
    found = _unread(label, cm.TECHNIQUE_CONTENT_HASH, cm.REASON_DIR_UNLISTABLE)
    return found, LegacyForm(evidence="not_measured"), expected


def _w8_size_unread(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W8, a size not measured (technique ``file-stat``)."""
    expected = _fact_entry(label, "not_measured", "file-unreadable")
    found = _unread(label, cm.TECHNIQUE_FILE_STAT, cm.REASON_FILE_UNREADABLE)
    return found, LegacyForm(evidence="not_measured"), expected


def _w8_size_stat(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W8, a size from the file system (``measured_stat``)."""
    expected = _fact_entry(label, "measured_stat")
    found = _measured("byte_size", _content(label), cm.TECHNIQUE_FILE_STAT)
    return found, LegacyForm(evidence="measured_stat"), expected


def _digest_entry(source: str, filename: str, value: str, level: str) -> str:
    """W9's entries: ``provenance_acquisition._digest``, which wrote
    ``provenance_segment(provenance_source(source, file=filename), "Value",
    value)`` then ``f"{found} | {evidence_segment(level)}"``."""
    found = provenance_segment(provenance_source(source, file=filename), "Value", value)
    return f"{found} | {evidence_segment(level)}"


def _w9_measured(label: str, value: str = _HEX) -> tuple[cm.Claim, LegacyForm, str]:
    """W9, the digest measured; the file name carries the hostile text."""
    source = cm.SourceRef(
        label="downloaded file", kind=cm.KIND_ARTIFACT_CONTENT, container=label
    )
    found = _measured("sha256", source, cm.TECHNIQUE_CONTENT_HASH, value)
    expected = _digest_entry("downloaded file", label, value, "measured_read")
    return found, LegacyForm(evidence="measured_read"), expected


def _w9_declared(label: str) -> tuple[cm.Claim, LegacyForm, str]:
    """W9, the digest the index declared."""
    found = cm.Claim(
        field="sha256_declared",
        source=cm.SourceRef(
            label="PyPI JSON API", kind=cm.KIND_REGISTRY, container=label
        ),
        asserter=cm.OTHER_PARTY,
        basis=cm.DETECTED,
        value=_HEX,
    )
    expected = _digest_entry("PyPI JSON API", label, _HEX, "declared")
    return found, LegacyForm(evidence="declared"), expected


_Shape = Callable[[str], tuple[cm.Claim, LegacyForm, str]]
_SHAPES: dict[str, _Shape] = {
    "w1": _w1,
    "w2": _w2,
    "w3": _w3_whole,
    "w3-bound": _w3_bounded,
    "w4": _w4,
    "w5": _w5,
    "w6-w7": _w6_w7,
    "w8-hash": _w8_hash,
    "w8-dir": _w8_dir,
    "w8-size": _w8_size_unread,
    "w8-stat": _w8_size_stat,
    "w9": _w9_measured,
    "w9-declared": _w9_declared,
}


@pytest.mark.parametrize("label", _LABELS, ids=_LABEL_IDS)
@pytest.mark.parametrize("shape", sorted(_SHAPES))
def test_each_shape_writes_todays_string(shape: str, label: str) -> None:
    found, form, expected = _SHAPES[shape](label)
    assert legacy_claim_entry(found, form) == expected


def test_field_none_uses_the_location_and_no_evidence_writes_none() -> None:
    found, _form, _expected = _w2("m.crfsuite")
    assert (
        legacy_claim_entry(found, LegacyForm())
        == "Source: m.crfsuite | Field: FEAT.num"
    )
    no_location = dataclasses.replace(found, source=_content("m.crfsuite"))
    assert legacy_claim_entry(no_location, LegacyForm()) == "Source: m.crfsuite"


@pytest.mark.parametrize("location", ["oid", "", None], ids=["set", "empty", "none"])
def test_no_field_drops_the_location(location: str | None) -> None:
    """:data:`NO_FIELD` is apart from every string: an empty location or
    ``Field`` text is still written, as the old builders wrote it."""
    found = dataclasses.replace(
        _pointer_claim("p.bin", "verified_using"),
        source=cm.SourceRef(label="p.bin", kind=cm.KIND_POINTER, location=location),
    )
    assert legacy_claim_entry(found, LegacyForm(field=NO_FIELD)) == "Source: p.bin"
    by_location = "Source: p.bin"
    if location is not None:
        by_location = provenance_segment(by_location, "Field", location)
    assert legacy_claim_entry(found, LegacyForm()) == by_location
    assert legacy_claim_entry(found, LegacyForm(field="")) == "Source: p.bin | Field: "


@pytest.mark.parametrize(
    ("cut", "walked"),
    [(False, True), (False, False), (True, False)],
    ids=["walked", "one-block", "cut"],
)
@pytest.mark.parametrize("key", ["", " ", "a"], ids=["empty", "blank", "plain"])
def test_an_array_key_of_any_text_is_its_field(
    key: str, cut: bool, walked: bool
) -> None:
    """W3 through its claim builder: a key of length 0 (the GGUF header
    reader accepts one) keeps its ``Field`` segment, as
    ``gguf._categorize_gguf_fields`` wrote it; the count an array's head
    states has the old word too, with the old ``Evidence`` when the read
    stopped inside the array (*cut*) and without."""
    source = content_source("m.gguf", key)
    found = array_length_claim(f"{key}.length", source, walked=walked)
    form = LegacyForm(method="array_length", evidence="declared" if cut else None)
    expected = _field_method("m.gguf", key, "array_length")
    if cut:
        expected = f"{expected} | {evidence_segment('declared')}"
    assert legacy_claim_entry(found, form) == expected


def test_an_empty_value_is_written() -> None:
    """W9 with an empty digest: the ``Value`` segment stays, empty."""
    found, form, expected = _w9_measured("d.tar.gz", value="")
    assert expected.endswith(" | Value:  | Evidence: measured_read")
    assert legacy_claim_entry(found, form) == expected


def test_the_container_goes_before_the_location() -> None:
    """``File`` (the container) then ``Field`` (the location)."""
    found = _measured(
        "x",
        cm.SourceRef(
            label="a.zip",
            kind=cm.KIND_ARTIFACT_CONTENT,
            container="m.pt",
            location="data.pkl",
        ),
        cm.TECHNIQUE_ELEMENT_COUNT,
    )
    expected = "Source: a.zip | File: m.pt | Field: data.pkl"
    assert legacy_claim_entry(found, LegacyForm()) == expected


@pytest.mark.parametrize("text", ["p", "p | Method: x", "p\nq"], ids=_LABEL_IDS[2:5])
def test_package_after_the_file_and_note_before_the_evidence(text: str) -> None:
    """``Package`` (the claim's) after ``File``, before ``Field`` (an order
    PR 5.2 may revisit: no entry of today has both); ``Note`` (the form's)
    after ``Value``, before ``Evidence``; both sanitised."""
    found, form, _expected = _w9_measured("d.tar.gz", value="v")
    assert found.source is not None
    located = dataclasses.replace(found.source, location="loc")
    found = dataclasses.replace(found, package=text, source=located)
    entry = legacy_claim_entry(found, dataclasses.replace(form, note=text))
    clean = provenance_segment("", "Package", text)[len(" | Package: ") :]
    assert entry == (
        f"Source: downloaded file | File: d.tar.gz | Package: {clean} | Field: loc"
        f" | Value: v | Note: {clean} | Evidence: measured_read"
    )


#: One claim per facet that fits no legacy row of its form, each passing
#: the claim checks: (shape, the change, the form's override or ``None``).
_MISFITS: dict[str, tuple[_Shape, dict[str, object], LegacyForm | None]] = {
    "asserter": (_w5, {"asserter": cm.ORIGINATOR, "basis": cm.DECLARED}, None),
    "basis": (_w5, {"basis": cm.DECLARED}, None),
    "method": (_w5, {"method": cm.PARSED}, None),
    "technique": (_w1, {"technique": cm.TECHNIQUE_ELEMENT_COUNT}, None),
    "kind": (_w2, {"source": cm.SourceRef(label="m", kind=cm.KIND_REGISTRY)}, None),
    "evidence": (_w9_measured, {}, LegacyForm(evidence="measured_stat")),
    "unknown": (_w2, {}, LegacyForm(method="no_such_method")),
    "rule": (_w2, {}, LegacyForm(method="latest-release")),
}


@pytest.mark.parametrize("facet", sorted(_MISFITS))
def test_a_facet_no_row_has_is_an_internal_error(facet: str) -> None:
    shape, change, form = _MISFITS[facet]
    found, own_form, _expected = shape("m")
    misfit = dataclasses.replace(found, **change)  # type: ignore[arg-type]
    assert not cm.claim_problems(misfit)
    with pytest.raises(InternalError, match="fit no legacy"):
        legacy_claim_entry(misfit, own_form if form is None else form)


def test_a_claim_with_problems_is_an_internal_error() -> None:
    found, form, _expected = _w5("m")
    broken = dataclasses.replace(found, method=cm.READ)
    with pytest.raises(InternalError, match="method-read-written"):
        legacy_claim_entry(broken, form)


def test_a_reason_needs_not_measured() -> None:
    found, _form, _expected = _w8_hash("m")
    with pytest.raises(InternalError, match="reason"):
        legacy_claim_entry(found, LegacyForm())


def test_a_claim_with_no_source_is_an_internal_error() -> None:
    synthesized = cm.Claim(
        field="kind",
        asserter=cm.SBOM_TOOL,
        method=cm.SYNTHESIZED,
        technique="format-implied",
        basis=cm.INFERRED,
    )
    assert not cm.claim_problems(synthesized)
    with pytest.raises(InternalError, match="source"):
        legacy_claim_entry(synthesized, LegacyForm())


def test_record_legacy_claim_writes_under_the_claims_field() -> None:
    found, form, expected = _w2("m")
    provenance = {"parameter_count": "Source: old", "other": "Source: x"}
    record_legacy_claim(provenance, found, form)
    assert provenance == {"parameter_count": expected, "other": "Source: x"}


def test_record_fact_takes_a_claim_entry_with_its_precedence() -> None:
    """The seam of W8: a fact ranked by :func:`record_fact`, its entry from
    a claim, gives what the fact's own entry gives."""
    found, form, _expected = _w8_size_stat("d.csv")
    fact = Fact.measured_stat(7, "d.csv")
    by_fact = {"byte_size": "Source: card"}
    by_claim = dict(by_fact)
    record_fact(by_fact, "byte_size", fact)
    record_fact(by_claim, "byte_size", fact, entry=legacy_claim_entry(found, form))
    assert (
        by_claim == by_fact == {"byte_size": "Source: d.csv | Evidence: measured_stat"}
    )
    unread = Fact[int].not_measured("d.csv", "over-size-number-limit")
    record_fact(by_claim, "byte_size", unread, entry="never written")
    assert by_claim == by_fact


@pytest.mark.parametrize(
    ("old", "expected"),
    [
        (None, "Source: config.json | File: https://h/o/m | Field: #/k"),
        (LegacySource("Hub"), "Source: Hub | Field: #/k"),
        (
            LegacySource("Hub", "a | b"),
            "Source: Hub | File: a \\u007c b | Field: #/k",
        ),
    ],
    ids=["claim", "label", "label-and-file"],
)
def test_an_old_source_is_written_in_place_of_the_claims(
    old: LegacySource | None, expected: str
) -> None:
    """The form's old ``Source`` and ``File`` replace the claim's label and
    container (no ``File`` when it gives none); without one the claim's
    are written. The old text is sanitised as any other."""
    found = cm.Claim(
        field="k",
        source=cm.SourceRef(
            label="config.json",
            kind=cm.KIND_REPOSITORY,
            location="#/k",
            container="https://h/o/m",
        ),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
    assert legacy_claim_entry(found, LegacyForm(source=old)) == expected
