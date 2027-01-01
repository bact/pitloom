# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``--allow-build``'s build-and-read fallback at the
``get_wheel_files()``/``_discover_included_files()`` dispatch level.

Split out of tests/core/models_wheel/test_models_wheel_dispatch.py
(already near this repo's file-size soft limit) purely to keep both
files under it -- no relationship to that file's own tests beyond both
covering ``get_wheel_files()`` dispatch.

See also: tests/core/models_wheel/test_models_wheel_build_and_read.py
for the generic mechanism's own standalone unit tests;
tests/core/models_wheel/test_models_wheel_dispatch.py for
``test_get_wheel_files_unhandled_backend_falls_back_with_warning``, which
this file's tests complement (uv_build's ``allow_build=False`` case is
covered there and deliberately left unchanged by this feature);
tests/core/models_wheel/test_models_wheel_build_timeout.py for
``--build-timeout``/``BuildSettings`` threading at this same dispatch
level, split out to keep both files under this repo's file-size soft
limit.
"""

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom.core._models_wheel_build_and_read import build_and_read_wheel
from pitloom.core._models_wheel_types import IncludedFile
from pitloom.core._project_code import ProjectCode
from pitloom.core.build_options import BuildOptions
from pitloom.core.models import get_wheel_files
from tests.build_and_read_shared import (
    BUILD_AND_READ,
    BuildAndReadResult,
    make_backend_project,
)


def _recording_hatchling_discover(
    calls: list[Path],
) -> Callable[[Path], list[IncludedFile]]:
    """A fake Hatchling ``discover()`` that records every call it
    receives, for asserting it either was or wasn't reached."""

    def _discover(
        project_dir: Path, *, code: ProjectCode = ProjectCode.LEFT_OUT
    ) -> list[IncludedFile]:
        assert code is ProjectCode.UNUSED  # another backend's project
        calls.append(project_dir)
        return []

    return _discover


