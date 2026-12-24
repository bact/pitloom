# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the fastText metadata extractor (mocked fasttext model).

See also: test_fasttext_integration.py for the real-fixture integration
tests.
"""

# pylint: disable=missing-function-docstring
# pylint: disable=redefined-outer-name
# pylint: disable=use-implicit-booleaness-not-comparison

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, TypedDict, cast
from unittest.mock import MagicMock, patch

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract.ai_model.fasttext import read_fasttext
from tests.extract.ai_model.fasttext_builders import fasttext_file

# The Python fasttext package exposes training configuration via the C++
# binding at model.f.getArgs().  Loss and model type are enum objects whose
# .name attribute gives the string value (e.g. "softmax", "supervised").


class _FasttextArgsConfig(TypedDict, total=True):
    model_name: str
    loss_name: str
    dim: int
    lr: float
    epoch: int
    word_ngrams: int
    min_count: int
    min_count_label: int
    minn: int
    maxn: int
    neg: int
    bucket: int
    ws: int


_FASTTEXT_ARGS_DEFAULTS: _FasttextArgsConfig = {
    "model_name": "skipgram",
    "loss_name": "ns",
    "dim": 100,
    "lr": 0.05,
    "epoch": 5,
    "word_ngrams": 1,
    "min_count": 5,
    "min_count_label": 0,
    "minn": 3,
    "maxn": 6,
    "neg": 5,
    "bucket": 2000000,
    "ws": 5,
}


def _make_fasttext_args(config: _FasttextArgsConfig) -> MagicMock:
    """Build a mock Args object as returned by model.f.getArgs().

    All keys must be present in *config*; merge with
    :data:`_FASTTEXT_ARGS_DEFAULTS` before calling when supplying partial
    overrides.
    """
    mock_loss = MagicMock()
    mock_loss.name = config["loss_name"]
    mock_model_enum = MagicMock()
    mock_model_enum.name = config["model_name"]

    args = MagicMock()
    args.dim = config["dim"]
    args.lr = config["lr"]
    args.epoch = config["epoch"]
    args.wordNgrams = config["word_ngrams"]
    args.minCount = config["min_count"]
    args.minCountLabel = config["min_count_label"]
    args.minn = config["minn"]
    args.maxn = config["maxn"]
    args.neg = config["neg"]
    args.bucket = config["bucket"]
    args.ws = config["ws"]
    args.loss = mock_loss
    args.model = mock_model_enum
    return args


def _make_fasttext_model(
    labels: list[str] | None = None,
    **kwargs: Any,
) -> MagicMock:
    """Build a mock fasttext model backed by a mock args object."""
    config = cast(_FasttextArgsConfig, {**_FASTTEXT_ARGS_DEFAULTS, **kwargs})
    args = _make_fasttext_args(config)
    mock_f = MagicMock(**{"getArgs.return_value": args, "isQuant.return_value": False})

    mock_model = MagicMock()
    mock_model.f = mock_f
    mock_model.get_labels.return_value = labels or []
    return mock_model


def test_fasttext_missing_library(tmp_path: Path) -> None:
    """``library-missing`` comes before the layout check: a cut file is not
    reported as unreadable when the library could not read it anyway."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(b"fake")
    with patch.dict("sys.modules", {"fasttext": None}):
        with pytest.raises(ImportError, match="fasttext"):
            read_fasttext(model_file)


def test_fasttext_load_failure(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file())

    mock_fasttext = MagicMock()
    mock_fasttext.load_model.side_effect = OSError("bad file")

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        with caplog.at_level(logging.DEBUG, logger="pitloom.extract.ai_model.fasttext"):
            with pytest.raises(ValueError, match="Failed to load fastText"):
                read_fasttext(model_file)

    # Load failure is logged at debug level before being re-raised.
    assert any("model.bin" in r.message for r in caplog.records)


