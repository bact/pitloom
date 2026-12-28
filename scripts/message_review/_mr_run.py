# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run the scenarios, each surface of each in a folder and a process of its
own, and keep what it said and wrote.

The environment is the licence sweep's (:func:`_sweep_run.child_env`): the
checkout's ``src`` first, the creation time pinned, every connection refused.
A scenario with ``network: loopback`` gets the remote sweep's server and
environment, where 127.0.0.1 alone answers; ``{git}`` in its ``run`` is the
base URL of that sweep's Git server.

See also: ``_mr_driver.py`` (the child), ``_mr_read.py`` (what is read).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess  # nosec B404
import sys
import tarfile
import zipfile
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from _mr_build import make, needs_root, write_root_fragment
from _mr_driver import RAISED, SBOM
from _mr_load import HERE, Scenario, ScenarioError, read_yaml
from _mr_read import root_id

ROOT = HERE.parents[1]
for _name in ("licence_sweep", "content_sweep"):
    sys.path.append(str(HERE.parent / _name))

# pylint: disable=wrong-import-position,wrong-import-order
from _cs_remote_env import Servers, loopback_env, masks  # noqa: E402
from _cs_remote_fake import serving_corpus  # noqa: E402
from _sweep_run import Tree, child_env, mask  # noqa: E402

# pylint: enable=wrong-import-position,wrong-import-order

__all__ = ["ROOT", "Run", "fresh", "run_all"]

_DRIVER = HERE / "_mr_driver.py"
_HOOK_TABLE = "\n[tool.hatch.build.hooks.pitloom]\n"
_GENERATE = ("project", "generate", "wheel", "model", "enrich", "env")
_TIMEOUT = 300
#: The file that says a folder was made here, so that it may be emptied.
_MARK = ".message-review"
_POINTER = re.compile(
    rb"version https://git-lfs\.github\.com/spec/v1\noid sha256:([0-9a-f]{64})\n"
)
#: The creation time and the clock's move, in seconds, of a run made twice.
_CREATED = "2026-01-15T10:00:00Z"
_LATER = 400 * 24 * 3600 + 1
#: The base URL of the Git server, in a scenario's ``run``.
_GIT = "{git}"
_FENCE = re.compile(r"^::stop-commands::(\S+)$", re.M)


@dataclass
class Run:  # pylint: disable=too-many-instance-attributes
    """What one surface of one scenario did: its exit status, its text on
    both streams, the exception of a library or hook run, the SBOM, the files
    changed among those that must not be, the connections refused, whether
    the wheel ``embed-wheel`` was given holds an SBOM, the SHA-256 of each
    file it was given, whether a second run wrote
    the same SBOM, and why the run could not be made (``broken``)."""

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
    disk: dict[str, str] = field(default_factory=dict)
    same: bool | None = None
    broken: str = ""


def _command(scenario: Scenario) -> list[str]:
    words = scenario.words
    if words[0] in ("project", "wheel") and not scenario.network:
        words.append("--offline")
    if words[0] in (*_GENERATE, "merge"):
        words += ["-o", SBOM]
    if scenario.repeat:
        words += ["--creation-datetime", _CREATED]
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


def _action(folder: Path, env: dict[str, str], target: str, offline: bool) -> Any:
    """The Action's own ``generate`` step with *target* as its ``project-path``,
    its ``loom`` the driver's."""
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
    inputs |= {"PL_PROJECT_PATH": target, "PL_OUTPUT": SBOM}
    inputs["PL_OFFLINE"] = "true" if offline else ""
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


def _known(raw: bytes, checkout: bool) -> str:
    """The SHA-256 an SBOM states for the content *raw*: its own, and in a
    *checkout* the one a Git LFS pointer names."""
    found = _POINTER.match(raw) if checkout else None
    return found[1].decode() if found else hashlib.sha256(raw).hexdigest()


def _members(path: Path) -> Iterator[tuple[str, bytes]]:
    if path.suffix == ".whl" and zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as wheel:
            yield from ((name, wheel.read(name)) for name in wheel.namelist())
    elif path.name.endswith(".tar.gz") and tarfile.is_tarfile(path):
        with tarfile.open(path) as sdist:
            for one in sdist:
                held = sdist.extractfile(one)
                if held is not None:
                    yield one.name, held.read()


