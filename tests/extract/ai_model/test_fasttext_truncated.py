# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A truncated fastText model is refused before the native loader runs: on
such a file the loader reports uninitialised values (a quantised model, a
``qout``, Args that differ run to run) or reads without end. So is a whole
one holding a value that crashes or hangs the loader, and one whose
n-grams are over the subword cap.

See also: tests/extract/ai_model/formats/test_fasttext_layout.py (the
layout check itself) and test_fasttext_mocked.py.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, create_autospec, patch

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.extract.ai_model import fasttext as fasttext_reader
from pitloom.extract.ai_model.fasttext import (
    MAX_FASTTEXT_SUBWORD_UNITS,
    read_fasttext,
)
from pitloom.extract.ai_model.limits import ModelOverCap
from pitloom.logging_config import CODE_ATTR
from tests.extract.ai_model.fasttext_builders import DICTIONARY_OFFSET, fasttext_file

from .test_fasttext_mocked import _make_fasttext_model

# Real binary fixtures, and files written and loaded through the binding.
pytestmark = pytest.mark.platform

_FT = Path(__file__).parents[2] / "fixtures" / "aimodels" / "fasttext"
_LENGTHS = [8, 64, 92, 100, 400, 50_000, -1]


def _cut(tmp_path: Path, name: str, length: int) -> Path:
    data = (_FT / name).read_bytes()
    path = tmp_path / f"cut{length}-{name}"
    path.write_bytes(data[:length])
    return path


@pytest.mark.parametrize("length", _LENGTHS)
@pytest.mark.parametrize("name", ["sentimentdemo.bin", "lid.176.ftz"])
def test_a_cut_model_is_refused_before_loading_the_same_way_each_time(
    tmp_path: Path, name: str, length: int
) -> None:
    """The loader, here a mock answering as a loaded cut file can (a
    quantised model), is never called; two reads give one reason."""
    path = _cut(tmp_path, name, length)
    model = _make_fasttext_model(model_name="supervised")
    model.f.isQuant.return_value = True
    mock_fasttext = MagicMock()
    mock_fasttext.load_model.return_value = model
    reasons = []
    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        for _ in range(2):
            with pytest.raises(ValueError) as caught:
                read_fasttext(path)
            reasons.append(str(caught.value))
    mock_fasttext.load_model.assert_not_called()
    assert reasons[0] == reasons[1]
    assert reasons[0].startswith("not a readable fastText model: truncated: ")
    assert str(tmp_path) not in reasons[0]  # the reason names no path


def _pruned_past_bucket() -> bytes:
    data = bytearray(fasttext_file(args={"bucket": 2**31 - 1}))
    data[DICTIONARY_OFFSET + 20 : DICTIONARY_OFFSET + 28] = (2**31).to_bytes(
        8, "little"
    )
    return bytes(data)


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (
            fasttext_file(args={"bucket": 0, "minn": 3, "maxn": 6}),
            "args.bucket is 0, with character n-grams of 3 to 6",
        ),
        (
            fasttext_file(args={"loss": 1}, counts=(1, 2**61)),
            f"dictionary entry of count {2**61}",
        ),
        (
            _pruned_past_bucket(),
            "pruned index of 2147483648 pairs, more than args.bucket 2147483647",
        ),
    ],
    ids=["bucket-0", "hs-count", "pruned"],
)
def test_a_whole_file_the_loader_cannot_load_is_refused_before_loading(
    tmp_path: Path, data: bytes, reason: str
) -> None:
    """SIGFPE, SIGSEGV or a loop without end in the loader: never reached."""
    path = tmp_path / "model.bin"
    path.write_bytes(data)
    mock_fasttext = MagicMock()
    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        with pytest.raises(ValueError) as caught:
            read_fasttext(path)
    mock_fasttext.load_model.assert_not_called()
    assert str(caught.value) == f"not a readable fastText model: {reason}"


def _over_subword_cap(tmp_path: Path) -> Path:
    path = tmp_path / "maxn.bin"
    args = {"minn": 0, "maxn": 2**31 - 1}
    path.write_bytes(fasttext_file(args=args, words=(b"w" * 3000,)))
    return path


