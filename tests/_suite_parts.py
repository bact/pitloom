# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run one part of the suite, and record which tests it collected and ran.

CI splits the suite over several jobs for each system (``test.yml``)::

    pytest tests/ -m "not network" --shard 2/4 --shard-record shard.json.gz

Each job collects every test and keeps the files of its own part, by the
recorded times in ``scripts/ci/suite-times.json`` (:func:`part_of`).
``scripts/ci/suite_parts.py check`` then compares the records: every test
collected must have run in exactly one part.

See also: tests/conftest.py (imports the two hooks),
scripts/ci/suite_parts.py, tests/test_suite_parts.py.
"""

from __future__ import annotations

import collections
import functools
import gzip
import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

TIMES = Path(__file__).resolve().parents[1] / "scripts" / "ci" / "suite-times.json"


def pytest_addoption(parser: pytest.Parser) -> None:
    """The two options of a part of the suite."""
    group = parser.getgroup("shards", "parts of the suite (tests/_suite_parts.py)")
    group.addoption("--shard", metavar="N/COUNT", help="run part N of COUNT")
    group.addoption("--shard-record", metavar="FILE", help="write what ran to FILE")


def parse_shard(text: str) -> tuple[int, int]:
    """*text* (``2/4``) as the number of the part, from 1, and the count."""
    number, slash, count = text.partition("/")
    if slash and number.isdecimal() and count.isdecimal():
        if 1 <= int(number) <= int(count):
            return int(number), int(count)
    raise pytest.UsageError(f"--shard {text}: not N/COUNT, with N from 1 to COUNT")


@functools.cache
def recorded_times() -> Mapping[str, float]:
    """The seconds of each file that takes long, by its path from ``tests/``;
    ``""``: the mean seconds of a test in the other files."""
    times: dict[str, float] = json.loads(TIMES.read_bytes())
    return times


def part_of(
    tests: Mapping[str, int], count: int, times: Mapping[str, float]
) -> dict[str, int]:
    """The part, from 1 to *count*, of each file of *tests* (its number of
    tests). The file that takes longest goes first, each to the part with the
    least to do so far. A file with no time in *times* counts as its number of
    tests by the mean time. Files and parts that tie go by name and number, so
    every job finds the same answer."""
    mean = times.get("", 1.0)
    costs = {name: times.get(name, mean * number) for name, number in tests.items()}
    load = [0.0] * count
    parts = {}
    for name in sorted(costs, key=lambda name: (-costs[name], name)):
        least = load.index(min(load))
        load[least] += costs[name]
        parts[name] = least + 1
    return parts


def _file_of(nodeid: str) -> str:
    return nodeid.partition("::")[0].removeprefix("tests/")


class ShardPlugin:
    """Keeps the tests of one part, and writes the record of a run.

    In a run with workers each worker collects and hands the list to the
    controller, which sees every report and writes the record."""

    def __init__(self, config: pytest.Config) -> None:
        self.number, self.count = parse_shard(config.getoption("--shard") or "1/1")
        self.record: str | None = config.getoption("--shard-record")
        self.worker_output: dict[str, Any] | None = getattr(
            config, "workeroutput", None
        )
        self.collected: list[list[str]] = []
        self.ran: list[str] = []

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item]
    ) -> None:
        """Last, so after ``-m`` and ``-k`` have taken their tests out."""
        ids = [item.nodeid for item in items]
        self.collected.append(ids)
        if self.worker_output is not None:
            self.worker_output["shard_collected"] = ids
        tests = collections.Counter(map(_file_of, ids))
        parts = part_of(tests, self.count, recorded_times())
        kept: list[pytest.Item] = []
        left: list[pytest.Item] = []
        for item in items:
            own = parts[_file_of(item.nodeid)] == self.number
            (kept if own else left).append(item)
        items[:] = kept
        config.hook.pytest_deselected(items=left)

    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node: Any) -> None:
        """What a worker collected; a worker that died says nothing."""
        output = getattr(node, "workeroutput", None) or {}
        if "shard_collected" in output:
            self.collected.append(output["shard_collected"])

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """A test ran once its teardown is over, whatever its outcome."""
        if report.when == "teardown":
            self.ran.append(report.nodeid)

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, exitstatus: int) -> None:
        """Write the record, from the one process that has all reports."""
        if self.record is None or self.worker_output is not None:
            return
        first = sorted(self.collected[0]) if self.collected else []
        record = {
            "shard": self.number,
            "shards": self.count,
            "attempt": os.environ.get("GITHUB_RUN_ATTEMPT", ""),
            "commit": os.environ.get("SUITE_COMMIT", ""),
            "exit": int(exitstatus),
            "agreed": all(sorted(ids) == first for ids in self.collected),
            "collected": first,
            "ran": sorted(self.ran),
        }
        with gzip.open(self.record, "wt", encoding="utf-8") as file:
            json.dump(record, file)


def pytest_sessionstart(session: pytest.Session) -> None:
    """Add the plugin when either option is given."""
    config = session.config
    if config.getoption("--shard") or config.getoption("--shard-record"):
        config.pluginmanager.register(ShardPlugin(config), "pitloom-shards")
