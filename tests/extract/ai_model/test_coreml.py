# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Core ML adapter on built files: the fields, the claim of every
value, the type of model, the parameter count of each model type and why
there is none, the outcome the scanner records for it, and how a bound or
a failed read is said.

See also: :mod:`pitloom.extract.ai_model.coreml`,
``formats/test_coreml.py`` (the reader) and
``formats/test_coreml_program.py`` (the ML Program walk).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
import random
import sys
from pathlib import Path
from typing import NoReturn

import pytest

from pitloom.core.claim import outcome_string, reason_class
from pitloom.extract._model_named import read_model_file
from pitloom.extract.ai_model import _mapped_file as mapped_file
from pitloom.extract.ai_model import coreml as adapter
from pitloom.extract.ai_model.coreml import read_coreml
from pitloom.extract.ai_model.formats import Limits, Malformed
from pitloom.extract.ai_model.limits import ModelOverCap
from pitloom.logging_config import CODE_ATTR
from tests.extract.ai_model.entry_text import from_stated, implied, legacy, stated
from tests.fixtures.coreml_build import (
    COREMLTOOLS_VERSION_KEY,
    const,
    description,
    entry,
    feature,
    function,
    lfield,
    metadata,
    ml_program,
    model,
    multi_array,
    nested,
    op,
    program,
    rich,
    tensor_type,
    vfield,
)

pytestmark = pytest.mark.platform  # a memory map, closed before the file goes

#: A file name holding a newline cannot be made on Windows.
_WINDOWS = sys.platform == "win32"

_W = "@model_path/weights/weight.bin"
_COUNT_AT = "/mlProgram/functions"
_USER_AT = "/description/metadata/userDefined/" + COREMLTOOLS_VERSION_KEY


def _write(tmp_path: Path, data: bytes, name: str = "m.mlmodel") -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _not_measured(location: str, reason: str, note: str | None = None) -> str:
    text = (
        f"Source: m.mlmodel | Kind: artifact-content | Location: {location}"
        " | Asserter: sbom-tool | Method: derived | Technique: tensor-element-sum"
        f" | Basis: not-measured | Reason: {reason}"
        f" | Reason-Class: {reason_class(reason)}"
    )
    return text if note is None else f"{text} | Note: {note}"


def test_a_rich_model_maps_every_field_with_its_claim(tmp_path: Path) -> None:
    meta = read_coreml(_write(tmp_path, rich()))
    info = meta.format_info
    assert (info.model_format, info.format_version) == ("coreml", "7")
    assert (info.writing_tool, info.writing_tool_version) == ("coremltools", "9.0")
    assert (meta.name, meta.description, meta.version) == (
        None,
        "A linear layer",
        "1.0.0",
    )
    assert (meta.license, meta.originators) == ("Apache-2.0", ["Example Lab"])
    assert meta.type_of_model is None
    assert meta.parameter_count == 10
    assert meta.inputs == [
        {
            "name": "x",
            "description": "features",
            "feature_type": "multiArrayType",
            "dtype": "float32",
            "shape": [1, 4],
        }
    ]
    assert meta.properties["model_type"] == "mlProgram"
    label, at = "m.mlmodel", "/description/metadata/"
    assert meta.provenance == {
        "format_version": stated(label, "/specificationVersion"),
        "description": stated(label, at + "shortDescription"),
        "input": stated(label, "/description/input"),
        "license": legacy(label, at + "license"),
        "originator": stated(label, at + "author"),
        "output": stated(label, "/description/output"),
        "parameter_count": from_stated(label, _COUNT_AT, "tensor-element-sum"),
        "property.model_type": from_stated(label, "/mlProgram", "code-lookup"),
        "property.specification_version": stated(label, "/specificationVersion"),
        "property.user_defined.com.github.apple.coremltools.source": stated(
            label, at + "userDefined/com.github.apple.coremltools.source"
        ),
        "property.user_defined." + COREMLTOOLS_VERSION_KEY: stated(label, _USER_AT),
        "version": stated(label, at + "versionString"),
        "writing_tool": implied(label, _USER_AT, "format-implied"),
        "writing_tool_version": stated(label, _USER_AT),
    }


