# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``warn_discovery_failed()`` (the shared per-backend
discovery-failure ``WARNING:``) and ``has_uv_build_backend_overrides()``.

``has_uv_build_backend_overrides()``: every malformed/
absent-nesting branch of its ``tool.uv.build-backend`` walk, plus the
tri-state (absent/empty/populated) distinction on the two file-filtering
keys themselves. See also:
tests/core/models_wheel/test_models_wheel_dispatch.py's
``test_get_wheel_files_uv_build_fallback_warns_about_wheel_exclude``/
``test_get_wheel_files_uv_build_fallback_no_hint_without_file_filter_keys``
for the end-to-end (parsed real pyproject.toml -> sharpened WARNING:)
behaviour this function feeds into.
"""

from __future__ import annotations

import errno
import importlib
import logging
import os
import sys
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

import pytest

from pitloom.core._models_wheel_hatchling import discover as discover_hatchling
from pitloom.core._models_wheel_types import (
    BackendPieceMissingError,
    discovery_failure_text,
    has_uv_build_backend_overrides,
    warn_discovery_failed,
)
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.models import get_wheel_files
from pitloom.core.quote_source import quote_source
from pitloom.logging_config import configure_logging
from tests._unreadable import refused

_MULTI_LINE = "first line\n\n  second line\r\nthird"
_ONE_LINE = "first line second line third"


@pytest.mark.parametrize(
    ("module_name", "backend", "raiser"),
    [
        pytest.param("flit", "Flit", ("flit_core.config", "read_flit_config")),
        pytest.param(
            "hatchling", "Hatchling", ("hatchling.builders.wheel", "WheelBuilder")
        ),
        pytest.param("pdm", "PDM", ("pitloom.core._models_wheel_pdm", "wheel_builder")),
        pytest.param("poetry", "Poetry", ("poetry.core.factory", "Factory")),
        pytest.param(
            "setuptools",
            "Setuptools",
            ("pitloom.core._models_wheel_setuptools", "_load_distribution"),
        ),
    ],
)
@pytest.mark.parametrize("clone", [False, True], ids=["local", "clone"])
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_backend_discovery_failure_logs_one_line(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    module_name: str,
    backend: str,
    raiser: tuple[str, str],
    clone: bool,
) -> None:
    """Every backend discoverer routes its blanket failure through the
    shared helper, which collapses a multi-line exception to one line; in
    a Git URL's clone it says the exception's type alone, as its text can
    quote a file the backend read."""
    module = importlib.import_module(f"pitloom.core._models_wheel_{module_name}")

    def fail(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise RuntimeError(_MULTI_LINE)

    monkeypatch.setattr(importlib.import_module(raiser[0]), raiser[1], fail)
    spy = mock.create_autospec(warn_discovery_failed, side_effect=warn_discovery_failed)
    monkeypatch.setattr(module, "warn_discovery_failed", spy)

    with caplog.at_level(logging.WARNING), ExitStack() as stack:
        if clone:
            stack.enter_context(reading_remote_clone(str(tmp_path)))
        assert module.discover(tmp_path) is None

    spy.assert_called_once()
    said = (
        "RuntimeError (text not shown for a downloaded repository)"
        if clone
        else _ONE_LINE
    )
    assert [r.getMessage() for r in caplog.records] == [
        f"DIR={tmp_path}: {backend} file discovery failed; {said}"
    ]


def test_pitloom_own_failure_text_is_said_in_a_clone(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING), reading_remote_clone(str(tmp_path)):
        warn_discovery_failed(
            logging.getLogger("pitloom.t"),
            "Flit",
            tmp_path,
            BackendPieceMissingError("mine"),
        )
    assert caplog.records[0].getMessage().endswith("; mine")


def test_real_hatchling_failure_is_one_tagged_stderr_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Hatchling's own "no directory matches the project name" error is
    multi-line; the WARNING must still be one ``WARNING:`` line."""
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "nomatch"\nversion = "0.1.0"\n', encoding="utf-8"
    )
    configure_logging(debug=False)

    assert discover_hatchling(tmp_path) is None

    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("WARNING: DIR=")
    assert ": Hatchling file discovery failed; " in lines[0]
    assert "no directory that matches the name of your project" in lines[0]


