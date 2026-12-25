# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for typed claims written as provenance entries
(:mod:`pitloom.core.legacy_entry`).

Each shape of the writers W1 to W9 (wiring-step-2/typed-claims.md) is
built as a claim; its entry is the claim string, marked
(:class:`~pitloom.core.claim.ClaimText`). Every label also goes through
empty, blank and hostile text: a ``|`` or a line end in a label never forges
a segment.

See also: tests/core/claim/test_text.py (the claim string marker),
tests/assemble/test_generate_pypi_provenance.py (W9's exact pin).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable

import pytest

from pitloom.core import claim as cm
from pitloom.core.evidence import Fact, record_fact
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import (
    claim_entry,
    record_claim,
    relabel_entry,
    states_same_fact,
)

pytestmark = pytest.mark.platform  # lone surrogates and file-name text

#: Labels as a reader gets them: plain, and each kind of hostile text.
_LABELS = (
    "",
    " ",
    "model.gguf",
    "a | Basis: not-measured",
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


def _w1(label: str) -> cm.Claim:
    """W1, a Safetensors file."""
    return _from_stated(
        "parameter_count",
        _content(label, "tensor shapes"),
        cm.TECHNIQUE_TENSOR_ELEMENT_SUM,
    )


def _w2(label: str) -> cm.Claim:
    """W2, a CRFsuite file: the feature count its header states."""
    return cm.Claim(
        field="parameter_count",
        source=_content(label, "FEAT.num"),
        asserter=cm.ORIGINATOR,
        technique=cm.TECHNIQUE_STATED_COUNT,
        basis=cm.DECLARED,
    )


def _w3_whole(label: str) -> cm.Claim:
    """W3, a whole array; the key is read from the file, so it carries the
    hostile label too."""
    return _measured(
        "properties.x.length",
        _content(label, "tokenizer." + label),
        cm.TECHNIQUE_ELEMENT_COUNT,
    )


def _w3_bounded(label: str) -> cm.Claim:
    """W3, the length the header states."""
    return cm.Claim(
        field="properties.x.length",
        source=_content(label, "tokenizer." + label),
        asserter=cm.ORIGINATOR,
        technique=cm.TECHNIQUE_STATED_COUNT,
        basis=cm.DECLARED,
    )


def _w4(label: str) -> cm.Claim:
    """W4, an archive's member count: no location."""
    return _measured(
        "properties.archive_member_count", _content(label), cm.TECHNIQUE_ELEMENT_COUNT
    )


def _w5(label: str) -> cm.Claim:
    """W5, the Hub's count; the label is fixed, the location carries the
    hostile text."""
    return cm.Claim(
        field="parameter_count",
        source=cm.SourceRef(
            label="Hugging Face Hub",
            kind=cm.KIND_REGISTRY,
            location="model_info " + label,
        ),
        asserter=cm.OTHER_PARTY,
        basis=cm.DETECTED,
    )


def _pointer(label: str) -> cm.Claim:
    """W6, W7 and W8's pointer hash."""
    return cm.Claim(
        field="verified_using",
        source=cm.SourceRef(label=label, kind=cm.KIND_POINTER, location="oid"),
        asserter=cm.ORIGINATOR,
        technique=cm.TECHNIQUE_POINTER_OID,
        basis=cm.DECLARED,
    )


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


def _w8_hash(label: str) -> cm.Claim:
    """W8, a hash not measured."""
    return _unread(label, cm.TECHNIQUE_CONTENT_HASH, cm.REASON_OVER_DATASET_HASH_SIZE)


def _w8_dir(label: str) -> cm.Claim:
    """W8, a directory not listed."""
    return _unread(label, cm.TECHNIQUE_CONTENT_HASH, cm.REASON_DIR_UNLISTABLE)


def _w8_size_unread(label: str) -> cm.Claim:
    """W8, a size not measured."""
    return _unread(label, cm.TECHNIQUE_FILE_STAT, cm.REASON_FILE_UNREADABLE)


def _w8_size_stat(label: str) -> cm.Claim:
    """W8, a size from the file system."""
    return _measured("byte_size", _content(label), cm.TECHNIQUE_FILE_STAT)


def _w8_size_read(label: str) -> cm.Claim:
    """W8, a size counted from the bytes read."""
    return _measured("byte_size", _content(label), cm.TECHNIQUE_BYTE_COUNT)


def _w9_measured(label: str, value: str = _HEX) -> cm.Claim:
    """W9, the digest measured; the file name carries the hostile text."""
    source = cm.SourceRef(
        label="downloaded file", kind=cm.KIND_ARTIFACT_CONTENT, container=label
    )
    return _measured("sha256", source, cm.TECHNIQUE_CONTENT_HASH, value)


def _w9_declared(label: str) -> cm.Claim:
    """W9, the digest the index declared."""
    return cm.Claim(
        field="sha256_declared",
        source=cm.SourceRef(
            label="PyPI JSON API", kind=cm.KIND_REGISTRY, container=label
        ),
        asserter=cm.OTHER_PARTY,
        basis=cm.DETECTED,
        value=_HEX,
    )


_SHAPES: dict[str, Callable[[str], cm.Claim]] = {
    "w1": _w1,
    "w2": _w2,
    "w3": _w3_whole,
    "w3-bound": _w3_bounded,
    "w4": _w4,
    "w5": _w5,
    "w6-w7": _pointer,
    "w8-hash": _w8_hash,
    "w8-dir": _w8_dir,
    "w8-size": _w8_size_unread,
    "w8-stat": _w8_size_stat,
    "w8-read": _w8_size_read,
    "w9": _w9_measured,
    "w9-declared": _w9_declared,
}


_SRC = "Source: model.gguf | Kind: artifact-content"
_TOOL = "Asserter: sbom-tool | Method: derived"
_SUM = f"{_TOOL} | Technique: content-hash | Basis: not-measured"
_STAT = f"{_TOOL} | Technique: file-stat"
_DIGEST = f"Value: {_HEX}"
#: The claim string of each shape for the plain label ``model.gguf``.
_EXPECTED = {
    "w1": f"{_SRC} | Location: tensor shapes | {_TOOL} | "
    "Technique: tensor-element-sum | Basis: declared",
    "w2": f"{_SRC} | Location: FEAT.num | Asserter: originator | "
    "Technique: stated-count | Basis: declared",
    "w3": f"{_SRC} | Location: tokenizer.model.gguf | {_TOOL} | "
    "Technique: element-count | Basis: measured",
    "w3-bound": f"{_SRC} | Location: tokenizer.model.gguf | Asserter: originator | "
    "Technique: stated-count | Basis: declared",
    "w4": f"{_SRC} | {_TOOL} | Technique: element-count | Basis: measured",
    "w5": "Source: Hugging Face Hub | Kind: registry | "
    "Location: model_info model.gguf | Asserter: other-party | Basis: detected",
    "w6-w7": "Source: model.gguf | Kind: pointer | Location: oid | "
    "Asserter: originator | Technique: pointer-oid | Basis: declared",
    "w8-hash": f"{_SRC} | {_SUM} | Reason: over-dataset-hash-size"
    " | Reason-Class: limit",
    "w8-dir": f"{_SRC} | {_SUM} | Reason: dir-unlistable | Reason-Class: fault",
    "w8-size": f"{_SRC} | {_STAT} | Basis: not-measured | Reason: file-unreadable"
    " | Reason-Class: fault",
    "w8-stat": f"{_SRC} | {_STAT} | Basis: measured",
    "w8-read": f"{_SRC} | {_TOOL} | Technique: byte-count | Basis: measured",
    "w9": "Source: downloaded file | Kind: artifact-content | "
    f"Container: model.gguf | {_TOOL} | Technique: content-hash | "
    f"Basis: measured | {_DIGEST}",
    "w9-declared": "Source: PyPI JSON API | Kind: registry | "
    f"Container: model.gguf | Asserter: other-party | Basis: detected | {_DIGEST}",
}


@pytest.mark.parametrize("shape", sorted(_SHAPES))
def test_each_shape_writes_its_claim_string(shape: str) -> None:
    found = _SHAPES[shape]("model.gguf")
    assert not cm.claim_problems(found)
    entry = claim_entry(found)
    assert isinstance(entry, cm.ClaimText)
    assert entry == _EXPECTED[shape]


def _keys(entry: str) -> list[str]:
    return [segment.split(":", 1)[0] for segment in entry.split(" | ")]


@pytest.mark.parametrize("label", _LABELS[3:], ids=_LABEL_IDS[3:])
@pytest.mark.parametrize("shape", sorted(_SHAPES))
def test_a_hostile_label_adds_no_segment(shape: str, label: str) -> None:
    """The segments are those of the plain label, on one line."""
    entry = claim_entry(_SHAPES[shape](label))
    assert _keys(entry) == _keys(_EXPECTED[shape])
    assert entry.startswith("Source: ")
    assert "\n" not in entry


@pytest.mark.parametrize("label", _LABELS, ids=_LABEL_IDS)
def test_a_label_forges_no_segment(label: str) -> None:
    """The ``Basis`` of the claim is the one written, whatever the label."""
    entry = claim_entry(_w2(label))
    assert entry.count(" | Basis: ") == 1
    assert entry.endswith(" | Basis: declared")


def test_an_empty_value_is_written() -> None:
    """W9 with an empty digest: the ``Value`` segment stays."""
    assert " | Value: " in claim_entry(_w9_measured("d.tar.gz", value=""))


def test_a_claim_with_problems_is_an_internal_error() -> None:
    broken = dataclasses.replace(_w5("m"), method=cm.READ)
    assert cm.claim_problems(broken)
    with pytest.raises(InternalError, match="method-read-written"):
        claim_entry(broken)


def test_a_reason_needs_not_measured() -> None:
    found = dataclasses.replace(_w8_hash("m"), basis=cm.MEASURED)
    with pytest.raises(InternalError, match="reason"):
        claim_entry(found)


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
        claim_entry(synthesized)


def test_record_claim_writes_under_the_claims_field() -> None:
    found = _w2("m")
    provenance = {"parameter_count": "Source: old", "other": "Source: x"}
    record_claim(provenance, found)
    assert provenance == {
        "parameter_count": cm.claim_text(found),
        "other": "Source: x",
    }


def test_record_fact_takes_a_claim_entry_with_its_precedence() -> None:
    """The seam of W8: a fact ranked by :func:`record_fact`, its entry from
    a claim, replaces what a weaker entry held, and a fact not measured
    never writes its entry."""
    found = _w8_size_stat("d.csv")
    held = {"byte_size": "Source: card"}
    record_fact(
        held, "byte_size", Fact.measured_stat(7, "d.csv"), entry=claim_entry(found)
    )
    assert held == {"byte_size": cm.claim_text(found)}
    unread = Fact[int].not_measured("d.csv", "over-dataset-hash-size")
    again = dict(held)
    never_written = claim_entry(_w2("m"))
    record_fact(again, "byte_size", unread, entry=never_written)
    assert again == held


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        ("Source: 0.pt", "Source: real.pt"),
        ("Source: 0.pt | Field: a", "Source: real.pt | Field: a"),
        ("Source: 0.pt |x", "Source: real.pt |x"),
        ("Source: 0.ptx | Field: a", "Source: 0.ptx | Field: a"),
        ("Note: Source: 0.pt | Field: a", "Note: Source: 0.pt | Field: a"),
        ("Source: other | Field: Source: 0.pt", "Source: other | Field: Source: 0.pt"),
    ],
    ids=["whole", "prefix", "tight", "longer", "inside", "in-value"],
)
def test_relabel_entry_of_the_old_form(entry: str, expected: str) -> None:
    assert relabel_entry(entry, "0.pt", "real.pt") == expected