@pytest.mark.parametrize(
    ("member", "word"),
    [
        (300, "linear model"),
        (400, "linear model"),
        (301, "support vector machine"),
        (401, "support vector machine"),
        (302, "tree ensemble"),
        (402, "tree ensemble"),
        (500, None),
        (202, None),
    ],
    ids=["glm-r", "glm-c", "svm-r", "svm-c", "tree-r", "tree-c", "nn", "pipeline"],
)
def test_the_type_of_model_is_a_coined_word_or_none(
    tmp_path: Path, member: int, word: str | None
) -> None:
    meta = read_coreml(_write(tmp_path, model(lfield(member, b""))))
    assert meta.type_of_model == word
    name = meta.properties["model_type"]
    assert meta.provenance.get("type_of_model") == (
        None if word is None else from_stated("m.mlmodel", f"/{name}", "code-lookup")
    )


@pytest.mark.parametrize(
    ("data", "entry_text"),
    [
        (
            model(lfield(500, b"")),
            _not_measured("/neuralNetwork", "format-unsupported", "neuralNetwork"),
        ),
        (
            model(lfield(302, b"")),
            _not_measured(
                "/treeEnsembleRegressor", "format-unsupported", "treeEnsembleRegressor"
            ),
        ),
        (
            model(lfield(4000, b"")),
            _not_measured("/4000", "format-unsupported", "Type field 4000"),
        ),
        (
            model(ml_program(op("constexpr_lut_to_dense"))),
            _not_measured(
                _COUNT_AT, "weights-undecoded", "mlProgram: compressed weights"
            ),
        ),
        (
            model(
                ml_program(
                    nested("cond", const(tensor_type(2), blob=(_W, 0))),
                    const(tensor_type(3), blob=(_W, 0)),
                )
            ),
            _not_measured(
                _COUNT_AT,
                "source-malformed",
                "mlProgram: a weight blob stated with two element counts",
            ),
        ),
        (model(lfield(900, b"")), None),
        (model(lfield(607, b"")), None),
        (model(), None),
        (model(ml_program()), None),
    ],
    ids=[
        "neural-network",
        "tree",
        "undeclared",
        "compressed",
        "two-counts",
        "identity",
        "normalizer",
        "no-type",
        "empty-program",
    ],
)
def test_why_a_model_has_no_count(
    tmp_path: Path, data: bytes, entry_text: str | None
) -> None:
    meta = read_coreml(_write(tmp_path, data))
    assert meta.parameter_count is None
    assert meta.provenance.get("parameter_count") == entry_text


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (
            model(description(), lfield(500, b"")),
            "partial | Reason: format-unsupported"
            " | Reason-Class: unable | Note: neuralNetwork",
        ),
        (
            model(description(), ml_program(op("constexpr_x"))),
            "partial | Reason: weights-undecoded"
            " | Reason-Class: unable | Note: mlProgram: compressed weights",
        ),
        (model(description(), lfield(900, b"")), None),
        (model(description(), ml_program(const(tensor_type(2), blob=(_W, 0)))), None),
        (
            model(
                description(),
                ml_program(
                    nested("cond", const(tensor_type(2), blob=(_W, 0))),
                    const(tensor_type(3), blob=(_W, 0)),
                ),
            ),
            None,
        ),
    ],
    ids=["no-rule", "compressed", "weightless", "counted", "two-counts"],
)
def test_the_scanner_records_partial_for_a_count_it_cannot_make(
    tmp_path: Path, data: bytes, expected: str | None
) -> None:
    found = read_model_file(_write(tmp_path, data), shown="m.mlmodel")
    outcomes = [outcome_string(o) for o in found.source_outcome]
    assert outcomes == (
        []
        if expected is None
        else [f"Source: m.mlmodel | Kind: artifact-content | Outcome: {expected}"]
    )


@pytest.mark.parametrize(
    ("name", "shown"),
    [
        ("m.mlmodel", "m.mlmodel"),
        pytest.param(
            "m\nx.mlmodel",
            "m\\nx.mlmodel'",
            marks=pytest.mark.skipif(_WINDOWS, reason="no newline in a name"),
        ),
    ],
    ids=["plain", "newline"],
)
def test_a_blob_of_two_counts_is_said_once_and_the_model_kept(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str, shown: str
) -> None:
    counts = [const(tensor_type(n), blob=(_W, 0)) for n in (2, 3, 4, 3)]
    data = model(description(metadata(lfield(1, "about"))), ml_program(*counts))
    path = _write(tmp_path, data, name)
    with caplog.at_level(logging.WARNING):
        meta = read_coreml(path)
    [record] = caplog.records
    assert getattr(record, CODE_ATTR) == "parameter-count-invalid"
    text = record.getMessage()
    assert text.startswith("FORMAT=coreml FILE=")
    assert text.endswith(
        f"{shown}: an ML Program weight blob is stated with two element counts;"
        " parameter count not recorded"
    )
    assert "\n" not in text
    assert meta.parameter_count is None
    assert meta.description == "about"
    assert (
        "Reason: source-malformed | Reason-Class: fault"
        in meta.provenance["parameter_count"]
    )


