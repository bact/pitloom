# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""get_wheel_files(): a packaged file longer than one chunk is read in
pieces, and described as one read whole.

See also: test_models_wheel_files.py (the header and content-type scans).
"""

import hashlib
import tracemalloc
from pathlib import Path

import pytest

from pitloom.core.file_hash import CHUNK_BYTES
from pitloom.core.models import get_wheel_files
from pitloom.core.project import ProjectFile
from pitloom.extract._file_headers import guess_content_type

from .test_models_wheel_files import _make_header_project, _patch_recurse

pytestmark = pytest.mark.platform

_HEADER = b"# SPDX-License-Identifier: MIT\n"
_CODE = b"def size(path: str) -> int:\n    return os.stat(path).st_size\n" * 20
_LONGER = [CHUNK_BYTES - 1, CHUNK_BYTES, CHUNK_BYTES + 1, 2 * CHUNK_BYTES + 7]


def _entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, data: bytes, *, hashed: bool = True
) -> ProjectFile:
    """The entry of a packaged file of no telling name that holds *data*."""
    tmp_path.mkdir(exist_ok=True)
    tagged, plain = _make_header_project(tmp_path)
    file = plain.with_name("blob")
    file.write_bytes(data)
    _patch_recurse(monkeypatch, tagged, file)
    _, files, _ = get_wheel_files(
        tmp_path,
        scan_file_headers=True,
        detect_content_type=True,
        skip_merkle_root=not hashed,
    )
    (entry,) = [f for f in files if f.physical_path == "pkg/blob"]
    return entry


@pytest.mark.parametrize("hashed", [True, False])
@pytest.mark.parametrize("size", _LONGER)
def test_a_file_of_about_a_chunk_is_described_as_read_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, size: int, hashed: bool
) -> None:
    """On both sides of a chunk's end. What tells the type stands at the end
    of the file, after blanks only, so its first chunk alone tells another."""
    pytest.importorskip("magika")
    data = _HEADER + b" " * (size - len(_HEADER) - len(_CODE)) + _CODE
    assert len(data) == size
    assert guess_content_type(data, "blob") != guess_content_type(
        data[: size - len(_CODE)], "blob"
    )

    entry = _entry(tmp_path, monkeypatch, data, hashed=hashed)

    assert (entry.content_type, entry.content_type_method) == guess_content_type(
        data, "blob"
    )
    assert entry.spdx_license_identifier == "MIT"
    digests = (entry.digest_sha256, entry.digest_sha512)
    if hashed:
        assert digests == (
            hashlib.sha256(data).hexdigest(),
            hashlib.sha512(data).hexdigest(),
        )
    else:
        assert digests == (None, None)


def test_a_long_file_is_never_held_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = b"\x7f" + bytes(24 * CHUNK_BYTES)
    _entry(tmp_path / "first", monkeypatch, b"x")  # what the first use loads
    tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        _entry(tmp_path / "again", monkeypatch, data)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak - before < 6 * CHUNK_BYTES


def test_a_read_that_fails_while_the_type_is_told_keeps_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Its hash is known by then: only the content type is not."""

    # pylint: disable-next=too-few-public-methods
    class _Failing:
        def identify_stream(self, stream: object) -> None:
            raise OSError(5, "Input/output error")

    monkeypatch.setattr("pitloom.extract._file_headers._get_magika", _Failing)
    data = bytes(CHUNK_BYTES + 1)

    entry = _entry(tmp_path, monkeypatch, data)

    assert entry.digest_sha256 == hashlib.sha256(data).hexdigest()
    assert entry.content_type is None
    assert "Input/output error" in caplog.text
