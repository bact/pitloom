# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run the scenarios, each surface of each in a folder and a process of its
own, and keep what it said and wrote.

The environment is the licence sweep's (:func:`_sweep_run.child_env`): the
checkout's ``src`` first, the creation time pinned, every connection refused.
A scenario with ``network: loopback`` gets the remote sweep's server and
environment, where 127.0.0.1 alone answers.

See also: ``_mr_driver.py`` (the child), ``_mr_read.py`` (what is read).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess  # nosec B404
import sys
import zipfile
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from _mr_build import make, needs_root, write_root_fragment
from _mr_driver import RAISED, SBOM
from _mr_load import HERE, Scenario, read_yaml
from _mr_read import root_id

ROOT = HERE.parents[1]
for _name in ("licence_sweep", "content_sweep"):
    sys.path.append(str(HERE.parent / _name))

# pylint: disable=wrong-import-position,wrong-import-order
from _cs_remote_env import Servers, loopback_env, masks  # noqa: E402
from _cs_remote_fake import serving_corpus  # noqa: E402
from _sweep_run import Tree, child_env, mask  # noqa: E402

# pylint: enable=wrong-import-position,wrong-import-order

__all__ = ["ROOT", "Run", "run_all"]

_DRIVER = HERE / "_mr_driver.py"
_HOOK_TABLE = "\n[tool.hatch.build.hooks.pitloom]\n"
_GENERATE = ("project", "wheel", "model", "enrich", "env")
_TIMEOUT = 300
_FENCE = re.compile(r"^::stop-commands::(\S+)$", re.M)


@dataclass
class Run:  # pylint: disable=too-many-instance-attributes
    """What one surface of one scenario did: its exit status, its text on
    both streams, the exception of a library or hook run, the SBOM, the files
    changed among those that must not be, the connections refused, whether
    the wheel ``embed-wheel`` was given holds an SBOM, and why the run could
    not be made (``broken``)."""

    scenario: str
    surface: str
    exit: int
    stderr: str
    stdout: str
    raised: dict[str, Any] | None
    sbom: str | None
    changed: list[str]
    refused: list[str]
    embedded: bool | None = None
    broken: str = ""


def _command(scenario: Scenario) -> list[str]:
    words = scenario.words
    if words[0] in ("project", "wheel") and not scenario.network:
        words.append("--offline")
    if words[0] in (*_GENERATE, "merge"):
        words += ["-o", SBOM]
    return words


def _start(command: list[str], folder: Path, env: dict[str, str]) -> Any:
    return subprocess.run(  # nosec B603
        command,
        cwd=folder,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=_TIMEOUT,
        check=False,
    )


def _action(folder: Path, env: dict[str, str]) -> Any:
    """The Action's own ``generate`` step, its ``loom`` the driver's."""
    steps = read_yaml(ROOT / "action.yml")["runs"]["steps"]
    step = next(one for one in steps if one.get("id") == "generate")
    tools = folder / "tools"
    tools.mkdir()
    for name, words in (("loom", f'"{_DRIVER}" loom'), ("python", "")):
        shim = tools / name
        shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" {words} "$@"\n', "utf-8")
        shim.chmod(0o755)
    script = tools / "generate.sh"
    script.write_text(step["run"], encoding="utf-8")
    inputs = dict.fromkeys(step["env"], "")
    inputs |= {"PL_PROJECT_PATH": "demo", "PL_OUTPUT": SBOM, "PL_OFFLINE": "true"}
    env = {
        **env,
        **inputs,
        "PATH": f"{tools}{os.pathsep}{env['PATH']}",
        "GITHUB_ACTION_PATH": str(ROOT),
        "GITHUB_OUTPUT": str(folder / "github-output"),
    }
    return _start(["bash", "-eo", "pipefail", str(script)], folder, env)


def _driver(surface: str, given: dict[str, Any]) -> list[str]:
    return [sys.executable, str(_DRIVER), surface, json.dumps(given)]


