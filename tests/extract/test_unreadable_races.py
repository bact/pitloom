# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The looks at an input that say why the system refuses it: what is gone
by then is left to the read, never called unreadable, and a refusal of one
part names that part.

See also: tests/test_unreadable_input_surfaces.py (each command).
"""

from __future__ import annotations

import errno
import logging
import os
import zipfile
from pathlib import Path

import pytest

from pitloom.assemble.spdx3.fragments import fragment_files
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.given_file import require_readable
from pitloom.extract import scanner_project
from pitloom.extract._model_left_out import LeftOut
from pitloom.extract._model_named_check import named_candidate
from pitloom.extract.project import _sdist_scan
from pitloom.extract.project._readable import refuse_unreadable_project
from pitloom.messages import CodedOSError, code_of
from pitloom.messages.files import SBOM_USE
from tests._code_records import coded
from tests._unreadable import refused

pytestmark = pytest.mark.platform

_LOG = logging.getLogger("pitloom.test")


def test_what_is_gone_is_left_to_the_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def vanished(_path: Path) -> bytes:
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT))

    monkeypatch.setattr(scanner_project, "read_ai_model_header", vanished)
    gone = tmp_path / "gone"
    require_readable(gone, use=SBOM_USE)
    require_readable(tmp_path, use=SBOM_USE)  # a directory is no file
    assert not fragment_files(gone)
    with pytest.raises(FileNotFoundError) as caught:
        named_candidate(gone.with_suffix(".gguf"), None).sniff()
    assert code_of(caught.value) is None
    held = LeftOut(_LOG)
    held.unlisted(gone, "gone")
    held.unlisted(tmp_path, "there")
    held.say()
    assert not coded(caplog)


def test_one_cause_is_held_per_file(caplog: pytest.LogCaptureFixture) -> None:
    held = LeftOut(_LOG)
    for reason in (errno.EACCES, errno.EIO):
        error = OSError(reason, os.strerror(reason))
        held.unread("m.gguf", error, AiModelFormat.GGUF)
    held.say()
    held.say()  # said, so no longer held
    ((code, line),) = coded(caplog)
    assert code == "file-unreadable" and os.strerror(errno.EACCES) in line


def test_a_project_file_that_cannot_be_looked_at_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The directory lists, its files cannot be looked at (read without
    search permission)."""
    marker = tmp_path / "pyproject.toml"
    marker.write_bytes(b"")
    with refused(marker, monkeypatch, unseen=True):
        with pytest.raises(CodedOSError) as caught:
            refuse_unreadable_project(tmp_path, shown="p")
    named = os.path.join("p", "pyproject.toml")
    assert str(caught.value).startswith(
        f"FILE={named}: could not read for the input check; "
    )


@pytest.mark.parametrize("broken", [False, True], ids=["refused", "damaged"])
def test_an_archive_opened_late_says_a_refusal_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, broken: bool
) -> None:
    path = tmp_path / "demo-1.0.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("demo-1.0/LICENSE", "MIT")
    if broken:
        path = tmp_path / "demo-1.0.tar.gz"
        path.write_bytes(b"\x1f\x8b\x08\x00damaged")
        with pytest.raises(Exception) as caught:
            _sdist_scan.read_named_member(path, "LICENSE")
        assert code_of(caught.value) is None
        return
    with refused(path, monkeypatch), pytest.raises(CodedOSError) as denied:
        _sdist_scan.read_named_member(path, "LICENSE")
    assert code_of(denied.value) == "file-unreadable"
    assert str(denied.value).startswith(f"FILE={path}: could not read for the SBOM; ")
