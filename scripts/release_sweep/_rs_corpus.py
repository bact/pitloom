# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The corpus of the release sweep, and the runs of it through one tree.

The corpora of ``scripts/content_sweep`` (its own, ``--project`` and
``--remote``: the fixtures' models, projects, locks and sdists, the Hatchling
hook, and the Hub, PyPI and Git routes over ``127.0.0.1``) and the scenarios
of ``_rs_cli_driver.py``, each under the two settings of :data:`CONFIGS`.
Its ``--outcome`` cases are left out: they lower limits inside Pitloom, by
names a release does not share.

See also: ``__main__.py`` (the tool).
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from fnmatch import fnmatchcase
from pathlib import Path

from _cs_corpus import Case
from _cs_corpus import build_corpus as content_corpus
from _cs_project_corpus import build_corpus as project_corpus
from _cs_remote_corpus import build_corpus as remote_corpus
from _cs_remote_env import Servers
from _cs_run import RunFiles, Setting, plan, preflight, run_tree
from _rs_cli_driver import SCENARIOS
from _rs_diff import Outcome
from _sweep_run import SweepError, Tree

__all__ = ["CONFIGS", "Corpus", "Run", "serving", "spdx_of"]

#: The default provenance setting, and the one that keeps every entry.
CONFIGS = (("minimal", "both", "minimal"), ("full", "both", "full"))
_DRIVER = Path(__file__).resolve().parent / "_rs_cli_driver.py"

Run = tuple[Case, str, str]


def spdx_of(files: RunFiles) -> Outcome:
    """What a run gave, as the compare reads it.

    Raises:
        SweepError: the run was stopped at the time limit.
    """
    if files.timed_out:
        raise SweepError("a run was stopped at the time limit")
    err, out = (raw.decode("utf-8", "replace") for raw in (files.stderr, files.stdout))
    return Outcome(files.exit_code, err, files.sbom, out)


@dataclass(frozen=True)
class Corpus:
    """The planned runs and how to make them: *local* ones, and the
    *remote* ones against *servers*."""

    local: list[Run]
    remote: list[Run]
    setting: Setting
    servers: Servers

    @property
    def ids(self) -> list[str]:
        """The id of every run."""
        return sorted(run for _, _, run in (*self.local, *self.remote))

    def run(
        self, label: str, root: Path, only: frozenset[str] | None = None
    ) -> dict[str, Outcome]:
        """The outcome of each run (of *only*) under the checkout *root*."""
        tree = Tree(label, root.resolve())
        preflight(tree, self.setting.where)
        out: dict[str, Outcome] = {}
        for runs, loopback in ((self.local, None), (self.remote, self.servers)):
            chosen = [r for r in runs if only is None or r[2] in only]
            setting = replace(self.setting, loopback=loopback)
            files = run_tree(tree, chosen, setting)
            out.update({run: spdx_of(files[run]) for run in files})
        return out


def _prefixed(prefix: str, cases: list[Case]) -> list[Case]:
    return [replace(case, id=f"{prefix}-{case.id}") for case in cases]


def _scenarios() -> list[Case]:
    return [
        Case(f"cli-{name}", "loom", _DRIVER, extra=(name,), configured=False)
        for name in sorted(SCENARIOS)
    ]


@contextmanager
def serving(root: Path, out: Path, only: list[str], jobs: int) -> Iterator[Corpus]:
    """The corpus of the checkout *root*, its servers running."""
    # Its servers are the test suite's helpers.
    # pylint: disable-next=import-outside-toplevel
    from _cs_remote_fake import serving_corpus

    stage = out / "_corpus"
    cases = content_corpus(root, stage) + _prefixed("p", project_corpus(root, None))
    local = _plan([*cases, *_scenarios()], only)
    with serving_corpus(out / "_served") as servers:
        remote = _plan(_prefixed("r", remote_corpus(servers.git)), only)
        if not servers.git:
            sys.stderr.write("WARNING: git-*: left out, no Git server here\n")
        setting = Setting(out, stage, root, jobs, configs=CONFIGS)
        yield Corpus(local, remote, setting, servers)


def _plan(cases: list[Case], only: list[str]) -> list[Run]:
    every = plan(cases, ["*"], CONFIGS)
    return [r for r in every if any(fnmatchcase(r[2], p) for p in only)]
