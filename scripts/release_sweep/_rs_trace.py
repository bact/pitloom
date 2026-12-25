# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which pull request made a kind of difference: the first merge, by
bisection between the base and the head, whose tree shows the kind on an
input that shows it at the head.

A kind that comes, goes and comes again is told by one of its merges, so an
answer is a pointer to read, not a proof; :data:`~_rs_rules.RULES` holds what
was read.

See also: ``_rs_diff.py`` (what a kind is).
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess  # nosec B404
import sys
import tarfile
from collections.abc import Iterable
from pathlib import Path

from _rs_corpus import Corpus
from _rs_diff import Difference, Outcome, differences

__all__ = ["Tracer", "merges"]

_PULL = re.compile(r"^Merge pull request #(\d+) ")


def _git(repo: Path, *args: str) -> bytes:
    git = shutil.which("git") or "git"
    return subprocess.run(  # nosec B603
        [git, "-C", str(repo), *args], check=True, capture_output=True
    ).stdout


def merges(repo: Path, base: str, head: str) -> list[tuple[str, int]]:
    """``(commit, pull request)`` of each merge into the main line from
    *base* (left out) to *head*, oldest first. Where the main line was moved
    to a branch that had merged it, it is the second parent that is followed."""
    kept = set(_git(repo, "rev-list", f"{base}..{head}").decode().split())
    found = []
    at = _git(repo, "rev-parse", f"{head}^{{commit}}").decode().strip()
    while at in kept:
        said = _git(repo, "log", "-1", "--format=%P%n%s", at).decode()
        parents, subject = said.rstrip("\n").split("\n", 1)
        pull = _PULL.match(subject)
        if pull:
            found.append((at, int(pull[1])))
        held = parents.split()
        moved = pull is None and len(held) > 1 and "origin/main" in subject
        at = held[1] if moved else held[0]
    return found[::-1]


# pylint: disable-next=too-few-public-methods
class Tracer:
    """Bisects kinds over the merges of *repo* with the runs of *corpus*;
    *base*: the outcomes of the base."""

    def __init__(
        self,
        repo: Path,
        ends: tuple[str, str],
        corpus: Corpus,
        base: dict[str, Outcome],
    ) -> None:
        self._repo = repo
        self._line = merges(repo, *ends)
        self._corpus = corpus
        self._base = base
        self._kinds: dict[tuple[int, str], set[str]] = {}

    def _tree(self, at: int) -> Path:
        commit = self._line[at][0]
        folder = self._corpus.setting.where / "_trees" / commit[:12]
        raw = _git(self._repo, "archive", "--format=tar", commit, "src")
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            archive.extractall(folder, filter="data")  # nosec B202
        return folder

    def _probe(self, at: int, runs: Iterable[str]) -> None:
        # A merge is the middle of a span in one round only: never asked twice.
        todo = frozenset(runs)
        got = self._corpus.run(f"at-{self._line[at][1]}", self._tree(at), todo)
        for run in todo:
            found = differences(run, self._base[run], got[run])
            self._kinds[at, run] = {d.kind for d in found}

    def trace(self, chosen: dict[str, Difference]) -> dict[str, int]:
        """Kind -> pull request, *chosen* giving one difference a kind;
        none where no pull request was merged."""
        if not self._line:
            return {}
        span = {kind: (-1, len(self._line) - 1) for kind in chosen}
        while open_ := {
            k: (lo + hi) // 2 for k, (lo, hi) in span.items() if hi - lo > 1
        }:
            by_commit: dict[int, set[str]] = {}
            for kind, mid in open_.items():
                by_commit.setdefault(mid, set()).add(chosen[kind].run)
            for mid, runs in sorted(by_commit.items()):
                self._probe(mid, runs)
            sys.stderr.write(f"INFO: trace: {len(open_)} kinds open\n")
            for kind, mid in open_.items():
                lo, hi = span[kind]
                shown = kind in self._kinds[mid, chosen[kind].run]
                span[kind] = (lo, mid) if shown else (mid, hi)
        return {kind: self._line[hi][1] for kind, (_, hi) in span.items()}
