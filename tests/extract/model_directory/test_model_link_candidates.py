# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model file or model directory that links out of the folder or project
scanned is not read as a model, said once (``file-unreadable/outside-model``):
no header verdict of the file it leads to; a link named itself is read. A
directory whose marker links out is not recognised by it, said once. A hub
cache reached through a linked repository folder or ``blobs/`` is said once
per model (``file-unreadable/linked-hub-repo``), not once per file. A path
is opened bound by the model's folder, so a directory on it swapped for a
link out is refused; a fail-closed path is keyed on its shortest part out.

See also: test_model_link_confinement.py (the reads of a model's files).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path, PurePath
from unittest import mock

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.model_member import LINK_OUT_OF_FOLDER
from pitloom.core.path_confine import OutsideRootError
from pitloom.core.project import ProjectFile
from pitloom.extract import _beside, _model_link_out
from pitloom.extract._beside import LeftFolderError, open_regular
from pitloom.extract._model_directory_disk import recognise_on_disk
from pitloom.extract._model_directory_walk import (
    ListedFile,
    measure_file,
    walk_directory,
)
from pitloom.extract._model_link_out import first_link_out
from pitloom.extract.model_target import model_files_in, resolve_sbom_target
from pitloom.extract.scanner_project import project_directories
from pitloom.messages import code_of
from tests._model_fixtures import copy_directory_fixture
from tests._symlink import CAN_SYMLINK
from tests.extract.model_grouping._grouping_fixtures import codes, put_read, scan

pytestmark = [
    pytest.mark.platform,
    pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege"),
]

_F = AiModelFormat
_OUT = "file-unreadable/outside-model"
_HUB = "file-unreadable/linked-hub-repo"
_LOG = "pitloom.extract._model_directory"


def _warned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]


@pytest.mark.parametrize("model", [True, False], ids=["a-model", "not-a-model"])
def test_a_folders_model_file_that_links_out_is_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, model: bool
) -> None:
    """No model and no header verdict of the file it leads to; the folder's
    one other model is its model; the link named itself is read."""
    secret = tmp_path / "elsewhere" / "s.safetensors"
    if model:
        put_read(_F.SAFETENSORS, secret.parent, secret.name)
    else:
        secret.parent.mkdir()
        secret.write_bytes(b"not a model at all")
    folder = tmp_path / "c3"
    put_read(_F.SAFETENSORS, folder, "a.safetensors")
    (folder / "b.safetensors").symlink_to(secret)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = model_files_in(folder, "c3")
    assert [m.shown for m in found] == ["c3/a.safetensors"]
    assert _warned(caplog) == [
        "FILE=c3/b.safetensors: a link out of the directory scanned; "
        "not read as a model"
    ]
    if model:  # named itself: read, the user's choice
        named = resolve_sbom_target(folder, subject="c3", file="b.safetensors")
        assert named.model is not None
        assert named.model.model_format is _F.SAFETENSORS