def test_fasttext_get_args_failure_logs_and_returns_empty(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """model.f.getArgs() failing (e.g. an unexpected binding version) is
    caught, logged, and hyperparameters/type_of_model fall back to empty/None
    rather than raising."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file())

    mock_model = MagicMock()
    mock_model.f.getArgs.side_effect = RuntimeError("binding mismatch")
    mock_model.get_labels.return_value = ["word"]

    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        with caplog.at_level(logging.DEBUG, logger="pitloom.extract.ai_model.fasttext"):
            meta = read_fasttext(model_file)

    assert meta.hyperparameters == {}
    assert meta.type_of_model is None
    # not known to be supervised: its label list may be the vocabulary
    mock_model.get_labels.assert_not_called()
    assert meta.outputs == []
    (message,) = [r.getMessage() for r in caplog.records if "getArgs" in r.message]
    assert "properties.label, outputs" in message
    assert "properties.loss_name, " in message


def test_fasttext_get_labels_failure_logs_and_returns_empty_outputs(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """model.get_labels() failing is caught, logged, and outputs/labels fall
    back to empty rather than raising."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file())

    mock_model = _make_fasttext_model(model_name="supervised")
    mock_model.get_labels.side_effect = RuntimeError("binding mismatch")

    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        with caplog.at_level(logging.DEBUG, logger="pitloom.extract.ai_model.fasttext"):
            meta = read_fasttext(model_file)

    assert meta.outputs == []
    assert "label" not in meta.properties
    assert any("label" in r.message for r in caplog.records)


def test_fasttext_basic_extraction(tmp_path: Path) -> None:
    model_file = tmp_path / "skipgram.bin"
    model_file.write_bytes(fasttext_file())

    mock_model = _make_fasttext_model(
        model_name="skipgram", dim=300, lr=0.025, epoch=10
    )
    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)

    assert meta.format_info.model_format == AiModelFormat.FASTTEXT
    assert meta.type_of_model == "skipgram"
    assert meta.hyperparameters["dim"] == 300
    assert "lr" not in meta.hyperparameters  # not stored in the file
    assert meta.hyperparameters["epoch"] == 10
    assert meta.properties["loss_name"] == "ns"
    assert any(k.startswith("hyperparameter.") for k in meta.provenance)
    assert "type_of_model" in meta.provenance
    assert any(k.startswith("property.") for k in meta.provenance)


def test_fasttext_all_hyperparameters(tmp_path: Path) -> None:
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file())

    mock_model = _make_fasttext_model(
        word_ngrams=2,
        min_count=3,
        min_count_label=1,
        minn=2,
        maxn=5,
        neg=10,
        bucket=1000000,
        ws=3,
    )
    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)

    hp = meta.hyperparameters
    assert hp["wordNgrams"] == 2
    assert hp["minCount"] == 3
    assert "minCountLabel" not in hp
    assert hp["minn"] == 2
    assert hp["maxn"] == 5
    assert hp["neg"] == 10
    assert hp["bucket"] == 1000000
    assert hp["ws"] == 3


def test_fasttext_supervised_with_labels(tmp_path: Path) -> None:
    model_file = tmp_path / "classifier.bin"
    model_file.write_bytes(fasttext_file())

    mock_model = _make_fasttext_model(
        model_name="supervised",
        loss_name="softmax",
        dim=100,
        labels=["__label__pos", "__label__neg"],
    )
    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)

    assert meta.type_of_model == "supervised"
    assert meta.properties["loss_name"] == "softmax"
    assert json.loads(meta.properties["label"]) == ["__label__pos", "__label__neg"]


@pytest.mark.parametrize(
    "labels",
    [
        ["__label__a,b", "__label__c"],
        ['__label__say "hi"', "__label__plain"],
        ["__label__ดี", "__label__ไม่ดี,มาก", "__label__a"],
        ["z", "a", "m"],
    ],
    ids=["comma", "quote", "thai", "order-kept"],
)
def test_fasttext_labels_json_round_trip(tmp_path: Path, labels: list[str]) -> None:
    """Labels are a JSON array string: awkward characters survive, order kept."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file())
    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = _make_fasttext_model(
        model_name="supervised", loss_name="softmax", labels=labels
    )
    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)
    assert json.loads(meta.properties["label"]) == labels
    if any(ord(c) > 127 for label in labels for c in label):
        assert "ดี" in meta.properties["label"]


def test_fasttext_label_over_the_cap_keeps_the_count(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Same rule as CRFsuite: no label recorded, one warning, the label
    count still in ``outputs``."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file())
    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = _make_fasttext_model(
        model_name="supervised", labels=["__label__a", "x" * 4097]
    )
    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)
    (record,) = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert record.getMessage() == (
        f"FILE={model_file}: larger than the 4096-byte label cap; no label recorded"
    )
    assert "label" not in meta.properties
    assert "label" not in meta.raw_metadata
    assert "property.label" not in meta.provenance
    assert meta.outputs == [{"name": "label_probabilities", "shape": [2]}]


def test_fasttext_supervised_outputs_label_count(tmp_path: Path) -> None:
    model_file = tmp_path / "classifier.bin"
    model_file.write_bytes(fasttext_file())

    labels = ["__label__pos", "__label__neg", "__label__neu"]
    mock_model = _make_fasttext_model(
        model_name="supervised", loss_name="softmax", labels=labels
    )
    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)

    assert len(meta.outputs) == 1
    assert meta.outputs[0]["name"] == "label_probabilities"
    assert meta.outputs[0]["shape"] == [3]
    assert "output" in meta.provenance


@pytest.mark.parametrize(
    ("model_name", "labels_read", "domain"),
    [
        ("supervised", True, ["text classification", "natural language processing"]),
        ("skipgram", False, ["natural language processing"]),
        ("cbow", False, ["natural language processing"]),
    ],
)
def test_fasttext_labels_and_classification_only_when_supervised(
    tmp_path: Path, model_name: str, labels_read: bool, domain: list[str]
) -> None:
    """On a cbow or skipgram model fastText's get_labels() returns the word
    vocabulary (training text): never called, so no labels, no outputs and
    no text-classification domain; the training args are still read."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file())
    words = ["</s>", "secret", "words"]
    mock_model = _make_fasttext_model(model_name=model_name, labels=words)
    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)

    assert mock_model.get_labels.called is labels_read
    assert ("label" in meta.properties) is labels_read
    assert bool(meta.outputs) is labels_read
    assert meta.domain == domain
    assert meta.type_of_model == model_name
    assert meta.hyperparameters["dim"] == 100


