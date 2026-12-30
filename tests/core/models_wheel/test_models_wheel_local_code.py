# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A local project's own code while its files are listed: which settings go
without ``BuildOptions.allow``, which stay (an entry
out of the project), and that no fallback runs any.

See also: :mod:`tests.core.models_wheel.test_models_wheel_clone_code` (each
setting that names code, in a clone and in a local project),
:mod:`tests.test_project_code_surfaces` (each surface).
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

import pytest
from hatchling.metadata.plugin.interface import MetadataHookInterface
from hatchling.plugin.manager import PluginManager
from hatchling.version.source.plugin.interface import VersionSourceInterface

from pitloom.core import _models_wheel_dispatch as dispatch
from pitloom.core._models_wheel_hatchling import discover
from pitloom.core._project_code import ProjectCode, project_code
from pitloom.core.build_options import BuildOptions
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.models import get_wheel_files
from pitloom.logging_config import CODE_ATTR

pytestmark = pytest.mark.platform

_CODE = "config-unsafe/project-code"
_HATCH = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
[project]
name = "demo"
"""
_SETUPTOOLS = """\
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"
[project]
name = "demo"
version = "1"
"""
_CUSTOM_HOOK = """\
from hatchling.metadata.plugin.interface import MetadataHookInterface
class Hook(MetadataHookInterface):
    def update(self, metadata):
        pass
"""


def _write(root: Path, files: dict[str, str]) -> Path:
    """*files* below *root*, ``MARK`` in one the line that writes the marker
    file ``RAN`` beside *root*."""
    marker = root.parent / "RAN"
    mark = f"import pathlib; pathlib.Path({str(marker)!r}).write_text('x')\n"
    for name, text in {"demo/__init__.py": "", **files}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text.replace("MARK", mark), encoding="utf-8")
    return root


def _listed(root: Path, *, allow: bool = False) -> list[str]:
    _root, files, cleanup = get_wheel_files(
        root, build_options=BuildOptions(allow=allow)
    )
    cleanup()
    return [f.distribution_path for f in files]


def _ignored(caplog: pytest.LogCaptureFixture) -> list[str]:
    """``<file>: <settings>`` of each line said."""
    said = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == _CODE and r.levelno == logging.WARNING
    ]
    shape = (
        r"FILE=(.*): the project's own build code is not run without "
        r"BuildOptions\.allow; (.*) ignored, file list may miss what it adds"
    )
    found = [re.fullmatch(shape, line) for line in said]
    assert all(found), said
    return [f"{m[1]}: {m[2]}" for m in found if m]


@pytest.mark.parametrize("allowed", [False, True])
@pytest.mark.parametrize("clone", [False, True])
def test_code_runs_only_if_allowed_and_never_a_clones(
    tmp_path: Path, clone: bool, allowed: bool
) -> None:
    if clone:
        with reading_remote_clone(str(tmp_path)):
            assert project_code(allowed=allowed) is ProjectCode.LEFT_OUT
    else:
        assert project_code(allowed=allowed).runs is allowed


@pytest.fixture(name="plugin_calls")
def _plugin_calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The calls of ``acme``, a metadata hook and a version source of an
    installed plugin."""
    calls: list[str] = []
    monkeypatch.setenv("DEMO_VERSION", "1")

    class Acme(MetadataHookInterface):
        """Records that it ran."""

        PLUGIN_NAME = "acme"

        def update(self, metadata: dict[str, Any]) -> None:
            calls.append(metadata["name"])

    class AcmeSource(VersionSourceInterface):
        """Records that it was asked."""

        PLUGIN_NAME = "acme"

        def get_version_data(self) -> dict[str, Any]:
            calls.append("version")
            return {"version": "1"}

        def set_version(self, version: str, version_data: dict[str, Any]) -> None:
            raise NotImplementedError

    plugins = {"metadata_hook": Acme, "version_source": AcmeSource}
    real = PluginManager.__getattr__

    def with_acme(self: PluginManager, name: str) -> Any:
        found = real(self, name)
        if name not in plugins:
            return found
        get = found.get
        monkeypatch.setattr(
            found, "get", lambda key: plugins[name] if key == "acme" else get(key)
        )
        return found

    monkeypatch.setattr(PluginManager, "__getattr__", with_acme)
    return calls


@pytest.mark.parametrize("allow", [False, True], ids=["default", "allowed"])
@pytest.mark.parametrize("custom", [False, True], ids=["alone", "custom-too"])
def test_an_installed_plugins_metadata_hook_runs_when_allowed(
    tmp_path: Path,
    plugin_calls: list[str],
    caplog: pytest.LogCaptureFixture,
    custom: bool,
    allow: bool,
) -> None:
    """A project's settings can name code for it to run; it chooses no file,
    so only the ``custom`` hook beside it is named."""
    hooks = "[tool.hatch.metadata.hooks.acme]\n"
    root = _write(
        tmp_path / "p",
        {
            "pyproject.toml": _HATCH
            + 'version = "1"\ndynamic = ["readme"]\n'
            + hooks
            + ("[tool.hatch.metadata.hooks.custom]\n" if custom else ""),
            "hatch_build.py": "MARK" + _CUSTOM_HOOK,
        },
    )
    files = discover(root, code=ProjectCode.RUN if allow else ProjectCode.LEFT_OUT)
    assert [f.distribution_path for f in files or []] == ["demo/__init__.py"]
    assert plugin_calls == (["demo"] if allow else [])
    assert (tmp_path / "RAN").exists() is (allow and custom)
    said = ["pyproject.toml: tool.hatch.metadata.hooks.custom"]
    assert _ignored(caplog) == (said if custom and not allow else [])


