# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""fastText quantisation: read from the ``quant_input`` flag
(``model.f.isQuant()``), never from the file suffix.

See also: test_fasttext_integration.py (the real fixtures) and
test_fasttext_mocked.py (a mocked model).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from pitloom.extract.ai_model.fasttext import read_fasttext
from tests.extract.ai_model.entry_text import from_stated

# Real binary fixtures, loaded through the native binding.
pytestmark = pytest.mark.platform

_FT = Path(__file__).parents[2] / "fixtures" / "aimodels" / "fasttext"
_SENTIMENT = _FT / "sentimentdemo.bin"


@pytest.mark.parametrize("name", ["sentimentdemo.bin", "lid.176.ftz"])
def test_a_quantised_model_records_product_quantization(name: str) -> None:
    """``sentimentdemo.bin`` is quantised too: the flag decides, not ``.ftz``."""
    pytest.importorskip("fasttext")
    meta = read_fasttext(_FT / name)
    assert meta.quantization == "product quantization"
    assert meta.hyperparameters["qout"] is False
    assert meta.provenance["quantization"] == from_stated(
        name, "quant_input", "code-lookup"
    )


def _wrapped_model(is_quant: Any, qout: bool) -> MagicMock:
    """The real ``sentimentdemo.bin`` behind a mock whose ``f.isQuant`` is
    *is_quant* (a return value, or an exception to raise), its ``args.qout``
    set to *qout*."""
    import fasttext  # pylint: disable=import-outside-toplevel

    real = fasttext.load_model(str(_SENTIMENT))
    args = real.f.getArgs()
    args.qout = qout
    wrapped = MagicMock(spec=type(real))  # the binding's _FastText
    wrapped.f = MagicMock(spec=type(real.f))
    wrapped.f.getArgs.return_value = args
    if isinstance(is_quant, Exception):
        wrapped.f.isQuant.side_effect = is_quant
    else:
        wrapped.f.isQuant.return_value = is_quant
    wrapped.get_labels.side_effect = real.get_labels
    return wrapped


@pytest.mark.parametrize(
    ("is_quant", "qout"),
    [(False, True), (RuntimeError("binding mismatch"), True), (True, True)],
    ids=["plain", "raises", "qout"],
)
def test_the_flag_decides_quantization_and_qout(
    is_quant: Any, qout: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """Not quantised, or the flag unreadable: neither ``quantization`` nor
    ``qout`` (even with ``args.qout`` set); an unreadable flag warns once and
    the rest is read. Quantised: ``qout`` is recorded as stored."""
    pytest.importorskip("fasttext")
    model = _wrapped_model(is_quant, qout)
    target = "pitloom.extract.ai_model.fasttext._load_fasttext_model"
    with patch(target, return_value=(model, 12)):
        meta = read_fasttext(_SENTIMENT)
    assert meta.hyperparameters["dim"] == 21 and meta.properties["label"]
    warnings = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    if is_quant is True:
        assert meta.quantization == "product quantization"
        assert meta.hyperparameters["qout"] is True
        assert not warnings
        return
    assert meta.quantization is None
    assert "qout" not in meta.hyperparameters
    assert "quantization" not in meta.provenance
    if isinstance(is_quant, Exception):
        (message,) = warnings
        assert "isQuant(): binding mismatch" in message
        assert "quantization, hyperparameters.qout" in message
    else:
        assert not warnings