def test_fasttext_ftz_extension(tmp_path: Path) -> None:
    model_file = tmp_path / "model.ftz"
    model_file.write_bytes(fasttext_file())

    mock_model = _make_fasttext_model(model_name="cbow")
    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)

    assert meta.format_info.model_format == AiModelFormat.FASTTEXT
    assert meta.type_of_model == "cbow"


def test_fasttext_args_partial_attributes_skip_none_values(tmp_path: Path) -> None:
    """When getattr(args, attr, None) returns None for some hyperparameter
    attrs (e.g. an older binding missing a field), those keys are simply
    skipped rather than added with a None value."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file())

    # pylint: disable-next=too-few-public-methods
    class _PartialArgs:
        # Only "dim" is present; all other hyperparameter attrs are absent,
        # so getattr(..., None) falls back to None and is skipped.
        dim = 100
        loss = None
        model = None

    mock_f = MagicMock()
    mock_f.getArgs.return_value = _PartialArgs()

    mock_model = MagicMock(spec=["f"])
    mock_model.f = mock_f

    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)

    assert meta.hyperparameters == {"dim": 100}
    assert "lr" not in meta.hyperparameters
    assert meta.type_of_model is None
    assert meta.properties == {}
    assert meta.outputs == []


def test_fasttext_no_loss_attribute_skips_loss_name(tmp_path: Path) -> None:
    """When args.loss is absent/falsy, "loss_name" is not added to
    properties and no properties.loss_name provenance entry is recorded."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file())

    mock_model = _make_fasttext_model()
    mock_model.f.getArgs.return_value.loss = None

    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)

    assert "loss_name" not in meta.properties
    assert "property.loss_name" not in meta.provenance


def test_fasttext_no_get_labels_method_returns_empty_outputs(
    tmp_path: Path,
) -> None:
    """When the model object has no get_labels attribute at all (as opposed
    to it raising), properties/outputs stay empty without touching
    get_labels."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file())

    mock_f = MagicMock()
    mock_f.getArgs.return_value = _make_fasttext_args(
        {**_FASTTEXT_ARGS_DEFAULTS, "model_name": "supervised"}
    )

    mock_model = MagicMock(spec=["f"])
    mock_model.f = mock_f

    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)

    assert meta.outputs == []
    assert "label" not in meta.properties


def test_fasttext_no_name_or_description(tmp_path: Path) -> None:
    """fastText models do not store a name or description field."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file())

    mock_model = _make_fasttext_model()
    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = mock_model

    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)

    assert meta.name is None
    assert meta.description is None
    assert meta.version is None


@pytest.mark.parametrize(
    ("version", "model_name", "maxn_kept"),
    [
        (12, "supervised", True),
        (11, "supervised", False),  # loader resets
        (11, "skipgram", True),  # only supervised
    ],
    ids=["v12", "v11-supervised", "v11-skipgram"],
)
def test_maxn_is_not_read_from_a_version_11_supervised_model(
    tmp_path: Path, version: int, model_name: str, maxn_kept: bool
) -> None:
    """The loader resets ``maxn`` there: the binding reports a default."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file(version=version))
    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = _make_fasttext_model(model_name=model_name)
    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)
    assert ("maxn" in meta.hyperparameters) is maxn_kept
    assert meta.hyperparameters["minn"] == 3  # the rest is read as before


def test_the_version_is_read_before_loading(tmp_path: Path) -> None:
    """With the layout check, before the loader runs: a file gone after
    loading still drops a version 11 supervised model's ``maxn``, and the
    rest is unchanged."""
    model_file = tmp_path / "model.bin"
    model_file.write_bytes(fasttext_file(version=11))
    mock_model = _make_fasttext_model(model_name="supervised")

    def load_then_vanish(_path: str) -> MagicMock:
        model_file.unlink()
        return mock_model

    mock_fasttext = MagicMock()
    mock_fasttext.load_model.side_effect = load_then_vanish
    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        meta = read_fasttext(model_file)
    assert "maxn" not in meta.hyperparameters and meta.hyperparameters["minn"] == 3
