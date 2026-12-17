# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The basis of each value a model reader derives: ``measured`` where
Pitloom read or counted the things themselves, ``declared`` where it
computed the value from what the file states. A count the file states
and Pitloom takes as it is is the file's own statement (``originator``,
``stated-count``, ``declared``, no method).

One row per writer: a parameter count rests on shapes (``declared``)
while a count of entries beside it in the same file stays ``measured``.
Two arrays of one GGUF file differ: a string array's entries are each met
by the read, an array of fixed-size elements is passed as one block and
has the count its head states.

See also: tests/core/claim/test_derived_basis.py (the weakest input),
tests/extract/ai_model/test_content_fact_labels.py (the whole entries).
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from pitloom.core.claim import Claim, claim_problems, parse_claim_string
from pitloom.extract.ai_model import _content_claims as claims
from pitloom.extract.ai_model import read_ai_model

pytestmark = pytest.mark.platform  # model files read, one memory-mapped

_ROOT = Path(__file__).parents[2] / "fixtures" / "aimodels"
_COUNT = "parameter_count"
_SUM, _ELEMENTS, _CODE = "tensor-element-sum", "element-count", "code-lookup"
_STATED, _READ = "declared", "measured"
#: The facets of a count the file states, taken as it is.
_TAKEN = ("originator", None, "stated-count", _STATED)

#: (fixture, library it needs, field, technique, basis); the technique
#: ``stated-count`` is the originator's, any other Pitloom's derivation.
_CASES = [
    # A sum of stated shapes, and the entries of an array beside it.
    ("gguf/stories260K.gguf", "gguf", _COUNT, _SUM, _STATED),
    (
        "gguf/stories260K.gguf",
        "gguf",
        "property.tokenizer.ggml.tokens.length",
        _ELEMENTS,
        _READ,
    ),
    # Fixed-size elements, passed as one block: the head's count.
    (
        "gguf/stories260K.gguf",
        "gguf",
        "property.tokenizer.ggml.scores.length",
        _TAKEN[2],
        _STATED,
    ),
    ("gguf/ggml-vocab-phi-3.gguf", "gguf", "quantization", _CODE, _STATED),
    (
        "safetensors/phi-tiny-random.safetensors",
        "safetensors",
        _COUNT,
        _SUM,
        _STATED,
    ),
    ("onnx/squeezenet1.1-7.onnx", "onnx", _COUNT, _SUM, _STATED),
    ("onnx/linear-classifier-ml.onnx", "onnx", "type_of_model", _CODE, _STATED),
    # Sizes a weights config states, and the members the archive lists.
    ("pytorch_pt2/example-model.pt2", "", _COUNT, _SUM, _STATED),
    (
        "pytorch_pt2/example-model.pt2",
        "",
        "property.archive_member_count",
        _ELEMENTS,
        _READ,
    ),
    # A count a chunk header states: nothing counted, nothing computed.
    ("crfsuite/complete.crfsuite", "", _COUNT, _TAKEN[2], _STATED),
    ("crfsuite/complete.crfsuite", "", "type_of_model", _CODE, _STATED),
    ("fasttext/lid.176.ftz", "fasttext", "type_of_model", _CODE, _STATED),
    ("numpy/example-model-v1.npy", "numpy", "property.header_encoding", _CODE, _STATED),
    (
        "numpy/example-model-bundle.npz",
        "numpy",
        "property.array_count",
        _ELEMENTS,
        _READ,
    ),
    ("keras/example-model.keras", "", "property.layer_count", _ELEMENTS, _READ),
]


@pytest.mark.parametrize(
    ("rel", "library", "field", "technique", "basis"),
    _CASES,
    ids=[f"{Path(c[0]).suffix[1:]}-{'-'.join(c[2].split('.')[-2:])}" for c in _CASES],
)
def test_a_derived_value_says_what_it_rests_on(
    rel: str, library: str, field: str, technique: str, basis: str
) -> None:
    if library:
        pytest.importorskip(library)
    entry = read_ai_model(_ROOT / rel).provenance[field]
    found = parse_claim_string(entry, field=field)
    assert not found.problems
    claim = found.claim
    whose = _TAKEN[:2] if technique == _TAKEN[2] else ("sbom-tool", "derived")
    assert (claim.asserter, claim.method) == whose
    assert (claim.technique, claim.basis) == (technique, basis)
    assert not claim_problems(claim)


def test_the_two_claim_helpers_differ_by_the_basis_only() -> None:
    source = claims.content_source("m.gguf", "tensor_infos")
    read = claims.measured_claim("x", source, _ELEMENTS)
    stated = claims.from_stated_claim("x", source, _ELEMENTS)
    assert (read.basis, stated.basis) == (_READ, _STATED)
    assert {read.asserter, stated.asserter} == {"sbom-tool"}
    assert {read.method, stated.method} == {"derived"}
    assert not claim_problems(read) and not claim_problems(stated)


def _facets(claim: Claim) -> tuple[str | None, ...]:
    return (claim.asserter, claim.method, claim.technique, claim.basis)


def test_each_parameter_count_claim_rests_on_a_statement() -> None:
    source = claims.content_source("m", "at")
    assert _facets(claims.tensor_sum_claim(source)) == (
        "sbom-tool",
        "derived",
        _SUM,
        _STATED,
    )
    # a header's count taken as it is: the file's statement, not a derivation
    assert _facets(claims.feature_count_claim(source)) == _TAKEN
    # the members an archive lists were read
    assert claims.archive_member_count_claim("m").basis == _READ
    # a count not made keeps the technique and says why
    unread = claims.not_measured_count_claim(source)
    assert (unread.technique, unread.basis) == (_SUM, "not-measured")


@pytest.mark.parametrize(
    ("walked", "facets"),
    [(True, ("sbom-tool", "derived", _ELEMENTS, _READ)), (False, _TAKEN)],
    ids=["walked", "stated"],
)
def test_an_array_length_is_pitlooms_only_when_its_elements_were_walked(
    walked: bool, facets: tuple[str | None, ...]
) -> None:
    source = claims.content_source("m.gguf", "k")
    claim = claims.array_length_claim("k", source, walked=walked)
    assert _facets(claim) == facets
    assert claim.field == "property.k"
    assert not claim_problems(claim)


def test_a_stated_count_is_one_shape_whatever_the_field() -> None:
    """An array's length and a parameter count a header states differ by
    the field only."""
    source = claims.content_source("m", "at")
    length = claims.array_length_claim("k", source, walked=False)
    count = claims.feature_count_claim(source)
    assert dataclasses.replace(length, field=count.field) == count
    assert count == claims.stated_count_claim(_COUNT, source)
