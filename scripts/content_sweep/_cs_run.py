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
import shutil
import subprocess  # nosec B404
import sys
import sysconfig
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import _cs_constants as k
from _cs_corpus import Case
from _cs_diff import FILES, RunFiles
from _cs_facts import creation_times
from _sweep_run import SweepError, Tree, child_env, mask

__all__ = ["RunFiles", "Setting", "plan", "preflight", "run_tree"]

_TIMEOUT = 900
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
    (*jobs*)."""

    where: Path
    stage: Path
    corpus_root: Path
    jobs: int = 4


def plan(cases: Iterable[Case], only: Iterable[str]) -> list[tuple[Case, str, str]]:
    """``(case, config, run id)`` for each run whose id matches one of the
    :mod:`fnmatch` patterns *only*, sorted by id. The id is
    ``<case>/<config>``; a case with no provenance settings runs once as
    ``<case>/default``.

    Raises:
        SweepError: a pattern of *only* matches no run (named).
    """
    every = []
    for case in cases:
        names = [c[0] for c in k.CONFIGS] if case.configured else ["default"]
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
    """The path of the ``pitloom`` that *tree*'s environment imports.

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
            timeout=_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise SweepError(f"{tree.label}: cannot start Python: {error}") from error
    imported = Path(done.stdout.decode("utf-8", "replace").strip())
    src = (tree.root / "src").resolve()
    if done.returncode != 0 or src not in imported.resolve().parents:
        raise SweepError(f"{tree.label}: pitloom came from {imported}, not {src}")
    return str(imported)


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
    out = []
    for path, word in pairs:
        out.extend([(str(path), word), (str(path.resolve()), word)])
    return out


def _scrub(raw: bytes, masks: list[tuple[str, str]]) -> bytes:
    try:
        text: str = mask(raw.decode("utf-8"), masks)
        return text.encode("utf-8")
    except UnicodeError:
        return raw


def _argv(case: Case, config: str, work: Path, corpus_root: Path) -> list[str]:
    if case.command == "loom":
        return [
            sys.executable,
            str(case.source),
            str(corpus_root),
            *case.extra,
            k.EPOCH,
        ]
    target = case.source
    if case.copy:
        target = work / case.source.name
        shutil.copytree(case.source, target)
    flags = ["-o", _SBOM]
    if case.configured:
        chosen = {name: (fmt, detail) for name, fmt, detail in k.CONFIGS}[config]
        (work / "config.toml").write_text(
            "[tool.pitloom.provenance]\n"
            f'format = "{chosen[0]}"\ndetail = "{chosen[1]}"\n',
            encoding="ascii",
            newline="\n",
        )
        flags = ["--config", "config.toml", *flags]
    return [
        sys.executable,
        "-m",
        "pitloom",
        case.command,
        *flags,
        *case.extra,
        str(target),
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
    two sweeps.

    Raises:
        SweepError: a ``CreationInfo`` holds another time.
    """
    try:
        loaded = json.loads(sbom) if sbom is not None else None
    except ValueError:
        return
    allowed = {k.PINNED_CREATED} | _input_times(case)
    stray = sorted(set(creation_times(loaded)) - allowed)
    if stray:
        raise SweepError(f"{run}: creation time not pinned: {', '.join(stray)}")


def run_one(tree: Tree, item: tuple[Case, str, str], setting: Setting) -> RunFiles:
    """Run one ``(case, config, id)`` of the plan under *tree*, save its
    files below *where* and return them.

    Raises:
        SweepError: the process cannot start or does not end in time.
    """
    case, config, run = item
    save = setting.where / tree.label / case.id / config
    work = save / "work"
    work.mkdir(parents=True)
    try:
        command = _argv(case, config, work, setting.corpus_root)
        masks = _masks(tree, setting, work)
        done = subprocess.run(  # nosec B603
            command,
            env=child_env(tree, work / "net.log"),
            cwd=work,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=_TIMEOUT,
            check=False,
        )
        written = work / _SBOM
        sbom = _scrub(written.read_bytes(), masks) if written.is_file() else None
    except (OSError, subprocess.SubprocessError) as error:
        raise SweepError(f"{run}: {tree.label}: {error}") from error
    finally:
        shutil.rmtree(work, ignore_errors=True)
    files = RunFiles(
        done.returncode, _scrub(done.stdout, masks), _scrub(done.stderr, masks), sbom
    )
    _require_pinned_time(case, run, sbom)
    for name in FILES:
        data = files.file(name)
        if data is not None:
            (save / _NAMES[name]).write_bytes(data)
    return files


def run_tree(
    tree: Tree, runs: list[tuple[Case, str, str]], setting: Setting
) -> dict[str, RunFiles]:
    """Every run of *runs* under *tree*, by id."""
    with ThreadPoolExecutor(max_workers=max(1, setting.jobs)) as pool:
        results = list(pool.map(lambda item: run_one(tree, item, setting), runs))
    return {item[2]: result for item, result in zip(runs, results, strict=True)}
