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


def _write(folder: Path, part: int, newest: int = 1, **changes: Any) -> Path:
    record = {
        "shard": part,
        "shards": 2,
        "attempt": str(newest),
        "commit": "c0",
        "exit": 0,
        "agreed": True,
        "collected": _TESTS,
        "ran": _TESTS[:2] if part == 1 else _TESTS[2:],
        **changes,
    }
    path = folder / f"shard-linux-py3.14-{part}-a{newest}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as file:
        json.dump(record, file)
    return path


def test_parts_that_make_the_suite_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(tmp_path, 1)
    _write(tmp_path, 2)
    assert mod.check(tmp_path, [LEG], "c0") == 0
    done = capsys.readouterr()
    assert (
        done.out
        == "linux-py3.14: 4 tests, each run once in 2 parts (attempt 1: 1, 2)\n"
    )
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
        ({"commit": "c1"}, "ran on commit c1, not c0"),
        ({"commit": ""}, "ran on commit ?, not c0"),
        ({"exit": 1}, "attempt 1: pytest ended with 1"),
        ({"exit": 3}, "attempt 1: pytest ended with 3"),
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
    assert mod.check(tmp_path, [LEG], "c0") == 1
    err = capsys.readouterr().err
    assert said in err
    assert err.startswith("ERROR: linux-py3.14")


