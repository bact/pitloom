# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""When a model file has the media type registered for its format.

See also: tests/test_model_content_type_surfaces.py (the surfaces).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo
from pitloom.core.model_format_recognition import (
    BY_MARKER,
    BY_SIGNATURE,
    BY_SUFFIX,
    FormatRecognition,
)
from pitloom.core.model_media_type import (
    REGISTERED_MEDIA_TYPES,
    registered_media_type,
)
from pitloom.extract.ai_model import read_ai_model
from tests._model_fixtures import fixture_path

_F = AiModelFormat
_HDF5 = "application/vnd.hdfgroup.hdf5"


def _info(
    told: AiModelFormat, rule: str | None, opened_as: AiModelFormat | None = None
) -> AiModelFormatInfo:
    info = AiModelFormatInfo(model_format=told, opened_as=opened_as)
    info.mark_recognised(None if rule is None else FormatRecognition(told, rule))
    return info


@pytest.mark.parametrize(
    ("info", "expected"),
    [
        (_info(_F.HDF5, BY_SIGNATURE), _HDF5),  # its reader could not run
        (_info(_F.HDF5, BY_SUFFIX), None),
        (_info(_F.HDF5, BY_MARKER), None),  # the bytes of another file
        (_info(_F.HDF5, BY_SUFFIX, _F.HDF5), _HDF5),  # a userblock
        (_info(_F.KERAS, None, _F.HDF5), _HDF5),  # the caller named it
        (_info(_F.HDF5, None), None),  # a hand-built model
        (_info(_F.KERAS, BY_SUFFIX), None),  # a ZIP archive
        (_info(_F.GGUF, BY_SIGNATURE), None),  # none registered
        (AiModelFormatInfo(), None),
    ],
    ids=[
        "signature",
        "suffix",
        "marker",
        "opened",
        "opened-named",
        "hand-built",
        "keras-zip",
        "gguf",
        "empty",
    ],
)
def test_the_type_rests_on_the_bytes_seen(
    info: AiModelFormatInfo, expected: str | None
) -> None:
    assert registered_media_type(info) == expected


def test_a_format_restated_as_another_has_no_type() -> None:
    info = _info(_F.HDF5, BY_SIGNATURE, _F.HDF5)
    assert registered_media_type(info) == _HDF5
    info.model_format = _F.ONNX
    assert registered_media_type(info) is None


def test_a_caller_naming_the_format_seen_keeps_the_type() -> None:
    """A Keras model in an HDF5 file, which the caller calls HDF5."""
    info = _info(_F.KERAS, None, _F.HDF5)
    info.model_format = _F.HDF5
    assert info.read_format == _F.KERAS
    assert registered_media_type(info) == _HDF5


def test_a_type_is_not_that_of_a_file_with_other_bytes() -> None:
    info = _info(_F.HDF5, BY_SIGNATURE)
    info.other_bytes = True
    assert registered_media_type(info) is None


@pytest.mark.parametrize("userblock", [0, 512])
def test_an_hdf5_file_read_is_one_wherever_its_signature_is(
    tmp_path: Path, userblock: int
) -> None:
    h5py = pytest.importorskip("h5py")
    path = tmp_path / "m.h5"
    with h5py.File(path, "w", userblock_size=userblock):
        pass
    read = read_ai_model(path).format_info
    assert read.recognition is not None
    assert (read.recognition.rule == BY_SUFFIX) == bool(userblock)
    assert registered_media_type(read) == _HDF5


def test_a_keras_archive_has_none() -> None:
    assert registered_media_type(read_ai_model(fixture_path(_F.KERAS)).format_info) is (
        None
    )


def test_no_generic_container_is_in_the_table() -> None:
    assert not {"application/zip", "application/octet-stream"} & set(
        REGISTERED_MEDIA_TYPES.values()
    )