def test_allow_build_dispatches_unhandled_backend_to_build_and_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A backend with no static discovery module (uv_build) reaches
    ``build_and_read_wheel()`` when ``allow_build=True``, never
    Hatchling."""
    make_backend_project(tmp_path, "uv_build")
    (tmp_path / "a.py").write_text("a = 1\n", encoding="utf-8")

    mock_build = mock.create_autospec(
        build_and_read_wheel,
        return_value=(
            [IncludedFile(path=str(tmp_path / "a.py"), distribution_path="pkg/a.py")],
            lambda: None,
        ),
    )
    hatchling_called: list[Path] = []
    monkeypatch.setattr(BUILD_AND_READ, mock_build)
    monkeypatch.setattr(
        "pitloom.core._models_wheel_hatchling.discover",
        _recording_hatchling_discover(hatchling_called),
    )

    _root, files, _ = get_wheel_files(tmp_path, build_options=BuildOptions(allow=True))

    assert not hatchling_called
    assert [f.distribution_path for f in files] == ["pkg/a.py"]


def test_allow_build_failure_falls_back_to_hatchling_with_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """When build-and-read itself fails (returns ``None``), the
    unhandled-backend path still falls back to the Hatchling heuristic --
    ``--allow-build``'s worst case must never be worse than not passing
    it at all."""
    make_backend_project(tmp_path, "uv_build")
    hatchling_called: list[Path] = []

    mock_build = mock.create_autospec(build_and_read_wheel, return_value=None)
    monkeypatch.setattr(BUILD_AND_READ, mock_build)
    monkeypatch.setattr(
        "pitloom.core._models_wheel_hatchling.discover",
        _recording_hatchling_discover(hatchling_called),
    )

    with caplog.at_level(logging.WARNING):
        get_wheel_files(tmp_path, build_options=BuildOptions(allow=True))

    assert hatchling_called
    assert "BuildOptions.allow runs a PEP 517 build" in caplog.text
    assert "build-and-read failed" in caplog.text


def test_allow_build_failure_hint_does_not_suggest_allow_build_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """When build-and-read was already tried (allow_build=True) and failed,
    the fallback WARNING:'s sharpened [tool.uv.build-backend]-overrides hint
    must NOT tell the user to "pass --allow-build". Compare the sibling
    ``allow_build=False`` case in test_models_wheel_dispatch.py's
    ``test_get_wheel_files_uv_build_fallback_warns_about_wheel_exclude``,
    where the hint IS expected (no build was attempted)."""
    make_backend_project(tmp_path, "uv_build")
    with (tmp_path / "pyproject.toml").open("a", encoding="utf-8") as f:
        f.write('\n[tool.uv.build-backend]\nwheel-exclude = ["pkg/vendored/**"]\n')

    mock_build = mock.create_autospec(build_and_read_wheel, return_value=None)
    monkeypatch.setattr(BUILD_AND_READ, mock_build)

    with caplog.at_level(logging.WARNING):
        get_wheel_files(tmp_path, build_options=BuildOptions(allow=True))

    assert "build-and-read failed" in caplog.text
    assert "pass --allow-build" not in caplog.text


@pytest.mark.parametrize("options", [BuildOptions(), None], ids=["offered", "not"])
def test_a_caller_with_no_build_option_names_none(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, options: BuildOptions | None
) -> None:
    make_backend_project(tmp_path, "uv_build")
    with (tmp_path / "pyproject.toml").open("a", encoding="utf-8") as f:
        f.write('\n[tool.uv.build-backend]\nwheel-exclude = ["pkg/vendored/**"]\n')
    with caplog.at_level(logging.WARNING):
        get_wheel_files(tmp_path, build_options=options)
    assert "uv_build" in caplog.text
    assert ("BuildOptions.allow" in caplog.text) == (options is not None)


def test_allow_build_second_tier_fallback_for_registered_backend_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A REGISTERED backend (setuptools) whose own static discoverer
    fails (returns None) must reach build-and-read before Hatchling, when
    allow_build=True -- the "robustness fallback for Track A" the
    mechanism is designed to provide for every backend automatically,
    with zero backend-specific wiring."""
    make_backend_project(tmp_path, "setuptools.build_meta")
    (tmp_path / "a.py").write_text("a = 1\n", encoding="utf-8")
    hatchling_called: list[Path] = []

    # The explicit None is the failure signal; mypy requires the return.
    # pylint: disable-next=useless-return
    def _failed_setuptools_discover(
        project_dir: Path,
        *,
        pyproject_data: dict[str, object] | None = None,
        code: ProjectCode = ProjectCode.LEFT_OUT,
    ) -> list[IncludedFile] | None:
        del project_dir, pyproject_data, code
        return None

    mock_build = mock.create_autospec(
        build_and_read_wheel,
        return_value=(
            [IncludedFile(path=str(tmp_path / "a.py"), distribution_path="pkg/a.py")],
            lambda: None,
        ),
    )
    monkeypatch.setattr(
        "pitloom.core._models_wheel_setuptools.discover", _failed_setuptools_discover
    )
    monkeypatch.setattr(BUILD_AND_READ, mock_build)
    monkeypatch.setattr(
        "pitloom.core._models_wheel_hatchling.discover",
        _recording_hatchling_discover(hatchling_called),
    )

    _root, files, _ = get_wheel_files(tmp_path, build_options=BuildOptions(allow=True))

    assert not hatchling_called
    assert [f.distribution_path for f in files] == ["pkg/a.py"]


def test_allow_build_registered_backend_and_build_and_read_both_fail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """When a registered backend's static discovery fails AND the
    build-and-read fallback also fails, the function must still fall
    through to _skip_hatchling_fallback()'s give-up path (an empty
    result, not a crash) -- covers the second, distinct occurrence of
    this fallback chain (registered-backend-failure path, not the
    no-static-module path)."""
    make_backend_project(tmp_path, "setuptools.build_meta")

    # The explicit None is the failure signal; mypy requires the return.
    # pylint: disable-next=useless-return
    def _failed_setuptools_discover(
        project_dir: Path,
        *,
        pyproject_data: dict[str, object] | None = None,
        code: ProjectCode = ProjectCode.LEFT_OUT,
    ) -> list[IncludedFile] | None:
        del project_dir, pyproject_data, code
        return None

    mock_build = mock.create_autospec(build_and_read_wheel, return_value=None)
    monkeypatch.setattr(
        "pitloom.core._models_wheel_setuptools.discover", _failed_setuptools_discover
    )
    monkeypatch.setattr(BUILD_AND_READ, mock_build)

    with caplog.at_level(logging.WARNING):
        root, files, _ = get_wheel_files(
            tmp_path, build_options=BuildOptions(allow=True)
        )

    assert root is None
    assert files == []