@pytest.mark.parametrize(
    ("pyproject_data", "expected"),
    [
        pytest.param({}, False, id="no_tool_table"),
        pytest.param({"tool": "not-a-dict"}, False, id="tool_not_a_dict"),
        pytest.param({"tool": {}}, False, id="tool_present_no_uv"),
        pytest.param({"tool": {"uv": "not-a-dict"}}, False, id="uv_not_a_dict"),
        pytest.param({"tool": {"uv": {}}}, False, id="uv_present_no_build_backend"),
        pytest.param(
            {"tool": {"uv": {"build-backend": "not-a-dict"}}},
            False,
            id="build_backend_not_a_dict",
        ),
        pytest.param(
            {"tool": {"uv": {"build-backend": {}}}},
            False,
            id="build_backend_present_but_empty",
        ),
        pytest.param(
            {"tool": {"uv": {"build-backend": {"module-root": ""}}}},
            False,
            id="only_non_filtering_key_present",
        ),
        pytest.param(
            {"tool": {"uv": {"build-backend": {"module-name": "pkg._core"}}}},
            False,
            id="module_name_alone_is_not_a_filter",
        ),
        pytest.param(
            {"tool": {"uv": {"build-backend": {"wheel-exclude": []}}}},
            False,
            id="wheel_exclude_present_but_empty_list",
        ),
        pytest.param(
            {"tool": {"uv": {"build-backend": {"wheel-include": []}}}},
            False,
            id="wheel_include_present_but_empty_list",
        ),
        pytest.param(
            {"tool": {"uv": {"build-backend": {"wheel-exclude": ["a/**"]}}}},
            True,
            id="wheel_exclude_populated",
        ),
        pytest.param(
            {"tool": {"uv": {"build-backend": {"wheel-include": ["a/**"]}}}},
            True,
            id="wheel_include_populated",
        ),
        pytest.param(
            {
                "tool": {
                    "uv": {
                        "build-backend": {
                            "module-root": "",
                            "wheel-exclude": ["a/**"],
                        }
                    }
                }
            },
            True,
            id="filter_key_alongside_non_filter_key",
        ),
        pytest.param(
            {
                "tool": {
                    "uv": {
                        "build-backend": {
                            "wheel-exclude": [],
                            "wheel-include": ["a/**"],
                        }
                    }
                }
            },
            True,
            id="one_empty_one_populated_still_true",
        ),
    ],
)
def test_has_uv_build_backend_overrides(
    pyproject_data: dict[str, object], expected: bool
) -> None:
    assert has_uv_build_backend_overrides(pyproject_data) is expected


#: Each project, a folder the system refuses, and the place in it that the
#: backend looks at, which no ``dir-unlistable`` line names: one is outside
#: the project, one is not listed.
_REFUSED_PLACES = {
    "hatchling": (
        '[build-system]\nrequires = ["x"]\nbuild-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1"\n'
        '[tool.hatch.build.targets.wheel.force-include]\n"../out/it\'s" = "x"\n',
        "out",
        "it's",
    ),
    "poetry": (
        '[build-system]\nrequires = ["x"]\n'
        'build-backend = "poetry.core.masonry.api"\n[tool.poetry]\nname = "demo"\n'
        'version = "1"\ndescription = ""\nauthors = []\n',
        "p/src",
        "demo",
    ),
}


@pytest.mark.platform
@pytest.mark.parametrize(
    "backend",
    [
        "hatchling",
        pytest.param(
            "poetry",
            marks=pytest.mark.skipif(
                sys.version_info >= (3, 14),
                reason="Path.is_dir() answers False there: poetry-core finds none",
            ),
        ),
    ],
)
def test_a_refused_place_no_other_line_names_is_in_the_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    backend: str,
) -> None:
    text, folder, name = _REFUSED_PLACES[backend]
    root = tmp_path / "p"
    place = tmp_path / folder / name
    place.mkdir(parents=True)
    root.mkdir(exist_ok=True)
    (root / "pyproject.toml").write_text(text, encoding="utf-8")
    with refused(tmp_path / folder, monkeypatch):
        get_wheel_files(root, skip_merkle_root=True)[2]()
    assert not [m for m in caplog.messages if "[Errno" in m or "could not list" in m]
    (failed,) = [m for m in caplog.messages if " file discovery failed; " in m]
    assert failed.endswith(
        f"failed; {os.strerror(errno.EACCES)}: {quote_source(place)}"
    )


@pytest.mark.platform
def test_a_relative_place_is_of_the_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """PDM works in the project's directory and is out of it when its failure
    is said: another line names ``src``."""
    (tmp_path / "src" / "demo").mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["x"]\nbuild-backend = "pdm.backend"\n'
        '[project]\nname = "demo"\nversion = "1"\n',
        encoding="utf-8",
    )
    with refused(tmp_path / "src", monkeypatch):
        get_wheel_files(tmp_path, skip_merkle_root=True)[2]()
    said = [m.partition("PDM file discovery failed; ")[2] for m in caplog.messages]
    assert os.strerror(errno.EACCES) in said
    assert any(m.startswith("DIR=src: could not list ") for m in caplog.messages)


@pytest.mark.parametrize(
    ("error", "said"),
    [
        (PermissionError(errno.EACCES, "no"), "no"),
        (PermissionError("no strerror"), "no strerror"),
        (PermissionError(errno.EACCES, "no", 7), "no"),
        (PermissionError(errno.EACCES, "no", b"a\nb"), "no: 'a\\nb'"),
        (OSError(errno.EIO, "bad\ndisk", "f"), "bad disk: 'f'"),
    ],
    ids=["no-place", "text", "descriptor", "bytes-newline", "cause-newline"],
)
def test_a_refusal_is_said_on_one_line_without_its_number(
    tmp_path: Path, error: OSError, said: str
) -> None:
    assert discovery_failure_text(error, tmp_path) == said
