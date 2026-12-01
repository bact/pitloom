# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Edges of the Hugging Face config files beside a model
(:mod:`pitloom.extract._hf_sidecar`): a file replaced between the look and
the open, a folder that cannot be listed, a tokenizer file that is only
listed, and a model family the model file already states.

See also: tests/extract/test_hf_sidecar.py (the fields and their messages).
"""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
from unittest import mock

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.path_confine import NotRegularFileError
from pitloom.core.tokenizer_metadata import TokenizerFile
from pitloom.extract import _hf_sidecar
from pitloom.extract._hf_sidecar import fill_from_folder, open_regular
from tests._model_fixtures import make_hf_folder

pytestmark = pytest.mark.platform


def test_a_file_replaced_by_a_directory_between_the_look_and_the_open_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "config.json"
    target.write_bytes(b"{}")
    with open_regular(target) as handle:  # the control: a regular file opens
        assert handle.read() == b"{}"
    fake = mock.MagicMock(spec=os, wraps=os)
    fake.fstat.side_effect = lambda _fd: os.stat(tmp_path)  # a directory's
    monkeypatch.setattr(_hf_sidecar, "os", fake)
    with pytest.raises(NotRegularFileError):
        open_regular(target)
    fake.fstat.assert_called_once()  # it was looked at after the open


def test_a_folder_that_cannot_be_listed_gives_nothing_and_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    meta = AiModelMetadata()
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        fill_from_folder(meta, tmp_path / "vanished", "vanished/m.safetensors")
    assert (meta.type_of_model, meta.architecture) == (None, None)
    assert not meta.hyperparameters and meta.tokenizer is None
    assert not [r for r in caplog.records if r.levelno >= logging.INFO]


def test_a_tokenizer_file_that_is_not_parsed_is_listed_with_its_digest(
    tmp_path: Path,
) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    data = b'{"a": 0}'
    (folder / "vocab.json").write_bytes(data)
    meta = AiModelMetadata()
    fill_from_folder(meta, folder, "hf/m.safetensors")
    assert meta.tokenizer is not None
    assert TokenizerFile(
        "vocab.json", hashlib.sha256(data).hexdigest(), hashlib.sha512(data).hexdigest()
    ) in set(meta.tokenizer.files)


def test_a_model_family_the_model_file_states_is_kept(tmp_path: Path) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    control = AiModelMetadata()
    fill_from_folder(control, folder, "hf/m.safetensors")
    assert control.model_family not in (None, "base-name")  # the config's own
    meta = AiModelMetadata(model_family="base-name")
    fill_from_folder(meta, folder, "hf/m.safetensors")
    assert meta.model_family == "base-name"
    assert "model_family" not in meta.provenance
    assert meta.type_of_model == control.type_of_model == "gpt2"  # the rest filled