def test_a_count_not_made_and_a_cut_field_are_two_outcomes(tmp_path: Path) -> None:
    """One ``partial`` outcome per reason: each its own ``Note``."""
    long = metadata(lfield(1, "x" * ((1 << 20) + 1)))
    data = model(description(long), lfield(500, b""))
    found = read_model_file(_write(tmp_path, data), shown="m.mlmodel")
    head = "Source: m.mlmodel | Kind: artifact-content | Outcome: partial | Reason: "
    assert [outcome_string(o) for o in found.source_outcome] == [
        head + "format-unsupported | Reason-Class: unable | Note: neuralNetwork",
        head
        + "over-reader-field-limit | Reason-Class: limit"
        + " | Note: Core ML string, byte limit 1048576",
    ]


def test_a_multi_function_model_places_its_io_in_the_default_function(
    tmp_path: Path,
) -> None:
    fn = lfield(1, "b") + lfield(2, feature("in", multi_array([1])))
    fn += lfield(6, feature("s", lfield(8, b"")))
    data = model(
        description(lfield(20, lfield(1, "a")), lfield(20, fn), lfield(21, "b"))
    )
    meta = read_coreml(_write(tmp_path, data))
    assert meta.provenance["input"] == stated(
        "m.mlmodel", "/description/functions/1/input"
    )
    assert meta.provenance["property.states"] == stated(
        "m.mlmodel", "/description/functions/1/state"
    )
    assert meta.provenance["property.functions"] == stated(
        "m.mlmodel", "/description/functions"
    )
    assert meta.properties["default_function_name"] == "b"


def test_the_other_properties_and_their_places(tmp_path: Path) -> None:
    data = model(
        description(
            lfield(11, "label"),
            lfield(12, "probs"),
            lfield(50, feature("t", multi_array([2]))),
        ),
        vfield(10, 1),
        lfield(500, b""),
        lfield(502, b""),
        lfield(5000, b""),
    )
    meta = read_coreml(_write(tmp_path, data))
    props, prov = meta.properties, meta.provenance
    assert props["type_members"] == "[500,502]"
    assert props["undeclared_fields"] == "[5000]"
    assert props["is_updatable"] == "true"
    assert (props["predicted_feature_name"], props["predicted_probabilities_name"]) == (
        "label",
        "probs",
    )
    assert prov["property.type_members"] == stated("m.mlmodel")
    assert prov["property.undeclared_fields"] == stated("m.mlmodel")
    assert prov["property.is_updatable"] == stated("m.mlmodel", "/isUpdatable")
    assert prov["property.training_inputs"] == stated(
        "m.mlmodel", "/description/trainingInput"
    )
    assert prov["property.predicted_feature_name"] == stated(
        "m.mlmodel", "/description/predictedFeatureName"
    )


def test_a_model_of_only_undeclared_fields_says_its_number(tmp_path: Path) -> None:
    meta = read_coreml(_write(tmp_path, model(lfield(5000, b""), spec=0)))
    assert "model_type" not in meta.properties
    assert meta.properties["model_type_field"] == "5000"
    assert meta.provenance["property.model_type_field"] == stated("m.mlmodel", "/5000")
    assert meta.format_info.format_version is None


@pytest.mark.parametrize(
    ("value", "tool"),
    [("9.0", "coremltools"), ("  ", None), (None, None)],
    ids=["stated", "blank", "absent"],
)
def test_the_writing_tool_needs_its_version_stated(
    tmp_path: Path, value: str | None, tool: str | None
) -> None:
    user = b"" if value is None else entry(100, COREMLTOOLS_VERSION_KEY, value)
    meta = read_coreml(_write(tmp_path, model(description(metadata(user)))))
    assert meta.format_info.writing_tool == tool
    assert ("writing_tool" in meta.provenance) is (tool is not None)


