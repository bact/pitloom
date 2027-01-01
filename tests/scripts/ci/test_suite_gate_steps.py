# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The scripts in ``test.yml`` that decide on a run fail when they should.

Takes the steps of the jobs ``coverage`` and ``complete`` from the workflow,
fills in their expressions, and runs them as GitHub does on the Linux machine
they are for (``bash -e``). POSIX only: the tools they call are replaced by
shell scripts on ``PATH``.

See also: tests/scripts/ci/test_suite_parts_check.py (the checker itself).
"""

from __future__ import annotations

import gzip
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts.ci import suite_parts

_REPO = Path(__file__).resolve().parents[3]
_WORKFLOW = yaml.safe_load(
    (_REPO / ".github" / "workflows" / "test.yml").read_text(encoding="utf-8")
)
NOT_POSIX = sys.platform == "win32" or shutil.which("bash") is None

pytestmark = [
    pytest.mark.platform,
    pytest.mark.skipif(NOT_POSIX, reason="bash steps of a Linux job"),
]

PARTS = [(leg, part) for leg in suite_parts.LEGS for part in range(1, leg.shards + 1)]
Needs = dict[str, str]


def _value(expression: str, needs: Needs, skip: str) -> str:
    """An expression of the workflow, of ``needs``, ``==``, ``&&`` and ``||``
    only: the last two give one of their sides, as ``and`` and ``or`` do."""

    def known(match: re.Match[str]) -> str:
        if match[0] == "needs.decide.outputs.skip":
            return repr(skip)
        return repr(needs[match[1]])

    text = re.sub(r"needs\.(\w+)\.(?:result|outputs\.skip)", known, expression)
    text = text.replace("&&", " and ").replace("||", " or ")
    # pylint: disable-next=eval-used
    return str(eval(text, {"__builtins__": {}}))  # noqa: S307


def _step(job: str, name: str) -> dict[str, Any]:
    (step,) = [s for s in _WORKFLOW["jobs"][job]["steps"] if s.get("name") == name]
    assert isinstance(step, dict)
    return step


@pytest.fixture(name="run")
def _run(tmp_path: Path) -> Callable[..., subprocess.CompletedProcess[str]]:
    """Run a step in *tmp_path*, where ``git`` says the commit is ``c0`` and
    ``coverage`` notes its arguments and fails at the command ``$FAIL``."""
    tools = tmp_path / "bin"
    tools.mkdir()
    python = f'exec "{sys.executable}" "$@"'
    for name, body in (
        ("git", '[ "$*" = "rev-parse HEAD" ] && echo c0'),
        ("python", python),
        ("python3", python),
        ("coverage", 'echo "$*" >> calls; [ "$1" != "$FAIL" ]'),
    ):
        (tools / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        (tools / name).chmod(0o755)
    (tmp_path / "scripts").symlink_to(_REPO / "scripts")

    def run(
        job: str, name: str, needs: Needs, skip: str = "", fail: str = ""
    ) -> subprocess.CompletedProcess[str]:
        step = _step(job, name)
        filled = {
            key: re.sub(r"\$\{\{(.*?)\}\}", lambda m: _value(m[1], needs, skip), text)
            for key, text in step.get("env", {}).items()
        }
        path = f"{tools}{os.pathsep}{os.environ['PATH']}"
        return subprocess.run(
            ["bash", "-e", "-c", step["run"]],
            cwd=tmp_path,
            env={**os.environ, **filled, "PATH": path, "FAIL": fail},
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    return run


PASSED = {
    "decide": "skipped",
    "plan": "success",
    "test": "success",
    "coverage": "success",
}
BAD = ("failure", "cancelled", "skipped")


@pytest.mark.parametrize(
    ("changes", "skip", "code"),
    [
        ({}, "", 0),
        ({"decide": "success"}, "false", 0),
        ({"coverage": "skipped"}, "true", 0),
        *[({job: bad}, "", 1) for job in ("plan", "test", "coverage") for bad in BAD],
        ({"coverage": "skipped"}, "false", 1),
        ({"coverage": "failure"}, "true", 1),
        ({"coverage": "cancelled"}, "true", 1),
        ({"coverage": "skipped", "test": "failure"}, "true", 1),
    ],
    ids=str,
)
def test_every_job_must_have_passed(
    run: Callable[..., subprocess.CompletedProcess[str]],
    changes: Needs,
    skip: str,
    code: int,
) -> None:
    """Coverage may be left out only where the Linux parts are."""
    done = run("complete", "Every part passed", {**PASSED, **changes}, skip)
    assert done.returncode == code, done.stderr
    assert len(done.stderr.splitlines()) == code


def _records(folder: Path, system: str, changes: dict[str, Any] | None) -> None:
    """A record of each part; those of part 2 on *system* with *changes*, or
    ``None``: no record of *system*."""
    folder.mkdir()
    for leg, part in PARTS:
        other = leg.system == system and (changes is None or part == 2)
        if other and changes is None:
            continue
        tests = [f"t/{n}.py::x" for n in range(1, leg.shards + 1)]
        record = {
            "shard": part,
            "shards": leg.shards,
            "attempt": "1",
            "commit": "c0",
            "exit": 0,
            "agreed": True,
            "collected": tests,
            "ran": [tests[part - 1]],
            **((changes or {}) if other else {}),
        }
        path = folder / f"shard-{leg.name}-{part}-a1.json.gz"
        with gzip.open(path, "wt", encoding="utf-8") as file:
            json.dump(record, file)


@pytest.mark.parametrize("skip", ["", "false", "true"])
@pytest.mark.parametrize("system", ["ubuntu-latest", "windows-latest"])
@pytest.mark.parametrize(
    "changes",
    [{}, None, {"exit": 1}, {"commit": "c1"}, {"ran": []}],
    ids=["right", "missing", "failed", "commit", "not-run"],
)
def test_every_part_must_have_a_right_record(
    run: Callable[..., subprocess.CompletedProcess[str]],
    tmp_path: Path,
    changes: dict[str, Any] | None,
    system: str,
    skip: str,
) -> None:
    """Of the Linux parts only where they are not left out."""
    _records(tmp_path / "records", system, changes)
    done = run("complete", "Every test ran once", PASSED, skip)
    right = changes == {} or (skip == "true" and system == "ubuntu-latest")
    assert done.returncode == (0 if right else 1), done.stderr
    checked = {leg.name for leg in suite_parts.legs(linux=skip != "true")}
    said = {line.split(":")[0].split(",")[0] for line in done.stdout.splitlines()}
    assert (said == checked) is right


@pytest.mark.parametrize("fail", ["", "combine", "xml", "report", "part"])
def test_the_coverage_must_reach_the_floor(
    run: Callable[..., subprocess.CompletedProcess[str]], tmp_path: Path, fail: str
) -> None:
    """``coverage report`` is what holds it to the floor of ``pyproject.toml``."""
    data = [f"parts/coverage-part-{part}-a1/.coverage" for part in range(1, 5)]
    for name in data[1:] if fail == "part" else data:
        (tmp_path / name).parent.mkdir(parents=True)
        (tmp_path / name).touch()
    done = run("coverage", "Combine and judge", PASSED, fail=fail)
    assert (done.returncode == 0) is (fail == ""), done.stderr
    if not fail:
        calls = (tmp_path / "calls").read_text(encoding="utf-8").splitlines()
        assert calls == [f"combine {' '.join(data)}", "xml --fail-under=0", "report"]


def test_no_step_or_job_may_fail_unseen() -> None:
    """But the choice of the files for ``changed``, an early sign only."""
    jobs = _WORKFLOW["jobs"]
    steps = [
        (name, part) for name, job in jobs.items() for part in (job, *job["steps"])
    ]
    unseen = [(name, p.get("id")) for name, p in steps if "continue-on-error" in p]
    assert unseen == [("plan", "changed")]