def test_allow_build_never_invoked_when_registered_backend_succeeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The inverse and equally important property: when a registered
    backend's own static discoverer already succeeds, build-and-read
    must NEVER be consulted, even with allow_build=True -- a real build
    must never run when the fast, safe static rescan already worked."""
    make_backend_project(tmp_path, "setuptools.build_meta")
    (tmp_path / "a.py").write_text("a = 1\n", encoding="utf-8")

    def _succeeding_setuptools_discover(
        project_dir: Path,
        *,
        pyproject_data: dict[str, object] | None = None,
        code: ProjectCode = ProjectCode.LEFT_OUT,
    ) -> list[IncludedFile] | None:
        del project_dir, pyproject_data, code
        return [IncludedFile(path=str(tmp_path / "a.py"), distribution_path="pkg/a.py")]

    monkeypatch.setattr(
        "pitloom.core._models_wheel_setuptools.discover",
        _succeeding_setuptools_discover,
    )

    with mock.patch(BUILD_AND_READ) as mock_build:
        _root, files, _ = get_wheel_files(
            tmp_path, build_options=BuildOptions(allow=True)
        )

    mock_build.assert_not_called()
    assert [f.distribution_path for f in files] == ["pkg/a.py"]


@pytest.mark.parametrize("backend_project", ["none", "hatchling"])
def test_allow_build_never_reachable_for_none_or_hatchling_backend(
    backend_project: str, tmp_path: Path
) -> None:
    """build_and_read_wheel() must never be reachable when the detected
    backend is None (no pyproject.toml at all) or explicitly Hatchling --
    both fall straight through to Hatchling's own in-process discover(),
    a separate code path not gated by allow_build at all today."""
    if backend_project == "hatchling":
        make_backend_project(tmp_path, "hatchling.build")
        (tmp_path / "pkg").mkdir()
        (tmp_path / "pkg" / "__init__.py").write_text("", encoding="utf-8")

    with mock.patch(BUILD_AND_READ) as mock_build:
        get_wheel_files(tmp_path, build_options=BuildOptions(allow=True))

    mock_build.assert_not_called()


def test_allow_build_cleanup_called_even_on_per_file_read_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cleanup callback from a build-and-read result
    must still run even when a per-file read inside get_wheel_files()'s
    shared loop raises -- otherwise a temp directory leaks silently on
    every partial failure."""
    make_backend_project(tmp_path, "uv_build")
    cleanup_calls: list[bool] = []
    # A real file, whose open is made to fail below: one that does not exist
    # is skipped in silence.
    real_file = tmp_path / "a.py"
    real_file.write_text("a = 1\n", encoding="utf-8")

    def _cleanup() -> None:
        cleanup_calls.append(True)

    def _fake_build_and_read(
        project_dir: Path, *, isolated: bool = True, timeout: int = 1200
    ) -> BuildAndReadResult:
        del project_dir, isolated, timeout
        return (
            [IncludedFile(path=str(real_file), distribution_path="pkg/a.py")],
            _cleanup,
        )

    real_open = Path.open

    def _raise_on_open(self: Path, *args: Any, **kwargs: Any) -> Any:
        if self == real_file:
            raise OSError("boom")
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(BUILD_AND_READ, _fake_build_and_read)
    monkeypatch.setattr(Path, "open", _raise_on_open)

    root, files, _ = get_wheel_files(tmp_path, build_options=BuildOptions(allow=True))

    assert root is None
    assert files == []
    assert cleanup_calls == [True]


def test_no_build_isolation_forwarded_to_build_and_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``BuildOptions(no_isolation=True)`` must reach build_and_read_wheel() as
    ``isolated=False`` -- never silently dropped or coerced back to
    isolated."""
    make_backend_project(tmp_path, "uv_build")

    mock_build = mock.create_autospec(build_and_read_wheel, return_value=None)
    monkeypatch.setattr(BUILD_AND_READ, mock_build)
    monkeypatch.setattr(
        "pitloom.core._models_wheel_hatchling.discover", lambda project_dir, **_: []
    )

    get_wheel_files(tmp_path, build_options=BuildOptions(allow=True, no_isolation=True))

    mock_build.assert_called_once()
    assert mock_build.call_args.kwargs["isolated"] is False