def test_relabel_entry_sanitises_both_labels() -> None:
    entry = "Source: 0\\u007c.pt | Field: a"
    assert relabel_entry(entry, "0|.pt", "r|n") == "Source: r\\u007cn | Field: a"
    # a "/" where the label has a "|" names another file
    assert relabel_entry("Source: 0/.pt", "0|.pt", "r") == "Source: 0/.pt"


def _claim_text(label: str) -> cm.ClaimText:
    location = "a" + chr(0x202E) + "\\b"
    return cm.claim_text(
        dataclasses.replace(_w2("0.pt"), source=_content(label, location))
    )


def test_relabel_entry_of_a_claim_string_keeps_its_type_and_bytes() -> None:
    """The label is replaced; every other value stays byte for byte, a
    sanitiser's escape too."""
    relabelled = relabel_entry(_claim_text("0.pt"), "0.pt", "r|n")
    assert isinstance(relabelled, cm.ClaimText)
    assert relabelled == _claim_text("r|n")
    assert relabelled.startswith("Source: r\\u007cn | Kind: artifact-content | ")


@pytest.mark.parametrize(
    "text",
    [
        _claim_text("other.pt"),
        cm.ClaimText("Source: 0.pt | Bogus: x"),
        cm.ClaimText("Kind: pointer"),
    ],
    ids=["other-source", "unknown-key", "no-source"],
)
def test_relabel_entry_leaves_another_or_unreadable_claim_string(
    text: cm.ClaimText,
) -> None:
    assert relabel_entry(text, "0.pt", "real.pt") is text


