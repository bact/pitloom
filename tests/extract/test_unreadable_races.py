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
import tarfile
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
    _says_the_sdist(denied.value, path)


def _says_the_sdist(error: CodedOSError, path: Path) -> None:
    assert code_of(error) == "file-unreadable"
    assert str(error).startswith(f"FILE={path}: could not read for the SBOM; ")


@pytest.mark.parametrize("suffix", [".zip", ".tar.gz"])
@pytest.mark.parametrize("step", ["open", "list", "member", "caller"])
def test_an_error_is_the_archives_only_where_it_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, suffix: str, step: str
) -> None:
    """A bad disk at each step is the archive's, coded; what the caller does
    while it is open is not."""
    path = tmp_path / f"demo-1.0{suffix}"
    (tmp_path / "LICENSE").write_bytes(b"MIT")
    if suffix == ".zip":
        with zipfile.ZipFile(path, "w") as archive:
            archive.write(tmp_path / "LICENSE", "demo-1.0/PKG-INFO")
    else:
        with tarfile.open(path, "w:gz") as tar:
            tar.add(tmp_path / "LICENSE", "demo-1.0/PKG-INFO")
    failed = OSError(errno.EIO, os.strerror(errno.EIO))

    def fails(*_args: object, **_kwargs: object) -> None:
        raise failed

    kind = zipfile.ZipFile if suffix == ".zip" else tarfile.TarFile
    owner, name = {
        "open": (kind, "__init__"),
        "list": (
            _sdist_scan,
            "zip_file_members" if suffix == ".zip" else "file_members",
        ),
        "member": (kind, "open" if suffix == ".zip" else "extractfile"),
        "caller": (_sdist_scan, "_warn_shared_paths"),
    }[step]
    monkeypatch.setattr(owner, name, fails)
    with pytest.raises(OSError) as caught:
        _sdist_scan.scan_archive(path)
    if step == "caller":
        with pytest.raises(OSError) as own, _sdist_scan._opened(path, None):
            raise failed
        assert own.value is caught.value is failed
        return
    assert isinstance(caught.value, CodedOSError)
    assert caught.value.errno == errno.EIO
    _says_the_sdist(caught.value, path)
