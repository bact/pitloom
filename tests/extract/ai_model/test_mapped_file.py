# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one memory map of the TensorFlow Lite and Core ML adapters: a file
that cannot be mapped fails as any read does, for both.

See also: :mod:`pitloom.extract.ai_model._mapped_file`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.ai_model import _mapped_file
from pitloom.extract.ai_model.coreml import read_coreml
from pitloom.extract.ai_model.tflite import read_tflite

pytestmark = pytest.mark.platform  # files, a memory map

_READERS = [
    pytest.param(read_tflite, "TensorFlow Lite", id="tflite"),
    pytest.param(read_coreml, "Core ML", id="coreml"),
]


@pytest.mark.parametrize(("reader", "label"), _READERS)
@pytest.mark.parametrize(
    "error",
    [
        OverflowError("cannot fit 'int' into an index-sized integer"),
        ValueError("empty"),
    ],
    ids=["over-address-space", "emptied"],
)
def test_a_file_that_cannot_be_mapped_is_a_value_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    reader: Callable[[Path], AiModelMetadata],
    label: str,
    error: Exception,
) -> None:
    """A file over 2 GB on a 32-bit Python (``OverflowError``), or one
    emptied after its size was looked at, fails as any read does: only the
    documented exceptions leave the reader."""

    def refuse(*_args: object, **_kwargs: object) -> NoReturn:
        raise error

    monkeypatch.setattr(_mapped_file, "mmap", refuse)
    path = tmp_path / "model.bin"
    path.write_bytes(b"\x08\x01")
    with pytest.raises(ValueError, match=f"^Failed to read {label} file") as raised:
        reader(path)
    assert raised.value.__cause__ is error


@pytest.mark.parametrize(("reader", "label"), _READERS)
def test_a_file_that_cannot_be_opened_is_a_value_error(
    tmp_path: Path, reader: Callable[[Path], AiModelMetadata], label: str
) -> None:
    with pytest.raises(ValueError, match=f"^Failed to read {label} file") as raised:
        reader(tmp_path / "missing.bin")
    assert isinstance(raised.value.__cause__, OSError)


def test_an_empty_file_is_read_as_no_bytes(tmp_path: Path) -> None:
    path = tmp_path / "empty.bin"
    path.write_bytes(b"")
    with _mapped_file.mapped(path, "Core ML") as data:
        assert data == b""
