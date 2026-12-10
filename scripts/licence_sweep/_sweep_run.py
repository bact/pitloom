# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Sweep one source tree: start the workers with ``PYTHONPATH`` pinned to
the tree's ``src``, gather their records, and take every machine path out
of them.

A tree's records are: one ``meta`` (which ``pitloom`` ran), one ``file``
for each licence file of the corpus (an installed distribution's also
with ``own``, the reading with its stated licence), one ``target`` for
each SBOM (its outcome, its ``INFO:``, ``WARNING:`` and ``ERROR:``
lines and the digest of its bytes), one ``element`` for each element
with a licence fact and one ``typed`` for each element the typed licence
modules are run over (``_sweep_typed.py``).
Sorted, so the same tree and corpus write the same bytes.

See also: ``_sweep_worker.py`` (the process), ``_sweep_targets.py``.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import subprocess  # nosec B404
import sys
import sysconfig
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from _sweep_corpus import SweepError
from _sweep_stated import stated_of
from _sweep_targets import Target, prepare

__all__ = ["Plan", "SweepError", "Tree", "sweep_tree", "write_records"]

HERE = Path(__file__).resolve().parent
#: 2026-01-01T00:00:00Z, the creation time of every SBOM of a sweep.
EPOCH = "1767225600"
TAGS = ("ERROR: ", "WARNING: ", "INFO: ")
_SCRUBBED = ("PITLOOM_DEBUG", "PYTHONWARNINGS", "PYTHONSTARTUP", "PYTHONHOME")
_TIMEOUT = 900


@dataclass(frozen=True)
class Tree:
    """A source tree to sweep: *label* (``base`` or ``head``) names its
    files, *root* is the checkout whose ``src`` is imported."""

    label: str
    root: Path


@dataclass(frozen=True)
class Plan:
    """What a sweep covers: the checkout whose fixtures are the corpus
    (*corpus_root*, resolved), the targets whose label matches one of
    *only* and the licence files whose shown path matches *files* (both
    :mod:`fnmatch` patterns), with *jobs* processes at once."""

    corpus_root: Path
    only: tuple[str, ...] = ("*",)
    files: str = "*"
    jobs: int = 4


def mask(text: str, replacements: list[tuple[str, str]]) -> str:
    """*text* with every machine path of *replacements* (path, word)
    replaced, longest first, in its native and its POSIX spelling. A
    path of one character or that is only a root (``/``, ``C:\\``: the
    home of a container's root user) is left alone: it would replace
    every separator."""
    spelt = {}
    for path, word in replacements:
        roots = (PurePosixPath(path).anchor, PureWindowsPath(path).anchor)
        if len(path) > 1 and path not in roots:
            spelt[path] = word
            spelt[path.replace("\\", "/")] = word
    for path in sorted(spelt, key=len, reverse=True):
        text = text.replace(path, spelt[path])
    return text


def mask_deep(value: Any, replacements: list[tuple[str, str]]) -> Any:
    """:func:`mask` on every string inside *value* (keys left alone)."""
    if isinstance(value, str):
        return mask(value, replacements)
    if isinstance(value, list):
        return [mask_deep(item, replacements) for item in value]
    if isinstance(value, dict):
        return {key: mask_deep(item, replacements) for key, item in value.items()}
    return value


def tagged_lines(stderr: str) -> list[str]:
    """The ``ERROR:``, ``WARNING:`` and ``INFO:`` lines of *stderr*, in
    the order written."""
    return [line for line in stderr.splitlines() if line.startswith(TAGS)]


def sbom_digest(sbom: str | None, replacements: list[tuple[str, str]]) -> str | None:
    """The SHA-256 of the SBOM text *sbom* as UTF-8, its machine paths
    masked first (:func:`mask`), so two trees that write the same
    document give one digest; ``None`` for no SBOM."""
    if sbom is None:
        return None
    return hashlib.sha256(mask(sbom, replacements).encode("utf-8")).hexdigest()