@pytest.mark.parametrize(
    ("limits", "data", "said"),
    [
        ({"max_coreml_user_defined": 1}, rich(), "userDefined entries not read"),
        (
            {"max_coreml_weights": 1},
            model(ml_program(const(tensor_type(1), blob=(_W, 0)),
                             const(tensor_type(1), blob=(_W, 1)))),
            "parameter count not recorded",
        ),
        (
            {"max_coreml_total_string_bytes": 60},
            model(description(metadata(lfield(1, "x" * 50))),
                  program({"main": function({"CoreML5": b""})})),
            "parameter count not recorded",
        ),
    ],
    ids=["header", "walk", "both"],
)  # fmt: skip
def test_a_bound_on_a_part_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    limits: dict[str, int],
    data: bytes,
    said: str,
) -> None:
    monkeypatch.setattr(adapter, "COREML_LIMITS", Limits(**limits))
    with caplog.at_level(logging.WARNING):
        meta = read_coreml(_write(tmp_path, data))
    [record] = caplog.records
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert said in record.getMessage()
    assert "FORMAT=coreml" in record.getMessage()
    if said.startswith("parameter"):
        assert meta.provenance["parameter_count"] == _not_measured(
            _COUNT_AT, "over-reader-field-limit"
        )


@pytest.mark.parametrize(
    ("bound", "limit", "reason"),
    [
        ("max_coreml_work", 5, "larger than the 5-unit Core-ML-read cap"),
        ("max_coreml_message_parts", 1, "Core-ML-message-parts cap"),
    ],
    ids=["work", "parts"],
)
def test_a_bound_before_the_walk_is_a_cap_on_the_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bound: str, limit: int, reason: str
) -> None:
    monkeypatch.setattr(adapter, "COREML_LIMITS", Limits(**{bound: limit}))
    with pytest.raises(ModelOverCap) as raised:
        read_coreml(_write(tmp_path, rich() + description()))
    cap = raised.value.cap
    assert (cap.limit, cap.model_format) == (limit, "coreml")
    assert reason in cap.reason
    assert raised.value.fault == "over-reader-model-limit"


@pytest.mark.parametrize(
    "data",
    [b"\x0f", description(metadata(lfield(1, b"\xff")))],
    ids=["wire-type", "utf8"],
)
def test_a_file_that_does_not_parse_is_a_value_error(
    tmp_path: Path, data: bytes
) -> None:
    with pytest.raises(ValueError, match="^not a readable Core ML model") as raised:
        read_coreml(_write(tmp_path, data))
    assert isinstance(raised.value.__cause__, Malformed)


def test_an_empty_file_is_read_as_stating_nothing(tmp_path: Path) -> None:
    meta = read_coreml(_write(tmp_path, b""))
    assert meta.parameter_count is None and not meta.provenance


def test_a_file_that_cannot_be_opened_is_a_value_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="^Failed to read Core ML file"):
        read_coreml(tmp_path / "absent.mlmodel")


def test_a_file_that_cannot_be_mapped_is_a_value_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    error = OverflowError("cannot fit 'int' into an index-sized integer")

    def refuse(*_args: object, **_kwargs: object) -> NoReturn:
        raise error

    monkeypatch.setattr(mapped_file, "mmap", refuse)
    with pytest.raises(ValueError, match="^Failed to read Core ML file") as raised:
        read_coreml(_write(tmp_path, rich()))
    assert raised.value.__cause__ is error


def test_a_fuzz_corpus_raises_only_the_coded_failures(tmp_path: Path) -> None:
    """Seeded mutations of the rich model, read through the adapter: each
    is read, a :class:`ValueError` or a
    :class:`~pitloom.extract.ai_model.limits.ModelOverCap`."""
    data = rich()
    rng = random.Random("coreml-adapter")
    seen: set[str] = set()
    path = tmp_path / "f.mlmodel"
    for _ in range(300):
        mutated = bytearray(data)
        for _ in range(rng.randint(1, 4)):
            mutated[rng.randrange(len(mutated))] = rng.randrange(256)
        path.write_bytes(bytes(mutated))
        try:
            meta = read_coreml(path)
        except (ModelOverCap, ValueError) as exc:
            seen.add(type(exc).__name__)
        else:
            seen.add("read")
            assert all(isinstance(v, str) for v in meta.provenance.values())
    assert {"read", "ValueError"} <= seen
