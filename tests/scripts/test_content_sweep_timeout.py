# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The content-facts sweep (``scripts/content_sweep``): a run that times
out is killed (with its group), reported as an unexpected status, and the
other runs go on.

See also: ``test_content_sweep_platform.py`` (the other run statuses).
"""

import os
import sys
import time
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform

REPO = Path(__file__).resolve().parents[2]
PHI = "model-safetensors-phi-tiny-random.safetensors/both-minimal"

# --- timeouts ----------------------------------------------------------------

_GRANDCHILD = (
    "import subprocess, sys, time\n"
    "kid = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
    "print('partial', kid.pid, flush=True)\n"
    "time.sleep(60)\n"
)
BOUND = 0.5


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


@pytest.mark.skipif(os.name != "posix", reason="process groups are POSIX")
def test_a_timed_out_child_is_killed_with_its_group_and_what_it_wrote_is_kept(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    run = content_sweep["_cs_run"]
    started = time.monotonic()
    code, out, _err, timed_out = run.execute(
        [sys.executable, "-c", _GRANDCHILD], dict(os.environ), tmp_path, BOUND
    )
    assert time.monotonic() - started < 30
    assert (code, timed_out) == (run.TIMEOUT_EXIT, True)
    assert out.startswith(b"partial ")
    grandchild = int(out.split()[1])
    deadline = time.monotonic() + 10
    while _alive(grandchild) and time.monotonic() < deadline:
        time.sleep(0.05)  # reaped by init after the kill
    assert not _alive(grandchild)


def test_a_child_that_ends_in_time_is_no_timeout(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    run = content_sweep["_cs_run"]
    command = [
        sys.executable,
        "-c",
        "import sys; print('o'); print('e', file=sys.stderr)",
    ]
    done = run.execute(command, dict(os.environ), tmp_path, 60)
    assert done[0] == 0 and done[3] is False
    assert done[1].strip() == b"o" and done[2].strip() == b"e"


def test_without_a_group_kill_the_child_alone_is_killed(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def no_group(_pid: int, _signal: int) -> None:
        raise ProcessLookupError

    monkeypatch.setattr(os, "killpg", no_group, raising=False)
    run = content_sweep["_cs_run"]
    command = [
        sys.executable,
        "-c",
        "import time; print('x', flush=True); time.sleep(60)",
    ]
    code, out, _err, timed_out = run.execute(command, dict(os.environ), tmp_path, BOUND)
    assert (code, timed_out, out.strip()) == (run.TIMEOUT_EXIT, True, b"x")


def test_a_child_whose_output_stays_held_is_killed_after_the_drain(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    run = content_sweep["_cs_run"]
    monkeypatch.setattr(run, "_kill", lambda _proc: None)  # nothing ends it
    command = [
        sys.executable,
        "-c",
        "import time; print('y', flush=True); time.sleep(60)",
    ]
    done = run.execute(command, dict(os.environ), tmp_path, BOUND, 0.2)
    assert done[0] == run.TIMEOUT_EXIT and done[3] is True
    assert done[1].strip() in (b"", b"y")


def test_a_timeout_is_an_unexpected_status_and_the_other_runs_go_on(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    run, main = content_sweep["_cs_run"], content_sweep["main"]
    quick = (
        "import json\n"
        "graph = [{'type': 'CreationInfo', 'created': '2026-01-01T00:00:00Z'}]\n"
        "open('sbom.json', 'w').write(json.dumps({'@graph': graph}))\n"
    )
    slow = "import time\nprint('begun', flush=True)\ntime.sleep(60)\n"

    def argv(case: Any, _config: str, _work: Path, _root: Path) -> list[str]:
        return [sys.executable, "-c", slow if "phi" in case.id else quick]

    monkeypatch.setattr(run, "_argv", argv)
    monkeypatch.setattr(main, "preflight", lambda tree, _where: str(tree.root))
    flags = [
        "--only",
        PHI,
        "--only",
        "merge-fragments/default",
        "--timeout",
        str(BOUND),
    ]
    flags += ["--expect-kinds", "", "--expect-writers", ""]
    out = tmp_path / "o"
    base = ["--base", str(REPO), "--head", str(REPO), "--same-tree", "--out", str(out)]
    assert main.main([*base, *flags]) == 2
    error = capsys.readouterr().err
    for side in ("base", "head"):
        line = (
            f"ERROR: run={PHI} side={side} exit=124 sbom=no expected_exit=0 TIMED_OUT"
        )
        assert line in error
    assert "merge-fragments/default side" not in error
    summary = (out / "summary.md").read_text("utf-8")
    assert f"| `{PHI}` | base | timeout | no | 0 | NO |" in summary
    assert "Result: run failed" in summary
    saved = out / "base" / PHI.split("/", maxsplit=1)[0] / "both-minimal"
    assert (saved / "stdout.txt").read_bytes().strip() == b"begun"
    assert (saved / "exit.txt").read_bytes() == b"124"
    assert (out / "base" / "merge-fragments" / "default" / "sbom.json").is_file()


def test_the_timeout_option_defaults_to_the_run_limit(
    content_sweep: dict[str, ModuleType],
) -> None:
    parser = content_sweep["main"]._parser  # pylint: disable=protected-access
    parsed = parser().parse_args(["--base", "a", "--out", "o"])
    assert parsed.timeout == content_sweep["_cs_run"].TIMEOUT == 900.0