def test_parts_of_several_attempts_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The last one of each part counts, in number (10 after 9), and what the
    earlier ones were is no matter."""
    _write(tmp_path, 1)
    _write(tmp_path, 2, exit=1, ran=_TESTS[2:3])
    _write(tmp_path, 2, 9, exit=1)
    _write(tmp_path, 2, 10)
    assert mod.check(tmp_path, [LEG], "c0") == 0
    done = capsys.readouterr()
    assert done.out.endswith("in 2 parts (attempt 1: 1; attempt 10: 2)\n")
    assert done.err == ""


@pytest.mark.parametrize(
    ("changes", "said"),
    [
        ({"exit": 1}, "part 2, attempt 2: pytest ended with 1"),
        ({"commit": "c1"}, "part 2, attempt 2: ran on commit c1, not c0"),
        ({"attempt": "1"}, "part 2, attempt 2: the record is of attempt 1"),
        ({"ran": _TESTS[:2]}, "2 test(s) run more than once"),
        (None, "part 2, attempt 2: no readable record"),
    ],
    ids=["failed", "commit", "misnamed", "wrong-tests", "unreadable"],
)
def test_an_earlier_pass_does_not_hide_the_last_attempt(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    changes: dict[str, Any] | None,
    said: str,
) -> None:
    _write(tmp_path, 1)
    _write(tmp_path, 2)
    assert mod.check(tmp_path, [LEG], "c0") == 0
    path = _write(tmp_path, 2, 2, **(changes or {}))
    if changes is None:
        path.write_bytes(b"")
    assert mod.check(tmp_path, [LEG], "c0") == 1
    assert said in capsys.readouterr().err


def test_the_earlier_part_of_another_commit_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(tmp_path, 1, commit="c1")
    _write(tmp_path, 2, 2)
    assert mod.check(tmp_path, [LEG], "c0") == 1
    assert "part 1, attempt 1: ran on commit c1" in capsys.readouterr().err


def test_the_coverage_of_the_last_attempt_is_combined(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(mod, "LEGS", [LEG._replace(coverage=True), LEG])
    for name in ("1-a1", "2-a9", "2-a10"):
        (tmp_path / f"coverage-part-{name}").mkdir()
        (tmp_path / f"coverage-part-{name}" / ".coverage").touch()
    assert mod.main(["coverage", str(tmp_path)]) == 0
    printed = [Path(line).parent.name for line in capsys.readouterr().out.splitlines()]
    assert printed == ["coverage-part-1-a1", "coverage-part-2-a10"]
    (tmp_path / "coverage-part-1-a1" / ".coverage").unlink()
    with pytest.raises(SystemExit, match=r"coverage of parts \[2\] of \[1, 2\]"):
        mod.main(["coverage", str(tmp_path)])


def test_an_empty_suite_is_no_pass(tmp_path: Path) -> None:
    for shard in (1, 2):
        _write(tmp_path, shard, collected=[], ran=[])
    assert mod.check(tmp_path, [LEG], "c0") == 1
    assert mod.check(tmp_path, [], "c0") == 1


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
    assert mod.check(tmp_path, [LEG], "c0") == 1
    where = "part 2" if content is None else "part 2, attempt 1"
    assert f"{where}: no readable record" in capsys.readouterr().err


def test_a_test_name_starts_no_line_of_the_log(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A line starting with ``::`` is a command to the runner."""
    _write(tmp_path, 1)
    names = [f"t/c.py::x[\n::error::{n}]" for n in range(12)]
    _write(tmp_path, 2, ran=[*_TESTS[2:], *names])
    assert mod.check(tmp_path, [LEG], "c0") == 1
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
    ``always()`` would leave a failed check for a run that a newer one cancels.
    ``changed`` is an early sign, not waited for: ``test`` runs the same files."""
    jobs = _jobs()
    jobs.pop("changed")
    last = jobs["complete"]
    assert sorted(last["needs"]) == sorted(set(jobs) - {"complete"})
    assert last["if"].startswith("${{ !cancelled() && (")
    first, *later = last["steps"]
    assert "if" not in first
    assert {step["if"] for step in later} == {"${{ !cancelled() }}"}
    results = last["steps"][0]["env"]["RESULTS"]
    for name in set(jobs) - {"complete", "decide", "labels"}:
        assert f"{name}=" in results and f"needs.{name}.result" in results


def test_a_skipped_last_job_has_another_name() -> None:
    """GitHub counts a skipped check as passed. The name is the full one in the
    very case the job runs in."""
    last = _jobs()["complete"]
    ran = last["if"].removeprefix("${{ !cancelled() && ").removesuffix(" }}")
    assert last["name"] == (
        "${{ " + ran + " && 'All tests ran and passed' || 'Not run for this label' }}"
    )


def test_the_workflow_and_the_check_name_the_record_alike(tmp_path: Path) -> None:
    """The file of a part, and an artefact of its own for each attempt."""
    steps = _jobs()["test"]["steps"]
    step = next(s for s in steps if s.get("name") == "Run tests")
    name = step["env"]["RECORD"]
    leg = mod.LEGS[0]
    for key, value in (
        ("matrix.os", leg.system),
        ("matrix.python-version", leg.python),
        ("matrix.shard", "1"),
        ("github.run_attempt", "3"),
    ):
        name = name.replace("${{ " + key + " }}", value)
    (tmp_path / name).touch()
    # pylint: disable-next=protected-access
    assert mod._newest(tmp_path, leg, 1) == (3, tmp_path / name)
    uploads = [s["with"] for s in steps if "upload-artifact" in s.get("uses", "")]
    assert len(uploads) == 3
    for upload in uploads:
        assert upload["name"].endswith("}}-a${{ github.run_attempt }}")
        assert "overwrite" not in upload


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


def test_times_of_several_runs_are_the_median(tmp_path: Path) -> None:
    """The parts of three runs: of each file the middle run counts, also where
    the slow machine had another part. Two tests share the time of a file."""
    reports = []
    for run, (long, short) in enumerate([(40, 1), (20, 4), (10, 2)]):
        for name, seconds in (("test_changelog", long), ("test_suite_parts", short)):
            case = f'<testcase classname="tests.{name}" name="x" time="{seconds / 2}"/>'
            reports.append(tmp_path / f"{run}-{name}.xml")
            reports[-1].write_text(f"<testsuites>{case * 2}</testsuites>", "utf-8")
    assert mod.times_of(reports) == {"": 1.0, "test_changelog.py": 20}