def child_env(tree: Tree, netlog: Path) -> dict[str, str]:
    """The environment of a worker: the tree's ``src`` and then the
    network guard on ``PYTHONPATH``, the creation time pinned, nothing
    fetched. *netlog*: the file the guard notes each attempt in."""
    env = {k: v for k, v in os.environ.items() if k not in _SCRUBBED}
    env.update(
        PYTHONPATH=os.pathsep.join([str(tree.root / "src"), str(HERE / "_netguard")]),
        LICENCE_SWEEP_NETGUARD=str(netlog),
        SOURCE_DATE_EPOCH=EPOCH,
        PYTHONIOENCODING="utf-8",
        PYTHONHASHSEED="0",
        HF_HUB_OFFLINE="1",
    )
    return env


def _worker(tree: Tree, cwd: Path, out: Path, *args: str) -> tuple[list[Any], str]:
    """Run one worker job; return its records and its stderr."""
    command = [sys.executable, str(HERE / "_sweep_worker.py"), *args, "--out", str(out)]
    done = subprocess.run(  # nosec B603
        command,
        env=child_env(tree, out.with_suffix(".net")),
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=_TIMEOUT,
        check=False,
    )
    stderr = done.stderr.decode("utf-8", "replace")
    if done.returncode != 0 or not out.is_file():
        raise SweepError(f"worker {' '.join(args)} failed:\n{stderr}")
    lines = out.read_bytes().decode("ascii").splitlines()
    return [json.loads(line) for line in lines], stderr


def _replacements(tree: Tree, corpus_root: Path, work: Path) -> list[tuple[str, str]]:
    paths = sysconfig.get_paths()
    return [
        (str(work), "<work>"),
        (str(work.resolve()), "<work>"),
        (str(tree.root / "src"), "<tree>/src"),
        (str(corpus_root), "<corpus>"),
        (paths["purelib"], "<site-packages>"),
        (paths["platlib"], "<site-packages>"),
        (str(Path.home()), "<home>"),
    ]


def check_tree(tree: Tree, record: dict[str, Any]) -> dict[str, Any]:
    """Fail unless the worker that wrote *record* imported the tree's own
    ``pitloom``; the path is then dropped from the record.

    Raises:
        SweepError: another ``pitloom`` ran.
    """
    imported = Path(str(record.pop("pitloom_file", "")))
    src = (tree.root / "src").resolve()
    if src not in imported.parents:
        raise SweepError(f"{tree.label}: pitloom came from {imported}, not {src}")
    return record


def _attempts(out: Path) -> int:
    """How many connections the guard blocked for the worker of *out*,
    in it and in the Python processes it started."""
    log = out.with_suffix(".net")
    return len(log.read_bytes().splitlines()) if log.is_file() else 0


def _sweep_files(tree: Tree, plan: Plan, work: Path) -> list[Any]:
    jobs = max(1, plan.jobs)

    def shard(index: int) -> list[Any]:
        out = work / f"files-{index}.jsonl"
        args = ("files", "--corpus-root", str(plan.corpus_root), "--match", plan.files)
        return _worker(tree, work, out, *args, "--shard", f"{index}/{jobs}")[0]

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        shards = list(pool.map(shard, range(jobs)))
    metas = [check_tree(tree, part[0]) for part in shards]
    records = [metas[0]]
    records.extend(r for part in shards for r in part if r["record"] == "file")
    return records


def _sweep_target(
    tree: Tree, numbered: tuple[int, Target], work: Path, masks: list[tuple[str, str]]
) -> list[Any]:
    # Named by number: a label holds ``:`` and ``/``, no file name's.
    out = work / "out" / f"target-{numbered[0]:04d}.jsonl"
    target = numbered[1]
    args = ("target", "--kind", target.kind, "--label", target.label)
    records, stderr = _worker(tree, work / "cwd", out, *args, "--path", target.path)
    outcome = check_tree(tree, records[0])
    error = outcome["error"]
    summary = {
        "record": "target",
        "id": target.label,
        "kind": target.kind,
        "error": None if error is None else mask(error, masks),
        "licence_files": list(target.licence_files),
        "stderr": [mask(line, masks) for line in tagged_lines(stderr)],
        "sbom_sha256": sbom_digest(outcome.get("sbom"), masks),
        "network_attempts": _attempts(out),
    }
    return [summary, *(mask_deep(r, masks) for r in records[1:])]


