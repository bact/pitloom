# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run the corpus through one source tree.

Each run is one ``python -m pitloom ...`` process, its ``PYTHONPATH``
pinned to the tree's ``src`` (and the licence sweep's network guard), the
creation time pinned, in a folder of its own that is removed afterwards.
What it wrote (SBOM, stdout, stderr, exit status) is saved under
``<out>/<label>/<case>/<config>/`` with every machine path of this run
replaced by a word (``<work>``, ``<corpus>``, ``<tree>/src`` ...), so the
same tree and corpus write the same bytes anywhere.

See also: ``_cs_corpus.py`` (the cases), ``_cs_diff.py`` (the compare).
"""

from __future__ import annotations

import fnmatch
import json
import os
import shutil
import signal
import subprocess  # nosec B404
import sys
import sysconfig
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from time import sleep
from typing import IO, cast

import _cs_constants as k
from _cs_corpus import Case
from _cs_diff import FILES, RunFiles
from _cs_facts import creation_times, usable_sbom
from _cs_network import RETRY_AFTER, open_network, rate_limited
from _cs_remote_env import Servers, loopback_env, require_loopback_only
from _cs_remote_env import masks as remote_masks
from _sweep_run import SweepError, Tree, child_env, mask

__all__ = ["RunFiles", "Setting", "plan", "preflight", "run_tree"]

#: What a run may take, in seconds, and what is waited for its output after
#: it was killed.
TIMEOUT = 900.0
DRAIN = 5.0
#: The exit status recorded for a run that timed out.
TIMEOUT_EXIT = 124
_SBOM = "sbom.json"
_NAMES = {
    "sbom": _SBOM,
    "stdout": "stdout.txt",
    "stderr": "stderr.txt",
    "exit": "exit.txt",
}


@dataclass(frozen=True)
class Setting:
    """Where a sweep works: the folder it saves to (*where*), the folder
    of the files it writes for the corpus (*stage*), the checkout whose
    fixtures are the corpus (*corpus_root*) and how many runs go at once
    (*jobs*), each run for at most *timeout* seconds. Only with *network*
    does a case flagged as network get the network; every other run keeps
    the block. *configs*: the provenance settings a configured case runs
    under (:data:`~_cs_constants.CONFIGS`). *loopback*: the servers of a
    loopback sweep (``--remote``), whose runs may connect to ``127.0.0.1``
    and nowhere else."""

    where: Path
    stage: Path
    corpus_root: Path
    jobs: int = 4
    timeout: float = TIMEOUT
    network: bool = False
    configs: tuple[tuple[str, str, str], ...] = k.CONFIGS
    loopback: Servers | None = None


def plan(
    cases: Iterable[Case],
    only: Iterable[str],
    configs: tuple[tuple[str, str, str], ...] = k.CONFIGS,
) -> list[tuple[Case, str, str]]:
    """``(case, config, run id)`` for each run whose id matches one of the
    :mod:`fnmatch` patterns *only*, sorted by id. The id is
    ``<case>/<config>`` for each of *configs*; a case with no provenance
    settings runs once as ``<case>/default``.

    Raises:
        SweepError: a pattern of *only* matches no run (named).
    """
    every: list[tuple[Case, str, str]] = []
    for case in cases:
        names = [c[0] for c in configs] if case.configured else ["default"]
        every.extend((case, name, f"{case.id}/{name}") for name in names)
    dead = [
        pattern
        for pattern in only
        if not any(fnmatch.fnmatchcase(run, pattern) for _, _, run in every)
    ]
    if dead:
        raise SweepError("--only: no run matches " + ", ".join(map(repr, dead)))
    runs = [
        item
        for item in every
        if any(fnmatch.fnmatchcase(item[2], pattern) for pattern in only)
    ]
    return sorted(runs, key=lambda item: item[2])


def preflight(tree: Tree, scratch: Path) -> str:
    """The path of the ``pitloom`` that *tree*'s environment imports, in
    its POSIX spelling, so the report reads the same on every platform.

    Raises:
        SweepError: it is not under the tree's ``src``, or does not start.
    """
    command = [sys.executable, "-c", "import pitloom; print(pitloom.__file__)"]
    try:
        done = subprocess.run(  # nosec B603
            command,
            env=child_env(tree, scratch / "preflight.net"),
            cwd=scratch,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise SweepError(f"{tree.label}: cannot start Python: {error}") from error
    imported = Path(done.stdout.decode("utf-8", "replace").strip())
    src = (tree.root / "src").resolve()
    if done.returncode != 0 or src not in imported.resolve().parents:
        raise SweepError(f"{tree.label}: pitloom came from {imported}, not {src}")
    return imported.as_posix()


def _masks(tree: Tree, setting: Setting, work: Path) -> list[tuple[str, str]]:
    paths = sysconfig.get_paths()
    pairs = [
        (work, "<work>"),
        (setting.stage, "<stage>"),
        (setting.corpus_root, "<corpus>"),
        (tree.root / "src", "<tree>/src"),
        (Path(paths["purelib"]), "<site-packages>"),
        (Path(paths["platlib"]), "<site-packages>"),
        (Path.home(), "<home>"),
    ]
    out = remote_masks(setting.loopback) if setting.loopback else []
    for path, word in pairs:
        out.extend([(str(path), word), (str(path.resolve()), word)])
    return out


def _scrub(raw: bytes, masks: list[tuple[str, str]]) -> bytes:
    try:
        text: str = mask(raw.decode("utf-8"), masks)
        return text.encode("utf-8")
    except UnicodeError:
        return raw


def _argv(case: Case, config: str, work: Path, setting: Setting) -> list[str]:
    chosen = {name: (fmt, detail) for name, fmt, detail in setting.configs}
    if case.command == "loom":
        # A configured driver gets the provenance format and detail too.
        settings = chosen[config] if case.configured else ()
        return [
            sys.executable,
            str(case.source),
            str(setting.corpus_root),
            *case.extra,
            *settings,
            k.EPOCH,
        ]
    target: Path | str = case.address or case.source
    if case.copy:
        target = work / case.source.name
        if case.source.is_dir():
            shutil.copytree(case.source, target)
        else:
            shutil.copy2(case.source, target)
    flags = ["-o", _SBOM]
    if case.configured:
        (work / "config.toml").write_text(
            "[tool.pitloom.provenance]\n"
            f'format = "{chosen[config][0]}"\ndetail = "{chosen[config][1]}"\n',
            encoding="ascii",
            newline="\n",
        )
        flags = ["--config", "config.toml", *flags]
    # ``env`` reads the running environment: it takes no target.
    targets = [] if case.command == "env" else [str(target)]
    return [
        sys.executable,
        "-m",
        "pitloom",
        case.command,
        *flags,
        *case.extra,
        *targets,
    ]


def _input_times(case: Case) -> set[str]:
    """The creation times the input of *case* holds itself: the merge's
    fragments keep theirs (fixed in the files, not read from a clock)."""
    if case.command != "merge":
        return set()
    times: set[str] = set()
    for path in sorted(case.source.glob("*.json")):
        try:
            times.update(creation_times(json.loads(path.read_bytes())))
        except ValueError:
            continue
    return times


def _require_pinned_time(case: Case, run: str, sbom: bytes | None) -> None:
    """Fail unless every creation time in the SBOM of *run* is the pinned
    one, or one the input holds: a run on the clock would differ between
    two sweeps. An SBOM that is not usable has none to check (its run is
    reported by its status).

    Raises:
        SweepError: a ``CreationInfo`` holds another time.
    """
    loaded = usable_sbom(sbom)
    if loaded is None:
        return
    allowed = {k.PINNED_CREATED} | _input_times(case)
    stray = sorted(set(creation_times(loaded)) - allowed)
    if stray:
        raise SweepError(f"{run}: creation time not pinned: {', '.join(stray)}")


def _kill(proc: subprocess.Popen[bytes]) -> None:
    """Kill *proc* and, where the platform has process groups, its group."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (AttributeError, ProcessLookupError, PermissionError):
        proc.kill()


