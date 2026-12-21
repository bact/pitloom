# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the build directory of PDM file discovery: an empty directory
Pitloom makes, which a build hook may write to, removed by the cleanup the
discovery returns (:mod:`pitloom.core._models_wheel_dispatch`,
:mod:`pitloom.core._models_wheel_pdm`).

See also: tests/core/models_wheel/test_models_wheel_pdm.py (the PDM
discoverer), tests/core/models_wheel/test_models_wheel_dispatch.py.
"""

from __future__ import annotations

import hashlib
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import _models_wheel_dispatch, _models_wheel_pdm
from pitloom.core._models_wheel import get_wheel_files
from pitloom.core._models_wheel_dispatch import _discover_included_files
from pitloom.core._models_wheel_types import IncludedFile
from pitloom.core.internal_error import InternalError

pytestmark = pytest.mark.platform

_PYPROJECT = (
    '[build-system]\nrequires = ["pdm-backend"]\n'
    'build-backend = "pdm.backend"\n\n'
    '[project]\nname = "pkg"\nversion = "0.1.0"\n'
)
_GENERATED = "pkg/_generated.py"


# pylint: disable-next=too-few-public-methods
class _WritingHook:
    """A build hook that writes one file to the build directory, as
    ``run-setuptools`` or a project's own hook does (never a project's
    code: injected by the test)."""

    def pdm_build_update_files(self, context: Any, files: Any) -> None:
        """Write :data:`_GENERATED` under ``context.build_dir``."""
        del files
        target = context.ensure_build_dir() / _GENERATED
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"x = 1\n")


def _project(tmp_path: Path) -> Path:
    project_dir = tmp_path / "proj"
    (project_dir / "pkg").mkdir(parents=True)
    (project_dir / "pyproject.toml").write_text(_PYPROJECT, encoding="utf-8")
    (project_dir / "pkg" / "__init__.py").write_bytes(b"")
    return project_dir


@pytest.fixture(name="writing_hook")
def _writing_hook(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give every PDM builder made in discovery :class:`_WritingHook`."""
    real = _models_wheel_pdm.wheel_builder

    def with_hook(project_dir: Path, plugins: list[Any] | None = None) -> Any:
        builder = real(project_dir, plugins)
        # pylint: disable-next=protected-access
        hooks: list[Any] = builder._hooks
        hooks.append(_WritingHook())
        return builder

    monkeypatch.setattr(_models_wheel_pdm, "wheel_builder", with_hook)


@pytest.fixture(name="made_dirs")
def _made_dirs(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[Path]]:
    """Record each build directory the dispatch makes; remove any a failed
    test left."""
    made: list[Path] = []
    # pylint: disable-next=protected-access
    real = _models_wheel_dispatch._owned_build_dir

    def record() -> tuple[Path, Callable[[], None]]:
        path, remove = real()
        made.append(path)
        return path, remove

    monkeypatch.setattr(_models_wheel_dispatch, "_owned_build_dir", record)
    yield made
    for path in made:
        shutil.rmtree(path, ignore_errors=True)


def _generated(files: list[IncludedFile]) -> IncludedFile:
    (entry,) = [f for f in files if f.distribution_path == _GENERATED]
    return entry


@pytest.mark.usefixtures("writing_hook")
def test_a_file_a_hook_writes_lives_until_the_cleanup(
    tmp_path: Path, made_dirs: list[Path]
) -> None:
    """Listed, still on disk for the scan after discovery returns, and gone
    with its directory once the cleanup runs."""
    files, cleanup = _discover_included_files(_project(tmp_path))
    (build_dir,) = made_dirs
    generated = Path(_generated(files).path)
    assert generated.is_relative_to(build_dir)
    assert build_dir.name.startswith("pitloom-pdm-build-")
    assert generated.read_bytes() == b"x = 1\n"
    cleanup()
    assert not build_dir.exists()


def test_a_plain_project_leaves_no_build_directory(
    tmp_path: Path, made_dirs: list[Path]
) -> None:
    """No hook writes: the directory is made, stays empty, and the cleanup
    removes it."""
    files, cleanup = _discover_included_files(_project(tmp_path))
    assert {f.distribution_path for f in files} == {"pkg/__init__.py"}
    (build_dir,) = made_dirs
    assert not any(build_dir.iterdir())
    cleanup()
    assert not build_dir.exists()


def test_a_failed_discovery_removes_the_build_directory_at_once(
    tmp_path: Path,
    made_dirs: list[Path],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """pdm-backend fails: nothing is handed over, so the directory goes
    before the dispatch falls back."""

    def broken(project_dir: Path, plugins: list[Any] | None = None) -> Any:
        raise ValueError(f"no builder for {project_dir} {plugins}")

    monkeypatch.setattr(_models_wheel_pdm, "wheel_builder", broken)
    with caplog.at_level("WARNING"):
        _discover_included_files(_project(tmp_path))
    assert "PDM" in caplog.text
    (build_dir,) = made_dirs
    assert not build_dir.exists()


def test_an_error_escaping_discovery_removes_the_build_directory(
    tmp_path: Path, made_dirs: list[Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """An ``InternalError`` goes on through the dispatch, and the directory
    goes with it: nothing was handed over."""

    def broken(project_dir: Path, plugins: list[Any] | None = None) -> Any:
        raise InternalError(f"broken for {project_dir} {plugins}")

    monkeypatch.setattr(_models_wheel_pdm, "wheel_builder", broken)
    with pytest.raises(InternalError):
        _discover_included_files(_project(tmp_path))
    (build_dir,) = made_dirs
    assert not build_dir.exists()


@pytest.mark.usefixtures("writing_hook")
def test_the_scan_reads_a_hook_file_before_the_cleanup(
    tmp_path: Path, made_dirs: list[Path]
) -> None:
    """Through ``get_wheel_files()``: the hook's file is scanned (it has a
    digest), its directory outlives the scan, and the cleanup removes it."""
    _root, files, cleanup = get_wheel_files(_project(tmp_path))
    (scanned,) = [f for f in files if f.distribution_path == _GENERATED]
    assert scanned.digest_sha256 == hashlib.sha256(b"x = 1\n").hexdigest()
    (build_dir,) = made_dirs
    assert build_dir.is_dir()
    cleanup()
    assert not build_dir.exists()


@pytest.mark.usefixtures("writing_hook")
def test_a_direct_call_removes_its_own_build_directory(tmp_path: Path) -> None:
    """Without a *build_dir*, ``discover()`` uses one of its own and removes
    it before returning: the file is listed but no longer on disk."""
    files = _models_wheel_pdm.discover(_project(tmp_path))
    assert files is not None
    generated = Path(_generated(files).path)
    assert generated.parent.parent.name.startswith("pitloom-pdm-build-")
    assert not generated.parent.parent.exists()


@pytest.mark.usefixtures("writing_hook")
def test_a_given_build_directory_is_used_and_kept(tmp_path: Path) -> None:
    """A *build_dir* given is the hook's directory, and ``discover()``
    leaves its removal to the caller."""
    build_dir = tmp_path / "build"
    build_dir.mkdir()
    files = _models_wheel_pdm.discover(_project(tmp_path), build_dir=build_dir)
    assert files is not None
    assert Path(_generated(files).path) == build_dir / _GENERATED
    assert (build_dir / _GENERATED).is_file()