@pytest.mark.parametrize("hook", ["", "[tool.hatch.metadata.hooks.acme]\n"])
@pytest.mark.parametrize(
    "source",
    ['source = "code"', 'source = "acme"', "", 'source = "env"'],
    ids=["code", "plugin", "regex", "env"],
)
def test_no_version_source_is_asked(
    tmp_path: Path,
    plugin_calls: list[str],
    caplog: pytest.LogCaptureFixture,
    source: str,
    hook: str,
) -> None:
    """With any metadata hook Hatchling resolves the version first: from
    ``code``, by running the file, from a plugin's source perhaps with a
    command that the project names."""
    root = _write(
        tmp_path / "p",
        {
            "pyproject.toml": _HATCH + 'dynamic = ["version"]\n'
            f'[tool.hatch.version]\n{source}\npath = "v.py"\n{hook}',
            "v.py": 'MARK__version__ = "1"\n',
        },
    )
    assert _listed(root) == ["demo/__init__.py"]
    assert not (tmp_path / "RAN").exists()
    assert not plugin_calls and not _ignored(caplog)


def test_the_hooks_of_a_hatch_toml_are_named_there(
    tmp_path: Path, plugin_calls: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    root = _write(
        tmp_path / "p",
        {
            "pyproject.toml": _HATCH
            + 'version = "1"\n[tool.hatch.metadata.hooks.custom]\n',
            "hatch.toml": "[metadata.hooks.acme]\n[metadata.hooks.custom]\n",
            "hatch_build.py": "MARK" + _CUSTOM_HOOK,
        },
    )
    assert _listed(root) == ["demo/__init__.py"]
    assert not (tmp_path / "RAN").exists() and not plugin_calls
    assert _ignored(caplog) == ["hatch.toml: metadata.hooks.custom"]


def test_a_clone_names_a_plugins_metadata_hook_too(
    tmp_path: Path, plugin_calls: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    hook = "[tool.hatch.metadata.hooks.acme]\n"
    root = _write(tmp_path / "p", {"pyproject.toml": _HATCH + 'version = "1"\n' + hook})
    with reading_remote_clone(str(root)):
        assert _listed(root) == ["demo/__init__.py"]
    assert not plugin_calls
    (line,) = [r.getMessage() for r in caplog.records]
    assert line.endswith("; tool.hatch.metadata.hooks ignored")


def test_a_local_project_keeps_the_files_out_of_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Only the settings that name code go: a package folder beside the
    project, left out of a clone, stays, with every backend."""
    outside = tmp_path / "beside" / "other"
    outside.mkdir(parents=True)
    (outside / "__init__.py").write_text("", encoding="utf-8")
    hatch = _write(
        tmp_path / "h",
        {
            "pyproject.toml": _HATCH + 'version = "1"\n'
            "[tool.hatch.metadata.hooks.custom]\n"
            "[tool.hatch.build.targets.wheel.force-include]\n"
            '"../beside/other" = "other"\n',
            "hatch_build.py": "MARK" + _CUSTOM_HOOK,
        },
    )
    static = _write(
        tmp_path / "s",
        {
            "pyproject.toml": _SETUPTOOLS + "[tool.setuptools]\n"
            'packages = ["demo", "other"]\ncmdclass = {build_py = "demo.c.X"}\n'
            'package-dir = {other = "../beside/other"}\n',
            "demo/c.py": "MARK",
        },
    )
    old = _write(
        tmp_path / "c",
        {
            "setup.cfg": "[metadata]\nname = demo\nversion = 1\n[options]\n"
            "packages =\n    demo\n    other\n"
            "package_dir =\n    other = ../beside/other\n"
            "cmdclass =\n    build_py = demo.c.X\n",
            "setup.py": "from setuptools import setup\nsetup()\n",
            "demo/c.py": "MARK",
        },
    )
    assert _listed(hatch) == ["demo/__init__.py", "other/__init__.py"]
    assert _listed(static) == ["demo/__init__.py", "demo/c.py", "other/__init__.py"]
    assert _listed(old) == ["demo/__init__.py", "demo/c.py", "other/__init__.py"]
    assert not (tmp_path / "RAN").exists()
    assert _ignored(caplog) == [
        "pyproject.toml: tool.hatch.metadata.hooks.custom",
        "pyproject.toml: tool.setuptools.cmdclass",
        "setup.cfg: options.cmdclass",
    ]


@pytest.mark.parametrize("allow", [False, True], ids=["default", "failed-build"])
def test_the_hatchling_heuristic_runs_no_code(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    allow: bool,
) -> None:
    """A backend no discoverer reads: the heuristic stands in, after a build
    that failed too, and loads no hook of the project. Nothing is said: no
    build of it loads that hook."""
    root = _write(
        tmp_path / "p",
        {
            "pyproject.toml": _HATCH.replace("hatchling.build", "uv_build")
            + 'version = "1"\n[tool.hatch.metadata.hooks.custom]\n',
            "hatch_build.py": "MARK" + _CUSTOM_HOOK,
        },
    )
    built: list[object] = []

    def failed(*args: object, **_kwargs: object) -> None:
        built.append(args)

    monkeypatch.setattr(dispatch, "_try_build_and_read", failed)
    assert _listed(root, allow=allow) == ["demo/__init__.py"]
    assert bool(built) is allow
    assert not (tmp_path / "RAN").exists()
    assert not _ignored(caplog)