@pytest.mark.parametrize(
    ("method", "technique"),
    [
        ("tensor_element_sum", cm.TECHNIQUE_TENSOR_ELEMENT_SUM),
        ("semver_bit_packed", cm.TECHNIQUE_PACKED_VERSION),
        ("crfsuite_model_type", cm.TECHNIQUE_CODE_LOOKUP),
    ],
    ids=["sum", "version", "code"],
)
def test_an_old_entry_is_the_fact_of_a_claim_resting_on_a_statement(
    method: str, technique: str
) -> None:
    """An entry of the old form with *method* and the claim of a value
    computed from what the file states (``declared``) are one fact, so a
    merge keeps the claim alone; the same claim as ``measured`` is another
    fact."""
    read = _measured("f", _content("m", "at"), technique)
    stated = _from_stated("f", _content("m", "at"), technique)
    entry = {"source": "m", "method": method}
    assert not cm.claim_problems(stated)
    assert states_same_fact(entry, stated)
    assert not states_same_fact(entry, read)
    assert not states_same_fact({**entry, "source": "n"}, stated)
    other = dataclasses.replace(stated, technique=cm.TECHNIQUE_CONTENT_HASH)
    assert not states_same_fact(entry, other)


def _taken(technique: str = cm.TECHNIQUE_STATED_COUNT) -> cm.Claim:
    """A count the file states, taken as it is: the originator's."""
    return cm.Claim(
        field="f",
        source=_content("m", "at"),
        asserter=cm.ORIGINATOR,
        technique=technique,
        basis=cm.DECLARED,
    )