def test_a_folders_model_directory_that_links_out_is_none(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    source = copy_directory_fixture(_F.COREML_PACKAGE, tmp_path / "elsewhere")
    folder = tmp_path / "c3"
    folder.mkdir()
    (folder / source.name).symlink_to(source, target_is_directory=True)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        with pytest.raises(ValueError) as caught:  # why the folder has no model
            model_files_in(folder, "c3")
    assert (code_of(caught.value), caplog.records) == (_OUT, [])
    assert str(caught.value).startswith(f"FILE=c3/{source.name}: a link out")


def test_a_projects_model_file_and_directory_that_link_out_are_none(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = tmp_path / "p"
    mm = project / "src" / "pkg" / "mm"
    mm.mkdir(parents=True)
    secret = put_read(_F.SAFETENSORS, tmp_path / "elsewhere", "s.safetensors")
    (mm / "model.safetensors").symlink_to(secret)
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, tmp_path / "elsewhere")
    (mm / bundle.name).symlink_to(bundle, target_is_directory=True)
    names = ["src/pkg/mm/model.safetensors"] + [
        f"src/pkg/mm/{bundle.name}/{p.relative_to(bundle).as_posix()}"
        for p in sorted(bundle.rglob("*"))
        if p.is_file()
    ]
    files = [ProjectFile(name, name.removeprefix("src/")) for name in names]
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert not project_directories(project, files)
        assert not scan(project, files)
    assert codes(caplog.records) == [_OUT, _OUT]
    assert sorted(caplog.messages) == [
        "FILE=src/pkg/mm/model.safetensors: a link out of the directory scanned; "
        "not read as a model",
        f"FILE=src/pkg/mm/{bundle.name}: a link out of the directory scanned; "
        "not read as a model",
    ]


def test_a_marker_that_links_out_says_why_the_directory_is_none(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    source = copy_directory_fixture(_F.COREML_PACKAGE, tmp_path / "elsewhere")
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, tmp_path / "m")
    (bundle / "Manifest.json").unlink()
    (bundle / "Manifest.json").symlink_to(source / "Manifest.json")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert recognise_on_disk(bundle, "x.mlpackage") is None
        assert recognise_on_disk(bundle, "x.mlpackage") is None  # said once
    assert caplog.messages == [
        "FILE=x.mlpackage/Manifest.json: a link out of the model's directory; not read"
    ]


def _linked_hub(tmp_path: Path) -> Path:
    """A snapshot ``r`` of a hub repository folder that is a link, holding
    a Safetensors model and a ``config.json``, each a link into its
    ``blobs``."""
    real = tmp_path / "elsewhere" / "models--o--m"
    put_read(_F.SAFETENSORS, real / "blobs", "36a1")
    (real / "blobs" / "c0f").write_bytes(b"{}")
    repo = tmp_path / "cache" / "models--o--m"
    repo.parent.mkdir()
    repo.symlink_to(real, target_is_directory=True)
    snapshot = repo / "snapshots" / "r"
    snapshot.mkdir(parents=True)
    for name, blob in (("model.safetensors", "36a1"), ("config.json", "c0f")):
        (snapshot / name).symlink_to(Path("..", "..", "blobs", blob))
    return snapshot


def test_a_linked_hub_repository_is_said_once_per_model(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Its links into blobs: one line for the model; an ordinary link out
    beside them keeps its own line."""
    snapshot = _linked_hub(tmp_path)
    (snapshot / "w").symlink_to(put_read(_F.SAFETENSORS, tmp_path / "x", "w"))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        files = walk_directory(snapshot, "snap")
    assert {f.name: f.unmeasured for f in files} == dict.fromkeys(
        ("config.json", "model.safetensors", "w"), LINK_OUT_OF_FOLDER
    )
    assert codes(caplog.records) == [_HUB, _OUT]
    assert caplog.messages[0] == (
        "DIR=snap: in a Hugging Face cache whose repository directory or blobs/ "
        "is a link; its cache files not hashed; scan the model by its real path"
    )


def test_a_folder_in_a_linked_hub_repository_reads_no_candidate(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    snapshot = _linked_hub(tmp_path)
    put_read(_F.SAFETENSORS, snapshot, "b.safetensors")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        found = model_files_in(snapshot, "snap")
    assert [m.shown for m in found] == ["snap/b.safetensors"]
    assert codes(caplog.records) == [_HUB]


def test_a_directory_on_the_path_swapped_for_a_link_out_is_refused(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The file is no link; its directory ``sub`` became one after the
    walk entered it: the open is bound by the model's folder."""
    put_read(_F.SAFETENSORS, tmp_path / "elsewhere", "f")
    folder = tmp_path / "m"
    folder.mkdir()
    (folder / "sub").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    path = folder / "sub" / "f"
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        listed = measure_file(path, "sub/f", "m/sub/f", logging.getLogger(_LOG))
        assert listed.unmeasured is None  # its own directory: the control
        listed = measure_file(
            path, "sub/f", "m/sub/f", logging.getLogger(_LOG), folder=folder
        )
    assert listed == ListedFile("sub/f", unmeasured=LINK_OUT_OF_FOLDER)
    assert codes(caplog.records) == [_OUT]


def test_an_inside_link_before_an_unreported_junction_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``a`` is a link that stays; ``c/j`` leads out and is reported as
    nothing (a junction before Python 3.12): ``a/j`` is the link out."""
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "f").write_bytes(b"f")
    folder = tmp_path / "d"
    (folder / "c").mkdir(parents=True)
    (folder / "c" / "j").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    (folder / "a").symlink_to(folder / "c", target_is_directory=True)
    monkeypatch.setattr(_model_link_out, "isjunction", None)
    monkeypatch.setattr(_model_link_out, "islink", lambda path: Path(path).name == "a")
    assert first_link_out(folder, "a/j/f") == "a/j"


def test_a_reported_junction_that_stays_inside_is_no_link_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "f").write_bytes(b"f")
    (tmp_path / "d" / "j").mkdir(parents=True)
    (tmp_path / "d" / "j" / "k").symlink_to(tmp_path / "elsewhere" / "f")
    monkeypatch.setattr(
        _model_link_out, "isjunction", lambda path: Path(path).name == "j"
    )
    assert first_link_out(tmp_path / "d", "j/k") == "j/k"


def test_a_file_out_once_opened_is_left_folder_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The pre-open check let it be (mocked); the check on the file opened
    refuses it, as the folder's own error."""
    put_read(_F.SAFETENSORS, tmp_path / "elsewhere", "f")
    folder = tmp_path / "m"
    folder.mkdir()
    (folder / "f").symlink_to(tmp_path / "elsewhere" / "f")
    # pylint: disable-next=protected-access
    bound = mock.create_autospec(_beside._bound, return_value=PurePath(folder))
    monkeypatch.setattr(_beside, "_bound", bound)
    with pytest.raises(LeftFolderError) as raised:
        open_regular(folder / "f", folder=folder)
    assert isinstance(raised.value.__cause__, OutsideRootError)
    bound.assert_called_once()
