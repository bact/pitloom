# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the process that lists a project's files does with what it is asked,
and what it answers.

See also: test_discovery_run.py (the side that asks).
"""

# pylint: disable=protected-access

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import create_autospec

import pytest

from pitloom.core import _discovery_child, _models_wheel_flit
from pitloom.core._models_wheel_types import failure_is_unsaid
from pitloom.core._project_code import ProjectCode
from pitloom.core.unseen_payload import collected_payload

pytestmark = pytest.mark.platform


def _asked(path: Path, **changes: Any) -> Any:
    return {
        "backend": "flit",
        "project_dir": str(path),
        "build_dir": None,
        "code": ProjectCode.UNUSED.value,
        "collects": False,
        "says_failure": True,
        "noted": [],
        **changes,
    }


def _lists(monkeypatch: pytest.MonkeyPatch, run: Callable[[], object]) -> None:
    """Have the backend's listing call *run* and find no file."""

    def lister(_asked_for: object) -> Callable[[], list[object]]:
        def listing() -> list[object]:
            run()
            return []

        return listing

    monkeypatch.setattr(_discovery_child, "_lister", lister)


@pytest.mark.parametrize("name", [None, "b"], ids=["none", "given"])
def test_the_build_directory_is_the_one_asked_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str | None
) -> None:
    build_dir = None if name is None else tmp_path / name
    discover = create_autospec(_models_wheel_flit.discover, return_value=[])
    monkeypatch.setattr(_models_wheel_flit, "discover", discover)
    asked = _asked(tmp_path, build_dir=None if build_dir is None else str(build_dir))
    assert _discovery_child.list_asked(asked)["files"] == []
    discover.assert_called_once_with(
        tmp_path, build_dir=build_dir, code=ProjectCode.UNUSED
    )


def test_only_the_packages_setuptools_carries_are_told_of_the_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    vendored = str(tmp_path / "setuptools" / "_vendor")
    before = list(sys.path)
    monkeypatch.setattr(sys, "path", [*before, vendored, str(tmp_path / "other")])
    assert _discovery_child._carried(before) == [vendored]


@pytest.mark.parametrize("says", [True, False])
def test_whether_a_failure_is_said_is_as_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, says: bool
) -> None:
    unsaid: list[bool] = []
    _lists(monkeypatch, lambda: unsaid.append(failure_is_unsaid()))
    _discovery_child.list_asked(_asked(tmp_path, says_failure=says))
    assert unsaid == [not says]


def test_of_the_directories_refused_the_excluded_ones_are_told_apart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def exclude_a() -> None:
        payload = collected_payload()
        assert payload is not None
        payload.excludes = {"a"}.__contains__

    _lists(monkeypatch, exclude_a)
    refused = [("p/a", "a"), ("p/b", "b")]
    monkeypatch.setattr(_discovery_child, "refused_listings", lambda *_args: refused)
    told = _discovery_child.list_asked(_asked(tmp_path, collects=True))
    assert (told["refused"], told["excluded"]) == (["p/a", "p/b"], ["a"])
