# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The check that the parts of the suite are the whole suite, each test once,
and the jobs of ``test.yml`` that rely on it.

See also: scripts/ci/suite_parts.py, tests/test_suite_parts.py.
"""

from __future__ import annotations

import gzip
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

_REPO = Path(__file__).resolve().parents[3]

pytestmark = pytest.mark.platform  # runs git, reads and writes files
_TESTS = ["t/a.py::one", "t/a.py::two", "t/b.py::one", "t/b.py::two"]


def _load() -> ModuleType:
    path = _REPO / "scripts" / "ci" / "suite_parts.py"
    spec = importlib.util.spec_from_file_location("suite_parts_script", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


mod = _load()
LEG = mod.Leg("linux", "3.14", 2)


def _write(folder: Path, part: int, **changes: Any) -> Path:
    record = {
        "shard": part,
        "shards": 2,
        "attempt": "1",
        "agreed": True,
        "collected": _TESTS,
        "ran": _TESTS[:2] if part == 1 else _TESTS[2:],
        **changes,
    }
    path = folder / f"shard-linux-py3.14-{part}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as file:
        json.dump(record, file)
    return path


def test_parts_that_make_the_suite_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(tmp_path, 1)
    _write(tmp_path, 2)
    assert mod.check(tmp_path, [LEG], "1") == 0
    done = capsys.readouterr()
    assert done.out == "linux-py3.14: 4 tests, each run once in 2 parts\n"
    assert done.err == ""


@pytest.mark.parametrize(
    ("changes", "said"),
    [
        ({"ran": _TESTS[2:3]}, "1 test(s) not run"),
        ({"ran": []}, "2 test(s) not run"),
        ({"ran": _TESTS[1:]}, "1 test(s) run more than once"),
        ({"ran": [*_TESTS[2:], _TESTS[3]]}, "1 test(s) run more than once"),
        ({"ran": [*_TESTS[2:], "t/c.py::x"]}, "1 test(s) run, not collected"),
        ({"collected": _TESTS[:3]}, "collected other tests than part 1"),
        ({"collected": [*_TESTS, "t/c.py::x"]}, "collected other tests than part 1"),
        ({"collected": [], "ran": []}, "no test collected"),
        ({"agreed": False}, "its workers collected different tests"),
        ({"attempt": "2"}, "from attempt 2, not 1; re-run all jobs"),
        ({"attempt": ""}, "from attempt ?, not 1"),
        ({"shards": 3}, "the record is of part 2/3"),
        ({"shard": 1}, "the record is of part 1/2"),
    ],
    ids=lambda value: value.split(",")[0][:30] if isinstance(value, str) else "",
)
def test_a_part_that_is_not_right_fails(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    changes: dict[str, Any],
    said: str,
) -> None:
    _write(tmp_path, 1)
    _write(tmp_path, 2, **changes)
    assert mod.check(tmp_path, [LEG], "1") == 1
    err = capsys.readouterr().err
    assert said in err
    assert err.startswith("ERROR: linux-py3.14")


def test_an_empty_suite_is_no_pass(tmp_path: Path) -> None:
    for shard in (1, 2):
        _write(tmp_path, shard, collected=[], ran=[])
    assert mod.check(tmp_path, [LEG], "1") == 1
    assert mod.check(tmp_path, [], "1") == 1


@pytest.mark.parametrize("content", [None, b"", b"no gzip", "cut", "list"])
def test_a_record_missing_or_broken_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: bytes | str | None
) -> None:
    _write(tmp_path, 1)
    path = _write(tmp_path, 2)
    whole = path.read_bytes()
    if content is None:
        path.unlink()
    elif content == "cut":
        path.write_bytes(whole[:-12])
    elif content == "list":
        path.write_bytes(gzip.compress(b"[]"))
    else:
        assert isinstance(content, bytes)
        path.write_bytes(content)
    assert mod.check(tmp_path, [LEG], "1") == 1
    assert "part 2: no readable record" in capsys.readouterr().err


def test_a_test_name_starts_no_line_of_the_log(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A line starting with ``::`` is a command to the runner."""
    _write(tmp_path, 1)
    names = [f"t/c.py::x[\n::error::{n}]" for n in range(12)]
    _write(tmp_path, 2, ran=[*_TESTS[2:], *names])
    assert mod.check(tmp_path, [LEG], "1") == 1
    lines = capsys.readouterr().err.splitlines()
    assert not [line for line in lines if line.startswith("::")]
    assert lines[-1] == "  and 2 more"


def _jobs() -> dict[str, Any]:
    path = _REPO / ".github" / "workflows" / "test.yml"
    jobs = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]
    assert isinstance(jobs, dict)
    return jobs


