# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A process that Pitloom starts for one function imports only what that
function needs, and code in it that uses the public API still finds it.

See also: test_own_process.py (the process itself).
"""

from __future__ import annotations

import importlib
import pkgutil
import sys
import threading
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pitloom.core import _discovery_child, _discovery_run
from pitloom.core._package_on_first_use import PACKAGES, run_on_first_use
from pitloom.core._project_code import ProjectCode
from pitloom.core.own_process import call_in_own_process

pytestmark = pytest.mark.platform

_ROOT = str(Path(__file__).resolve().parents[2])
_THIS = "tests.core.test_package_on_first_use"
#: Parts of Pitloom, and libraries they import, that no listing needs.
_HEAVY = {
    *("pitloom.assemble", "pitloom.cli", "pitloom.enrich", "pitloom.id_registry"),
    *("pitloom.extract.ai_model", "pitloom.extract.dataset", "pitloom.loom"),
    *("numpy", "onnx"),
}
#: And these, but where reading the settings of setuptools imports them.
_SPDX = {"licenseid", "pitloom.export", "rdflib", "spdx_python_model"}
_PROJECT = """
[project]
name = "pkg"
version = "1"
description = "d"
"""


def _call(function: str, *, runs_project_code: bool = False, **argument: Any) -> Any:
    return call_in_own_process(
        f"{_THIS}:{function}",
        argument,
        60.0,
        path=[_ROOT, *(entry for entry in sys.path if entry)],
        runs_project_code=runs_project_code,
    )


def lists(argument: Mapping[str, Any]) -> list[Any]:
    """The files listed, what is imported then, and what of Pitloom's the
    listing itself imported."""
    # pylint: disable=protected-access
    lister, late = _discovery_child._lister, set[str]()

    def noting(asked: Any) -> Any:
        listing = lister(asked)

        def noted() -> Any:
            before = set(sys.modules)
            files = listing()
            late.update(set(sys.modules) - before)
            return files

        return noted

    _discovery_child._lister = noting
    listed = _discovery_child.list_asked(argument)
    return [
        sorted(name for _path, name in listed["files"] or []),
        sorted(sys.modules),
        sorted(name for name in late if name.partition(".")[0] == "pitloom"),
    ]


_LEGACY = {
    "setup.cfg": "[metadata]\nname = pkg\ndescription = %(name)s\n"
    "[options]\npackages = find:\n",
    "setup.py": "from setuptools import setup\n\nsetup()\n",
}


@pytest.mark.parametrize(
    ("backend", "manifests"),
    [
        *(
            pytest.param(backend, {"pyproject.toml": _PROJECT}, id=backend)
            for backend in ("flit", "hatchling", "pdm", "poetry", "setuptools")
        ),
        pytest.param("setuptools", _LEGACY, id="setuptools-legacy"),
    ],
)
def test_a_listing_imports_no_more_than_it_needs_and_first(
    tmp_path: Path, backend: str, manifests: Mapping[str, str]
) -> None:
    """A listing replaces parts of the standard library while it runs: an
    import of Pitloom's then, and of a library by it, meets those."""
    for name, text in manifests.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text('"""d"""\n', encoding="utf-8")
    listing = _discovery_run.Listing(backend, tmp_path, ProjectCode.UNUSED)
    # pylint: disable-next=protected-access
    files, imported, late = _call("lists", **_discovery_run._asked(listing))
    assert files == ["pkg/__init__.py"]
    assert not late
    assert f"pitloom.core._models_wheel_{backend}" in imported
    assert not (_HEAVY | (_SPDX if backend != "setuptools" else set())) & set(imported)


def test_no_package_binds_the_name_of_its_module_to_another_thing() -> None:
    """A name is first looked for among the modules."""
    for name in PACKAGES:
        package = importlib.import_module(name)
        modules = {found.name for found in pkgutil.iter_modules(package.__path__)}
        for bound in modules & set(vars(package)):
            assert vars(package)[bound] is sys.modules[f"{name}.{bound}"]


