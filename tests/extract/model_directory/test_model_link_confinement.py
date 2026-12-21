# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A link out of a model's folder is not followed by any read: the hub
cache exception holds only for the cache's own ``blobs`` (neither it nor
the repository folder a link); a project's measured digests of a file
beside a model do not stand for a link out; the evidence and marker reads
of a ``config.json`` or a container marker give nothing through one, not
even an over-cap line; a link swapped between its check and its open is
refused on the file opened; a path a project lists that resolves out
by a part no check names as a link is taken as one out (fail closed); and
a path out of the project by its spelling (anchored, on Windows a rooted
one with no drive too, or leading up) is asked of no link.

See also: test_model_directory_links.py (a link out on every route).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path, PurePath, PureWindowsPath
from unittest import mock

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.model_member import LINK_OUT_OF_FOLDER
from pitloom.extract import _beside, _model_directory_walk, _model_link_out
from pitloom.extract._beside import hub_cache_blobs, link_leaves, read_head
from pitloom.extract._model_directory_disk import recognise_on_disk
from pitloom.extract._model_directory_walk import (
    ListedFile,
    confined,
    measure_file,
    walk_directory,
)
from pitloom.extract._model_evidence import config_on_disk
from pitloom.extract._model_sidecars import read_sidecar
from pitloom.extract.ai_model.hf_config import MODEL_CONFIG_MAX_BYTES
from pitloom.extract.model_target import read_model_file
from pitloom.extract.scanner_project import project_candidates
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import copy_directory_fixture, found_format
from tests._symlink import CAN_SYMLINK
from tests.extract.model_grouping._grouping_fixtures import (
    MODEL_CONFIG,
    codes,
    project_files,
    put_read,
    put_unread,
    scan,
)

pytestmark = pytest.mark.platform

_F = AiModelFormat
_OUT = "file-unreadable/outside-model"
_HUB = "file-unreadable/linked-hub-repo"
_LINKS = pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")


def _outside(tmp_path: Path, name: str, data: bytes) -> Path:
    """The file *name*, holding *data*, in a folder out of every model."""
    path = tmp_path / "elsewhere" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [getattr(r, CODE_ATTR, "") for r in caplog.records]


@_LINKS
@pytest.mark.parametrize("linked", ["blobs", "repo"])
def test_a_hub_layout_through_a_link_grants_no_exception(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, linked: str
) -> None:
    """A snapshot's link into a ``blobs`` that is a link, or into the
    ``blobs`` of a repository folder that is one, is a link out."""
    elsewhere = tmp_path / "elsewhere" / "models--o--m"
    _outside(tmp_path, "models--o--m/blobs/36a1", b"not the model's")
    repo = tmp_path / "cache" / "models--o--m"
    if linked == "repo":
        repo.parent.mkdir()
        repo.symlink_to(elsewhere, target_is_directory=True)
    else:
        repo.mkdir(parents=True)
        (repo / "blobs").symlink_to(elsewhere / "blobs", target_is_directory=True)
    bundle = copy_directory_fixture(_F.COREML_PACKAGE, repo / "snapshots" / "r")
    (bundle / "w").symlink_to(Path("..", "..", "..", "blobs", "36a1"))
    assert hub_cache_blobs(bundle) is None
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        model = read_model_file(bundle, shown="tiny.mlpackage")
    member = {m.name: m for m in model.member_files}["tiny.mlpackage/w"]
    assert (member.sha256, member.unmeasured) == (None, LINK_OUT_OF_FOLDER)
    assert _said(caplog) == [_HUB]  # one for the model, none for the file


@_LINKS
def test_a_snapshot_reached_through_a_link_keeps_its_blobs(tmp_path: Path) -> None:
    """The folder named through a link to a real snapshot: the cache's own
    ``blobs``, resolved."""
    snapshot = tmp_path / "models--o--m" / "snapshots" / "r"
    snapshot.mkdir(parents=True)
    (tmp_path / "mine").symlink_to(snapshot, target_is_directory=True)
    assert hub_cache_blobs(tmp_path / "mine") == hub_cache_blobs(snapshot)
    assert hub_cache_blobs(snapshot) is not None


