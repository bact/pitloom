# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An input the user named that the system refuses: one coded ``ERROR:``
(``file-unreadable``, ``dir-unlistable``) naming it as typed, exit 1, on the
CLI, and the coded error from the library; never a bare errno, a second line
or another cause.

See also: tests/test_unreadable_file_surfaces.py (a file of a readable
project) and tests/_unreadable.py (:func:`refused`).
"""

from __future__ import annotations

import errno
import io
import os
import pickle
import sys
import tarfile
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom import (
    enrich_model,
    generate_merged_sbom,
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract._model_folder import FolderModels
from pitloom.extract.project import read_project
from pitloom.extract.remote import huggingface, is_huggingface_source, parse_hf_model_id
from pitloom.messages import code_of
from tests._model_fixtures import copy_directory_fixture
from tests._symlink import CAN_SYMLINK
from tests._unreadable import refused
from tests._wheel_fixtures import make_wheel, run_cli
from tests.extract.model_grouping._grouping_fixtures import put_read

pytestmark = pytest.mark.platform

_F = AiModelFormat
_DENIED = os.strerror(errno.EACCES)
_FILE = "file-unreadable"
_DIR = "dir-unlistable"
_OUT = "file-unreadable/outside-model"
#: A name that could forge a line of its own, where a name may hold one.
_ODD = "a\nERROR: b" if sys.platform != "win32" else "a b"
_PYPROJECT = '[project]\nname = "demo"\nversion = "1.0"\n'
_HEADER = "could not read header"
_LIST = "could not list for file discovery"
_SBOM = "could not read for the SBOM"
_META = "could not read for the project metadata"
_INPUT = "could not read for the input check"


def _put_sdist(root: Path, kind: str) -> str:
    """An sdist holding a ``pyproject.toml`` alone, a ``.zip`` for *kind*
    ``zip``."""
    if kind == "zip":
        with zipfile.ZipFile(root / "demo-1.0.zip", "w") as archive:
            archive.writestr("demo-1.0/pyproject.toml", _PYPROJECT)
        return "demo-1.0.zip"
    with tarfile.open(root / "demo-1.0.tar.gz", "w:gz") as tar:
        info = tarfile.TarInfo("demo-1.0/pyproject.toml")
        info.size = len(_PYPROJECT)
        tar.addfile(info, io.BytesIO(_PYPROJECT.encode()))
    return "demo-1.0.tar.gz"


def _put_folder(root: Path, kind: str) -> tuple[str, str]:
    """A directory of *kind* in *root*: as named, and the path to refuse."""
    folder = root / "d"
    folder.mkdir()
    refuse = "d"
    if kind in ("project-folder", "pyproject.toml", "setup.cfg", "setup.py"):
        name = "pyproject.toml" if kind == "project-folder" else kind
        text = {"setup.py": "import setuptools\nsetuptools.setup(name='demo')\n"}
        (folder / name).write_text(text.get(name, _PYPROJECT), encoding="utf-8")
        refuse = "d" if kind == "project-folder" else f"d/{kind}"
    elif kind == "marker":
        copy_directory_fixture(_F.TF_SAVEDMODEL, folder)
        (found,) = folder.iterdir()
        named = found.relative_to(root).as_posix()
        return named, f"{named}/saved_model.pb"
    elif kind == "fragments":
        (folder / "f.json").write_text("{}", encoding="utf-8")
    else:
        put_read(_F.SAFETENSORS, folder, "m.safetensors")
        refuse = "d/m.safetensors" if kind == "only-model" else "d"
    return "d", refuse


def _put(root: Path, kind: str) -> tuple[str, str]:
    """An input of *kind* in *root*: as named, and the path to refuse."""
    if kind == "model":
        put_read(_F.SAFETENSORS, root, "m.safetensors")
        named = "m.safetensors"
    elif kind in ("sdist", "zip"):
        named = _put_sdist(root, kind)
    elif kind == "wheel":
        named = make_wheel(root).name
    else:
        return _put_folder(root, kind)
    return named, named


_CASES = [
    *((command, "model", _FILE, _HEADER) for command in ("model", "generate")),
    ("enrich", "model", _FILE, _HEADER),
    *((command, "folder", _DIR, _LIST) for command in ("model", "generate", "enrich")),
    *((command, "marker", _FILE, _HEADER) for command in ("model", "enrich")),
    *((command, "only-model", _FILE, _HEADER) for command in ("model", "generate")),
    *(
        (command, kind, code, why)
        for command in ("project", "generate")
        for kind, code, why in (
            ("project-folder", _DIR, _LIST),
            ("pyproject.toml", _FILE, _META),
            ("setup.cfg", _FILE, _META),
            ("setup.py", _FILE, _META),
            ("sdist", _FILE, _SBOM),
            ("zip", _FILE, _SBOM),
        )
    ),
    ("wheel", "wheel", _FILE, _SBOM),
    ("wheel --embed", "wheel", _FILE, _SBOM),
    ("generate", "wheel", _FILE, _SBOM),
    ("merge", "fragments", _DIR, _LIST),
    *(
        ("embed-wheel w.whl --project-dir", kind, code, why)
        for kind, code, why in (
            ("project-folder", _DIR, _LIST),
            ("setup.py", _FILE, _META),
            ("sdist", _FILE, _SBOM),
        )
    ),
]


@pytest.mark.parametrize(
    ("command", "kind", "code", "why"), _CASES, ids=[f"{c}-{k}" for c, k, *_ in _CASES]
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_cli_says_one_coded_error_naming_the_input_as_typed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
    kind: str,
    code: str,
    why: str,
) -> None:
    named, target = _put(tmp_path, kind)
    monkeypatch.chdir(tmp_path)
    argv = [*command.split(), named]
    if command.startswith("embed-wheel"):
        argv[1] = make_wheel(tmp_path / "w").relative_to(tmp_path).as_posix()
    elif command != "wheel --embed":
        argv += ["-o", "o.json"]
    with refused(tmp_path / target, monkeypatch):
        run = run_cli(monkeypatch, capsys, *argv)
    assert (run.status, run.out, run.codes) == (1, [], [code])
    (line,) = run.err
    subject = "DIR" if code == _DIR else "FILE"
    # The one model of a folder is named as the folder's lines name it.
    shown = "m.safetensors" if kind == "only-model" else target.replace("/", os.sep)
    assert f"{subject}={shown}: {why}; {_DENIED} [{code}]" in line.replace("/", os.sep)
    assert not (tmp_path / "o.json").exists()


_LIBRARY: list[tuple[Callable[[Path], Any], str, str, type[Exception]]] = [
    (generate_model_sbom, "model", _FILE, OSError),
    (generate_model_sbom, "folder", _DIR, OSError),
    (enrich_model, "model", _FILE, OSError),
    (enrich_model, "folder", _DIR, ValueError),
    (enrich_model, "marker", _FILE, ValueError),
    (generate_project_sbom, "project-folder", _DIR, OSError),
    (generate_project_sbom, "pyproject.toml", _FILE, ValueError),
    (generate_project_sbom, "setup.py", _FILE, ValueError),
    (generate_project_sbom, "sdist", _FILE, OSError),
    (read_project, "zip", _FILE, OSError),
    (generate_wheel_sbom, "wheel", _FILE, OSError),
    (generate_merged_sbom, "fragments", _DIR, OSError),
]


@pytest.mark.parametrize(
    ("call", "kind", "code", "kept"),
    _LIBRARY,
    ids=[f"{call.__name__}-{kind}" for call, kind, *_ in _LIBRARY],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_library_raises_the_coded_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    call: Callable[[Path], Any],
    kind: str,
    code: str,
    kept: type[Exception],
) -> None:
    """Still of the class the entry point documents, *kept*; an
    :class:`OSError` is the one the system raised, and says so when copied."""
    named, target = _put(tmp_path, kind)
    with refused(tmp_path / target, monkeypatch), pytest.raises(kept) as caught:
        call(tmp_path / named)
    assert (code_of(caught.value), caplog.records) == (code, [])
    assert _DENIED in str(caught.value)
    for error in (caught.value, pickle.loads(pickle.dumps(caught.value))):
        assert (code_of(error), str(error)) == (code, str(caught.value))
        if kept is OSError:
            assert isinstance(error, PermissionError)
            assert (error.errno, error.strerror) == (errno.EACCES, _DENIED)
            assert os.path.abspath(error.filename) == str(tmp_path / target)


def test_a_file_that_is_no_project_is_one_whether_or_not_it_opens(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Read access would not help: only an sdist's name is asked to open."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pyproject.toml").write_text(_PYPROJECT, encoding="utf-8")
    for name in ("pyproject.toml", make_wheel(tmp_path).name):
        with refused(tmp_path / name, monkeypatch):
            run = run_cli(monkeypatch, capsys, "project", name, "-o", "o.json")
            assert (run.status, run.codes) == (1, ["project-not-found"])
            with pytest.raises(FileNotFoundError) as caught:
                read_project(tmp_path / name)
        assert code_of(caught.value) == "project-not-found"


def test_a_link_that_loops_is_as_one_that_dangles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Nothing is at either: the listing of a directory raises for a loop
    alone."""
    if not CAN_SYMLINK:
        pytest.skip("no symlink privilege")
    monkeypatch.chdir(tmp_path)
    runs = []
    for target in ("gone", None):
        for name in ("m.gguf", "pyproject.toml", "config.json"):
            folder = tmp_path / f"{target}-{name}"
            folder.mkdir()
            (folder / name).symlink_to(target or name)
            for command in ("model", "generate", "project"):
                run = run_cli(monkeypatch, capsys, command, folder.name, "-o", "o.json")
                assert run.status == 1 and len(run.codes) == 1
                runs.append((name, command, run.codes))
    assert runs[: len(runs) // 2] == runs[len(runs) // 2 :]
    put_read(_F.SAFETENSORS, tmp_path / "None-m.gguf", "b.safetensors")
    run = run_cli(monkeypatch, capsys, "model", "None-m.gguf", "-o", "o.json")
    assert run.status == 0


def test_an_odd_name_is_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / _ODD
    put_read(_F.SAFETENSORS, folder, "m.safetensors")
    for command in ("model", "project", "merge"):
        with refused(folder, monkeypatch):
            run = run_cli(monkeypatch, capsys, command, _ODD, "-o", "o.json")
        assert (run.status, run.codes, len(run.err)) == (1, [_DIR], 1)


def test_a_setup_py_beside_a_setup_cfg_that_names_the_project_is_a_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Only a project nothing else names ends for it."""
    (tmp_path / "setup.py").write_text("x = 1\n", encoding="utf-8")
    cfg = tmp_path / "setup.cfg"
    cfg.write_text("[metadata]\nname = demo\nversion = 1\n", encoding="utf-8")
    with refused(tmp_path / "setup.py", monkeypatch):
        assert read_project(tmp_path)[0].name == "demo"
        assert [getattr(r, "pitloom_code", "") for r in caplog.records] == [_FILE]
        cfg.write_text("[metadata]\nversion = 1\n", encoding="utf-8")
        with pytest.raises(ValueError) as caught:
            read_project(tmp_path)
    assert code_of(caught.value) == _FILE


@pytest.mark.parametrize("other", [None, "b.safetensors"], ids=["only", "beside-one"])
def test_a_folders_unread_model_is_a_warning_beside_one_that_is_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    other: str | None,
) -> None:
    """Alone, the ``ERROR:`` says it, once; beside a model, the
    ``WARNING:`` does and the SBOM is written."""
    monkeypatch.chdir(tmp_path)
    put_read(_F.SAFETENSORS, tmp_path / "d", "a.safetensors")
    if other is not None:
        put_read(_F.SAFETENSORS, tmp_path / "d", other)
    with refused(tmp_path / "d" / "a.safetensors", monkeypatch):
        run = run_cli(monkeypatch, capsys, "model", "d", "-o", "o.json")
    said = [line for line in run.err if _HEADER in line]
    assert len(said) == 1
    assert said[0].startswith("ERROR: " if other is None else "WARNING: ")
    assert run.status == (1 if other is None else 0)


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege")
@pytest.mark.parametrize("command", ["model", "generate"])
def test_a_link_out_that_was_the_folders_one_model_is_why_it_has_none(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    """Two links: the first by name ends the run, the other is said; one the
    system refuses comes first."""
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "d"
    folder.mkdir()
    outside = put_read(_F.SAFETENSORS, tmp_path / "x", "s.safetensors")
    for name in ("b.safetensors", "a.safetensors"):
        (folder / name).symlink_to(outside)
    run = run_cli(monkeypatch, capsys, command, "d", "-o", "o.json")
    assert (run.status, run.codes) == (1, [_OUT, _OUT])
    assert [line.split(": ")[0] for line in run.err] == ["WARNING", "ERROR"]
    assert "FILE=b.safetensors: a link out" in run.err[0]
    assert "FILE=a.safetensors: a link out" in run.err[1]
    put_read(_F.SAFETENSORS, folder, "z.safetensors")
    with refused(folder / "z.safetensors", monkeypatch):
        run = run_cli(monkeypatch, capsys, command, "d", "-o", "o.json")
    # b.safetensors was said in the first run of this process.
    assert run.codes == [_OUT, _FILE]


def test_a_folder_gone_while_it_is_read_keeps_its_own_error(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        FolderModels(tmp_path / "gone", "", "gone")


@pytest.mark.parametrize("command", ["model", "generate"])
def test_a_path_that_cannot_be_looked_at_is_not_sent_to_the_hub(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    """``a/b`` is spelt as a model id; a name nothing local has still is
    one."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "b").write_bytes(b"x")
    (tmp_path / "docs").mkdir()  # a first part the Hub reserves
    with refused(tmp_path / "a", monkeypatch), refused(tmp_path / "docs", monkeypatch):
        assert parse_hf_model_id("a/b") is None
        assert not is_huggingface_source("a/b")
        assert not is_huggingface_source("docs/hub")
        with mock.patch.object(huggingface, "read_huggingface", autospec=True) as asked:
            run = run_cli(monkeypatch, capsys, command, "a/b", "-o", "o.json")
    assert (run.status, run.codes, asked.called) == (1, [_FILE], False)
    assert f"FILE=a/b: {_INPUT}; {_DENIED}" in run.err[0].replace(os.sep, "/")
    assert parse_hf_model_id("c/b") == "c/b"
    assert is_huggingface_source("docs/hub")


def test_a_fragment_that_cannot_be_looked_at_is_left_out_as_unreadable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The directory lists: its read of the file says why, not that there
    is no fragment."""
    (tmp_path / "f.json").write_text("{}", encoding="utf-8")
    with (
        mock.patch(
            "pitloom.assemble.spdx3._fragments_read.is_regular_file",
            autospec=True,
            side_effect=PermissionError(errno.EACCES, _DENIED),
        ),
        refused(tmp_path / "f.json", monkeypatch),
    ):
        run = run_cli(monkeypatch, capsys, "merge", tmp_path, "-o", tmp_path / "o.json")
    assert run.status == 1
    assert run.codes[0] == "fragment-unreadable"
