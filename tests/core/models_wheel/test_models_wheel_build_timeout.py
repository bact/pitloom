# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``--build-timeout``/``BuildOptions`` threading through
``get_wheel_files()``/``_discover_included_files()``'s ``--allow-build``
dispatch.

Split out of tests/core/models_wheel/test_models_wheel_allow_build.py to
keep both files under this repo's file-size soft limit -- no relationship
to that file's own tests beyond both covering ``get_wheel_files()``
dispatch with ``BuildOptions(allow=True)``.

See also: tests/core/models_wheel/test_models_wheel_allow_build.py for
every other ``--allow-build`` dispatch behaviour (unaffected by
``build_timeout``'s addition);
tests/core/models_wheel/test_models_wheel_build_and_read.py for
``build_and_read_wheel()``'s own timeout handling
(``BuildTimeoutError``/``KeyboardInterrupt``), which this dispatch-level
file does not re-test; tests/core/test_build_options.py for timeout
validation, which happens when ``BuildOptions`` is constructed.
"""

import logging
from pathlib import Path
from unittest import mock

import pytest

from pitloom.core._models_wheel_build_and_read import build_and_read_wheel
from pitloom.core._models_wheel_types import IncludedFile
from pitloom.core._project_code import ProjectCode
from pitloom.core.build_options import BuildOptions
from pitloom.core.models import get_wheel_files
from pitloom.logging_config import CODE_ATTR
from tests.build_and_read_shared import BUILD_AND_READ, make_backend_project


def test_allow_build_settings_reach_build_and_read_no_static_module(
    tmp_path: Path,
) -> None:
    """``BuildSettings`` (isolated, timeout) reaches ``build_and_read_wheel()``
    unchanged at the no-static-module call site (uv_build)."""
    make_backend_project(tmp_path, "uv_build")

    with mock.patch(BUILD_AND_READ, autospec=True, return_value=None) as mock_build:
        get_wheel_files(
            tmp_path,
            build_options=BuildOptions(allow=True, no_isolation=True, timeout=45),
        )

    mock_build.assert_called_once_with(tmp_path, isolated=False, timeout=45)


def test_allow_build_settings_reach_build_and_read_registered_backend(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``BuildSettings`` also reaches ``build_and_read_wheel()`` unchanged
    at the registered-backend-static-discovery-failed call site
    (setuptools) -- the second of the two call sites in
    ``_models_wheel_dispatch.py``."""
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

    monkeypatch.setattr(
        "pitloom.core._models_wheel_setuptools.discover", _failed_setuptools_discover
    )

    with mock.patch(BUILD_AND_READ, autospec=True, return_value=None) as mock_build:
        get_wheel_files(tmp_path, build_options=BuildOptions(allow=True, timeout=90))

    mock_build.assert_called_once_with(tmp_path, isolated=True, timeout=90)


def test_allow_build_security_warning_shows_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The security-relevant "runs a PEP 517 build" ``WARNING:``
    must show the resolved timeout in seconds."""
    make_backend_project(tmp_path, "uv_build")

    mock_build = mock.create_autospec(build_and_read_wheel, return_value=None)
    monkeypatch.setattr(BUILD_AND_READ, mock_build)
    monkeypatch.setattr(
        "pitloom.core._models_wheel_hatchling.discover", lambda project_dir, **_: []
    )

    with caplog.at_level(logging.WARNING):
        get_wheel_files(tmp_path, build_options=BuildOptions(allow=True, timeout=333))

    assert (
        "BuildOptions.allow runs a PEP 517 build for up to 333 seconds" in caplog.text
    )
    (record,) = [r for r in caplog.records if "PEP 517 build" in r.getMessage()]
    assert getattr(record, CODE_ATTR) == "build-code-unsafe"


def test_allow_build_timeout_fallback_warning_still_fires(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """When build-and-read itself times out (returns ``None``, same as
    any other failure from this dispatch level's point of view -- the
    timeout-specific ``WARNING:`` is logged inside
    ``build_and_read_wheel()`` itself, not here), the Hatchling fallback
    ``WARNING:`` must still fire -- a timeout is not a special case at
    this dispatch level."""
    make_backend_project(tmp_path, "uv_build")

    mock_build = mock.create_autospec(build_and_read_wheel, return_value=None)
    monkeypatch.setattr(BUILD_AND_READ, mock_build)
    monkeypatch.setattr(
        "pitloom.core._models_wheel_hatchling.discover", lambda project_dir, **_: []
    )

    with caplog.at_level(logging.WARNING):
        get_wheel_files(tmp_path, build_options=BuildOptions(allow=True, timeout=5))

    assert "build-and-read failed" in caplog.text


def test_stray_build_flags_never_start_a_build(tmp_path: Path) -> None:
    """``no_isolation``/``timeout`` without ``allow`` must never reach
    ``build_and_read_wheel()`` -- a timeout alone is not an opt-in."""
    make_backend_project(tmp_path, "uv_build")

    with mock.patch(BUILD_AND_READ) as mock_build:
        get_wheel_files(
            tmp_path, build_options=BuildOptions(no_isolation=True, timeout=45)
        )

    mock_build.assert_not_called()