def _sweep_typed(
    tree: Tree, plan: Plan, work: Path, masks: list[tuple[str, str]]
) -> list[Any]:
    """The ``typed`` records of *tree*: the elements whose label
    matches the plan's ``only``, read in as many workers as jobs."""
    jobs = max(1, plan.jobs)
    only = [arg for pattern in plan.only for arg in ("--only", pattern)]

    def shard(index: int) -> list[Any]:
        out = work / f"typed-{index}.jsonl"
        args = ("typed", "--corpus-root", str(plan.corpus_root), *only)
        found = _worker(tree, work, out, *args, "--shard", f"{index}/{jobs}")[0]
        check_tree(tree, found[0])
        return found[1:]

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        shards = list(pool.map(shard, range(jobs)))
    return [mask_deep(r, masks) for part in shards for r in part]


def read_stated(
    tree: Tree, plan: Plan, work: Path, wanted: dict[str, str]
) -> dict[str, dict[str, Any]]:
    """Each corpus file of *wanted* (shown path to a stated licence)
    read by *tree* with that licence stated: by shown path, the stated
    value and the reading. One worker; ``{}`` for nothing wanted."""
    if not wanted:
        return {}
    asked = work / "stated.json"
    asked.write_bytes(json.dumps(wanted, sort_keys=True).encode("ascii"))
    args = ("stated", "--corpus-root", str(plan.corpus_root), "--stated", str(asked))
    found = _worker(tree, work, work / "stated.jsonl", *args)[0]
    check_tree(tree, found[0])
    return {
        r["id"]: {"stated": r["stated"], "reading": r["reading"]} for r in found[1:]
    }


def attach_stated(tree: Tree, plan: Plan, work: Path, records: list[Any]) -> None:
    """Give each file record of *records* that has a stated licence of
    its own (``_sweep_stated.stated_of``) the reading *tree* makes with
    it, as ``own``: the stated value and the reading."""
    own = read_stated(tree, plan, work, stated_of(records))
    for record in records:
        if record["record"] == "file" and record["id"] in own:
            record["own"] = own[record["id"]]


def sweep_tree(tree: Tree, plan: Plan, work: Path) -> list[Any]:
    """Every record of *tree*, sorted by kind of record and id. *work*
    is this tree's own scratch folder: its working copies are made anew,
    so one tree's run leaves nothing for the next."""
    targets = [
        target
        for target in prepare(plan.corpus_root, work / "targets")
        if any(fnmatch.fnmatchcase(target.label, only) for only in plan.only)
    ]
    for folder in ("cwd", "out"):
        (work / folder).mkdir()
    masks = _replacements(tree, plan.corpus_root, work)
    records = _sweep_files(tree, plan, work)
    with ThreadPoolExecutor(max_workers=max(1, plan.jobs)) as pool:
        for part in pool.map(
            lambda t: _sweep_target(tree, t, work, masks), enumerate(targets)
        ):
            records.extend(part)
    attach_stated(tree, plan, work, records)
    records.extend(_sweep_typed(tree, plan, work, masks))
    return sorted(records, key=lambda r: (r["record"] != "meta", r["record"], r["id"]))


def write_records(path: Path, records: list[Any]) -> None:
    """Write *records* as JSON lines (ASCII, LF, keys sorted)."""
    lines = [json.dumps(r, sort_keys=True, ensure_ascii=True) for r in records]
    path.write_bytes(("\n".join(lines) + "\n").encode("ascii"))


def read_records(path: Path) -> list[Any]:
    """The records of the JSON lines file at *path*."""
    return [json.loads(line) for line in path.read_bytes().decode("ascii").splitlines()]