def test_ngrams_over_the_subword_cap_are_over_cap(tmp_path: Path) -> None:
    path = _over_subword_cap(tmp_path)
    mock_fasttext = MagicMock()
    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        with pytest.raises(ModelOverCap) as caught:
            read_fasttext(path)
    mock_fasttext.load_model.assert_not_called()
    assert caught.value.cap.limit == MAX_FASTTEXT_SUBWORD_UNITS == 10**10
    assert caught.value.reason == (
        "larger than the 10000000000-unit fastText-subword cap"
    )
    assert caught.value.__cause__ is None


def test_a_dictionary_over_the_entry_cap_is_over_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "many.bin"
    path.write_bytes(fasttext_file(words=(b"", b"", b"")))
    # pylint: disable-next=protected-access
    limits = replace(fasttext_reader._LIMITS, max_fasttext_entries=3)
    monkeypatch.setattr(fasttext_reader, "_LIMITS", limits)
    monkeypatch.setattr(fasttext_reader, "MAX_FASTTEXT_ENTRIES", 3)
    mock_fasttext = MagicMock()
    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        with pytest.raises(ModelOverCap) as caught:
            read_fasttext(path)
    mock_fasttext.load_model.assert_not_called()
    assert caught.value.reason == "larger than the 3-entry fastText-dictionary cap"
    assert caught.value.cap.note == "fastText dictionary, entry limit 3"


def test_a_file_that_cannot_be_opened_is_a_value_error(tmp_path: Path) -> None:
    path = tmp_path / "dir.bin"
    path.mkdir()
    mock_fasttext = MagicMock()
    with patch.dict("sys.modules", {"fasttext": mock_fasttext}):
        with pytest.raises(ValueError, match="^Failed to read fastText file "):
            read_fasttext(path)
    mock_fasttext.load_model.assert_not_called()


def _never_load(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Replace the real ``fasttext.load_model`` with a spy that fails the
    test if called (the real one may not end on a cut file)."""
    fasttext = pytest.importorskip("fasttext")
    spy: MagicMock = create_autospec(
        fasttext.load_model, side_effect=AssertionError("native loader ran")
    )
    monkeypatch.setattr(fasttext, "load_model", spy)
    return spy


@pytest.mark.parametrize(
    ("over", "code", "text"),
    [
        (
            False,
            "model-unreadable",
            "not a readable fastText model: truncated: at least 416356 bytes needed, ",
        ),
        (
            True,
            "over-cap/reader-model-limit",
            ": larger than the 10000000000-unit fastText-subword cap; "
            "metadata not read",
        ),
    ],
    ids=["cut", "over-cap"],
)
def test_a_refused_model_is_a_stub_saying_why(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    over: bool,
    code: str,
    text: str,
) -> None:
    spy = _never_load(monkeypatch)
    path = _over_subword_cap(tmp_path) if over else _cut(tmp_path, "lid.176.ftz", 100)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        generate_model_sbom(path, output_path=tmp_path / "out.spdx3.json")
    spy.assert_not_called()
    (record,) = [r for r in caplog.records if hasattr(r, CODE_ATTR)]
    assert getattr(record, CODE_ATTR) == code
    assert record.levelno == logging.WARNING
    assert text in record.getMessage()
    assert "quantization" not in (tmp_path / "out.spdx3.json").read_text("utf-8")


@pytest.mark.parametrize(
    ("kwargs", "quantised", "qout"),
    [
        ({}, False, False),
        ({"flags": (1, 0)}, True, False),
        ({"flags": (1, 1), "qnorm": 1, "pruned": 2}, True, True),
        ({"version": 11, "args": {"bucket": 0, "minn": 3, "maxn": 6}}, False, False),
        ({"args": {"loss": 1}, "counts": (1, 10**15 - 1)}, False, False),
    ],
    ids=["dense", "quant-input", "quant-both", "v11-bucket-0", "hs-count"],
)
def test_the_binding_reads_a_built_file_as_the_layout_check_does(
    tmp_path: Path, kwargs: dict[str, Any], quantised: bool, qout: bool
) -> None:
    """Drift guard: the layout the check walks is the one the loader reads;
    and what it accepts at an edge (a version 11 supervised model with
    ``bucket`` 0 and ``maxn`` 6, the loader resetting ``maxn``; the largest
    count) the loader loads."""
    pytest.importorskip("fasttext")
    path = tmp_path / "built.bin"
    path.write_bytes(fasttext_file(**kwargs))
    meta = read_fasttext(path)
    assert (meta.quantization is not None) is quantised
    assert meta.hyperparameters.get("qout", False) is qout
    assert meta.hyperparameters["dim"] == 2
    assert meta.properties["label"] == '["__label__pos"]'