def execute(
    command: list[str],
    env: dict[str, str],
    cwd: Path,
    timeout: float,
    drain: float = DRAIN,
) -> tuple[int, bytes, bytes, bool]:
    """Run *command*: its exit status, stdout, stderr and whether it timed
    out. On a timeout the child (with its group, where there is one, so
    that a grandchild cannot hold the pipes) is killed, what it had
    written is kept and the status is :data:`TIMEOUT_EXIT`; the output is
    waited for *drain* seconds."""
    # pylint: disable-next=consider-using-with
    proc = subprocess.Popen(  # nosec B603
        command,
        env=env,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=os.name == "posix",
    )
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out, err, False
    except subprocess.TimeoutExpired as first:
        out, err = first.stdout or b"", first.stderr or b""
        _kill(proc)
    try:
        out, err = proc.communicate(timeout=drain)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    for pipe in (proc.stdout, proc.stderr):
        cast(IO[bytes], pipe).close()  # both are pipes: opened above
    return TIMEOUT_EXIT, out, err, True


def _save(save: Path, files: RunFiles) -> None:
    """Write the files of a run below *save*."""
    for name in FILES:
        data = files.file(name)
        if data is not None:
            (save / _NAMES[name]).write_bytes(data)


def _run_child(
    tree: Tree, case: Case, config: str, work: Path, setting: Setting
) -> RunFiles:
    """Run *case* under *tree* in the folder *work* and gather what it made,
    every machine path replaced."""
    command = _argv(case, config, work, setting)
    masks = _masks(tree, setting, work)
    env = child_env(tree, work / "net.log")
    if case.network and setting.network:
        env = open_network(env, tree.root / "src")
    if setting.loopback is not None:
        env = {**loopback_env(env, setting.loopback), **dict(case.env)}
    code, out, err, timed_out = execute(command, env, work, setting.timeout)
    if setting.loopback is not None:
        require_loopback_only(f"{case.id}/{config}: {tree.label}", work / "net.log")
    written = work / _SBOM
    sbom = _scrub(written.read_bytes(), masks) if written.is_file() else None
    return RunFiles(code, _scrub(out, masks), _scrub(err, masks), sbom, timed_out)


