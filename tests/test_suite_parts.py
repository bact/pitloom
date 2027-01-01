# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The suite in parts: which files a part gets, and what a run records.

See also: tests/_suite_parts.py, tests/scripts/ci/test_suite_parts_check.py.
"""

from __future__ import annotations

import collections
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

import pytest

from tests._suite_parts import ShardPlugin, parse_shard, part_of, recorded_times

_REPO = Path(__file__).resolve().parents[1]
_TIMEOUT = 300

pytestmark = pytest.mark.platform  # child processes, files


def test_the_longest_file_goes_first_to_the_part_with_least_to_do() -> None:
    times = {"a.py": 9, "b.py": 5, "c.py": 5, "": 1}
    tests = {"d.py": 3, "c.py": 1, "b.py": 1, "a.py": 1}
    assert part_of(tests, 2, times) == {"a.py": 1, "b.py": 2, "c.py": 2, "d.py": 1}


def test_the_parts_do_not_depend_on_the_order_of_the_files() -> None:
    tests = {f"{n}.py": n % 7 + 1 for n in range(200)}
    swapped = dict(reversed(tests.items()))
    assert list(tests) != list(swapped)
    assert part_of(tests, 5, {"3.py": 40}) == part_of(swapped, 5, {"3.py": 40})


@pytest.mark.parametrize("count", [1, 2, 7])
def test_every_file_has_one_part_of_those_asked_for(count: int) -> None:
    tests = {f"{n}.py": 1 for n in range(9)}
    parts = part_of(tests, count, {})
    assert parts.keys() == tests.keys()
    assert set(parts.values()) == set(range(1, count + 1))


def test_a_file_with_no_time_counts_by_its_tests() -> None:
    parts = part_of({"new.py": 100, "old.py": 1, "x.py": 1}, 2, {"old.py": 9, "": 1})
    assert parts == {"new.py": 1, "old.py": 2, "x.py": 2}


def test_most_recorded_files_still_exist() -> None:
    """A renamed file counts by its tests again, so a few may be gone."""
    names = [name for name in recorded_times() if name]
    gone = [name for name in names if not (_REPO / "tests" / name).is_file()]
    assert len(gone) * 5 < len(names), f"record the times anew: {gone}"


@pytest.mark.parametrize("text", ["0/2", "3/2", "2", "/", "a/2", "1/0", "1/-2", ""])
def test_a_wrong_part_is_refused(text: str) -> None:
    with pytest.raises(pytest.UsageError, match="not N/COUNT"):
        parse_shard(text)


_SAMPLE = """
import pytest

@pytest.mark.parametrize("n", range(3))
def test_passes(n):
    pass

def test_fails():
    raise AssertionError

def test_skips():
    pytest.skip("here")

@pytest.fixture
def broken():
    raise RuntimeError

def test_setup_fails(broken):
    pass

def test_left_out_by_k():
    pass
"""


def _run(folder: Path, shard: str, workers: str) -> dict[str, Any]:
    """The record of a child pytest over four files."""
    (folder / "conftest.py").write_text(
        "from tests._suite_parts import pytest_addoption, pytest_sessionstart\n",
        encoding="utf-8",
    )
    (folder / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    for name in "abcd":
        (folder / f"test_{name}.py").write_text(_SAMPLE, encoding="utf-8")
    paths = os.pathsep.join([str(_REPO), str(_REPO / "src")])
    record = folder / "record.json.gz"
    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-n", workers]
    options = ["-k", "not left_out", "--shard", shard, "--shard-record", str(record)]
    done = subprocess.run(
        [*command, *options],
        cwd=folder,
        env={
            **os.environ,
            "PYTHONPATH": paths,
            "GITHUB_RUN_ATTEMPT": "2",
            "SUITE_COMMIT": "c0",
        },
        capture_output=True,
        check=False,
        timeout=_TIMEOUT,
    )
    assert done.returncode == 1, done.stdout.decode("utf-8", "replace")
    with gzip.open(record, "rt", encoding="utf-8") as file:
        content: dict[str, Any] = json.load(file)
    return content


def test_a_file_that_imports_scripts_can_run_alone(tmp_path: Path) -> None:
    """As ``pytest FILE`` and the changed tests of a pull request do; from
    another directory, as ``python -m`` adds the current one to the path."""
    file = _REPO / "tests" / "scripts" / "ci" / "test_suite_gate_steps.py"
    config = ["-c", str(_REPO / "pyproject.toml"), "-p", "no:cacheprovider"]
    command = [sys.executable, "-m", "pytest", *config, "-n", "0", "--collect-only"]
    done = subprocess.run(
        [*command, "-q", str(file)],
        cwd=tmp_path,
        env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"},
        capture_output=True,
        check=False,
        timeout=_TIMEOUT,
    )
    assert done.returncode == 0, done.stdout.decode("utf-8", "replace")


@pytest.mark.parametrize("workers", ["0", "2"])
def test_the_parts_together_run_each_test_once(tmp_path: Path, workers: str) -> None:
    """Whatever its outcome; a test ``-k`` takes out is in no record."""
    records = [_run(tmp_path, f"{part}/3", workers) for part in (1, 2, 3)]
    collected = records[0]["collected"]
    assert len(collected) == 4 * 6
    assert not [name for name in collected if "left_out" in name]
    for part, record in enumerate(records, 1):
        assert (record["shard"], record["shards"]) == (part, 3)
        assert (record["attempt"], record["agreed"]) == ("2", True)
        assert (record["commit"], record["exit"]) == ("c0", 1)
        assert record["collected"] == collected
        assert 0 < len(record["ran"]) < len(collected)
    ran = collections.Counter(name for record in records for name in record["ran"])
    assert ran == collections.Counter(collected)


@pytest.mark.parametrize(
    ("second", "agreed"), [(["a", "b"], True), (["b", "a"], True), (["a", "c"], False)]
)
def test_the_record_says_whether_the_workers_agree(
    tmp_path: Path, second: list[str], agreed: bool
) -> None:
    """On the tests they collected, in whatever order."""
    record = tmp_path / "record.json.gz"
    options = {"--shard": "1/2", "--shard-record": str(record)}
    config = mock.create_autospec(pytest.Config, instance=True)
    config.getoption.side_effect = options.get
    config.workeroutput = None
    plugin = ShardPlugin(config)
    for tests in (["a", "b"], second):
        node = SimpleNamespace(workeroutput={"shard_collected": tests})
        plugin.pytest_testnodedown(node)
    plugin.pytest_sessionfinish(0)
    with gzip.open(record, "rt", encoding="utf-8") as file:
        assert json.load(file)["agreed"] is agreed
