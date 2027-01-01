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
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.assemble.spdx3.fragments import fragment_files
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.given_file import require_readable
from pitloom.core.path_confine import NotRegularFileError, OutsideRootError
from pitloom.extract import _model_folder, scanner_project
from pitloom.extract._model_left_out import LeftOut
from pitloom.extract._model_named import read_model_directory
from pitloom.extract._model_named_check import named_candidate
from pitloom.extract.model_target import model_files_in, resolve_sbom_target
from pitloom.extract.project import _sdist_scan
from pitloom.extract.project._readable import refuse_unreadable_project
from pitloom.messages import CodedOSError, CodedValueError, code_of
from pitloom.messages.files import SBOM_USE
from tests._code_records import coded
from tests._model_fixtures import copy_directory_fixture
from tests._unreadable import refused
from tests.extract.model_grouping._grouping_fixtures import put_read, put_unread

pytestmark = pytest.mark.platform

_F = AiModelFormat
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
    for swapped in (NotRegularFileError(), OutsideRootError()):  # since it was listed
        held.unread("p", swapped, _F.GGUF)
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
def test_an_archive_opened_late_says_a_refusal_or_the_damage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, broken: bool
) -> None:
    path = tmp_path / "demo-1.0.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("demo-1.0/LICENSE", "MIT")
    if broken:
        path = tmp_path / "demo-1.0.tar.gz"
        path.write_bytes(b"\x1f\x8b\x08\x00damaged")
        with pytest.raises(CodedValueError) as caught:
            _sdist_scan.read_named_member(path, "LICENSE")
        assert code_of(caught.value) == "sdist-unreadable"
        return
    with refused(path, monkeypatch), pytest.raises(CodedOSError) as denied:
        _sdist_scan.read_named_member(path, "LICENSE")
    _says_the_sdist(denied.value, path)


def _says_the_sdist(error: CodedOSError, path: Path) -> None:
    assert code_of(error) == "file-unreadable"
    assert str(error).startswith(f"FILE={path}: could not read for the SBOM; ")


@pytest.mark.parametrize("suffix", [".zip", ".tar.gz"])
@pytest.mark.parametrize("step", ["open", "list", "member", "caller"])
@pytest.mark.parametrize("number", [errno.EIO, errno.ENOENT, None])
def test_an_error_is_the_archives_only_where_it_is_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    suffix: str,
    step: str,
    number: int | None,
) -> None:
    """A bad disk at each step is the archive's, coded, and so is damage
    (``gzip.BadGzipFile``: no errno), by its own code; what the caller does
    while it is open is not, nor is an archive that is gone."""
    path = tmp_path / f"demo-1.0{suffix}"
    (tmp_path / "LICENSE").write_bytes(b"MIT")
    if suffix == ".zip":
        with zipfile.ZipFile(path, "w") as archive:
            archive.write(tmp_path / "LICENSE", "demo-1.0/PKG-INFO")
    else:
        with tarfile.open(path, "w:gz") as tar:
            tar.add(tmp_path / "LICENSE", "demo-1.0/PKG-INFO")
    failed = OSError("bad") if number is None else OSError(number, os.strerror(number))

    def fails(*_args: object, **_kwargs: object) -> None:
        raise failed

    kind = zipfile.ZipFile if suffix == ".zip" else tarfile.TarFile
    owner, name = {
        "open": (kind, "__init__"),
        "list": (_sdist_scan, "zip_links" if suffix == ".zip" else "file_members"),
        "member": (kind, "open" if suffix == ".zip" else "extractfile"),
        "caller": (_sdist_scan, "_warn_shared_paths"),
    }[step]
    monkeypatch.setattr(owner, name, fails)
    with pytest.raises((OSError, CodedValueError)) as caught:
        _sdist_scan.scan_archive(path)
    if step == "caller":
        # pylint: disable-next=protected-access
        with pytest.raises(OSError) as own, _sdist_scan._opened(path, None):
            raise failed
        assert own.value is failed
    if step == "caller" or number == errno.ENOENT:
        assert caught.value is failed
        return
    if number is None:
        assert code_of(caught.value) == "sdist-unreadable"
        return
    assert isinstance(caught.value, CodedOSError)
    assert caught.value.errno == errno.EIO
    _says_the_sdist(caught.value, path)


def _put_pointer(folder: Path) -> None:
    text = b"version https://git-lfs.github.com/spec/v1\noid sha256:%s\nsize 9\n"
    (folder / "p.gguf").write_bytes(text % (b"a" * 64))


def _put_marked(folder: Path) -> None:
    found = copy_directory_fixture(_F.TF_SAVEDMODEL, folder)
    for path in found.iterdir():
        path.rename(folder / path.name)


#: What a folder holds beside the ``m.safetensors`` the system refuses, and
#: how its read ends: with a model, or for the code of another cause.
_FOLDERS: dict[str, tuple[Callable[[Path], object], str | None]] = {
    "too-many-unread": (
        lambda folder: [
            put_unread(fmt, folder) for fmt in (_F.FLAX, _F.RUST_OT, _F.OPENVINO)
        ],
        "model-ambiguous/over-cap",
    ),
    "pointer": (_put_pointer, "lfs-pointer"),
    "one-unread": (lambda folder: put_unread(_F.FLAX, folder), None),
    "one-read": (
        lambda folder: put_read(_F.SAFETENSORS, folder, "z.safetensors"),
        None,
    ),
    "itself": (_put_marked, None),
}


@pytest.mark.parametrize("case", _FOLDERS)
def test_what_a_folder_leaves_out_is_said_however_its_read_ends(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    case: str,
) -> None:
    """Each end of the read says the file it could not look at, once."""
    monkeypatch.setattr(_model_folder, "MAX_FOLDER_CANDIDATES", 2)
    put, code = _FOLDERS[case]
    folder = tmp_path / "d"
    put_read(_F.SAFETENSORS, folder, "m.safetensors")
    put(folder)
    with refused(folder / "m.safetensors", monkeypatch):
        if code is None:
            assert resolve_sbom_target(folder, subject="d").model is not None
        else:
            with pytest.raises(ValueError) as caught:
                resolve_sbom_target(folder, subject="d")
            assert code_of(caught.value) == code
        if case in ("one-read", "one-unread"):
            assert len(model_files_in(folder)) == 1  # its own reading, said too
    held = [text for found, text in coded(caplog) if found == "file-unreadable"]
    assert len(held) == 1 + (code is None and case != "itself")
    assert all("m.safetensors: could not read header" in text for text in held)


def test_a_directory_recognised_by_another_marker_says_the_one_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    folder = tmp_path / "d"
    _put_marked(folder)
    (folder / "_CHECKPOINT_METADATA").write_text('{"item_handlers": {}}')
    with refused(folder / "saved_model.pb", monkeypatch):
        read_model_directory(folder)
    said = [text for code, text in coded(caplog) if code == "file-unreadable"]
    assert "saved_model.pb: could not read header" in said[0]
