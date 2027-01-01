# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The parts the test suite runs in on CI, and the check that none is missing.

``matrix`` prints the jobs of ``.github/workflows/test.yml`` as
``$GITHUB_OUTPUT`` lines, ``changed`` the test files a pull request changes,
for the job that runs them first, ``check`` compares what each job recorded,
and ``times`` writes ``suite-times.json`` anew from a job's test times.

:data:`LEGS` is the one place that sets the number of parts. GitHub runs at
most 5 macOS jobs of an account at once (and 20 or 40 jobs in all, by plan),
so more parts for macOS make several pull requests wait for each other.

Usage::

    python scripts/ci/suite_parts.py matrix
    python scripts/ci/suite_parts.py changed
    python scripts/ci/suite_parts.py check DIRECTORY [--attempt N] [--no-linux]
    python scripts/ci/suite_parts.py times pytest-junit.xml...

See also: tests/_suite_parts.py (which files a part gets, and the record).
"""

from __future__ import annotations

import argparse
import collections
import gzip
import json
import re
import subprocess  # nosec B404
import sys
import xml.etree.ElementTree as ET  # nosec B405
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any, NamedTuple

ROOT = Path(__file__).resolve().parents[2]
TIMES = Path(__file__).with_name("suite-times.json")

#: A file that takes less is not listed in ``suite-times.json``, in seconds.
LISTED_SECONDS = 5

#: The most test-seconds the changed files run for (about a quarter of it with
#: four workers), and what a file without a recorded time counts as.
CHANGED_SECONDS = 600

#: A test file whose name is safe in a command and in ``$GITHUB_OUTPUT``.
_TEST_FILE = re.compile(r"tests/(?:[\w.-]+/)*test_[\w.-]+\.py", re.ASCII)

#: How many names of tests a message shows.
SHOWN = 10


class Leg(NamedTuple):
    """One system the suite runs on, and in how many parts."""

    system: str
    python: str
    shards: int
    coverage: bool = False

    @property
    def name(self) -> str:
        """As in the names of the artefacts."""
        return f"{self.system}-py{self.python}"


LEGS = (
    Leg("ubuntu-latest", "3.10", 4),
    Leg("windows-latest", "3.11", 4),
    Leg("macos-latest", "3.13", 3),
    Leg("ubuntu-latest", "3.14", 4, coverage=True),
)


def legs(*, linux: bool = True) -> list[Leg]:
    """The systems of a run; without *linux* after a push that repeats a
    passed run."""
    return [leg for leg in LEGS if linux or not leg.system.startswith("ubuntu")]


def jobs(chosen: Iterable[Leg]) -> str:
    """The matrix of *chosen* as JSON: one job for each part."""
    return json.dumps(
        {
            "include": [
                {
                    "os": leg.system,
                    "python-version": leg.python,
                    "shard": shard,
                    "shards": leg.shards,
                    "coverage": leg.coverage,
                }
                for leg in chosen
                for shard in range(1, leg.shards + 1)
            ]
        }
    )


def changed_files() -> list[str]:
    """The files the checked-out merge commit of a pull request adds to or
    changes in its base."""
    done = subprocess.run(  # nosec B603 B607
        ["git", "diff", "-z", "--name-only", "--diff-filter=d", "HEAD^1", "HEAD"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    return done.stdout.decode("utf-8", "replace").split("\0")


def first_to_run(names: Iterable[str]) -> tuple[list[str], list[str]]:
    """The test files of *names* that fit in :data:`CHANGED_SECONDS`, the
    shortest first, and those left to the full run."""
    times = json.loads(TIMES.read_bytes())
    chosen: list[str] = []
    left: list[str] = []
    spent = 0.0
    costs = {
        name: times.get(name.removeprefix("tests/"), LISTED_SECONDS)
        for name in names
        if _TEST_FILE.fullmatch(name)
    }
    for name in sorted(costs, key=lambda name: (costs[name], name)):
        spent += costs[name]
        (chosen if spent <= CHANGED_SECONDS else left).append(name)
    return chosen, left


def _some(names: Iterable[str]) -> str:
    """A few of *names*, one in each line, as JSON text (no line break)."""
    listed = sorted(names)
    lines = [f"  {json.dumps(name)}" for name in listed[:SHOWN]]
    if len(listed) > SHOWN:
        lines.append(f"  and {len(listed) - SHOWN} more")
    return "\n".join(lines)


def _read(path: Path) -> dict[str, Any] | None:
    """A record, or ``None`` when there is none that can be read."""
    try:
        with gzip.open(path, "rt", encoding="utf-8") as file:
            record = json.load(file)
    except (OSError, EOFError, ValueError):
        return None
    return record if isinstance(record, dict) else None


def _shard_problems(
    record: dict[str, Any] | None, leg: Leg, shard: int, attempt: str | None
) -> list[str]:
    """What is wrong with the record of one part, by itself."""
    if record is None:
        return ["no readable record"]
    found = []
    if (record["shard"], record["shards"]) != (shard, leg.shards):
        found.append(f"the record is of part {record['shard']}/{record['shards']}")
    if not record["agreed"]:
        found.append("its workers collected different tests")
    if not record["collected"]:
        found.append("no test collected")
    if attempt is not None and record["attempt"] != attempt:
        found.append(
            f"from attempt {record['attempt'] or '?'}, not {attempt}; "
            "re-run all jobs, not only the failed ones"
        )
    return found


def leg_problems(leg: Leg, directory: Path, attempt: str | None) -> list[str]:
    """Why the parts of *leg* are not the whole suite, each test once."""
    problems = []
    records = []
    for shard in range(1, leg.shards + 1):
        record = _read(directory / f"shard-{leg.name}-{shard}.json.gz")
        found = _shard_problems(record, leg, shard, attempt)
        problems += [f"{leg.name}, part {shard}: {problem}" for problem in found]
        if record is not None:
            records.append(record)
    if problems:
        return problems
    collected = set(records[0]["collected"])
    for record in records[1:]:
        if other := collected ^ set(record["collected"]):
            problems.append(
                f"{leg.name}, part {record['shard']}: collected other tests than "
                f"part 1:\n{_some(other)}"
            )
    ran = collections.Counter(name for record in records for name in record["ran"])
    if missed := collected - set(ran):
        problems.append(f"{leg.name}: {len(missed)} test(s) not run:\n{_some(missed)}")
    if again := [name for name, times in ran.items() if times > 1]:
        problems.append(
            f"{leg.name}: {len(again)} test(s) run more than once:\n{_some(again)}"
        )
    if unknown := set(ran) - collected:
        problems.append(
            f"{leg.name}: {len(unknown)} test(s) run, not collected:\n{_some(unknown)}"
        )
    if not problems:
        print(
            f"{leg.name}: {len(collected)} tests, each run once in {leg.shards} parts"
        )
    return problems


def check(directory: Path, chosen: Sequence[Leg], attempt: str | None) -> int:
    """0 when every test of each system ran exactly once, else 1."""
    problems = [p for leg in chosen for p in leg_problems(leg, directory, attempt)]
    for problem in problems:
        print(f"ERROR: {problem}", file=sys.stderr)
    return int(bool(problems) or not chosen)


def _file_of(classname: str) -> str | None:
    """The test file, from ``tests/``, of a junit ``classname`` (a class in
    the file adds its own name)."""
    parts = classname.split(".")
    while len(parts) > 1:
        if (ROOT / Path(*parts)).with_suffix(".py").is_file():
            return Path(*parts[1:]).with_suffix(".py").as_posix()
        parts.pop()
    return None


def times_of(reports: Iterable[Path]) -> dict[str, float]:
    """The content of ``suite-times.json`` for the junit files *reports*, the
    parts of one run on one system. ``""``: the mean time of a test in the files
    that are not listed."""
    times: dict[str, list[float]] = collections.defaultdict(list)
    for report in reports:
        for case in ET.parse(report).getroot().iter("testcase"):  # nosec B314
            name = _file_of(case.get("classname", ""))
            if name is not None:
                times[name].append(float(case.get("time", "0")))
    listed = {n: round(sum(s)) for n, s in times.items() if sum(s) >= LISTED_SECONDS}
    others = [
        s for name, seconds in times.items() if name not in listed for s in seconds
    ]
    mean = round(sum(others) / max(len(others), 1), 3)
    return {"": mean, **dict(sorted(listed.items()))}


def main(argv: Sequence[str] | None = None) -> int:
    """Run one of the commands."""
    parser = argparse.ArgumentParser(description="The parts of the test suite on CI.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("matrix")
    commands.add_parser("changed")
    checking = commands.add_parser("check")
    checking.add_argument("directory", type=Path)
    checking.add_argument("--attempt")
    checking.add_argument("--no-linux", action="store_true")
    timing = commands.add_parser("times")
    timing.add_argument("reports", type=Path, nargs="+")
    args = parser.parse_args(argv)
    if args.command == "matrix":
        print(f"all={jobs(legs())}")
        print(f"no-linux={jobs(legs(linux=False))}")
        print(f"systems={jobs(leg._replace(shards=1) for leg in LEGS)}")
        return 0
    if args.command == "changed":
        chosen, left = first_to_run(changed_files())
        print(f"changed={' '.join(chosen)}")
        for name in left:
            print(f"INFO: {name}: left to the full run", file=sys.stderr)
        return 0
    if args.command == "check":
        return check(args.directory, legs(linux=not args.no_linux), args.attempt)
    text = json.dumps(times_of(args.reports), indent=0)
    TIMES.write_text(f"{text}\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
