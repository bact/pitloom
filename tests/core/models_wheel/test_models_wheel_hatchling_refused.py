# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A directory that hides a path Hatchling's settings name, or that they
exclude: said once, and whether the package keeps its hash.

See also: test_models_wheel_unlistable.py (every backend).
"""

from __future__ import annotations

import errno
import logging
import os
from contextlib import nullcontext
from pathlib import Path

import pytest

from pitloom.core.models import get_wheel_files
from pitloom.core.unseen_payload import UnseenPayload
from tests._unreadable import refused, unlistable_with
from tests.core.models_wheel._unlistable_shared import (
    dir_warnings,
    discovered,
    project_of,
)

_HATCHLING = "hatchling.build"


def _hatch_project(tmp_path: Path, settings: str) -> Path:
    root = project_of(tmp_path, _HATCHLING)
    for name in ("src/demo/__init__.py", "src/two/__init__.py", "kept.py"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("", encoding="utf-8")
    with (root / "pyproject.toml").open("a", encoding="utf-8") as file:
        file.write(f"[tool.hatch.build.targets.wheel]\n{settings}\n")
    return root


@pytest.mark.platform
@pytest.mark.parametrize(
    ("settings", "refuse", "said"),
    [
        ('packages = ["src/demo", "src/two", "pkg"]', "src", ["src"]),
        ('only-include = ["src/demo/__init__.py", "kept.py"]', "src", ["src"]),
        ('only-include = ["src/demo", "pkg"]', "src/demo", ["src/demo"]),
        ('packages = ["src/gone", "pkg"]', "src/demo", []),
        ('packages = ["pkg"]', "src", []),
    ],
    ids=["packages", "file", "itself", "absent", "not-named"],
)
def test_a_directory_above_a_named_path_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    settings: str,
    refuse: str,
    said: list[str],
) -> None:
    """Hatchling asks ``os.path.isdir()`` of a path its settings name and
    lists nothing when the system refuses: said as a listing that fails, the
    rest still found; an absent one is quiet. One said costs the hash."""
    root, unseen = _hatch_project(tmp_path, settings), UnseenPayload()
    with caplog.at_level(logging.WARNING), refused(root / refuse, monkeypatch):
        found = discovered(root, unseen)
    lines = dir_warnings(caplog)
    assert [line.partition(":")[0] for line in lines] == [f"DIR={n}" for n in said]
    assert all(line.endswith("; the package gets no hash") for line in lines)
    assert unseen == UnseenPayload(directories=set(said))
    assert found
    assert not any(path.startswith(refuse) for path in found)


@pytest.mark.platform
@pytest.mark.parametrize("refuse", ["src", None])
def test_a_forced_include_the_system_refuses_is_not_said_to_be_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    refuse: str | None,
) -> None:
    """Hatchling stops as if it were not there. The line gives the cause
    alone, as another names the directory; one that is missing keeps
    Hatchling's words, which name it."""
    source = "src/demo" if refuse else "src/gone"
    root = _hatch_project(tmp_path, f'force-include = {{"{source}" = "demo"}}')
    held = refused(root / "src", monkeypatch) if refuse else nullcontext()
    with caplog.at_level(logging.WARNING), held:
        discovered(root)
    assert [m.partition(":")[0] for m in dir_warnings(caplog)] == (
        ["DIR=src"] if refuse else []
    )
    (failed,) = [m for m in caplog.messages if "Hatchling file discovery failed" in m]
    cause = failed.partition("discovery failed; ")[2]
    if refuse:
        assert cause == os.strerror(errno.EACCES)
    else:
        assert "not found" in cause and "gone" in cause


@pytest.mark.platform
@pytest.mark.parametrize(
    ("name", "refuse"),
    [("demo", "src"), ("Demo", "src/demo"), ("other", "src/demo"), ("two", "src/demo")],
    ids=["above", "itself-by-pep-503", "not-there", "another"],
)
def test_the_default_package_the_system_refuses_is_why_none_is_found(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    name: str,
    refuse: str,
) -> None:
    """With no ``packages``, Hatchling looks for the project's name in the
    root and in ``src``, and says a refused one is not there."""
    root, unseen = _hatch_project(tmp_path, ""), UnseenPayload()
    config = root / "pyproject.toml"
    text = config.read_text(encoding="utf-8")
    config.write_text(text.replace('"pkg"', f'"{name}"'), encoding="utf-8")
    with caplog.at_level(logging.WARNING), refused(root / refuse, monkeypatch):
        discovered(root, unseen)
    failed = [m for m in caplog.messages if "Hatchling file discovery failed" in m]
    hidden = name.lower() == "demo"
    assert [m.partition(":")[0] for m in dir_warnings(caplog)] == (
        [f"DIR={refuse}"] if hidden else []
    )
    assert unseen.directories == ({refuse} if hidden else set())
    causes = [m.partition("discovery failed; ")[2] for m in failed]
    assert [cause == os.strerror(errno.EACCES) for cause in causes] == (
        [] if name == "two" else [hidden]
    )


@pytest.mark.parametrize(
    ("settings", "costs"),
    [
        ('exclude = ["pkg/sub"]', False),
        ('exclude = ["pkg/sub/*.txt"]', True),
        ('exclude = ["pkg/sub/*", "!pkg/sub/a.py"]', True),
        ('exclude = ["pkg/sub"]\nartifacts = ["*.bin"]', True),
        ('exclude = ["pkg/sub"]\nforce-include = {"pkg/sub/a.py" = "a.py"}', True),
        ("", True),
    ],
    ids=["excluded", "in-part", "put-back", "artifacts", "force-include", "none"],
)
def test_a_directory_hatchling_is_known_to_exclude_costs_no_hash(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    settings: str,
    costs: bool,
) -> None:
    root = project_of(tmp_path, _HATCHLING)
    with (root / "pyproject.toml").open("a", encoding="utf-8") as file:
        file.write(f"[tool.hatch.build]\n{settings}\n")
    unseen = UnseenPayload()
    with (
        unlistable_with(root / "pkg/sub", errno.EACCES, monkeypatch),
        caplog.at_level(logging.WARNING, logger="pitloom"),
    ):
        get_wheel_files(root, unseen=unseen)
    assert unseen.directories == ({"pkg/sub"} if costs else set())
    (line,) = dir_warnings(caplog)
    assert line.endswith("; the package gets no hash") is costs