def test_the_matrix_has_each_part_of_each_system(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert mod.main(["matrix"]) == 0
    printed = dict(line.split("=", 1) for line in capsys.readouterr().out.splitlines())
    every = json.loads(printed["all"])["include"]
    assert len(every) == sum(leg.shards for leg in mod.LEGS)
    names = [(job["os"], job["python-version"], job["shard"]) for job in every]
    assert len(set(names)) == len(names)
    some = json.loads(printed["no-linux"])["include"]
    assert some == [job for job in every if not job["os"].startswith("ubuntu")]
    assert {job["os"] for job in some} == {"windows-latest", "macos-latest"}
    covered = {(job["os"], job["python-version"]) for job in every if job["coverage"]}
    assert covered == {("ubuntu-latest", "3.14")}
    systems = json.loads(printed["systems"])["include"]
    assert systems == [{**job, "shards": 1} for job in every if job["shard"] == 1]


def test_few_enough_macos_jobs_at_once() -> None:
    """GitHub runs five of an account: the parts, ``changed`` and build.yml."""
    assert sum(leg.shards for leg in mod.LEGS if "macos" in leg.system) + 2 <= 5


def test_the_last_job_waits_for_all_others_and_reads_each_result() -> None:
    """``decide`` and ``labels`` may fail or be skipped: the tests then run.
    ``changed`` is an early sign, no gate: ``test`` runs the same files."""
    jobs = _jobs()
    jobs.pop("changed")
    last = jobs["complete"]
    assert sorted(last["needs"]) == sorted(set(jobs) - {"complete"})
    assert "always()" in last["if"]
    results = last["steps"][0]["env"]["RESULTS"]
    for name in set(jobs) - {"complete", "decide", "labels"}:
        assert f"{name}=" in results and f"needs.{name}.result" in results


def test_the_workflow_and_the_check_name_the_record_alike() -> None:
    step = next(s for s in _jobs()["test"]["steps"] if s.get("name") == "Run tests")
    name = step["env"]["RECORD"]
    leg = mod.LEGS[0]
    for key, value in (
        ("os", leg.system),
        ("python-version", leg.python),
        ("shard", "1"),
    ):
        name = name.replace("${{ matrix." + key + " }}", value)
    assert name == f"shard-{leg.name}-1.json.gz"


@pytest.fixture(name="times")
def _times(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "times.json"
    path.write_text('{"": 0.1, "test_dear.py": 590, "a/test_b.py": 20}')
    monkeypatch.setattr(mod, "TIMES", path)


@pytest.mark.usefixtures("times")
@pytest.mark.parametrize(
    ("names", "chosen", "left"),
    [
        (["tests/test_dear.py", "tests/new/test_c.py"], [1, 0], []),
        (["tests/a/test_b.py", "tests/test_dear.py"], [0], [1]),
        (["src/pitloom/x.py", "tests/_shared.py", "tests/conftest.py", ""], [], []),
        (["tests/test_a b.py", "tests/test_$(x).py", "tests/test_a\n.py"], [], []),
        (
            ["x/tests/test_a.py", "tests/../test_a.py.txt", "tests/test_\u00e9.py"],
            [],
            [],
        ),
    ],
    ids=["fits", "over-the-cap", "no-test-file", "unsafe", "elsewhere"],
)
def test_the_changed_test_files_that_run_first(
    names: list[str], chosen: list[int], left: list[int]
) -> None:
    assert mod.first_to_run(names) == (
        [names[n] for n in chosen],
        [names[n] for n in left],
    )


@pytest.mark.usefixtures("times")
def test_the_changed_files_are_those_of_the_merge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Against the base, a deleted file left out."""
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)

    def git(*args: str) -> None:
        names = ("-c", "user.name=t", "-c", "user.email=t@example.org")
        command = ["git", *names, "-c", "commit.gpgsign=false", *args]
        subprocess.run(command, cwd=repo, check=True, capture_output=True)

    def commit(**files: str | None) -> None:
        for name, text in files.items():
            path = repo / "tests" / f"{name}.py"
            if text is None:
                path.unlink()
            else:
                path.write_text(text)
        git("add", "-A")
        git("commit", "-qm", "x")

    git("init", "-q", "-b", "main")
    commit(test_old="1", test_gone="1", test_kept="1")
    git("switch", "-qc", "topic")
    commit(test_old="2", test_gone=None, test_new="1")
    git("switch", "-q", "main")
    commit(test_of_main="1")
    git("merge", "-q", "--no-ff", "-m", "m", "topic")
    monkeypatch.setattr(mod, "ROOT", repo)
    assert mod.main(["changed"]) == 0
    assert capsys.readouterr().out == "changed=tests/test_new.py tests/test_old.py\n"


def test_times_are_added_up_by_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cases = "".join(
        f'<testcase classname="{name}" name="x" time="{time}"/>'
        for name, time in (
            ("tests.test_changelog", 4),
            ("tests.test_changelog.TestA", 3),
            ("tests.scripts.ci.test_suite_parts_check", 1),
            ("tests.scripts.ci.test_suite_parts_check", 2),
            ("tests.gone", 50),
        )
    )
    report = tmp_path / "junit.xml"
    report.write_text(f"<testsuites>{cases}</testsuites>", encoding="utf-8")
    monkeypatch.setattr(mod, "TIMES", tmp_path / "times.json")
    assert mod.main(["times", str(report)]) == 0
    written = json.loads((tmp_path / "times.json").read_bytes())
    assert written == {"": 1.5, "test_changelog.py": 7}