def _steady(stderr: str) -> str:
    """*stderr* with the random token of the Action's fence made one word."""
    fence = _FENCE.search(stderr)
    return stderr.replace(fence[1], "<token>") if fence else stderr


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _prepare(scenario: Scenario, surface: str, folder: Path, env: Any) -> None:
    make(folder, scenario.input)
    if surface == "hook":
        path = folder / "demo" / "pyproject.toml"
        path.write_text(path.read_text("utf-8") + _HOOK_TABLE, "utf-8")
    if needs_root(scenario.input):
        words = ["project", "demo", "--offline", "-o", "base.json"]
        done = _start(_driver("cli", {"words": words, "stand_in": {}}), folder, env)
        base = folder / "base.json"
        if not base.is_file():
            said = done.stderr.decode("utf-8", "replace").strip()
            raise RuntimeError(f"no SBOM of the project for its id: {said[-300:]}")
        write_root_fragment(folder, scenario.input, root_id(base.read_text("utf-8")))
        base.unlink()


def _sbom(folder: Path, surface: str) -> str | None:
    if surface == "hook":
        for path in (folder / "dist").glob("*.whl"):
            with zipfile.ZipFile(path) as archive:
                for name in archive.namelist():
                    if ".dist-info/sboms/" in name:
                        return archive.read(name).decode("utf-8")
        return None
    path = folder / SBOM
    return path.read_text(encoding="utf-8") if path.is_file() else None


def _embedded(scenario: Scenario, folder: Path) -> bool | None:
    if scenario.words[0] != "embed-wheel":
        return None
    with zipfile.ZipFile(folder / scenario.words[1]) as archive:
        return any(".dist-info/sboms/" in name for name in archive.namelist())


def _one(scenario: Scenario, surface: str, work: Path, servers: Servers | None) -> Run:
    folder = work / scenario.id / surface
    folder.mkdir(parents=True)
    netlog = work / f"{scenario.id}.{surface}.net"
    env = child_env(Tree("head", ROOT), netlog)
    replaced = [(str(folder), "."), (str(ROOT), "<checkout>")]
    given: dict[str, Any] = {
        "words": _command(scenario) if surface == "cli" else scenario.words,
        "library": scenario.library,
        "stand_in": scenario.stand_in,
    }
    if servers is not None:
        env = loopback_env(env, servers)
        given |= {"base": servers.base, "hub_timeout": scenario.hub_timeout}
        replaced += masks(servers)
    _prepare(scenario, surface, folder, env)
    before = {name: _digest(folder / name) for name in scenario.unchanged}
    if surface == "action":
        done = _action(folder, env)
    else:
        done = _start(_driver(surface, given), folder, env)
    raised = folder / RAISED
    sbom = _sbom(folder, surface)
    return Run(
        scenario=scenario.id,
        surface=surface,
        exit=done.returncode,
        stderr=_steady(mask(done.stderr.decode("utf-8", "replace"), replaced)),
        stdout=mask(done.stdout.decode("utf-8", "replace"), replaced),
        raised=json.loads(mask(raised.read_text("utf-8"), replaced))
        if raised.is_file()
        else None,
        sbom=None if sbom is None else mask(sbom, replaced),
        changed=[n for n, was in before.items() if _digest(folder / n) != was],
        refused=sorted(set(netlog.read_text("ascii").splitlines()))
        if netlog.is_file()
        else [],
        embedded=_embedded(scenario, folder),
    )


def _whole(scenario: Scenario, surface: str, work: Path, servers: Any) -> Run:
    """:func:`_one`; a run that could not be made is one too, so that the
    others are still reported."""
    try:
        return _one(scenario, surface, work, servers)
    except Exception as exc:  # pylint: disable=broad-exception-caught
        why = f"{type(exc).__name__}: {exc}".replace(str(work), "<work>")
        return Run(scenario.id, surface, 1, "", "", None, None, [], [], broken=why)


@contextmanager
def _servers(work: Path, wanted: bool) -> Iterator[Servers | None]:
    with serving_corpus(work / "served", False) if wanted else nullcontext() as made:
        yield made


def run_all(
    scenarios: Iterable[Scenario], work: Path, jobs: int, surfaces: tuple[str, ...]
) -> list[Run]:
    """Run each of *scenarios* on each of its surfaces that is one of
    *surfaces*, *jobs* at once, below *work* (emptied first)."""
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    held = [(one, name) for one in scenarios for name in one.on if name in surfaces]
    with _servers(work, any(one.network for one, _ in held)) as servers:
        with ThreadPoolExecutor(jobs) as pool:
            waiting = [
                pool.submit(_whole, one, name, work, servers if one.network else None)
                for one, name in held
            ]
            return [one.result() for one in waiting]
