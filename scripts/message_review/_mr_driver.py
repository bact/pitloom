# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One run of a scenario in a process of its own: ``_mr_driver.py SURFACE
JSON``, in the folder of its input.

*SURFACE* is ``cli`` (Pitloom's own command line), ``library`` (the public
function of the command) or ``hook`` (a wheel built by Hatchling's own
backend, which runs Pitloom's build hook). *JSON* holds ``words`` (the
command), ``library`` (keyword arguments), ``stand_in`` and, for a server on
127.0.0.1, ``base`` and ``hub_timeout``. ``_mr_driver.py loom WORD ...`` is
the command line alone, the ``loom`` of the Action's step.

The library and the hook report an error as an exception, which has no line
of its own: its class, code and text are written to ``raised.json``.

See also: ``_mr_run.py`` (what starts it).
"""

from __future__ import annotations

import functools
import importlib.abc
import importlib.machinery
import json
import os
import socket
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

SBOM = "sbom.json"
RAISED = "raised.json"


class _Broken(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Makes the import of one library fail as a broken install does."""

    def __init__(self, name: str) -> None:
        self.name = name

    def find_spec(self, fullname: str, _path: Any, _target: Any = None) -> Any:
        """A spec for the library alone."""
        if fullname != self.name:
            return None
        return importlib.machinery.ModuleSpec(fullname, self)

    def exec_module(self, module: Any) -> None:
        """Fail."""
        raise ImportError(f"stand-in: {self.name} is broken")


def _no_network(*_args: Any, **_kwargs: Any) -> Any:
    raise socket.gaierror("Name or service not known")


def _validator(state: str) -> None:
    """Let spdx3-validate read the test suite's copy of the SPDX model
    (``offline-copy``), or fail to download one (``no-network``)."""
    # pylint: disable-next=import-outside-toplevel
    import spdx3_validate

    if state == "no-network":
        socket.create_connection = _no_network
        return
    model = Path(__file__).resolve().parents[2] / "tests/fixtures/spdx-model"
    whole = spdx3_validate.validate
    spdx3_validate.validate = functools.partial(whole, model_dir=str(model))


def _stand_in(given: dict[str, str]) -> None:
    if "missing" in given:
        sys.modules[given["missing"]] = None  # type: ignore[assignment]
    if "broken" in given:
        sys.meta_path.insert(0, _Broken(given["broken"]))
    if "validator" in given:
        _validator(given["validator"])


def _point_at(base: str, timeout: str) -> None:
    folder = Path(__file__).resolve().parents[1] / "content_sweep"
    sys.path.append(str(folder))
    # pylint: disable-next=import-outside-toplevel
    from _cs_remote_driver import point_at

    point_at(base, timeout)


def _cli(words: list[str]) -> int:
    # pylint: disable-next=import-outside-toplevel
    from pitloom.__main__ import main as loom

    sys.argv = ["loom", *words]
    return int(loom() or 0)


def _library(words: list[str], options: dict[str, Any]) -> int:
    # pylint: disable-next=import-outside-toplevel
    from pitloom import assemble

    command, target = words[0], words[1]
    if command == "merge":
        assemble.generate_merged_sbom(target, output_path=SBOM)
        return 0
    if command != "model":
        options = {"offline": True, **options}
    made: Callable[..., Any] = {
        "project": assemble.generate_project_sbom,
        "wheel": assemble.generate_wheel_sbom,
        "model": assemble.generate_model_sbom,
    }[command]
    made(target, output_path=Path(SBOM), **options)
    return 0


def _hook(project: str) -> int:
    # pylint: disable-next=import-outside-toplevel
    from hatchling.build import build_wheel

    out = Path.cwd() / "dist"
    out.mkdir()
    os.chdir(project)
    build_wheel(str(out))
    return 0


def _raised(folder: Path, exc: Exception) -> None:
    said = {
        "class": type(exc).__name__,
        "code": getattr(exc, "pitloom_code", None),
        "text": str(exc),
    }
    (folder / RAISED).write_text(json.dumps(said), encoding="utf-8")


def main(argv: list[str]) -> int:
    """Run the scenario; return the exit status."""
    surface = argv[1]
    if surface == "loom":
        return _cli(argv[2:])
    given = json.loads(argv[2])
    folder = Path.cwd()
    _stand_in(given["stand_in"])
    if given.get("base"):
        _point_at(given["base"], given.get("hub_timeout", ""))
    if surface == "cli":
        return _cli(given["words"])
    try:
        if surface == "hook":
            return _hook(given["words"][1])
        return _library(given["words"], given["library"])
    except Exception as exc:  # pylint: disable=broad-exception-caught
        _raised(folder, exc)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