@_LINKS
def test_a_projects_digests_do_not_stand_for_a_link_out(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The project lists the OpenVINO ``.bin`` with the digests its build
    reads through the link; the model records the link out, said once."""
    folder = tmp_path / "p"
    put_unread(_F.OPENVINO, folder)
    weights = folder / "openvino_model.bin"
    secret = _outside(tmp_path, "secret.bin", weights.read_bytes())
    weights.unlink()
    weights.symlink_to(secret)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        [model] = scan(folder, project_files(folder))
    member = {m.name: m for m in model.member_files}["openvino_model.bin"]
    assert (member.sha256, member.unmeasured) == (None, LINK_OUT_OF_FOLDER)
    assert codes(caplog.records) == [_OUT]


@_LINKS
@pytest.mark.parametrize("route", ["disk", "project"])
@pytest.mark.parametrize(
    "raw",
    [MODEL_CONFIG, MODEL_CONFIG + b" " * MODEL_CONFIG_MAX_BYTES],
    ids=["model", "over-cap"],
)
def test_a_config_through_a_link_out_is_no_evidence_and_not_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, raw: bytes
) -> None:
    folder = tmp_path / "m"
    model = put_read(_F.SAFETENSORS, folder, "model.safetensors")
    (folder / "config.json").symlink_to(_outside(tmp_path, "config.json", raw))
    if route == "disk":
        configured = config_on_disk(model, "m/model.safetensors")
    else:
        candidates = project_candidates(folder, project_files(folder))
        [ask] = [c.beside.model_config for c in candidates if c.read_path == model]
        assert ask is not None
        configured = ask
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert not configured()
    assert not caplog.records  # no over-cap line of a file out of the folder


@_LINKS
def test_a_marker_through_a_link_out_recognises_nothing(tmp_path: Path) -> None:
    source = copy_directory_fixture(_F.TF_SAVEDMODEL, tmp_path / "elsewhere")
    directory = tmp_path / "d"
    directory.mkdir()
    (directory / "saved_model.pb").symlink_to(source / "saved_model.pb")
    control = found_format(recognise_on_disk(source, "s"))
    assert control is _F.TF_SAVEDMODEL
    assert recognise_on_disk(directory, "d") is None


@_LINKS
def test_read_head_opens_no_link_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "m").mkdir()
    link = tmp_path / "m" / "x"
    link.symlink_to(_outside(tmp_path, "x", b"secret"))
    opened = mock.create_autospec(_beside.open_regular)
    monkeypatch.setattr(_beside, "open_regular", opened)
    assert read_head(link, 4, tmp_path / "m") is None
    opened.assert_not_called()


@_LINKS
@pytest.mark.parametrize("route", ["walk", "sidecar", "evidence"])
def test_a_link_swapped_after_its_check_is_refused_once_opened(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
) -> None:
    """The check says the link stays (it did when asked); the file opened
    is out of the folder: refused, not read."""
    folder, model = tmp_path / "m", tmp_path / "m" / "model.safetensors"
    folder.mkdir()
    (folder / "config.json").symlink_to(_outside(tmp_path, "c.json", MODEL_CONFIG))
    stays = mock.create_autospec(link_leaves, return_value=False)
    monkeypatch.setattr(_model_directory_walk, "link_leaves", stays)
    monkeypatch.setattr(_beside, "link_leaves", stays)
    out = ListedFile("config.json", unmeasured=LINK_OUT_OF_FOLDER)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        if route == "walk":
            assert walk_directory(folder, "m") == [out]
        elif route == "sidecar":
            read = read_sidecar(folder / "config.json", "config.json", "m/c")
            assert (read.listed, read.facts) == (out, None)
        else:
            assert not config_on_disk(model, "m/model.safetensors")()
    assert _said(caplog) == ([] if route == "evidence" else [_OUT])
    stays.assert_called()


def test_a_path_out_by_no_named_link_is_taken_as_one_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A path that resolves out though no part is a link the system
    reports (a junction before Python 3.12): its shortest part that
    resolves out is one link out, said once; a junction that is reported
    is named itself."""
    (tmp_path / "j" / "k").mkdir(parents=True)
    (tmp_path / "j" / "k" / "f").write_bytes(b"f")
    monkeypatch.setattr(
        _model_link_out, "_resolves_out", lambda _directory, _parts: True
    )
    listed = [ListedFile("j/k/f", "1" * 64, "2" * 128)]
    monkeypatch.setattr(_model_link_out, "isjunction", None)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        kept = confined(tmp_path, "d", listed)
    assert kept == [ListedFile("j", unmeasured=LINK_OUT_OF_FOLDER)]
    assert caplog.messages == [
        "FILE=d/j: a link out of the model's directory; not read"
    ]
    caplog.clear()
    monkeypatch.setattr(
        _model_link_out, "isjunction", lambda path: Path(path).name == "k"
    )
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        kept = confined(tmp_path, "d", listed)
    assert kept == [ListedFile("j/k", unmeasured=LINK_OUT_OF_FOLDER)]
    assert _said(caplog) == [_OUT]


@pytest.mark.parametrize(
    ("raw", "flavour", "outside"),
    [
        ("a/b.onnx", PurePath, False),
        ("a/../b.onnx", PurePath, False),
        ("../b.onnx", PurePath, True),
        ("a/../../b.onnx", PurePath, True),
        ("a\\b.onnx", PureWindowsPath, False),
        ("/etc/b.onnx", PureWindowsPath, True),  # rooted, no drive
        ("\\etc\\b.onnx", PureWindowsPath, True),
        ("C:b.onnx", PureWindowsPath, True),  # a drive, no root
        ("C:\\b.onnx", PureWindowsPath, True),
        ("\\\\srv\\share\\b.onnx", PureWindowsPath, True),
    ],
)
def test_a_path_out_of_the_project_by_its_spelling_is_placed_outside(
    raw: str, flavour: type[PurePath], outside: bool
) -> None:
    assert _model_link_out.placed_outside(raw, flavour) is outside


def test_a_path_leading_up_out_of_the_project_is_asked_of_no_link(
    tmp_path: Path,
) -> None:
    with mock.patch.object(_model_link_out, "candidate_out", autospec=True) as asked:
        assert not _model_link_out.project_link_out(tmp_path, "../b.onnx")
        assert not _model_link_out.project_link_out(tmp_path, str(tmp_path / "b"))
        assert not asked.called
        _model_link_out.project_link_out(tmp_path, "a/../b.onnx")
    asked.assert_called_once_with(tmp_path, "b.onnx", "b.onnx", "")


def test_an_unresolvable_hub_layout_is_no_linked_hub(tmp_path: Path) -> None:
    """A folder whose hub cache layout cannot be resolved (a link loop on
    Windows, a NUL): no linked hub is said; the link check fails closed."""
    for error in (OSError(40, "Too many levels of symbolic links"), ValueError()):
        with mock.patch.object(_beside, "_hub_blobs", side_effect=error):
            assert not _beside.in_linked_hub(tmp_path / "w", tmp_path)


@_LINKS
@pytest.mark.parametrize(
    ("root", "leaves"),
    [("clone", True), ("unknown", True), ("model", False)],
    ids=["clone", "no-clone-root", "inside-the-model"],
)
def test_a_link_in_a_clone_that_stays_in_it_is_asked_of_the_model(
    tmp_path: Path, root: str, leaves: bool
) -> None:
    """In a Git URL's clone a link that stays in the clone (or whose clone
    is not known) is still a link out of the model's folder when it leaves
    that: the clone's refusal covers only a link out of the clone."""
    clone = tmp_path / "clone"
    folder = clone / "m"
    folder.mkdir(parents=True)
    other = clone / "other.bin" if root != "model" else folder / "other.bin"
    other.write_bytes(b"1234")
    (folder / "w.bin").symlink_to(other)
    with reading_remote_clone(None if root == "unknown" else str(clone)):
        assert link_leaves(folder / "w.bin", folder) is leaves


@_LINKS
def test_measure_file_asks_the_link_check_itself(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Every caller asks the link check first; measure_file, the one rule,
    asks it too, so a caller that does not still hashes no file out."""
    folder = tmp_path / "m"
    folder.mkdir()
    (folder / "w.bin").symlink_to(_outside(tmp_path, "w.bin", b"1234"))
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        record = measure_file(folder / "w.bin", "w.bin", "m/w.bin", logging.getLogger())
    assert record == ListedFile("w.bin", unmeasured=LINK_OUT_OF_FOLDER)
    assert _said(caplog) == [_OUT]
