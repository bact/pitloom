# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One run of a scenario in a process of its own: ``_mr_driver.py SURFACE
JSON``, in the folder of its input.

*SURFACE* is ``cli`` (Pitloom's own command line), ``library`` (the public
function of the command, or for the command ``script FILE`` that Python
file) or ``hook`` (a wheel built by Hatchling's own
backend, which runs Pitloom's build hook). *JSON* holds ``words`` (the
command), ``library`` (keyword arguments), ``stand_in``, ``clock`` (seconds to
move it by) and, for a server on 127.0.0.1, ``base`` and ``hub_timeout``.
``_mr_driver.py loom WORD ...`` is the command line alone, the ``loom`` of the
Action's step.

The library and the hook report an error as an exception, which has no line
of its own: its class, code and text are written to ``raised.json``.

See also: ``_mr_run.py`` (what starts it), ``_mr_stand_in.py`` (conditions).
"""

from __future__ import annotations

import json
import os
import runpy
import sys
from pathlib import Path
from typing import Any

from _mr_stand_in import move_clock, stand_in

SBOM = "sbom.json"
RAISED = "raised.json"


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
    if words[0] == "script":
        runpy.run_path(words[1], run_name="__main__")
        return 0
    # pylint: disable=import-outside-toplevel
    from pitloom import assemble
    from pitloom.core.build_options import BuildOptions

    # pylint: enable=import-outside-toplevel
    command = words[0]
    target = [] if command == "env" else [words[1]]
    if command == "merge":
        assemble.generate_merged_sbom(target[0], output_path=SBOM)
        return 0
    if command not in ("model", "env", "enrich"):
        options = {"offline": True, **options}
    if "build" in options:
        options["build_options"] = BuildOptions(**options.pop("build"))
    made: dict[str, Any] = {
        "project": assemble.generate_project_sbom,
        "wheel": assemble.generate_wheel_sbom,
        "model": assemble.generate_model_sbom,
        "enrich": assemble.enrich_model,
        "env": assemble.generate_env_sbom,
    }
    made[command](*target, output_path=Path(SBOM), **options)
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
    if given.get("clock"):
        move_clock(given["clock"])
    stand_in(given["stand_in"])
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