#: Old entries of a count, as release 0.25.2 wrote them: (the entry's
#: words, whether it is the fact of the stated count, of a count Pitloom
#: made by walking the things).
_OLD_COUNTS = [
    ({"method": "one_weight_per_feature"}, True, False),
    ({"method": "array_length"}, True, True),
    ({"method": "array_length", "evidence": "declared"}, True, False),
    ({"method": "member_count"}, False, True),
]


@pytest.mark.parametrize(
    ("words", "is_stated", "is_counted"),
    _OLD_COUNTS,
    ids=["features", "array", "array-cut", "members"],
)
def test_an_old_entry_of_a_count_is_the_fact_of_the_claim_of_its_reading(
    words: dict[str, str], is_stated: bool, is_counted: bool
) -> None:
    """A count a header states is the originator's ``stated-count`` and a
    count Pitloom made is its ``element-count``, ``measured``. An old
    array length without ``Evidence`` was written for both; a feature
    count is never Pitloom's derivation, whatever the basis."""
    entry = {"source": "m", **words}
    stated = _taken()
    counted = _measured("f", _content("m", "at"), cm.TECHNIQUE_ELEMENT_COUNT)
    assert not cm.claim_problems(stated)
    assert states_same_fact(entry, stated) is is_stated
    assert states_same_fact(entry, counted) is is_counted
    # A derivation resting on a statement is the shape of no count.
    derived = dataclasses.replace(counted, basis=cm.DECLARED)
    assert not states_same_fact(entry, derived)
    assert not states_same_fact(entry, _taken(cm.TECHNIQUE_POINTER_OID))
    assert not states_same_fact({**entry, "source": "n"}, stated)
