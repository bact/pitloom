# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""get_wheel_files(): a file header read in its script's encoding, and the
one warning for a header that is not text of it, named by a path that is
project-relative (a built file's distribution path).

See also: test_models_wheel_files.py (the header and content-type scans)
and tests/extract/test_file_headers_encoding.py (the decoding).
"""

from pathlib import Path

import pytest

from pitloom.core._models_wheel import _build_project_file_entry
from pitloom.core._models_wheel_types import FileScanConfig, IncludedFile
from pitloom.core.models import get_wheel_files
from pitloom.extract._file_headers import read_file_header

from .test_models_wheel_files import _make_header_project, _patch_recurse

pytestmark = pytest.mark.platform

_HEADER_LINE = "could not read for its file header; "
_LATIN_1_TAG = b"# SPDX-FileCopyrightText: 2020 Jos\xe9\n"


@pytest.mark.parametrize(
    ("cookie", "copyright_text", "message"),
    [
        (b"# -*- coding: latin-1 -*-\n", "2020 Jos\u00e9", None),
        (
            b"",
            None,
            "not UTF-8: 'utf-8' codec can't decode byte 0xe9 in position 34: "
            "invalid continuation byte",
        ),
        (
            b"# coding: ascii\n",
            None,
            "not text of the encoding its coding cookie names: 'ascii' codec "
            "can't decode byte 0xe9 in position 50: ordinal not in range(128)",
        ),
    ],
    ids=["cookie", "no-cookie", "cookie-wrong"],
)
def test_get_wheel_files_header_decoded_by_cookie(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    cookie: bytes,
    copyright_text: str | None,
    message: str | None,
) -> None:
    """A script's header is read in the encoding its cookie names; one it
    cannot decode records no value (not ``Jos``) and warns once, by path."""
    tagged_file, plain_file = _make_header_project(tmp_path)
    tagged_file.write_bytes(cookie + _LATIN_1_TAG)
    _patch_recurse(monkeypatch, tagged_file, plain_file)

    _root, files, _ = get_wheel_files(tmp_path, scan_file_headers=True)

    tagged = next(f for f in files if f.distribution_path == "pkg/tagged.py")
    assert tagged.copyright_text == copyright_text
    warned = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    expected = (
        [] if message is None else [f"FILE=pkg/tagged.py: {_HEADER_LINE}{message}"]
    )
    assert warned == expected


def test_a_built_file_header_warning_names_its_distribution_path(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """An ``--allow-build`` file lies in a temporary directory: the warning
    names its distribution path, never that absolute path."""
    built = tmp_path / "build" / "pkg" / "tagged.py"
    built.parent.mkdir(parents=True)
    built.write_bytes(_LATIN_1_TAG)
    project = tmp_path / "project"
    project.mkdir()
    entry, _ = _build_project_file_entry(
        built,
        IncludedFile(str(built), "pkg/tagged.py", built=True),
        project,
        need_bytes=True,
        skip_merkle_root=False,
        scan_config=FileScanConfig(read_file_header, None, (), "auto"),
    )
    assert entry.copyright_text is None
    assert entry.physical_path == built.as_posix()  # absolute
    messages = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert len(messages) == 1
    assert messages[0].startswith(f"FILE=pkg/tagged.py: {_HEADER_LINE}not UTF-8: ")