def _disk(folder: Path, checkout: bool) -> dict[str, str]:
    """The SHA-256 of each file below *folder* and of each member of a wheel
    or sdist there."""
    found = {}
    for path in folder.rglob("*"):
        if path.is_file():
            name = path.relative_to(folder).as_posix()
            found[name] = _known(path.read_bytes(), checkout)
            found |= {inner: _known(raw, False) for inner, raw in _members(path)}
    return found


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
    _before(scenario, folder, env)


def _before(scenario: Scenario, folder: Path, env: dict[str, str]) -> None:
    """Run each command of ``before`` in *folder*; what it says and writes
    besides its files is not judged."""
    for text in scenario.before:
        words = shlex.split(text)
        surface = "library" if words[0] == "script" else "cli"
        given = {"words": words, "library": {}, "stand_in": {}}
        done = _start(_driver(surface, given), folder, env)
        if done.returncode:
            said = done.stderr.decode("utf-8", "replace").strip()
            raise RuntimeError(f"before: {text}: {said[-300:]}")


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


def _again(
    scenario: Scenario, folder: Path, env: dict[str, str], given: dict[str, Any]
) -> bool:
    """Whether a second run, in another folder, on another day and with
    another order of sets, writes the SBOM of the run in *folder*."""
    other = folder.with_name(f"{folder.name}-again")
    other.mkdir()
    env = {**env, "PYTHONHASHSEED": "1"}
    _prepare(scenario, "cli", other, env)
    _start(_driver("cli", {**given, "clock": _LATER}), other, env)
    first, second = folder / SBOM, other / SBOM
    return second.is_file() and first.read_bytes() == second.read_bytes()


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
    if scenario.repeat and surface == "cli":
        del env["SOURCE_DATE_EPOCH"]
    if servers is not None:
        env = loopback_env(env, servers)
        if _GIT in scenario.run and not servers.git:
            raise RuntimeError("no git or git http-backend to serve a repository")
        given["words"] = [w.replace(_GIT, servers.git) for w in given["words"]]
        given |= {"base": servers.base, "hub_timeout": scenario.hub_timeout}
        replaced += masks(servers)
    _prepare(scenario, surface, folder, env)
    disk = _disk(folder, scenario.words[0] == "project" and surface != "hook")
    before = {name: _digest(folder / name) for name in scenario.unchanged}
    if surface == "action":
        done = _action(folder, env, given["words"][1], servers is None)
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
        disk=disk,
        same=_again(scenario, folder, env, given)
        if scenario.repeat and surface == "cli" and sbom is not None
        else None,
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
def _servers(work: Path, runs: list[str]) -> Iterator[Servers | None]:
    """The servers of the *runs* that need one, a Git server only if named."""
    served = work / "served"
    with_git = any(_GIT in run for run in runs)
    with serving_corpus(served, with_git) if runs else nullcontext() as made:
        yield made


def fresh(folder: Path) -> None:
    """Make *folder*, or empty it when it was made here.

    Raises:
        ScenarioError: it holds files and was not made here.
    """
    if folder.exists():
        if not folder.is_dir() or (
            any(folder.iterdir()) and not (folder / _MARK).is_file()
        ):
            raise ScenarioError(f"{folder} is not empty and was not made by the review")
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    (folder / _MARK).touch()


def run_all(
    scenarios: Iterable[Scenario], work: Path, jobs: int, surfaces: tuple[str, ...]
) -> list[Run]:
    """Run each of *scenarios* on each of its surfaces that is one of
    *surfaces*, *jobs* at once, below *work* (:func:`fresh`)."""
    fresh(work)
    held = [(one, name) for one in scenarios for name in one.on if name in surfaces]
    with _servers(work, [one.run for one, _ in held if one.network]) as servers:
        with ThreadPoolExecutor(jobs) as pool:
            waiting = [
                pool.submit(_whole, one, name, work, servers if one.network else None)
                for one, name in held
            ]
            return [one.result() for one in waiting]