def _run_in(
    work: Path, tree: Tree, case: Case, config: str, setting: Setting
) -> RunFiles:
    """:func:`_run_child` in the folder *work*, made for it and removed."""
    work.mkdir(parents=True)
    try:
        return _run_child(tree, case, config, work, setting)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_one(tree: Tree, item: tuple[Case, str, str], setting: Setting) -> RunFiles:
    """Run one ``(case, config, id)`` of the plan under *tree*, save its
    files below *where* and return them; a rate-limited network run is
    tried again (:data:`_cs_network.RETRY_AFTER`).

    Raises:
        SweepError: the process cannot start (a timeout is a status).
    """
    case, config, run = item
    save = setting.where / tree.label / case.id / config
    try:
        files = _run_in(save / "work", tree, case, config, setting)
        waits = RETRY_AFTER if case.network and setting.network else ()
        for number, wait in enumerate(waits, start=2):
            line = rate_limited(files)
            if line is None:
                break
            sys.stderr.write(
                f"INFO: network run {run} {tree.label}: try {number} after "
                f"{wait:.0f} s ({line})\n"
            )
            sleep(wait)
            # A folder of its own: Windows may still hold the one before.
            files = _run_in(save / f"work-{number}", tree, case, config, setting)
    except (OSError, subprocess.SubprocessError) as error:
        raise SweepError(f"{run}: {tree.label}: {error}") from error
    _require_pinned_time(case, run, files.sbom)
    _save(save, files)
    return files


def run_tree(
    tree: Tree, runs: list[tuple[Case, str, str]], setting: Setting
) -> dict[str, RunFiles]:
    """Every run of *runs* under *tree*, by id."""
    with ThreadPoolExecutor(max_workers=max(1, setting.jobs)) as pool:
        results = list(pool.map(lambda item: run_one(tree, item, setting), runs))
    return {item[2]: result for item, result in zip(runs, results, strict=True)}