def runs(argument: Mapping[str, Any]) -> list[str]:
    """What code that uses the package prints or raises."""
    said: list[str] = []
    try:
        # pylint: disable-next=exec-used
        exec(argument["code"], {"say": lambda x: said.append(str(x))})  # nosec B102
    except Exception as exc:  # pylint: disable=broad-exception-caught
        said.append(f"{type(exc).__name__}: {exc}")
    return said


@pytest.mark.parametrize(
    "code",
    [
        "import pitloom; say(pitloom.__version__); say(pitloom.generate.__module__)",
        "from pitloom import generate; say(generate.__qualname__)",
        "from pitloom import *; say(sorted(n for n in dir() if n != 'say'))",
        "from pitloom import loom; say(loom.__name__)",
        "import pitloom.assemble; say(pitloom.assemble.generate is pitloom.generate)",
        "from pitloom.extract import read_wheel, env; say(env.__name__);"
        "say(read_wheel.__module__)",
        "from pitloom.extract.project import read_project, reader;"
        "say(reader.read_project is read_project)",
        "import pitloom; pitloom.__version__; say(pitloom.extract.project.__name__)",
        "import pitloom.plugins.hatch as h; say(h.__name__)",
        "from pitloom import nothing",
        "import pitloom; pitloom.nothing",
        "import pitloom.nothing",
        "import pitloom; say(hasattr(pitloom, 'nothing')); say(pitloom.__version__)",
        "import pitloom, importlib; say(importlib.reload(pitloom) is pitloom);"
        "say(hasattr(pitloom, 'nothing')); say(pitloom.generate.__module__)",
        "import importlib.metadata as m; say(m.version('pitloom'))",
        "import pitloom; say(pitloom.__all__); say(pitloom.__doc__);"
        "say(pitloom.__file__); say(pitloom.__name__); say(list(pitloom.__path__))",
    ],
    ids=lambda code: code[:40],
)
def test_code_that_uses_the_package_finds_what_it_always_did(code: str) -> None:
    light = _call("runs", code=code)
    assert light and light == _call("runs", code=code, runs_project_code=True)


def _package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, init: str) -> ModuleType:
    """A package in place, its ``__init__`` the text *init*, not run."""
    # pylint: disable-next=import-outside-toplevel
    from importlib.util import module_from_spec, spec_from_file_location

    file = tmp_path / "__init__.py"
    file.write_text(init, encoding="utf-8")
    spec = spec_from_file_location("light_pkg", file)
    assert spec is not None
    package = module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "light_pkg", package)
    monkeypatch.setitem(sys.modules, "light_gate", ModuleType("light_gate"))
    run_on_first_use(package)
    return package


def test_a_thread_that_asks_meanwhile_waits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = _package(
        tmp_path, monkeypatch, "import light_gate\nlight_gate.run()\nname = object()\n"
    )
    running, go_on = threading.Event(), threading.Event()
    times: list[int] = []

    def run() -> None:
        times.append(1)
        running.set()
        assert go_on.wait(30)

    vars(sys.modules["light_gate"])["run"] = run
    found: list[Any] = []
    threads = [
        threading.Thread(target=lambda: found.append(getattr(package, "name", None)))
        for _ in range(4)
    ]
    threads[0].start()
    assert running.wait(30)
    for thread in threads[1:]:
        thread.start()
    threads[1].join(0.2)
    assert not found
    go_on.set()
    for thread in threads:
        thread.join(30)
    assert found == [package.name] * 4
    assert times == [1]


def test_an_init_that_fails_is_run_again_by_the_next(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As a failed import is; and one that asks for its own name, not yet
    there, is told so and not run again within itself."""
    init = (
        "import light_gate, light_pkg\n"
        "light_gate.seen.append(hasattr(light_pkg, 'name'))\n"
        "if len(light_gate.seen) == 1:\n    raise OSError('first')\n"
        "name = 1\n"
    )
    package = _package(tmp_path, monkeypatch, init)
    seen: list[bool] = []
    vars(sys.modules["light_gate"])["seen"] = seen
    with pytest.raises(OSError, match="first"):
        _ = package.name
    assert package.name == 1
    assert not hasattr(package, "other")
    assert seen == [False, False]
