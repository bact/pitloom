# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A function of Pitloom's called in a process of its own: what it logs, how
it ends, and that it never outlives its limit.

The functions called are this module's; a limit is short only where the test
waits for it.
"""

from __future__ import annotations

import io
import logging
import math
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom.core import _own_process_child, _stderr_relay, bounded_run, own_process
from pitloom.core.clone_mark import (
    in_remote_clone,
    reading_remote_clone,
    remote_clone_root,
    remote_clone_url,
)
from pitloom.core.discovery_limit import say_over_limit
from pitloom.core.internal_error import InternalError
from pitloom.core.own_process import (
    NotStartedError,
    ProcessEndedError,
    TooLongError,
    call_in_own_process,
)
from pitloom.logging_config import CODE_ATTR, log_once

pytestmark = pytest.mark.platform

_ROOT = str(Path(__file__).resolve().parents[2])


def _call(
    function: str, seconds: float = 60.0, *, as_is: bool = False, **argument: Any
) -> Any:
    return call_in_own_process(
        f"tests.core.test_own_process:{function}",
        argument,
        seconds,
        path=[_ROOT, *(entry for entry in sys.path if entry)],
        runs_project_code=as_is,
    )


_LINE = "DIR=%s: larger than the 9-second file-discovery cap; file list not read"


def told(argument: Mapping[str, Any]) -> list[Any]:
    log = logging.getLogger("pitloom.test")
    say_over_limit(log, Path(argument["x"]), 9.0)
    log.debug("not kept")
    log_once(log, logging.INFO, "key", "said once")
    logging.getLogger("other").warning("a library's")
    print("on stdout")
    clone = [in_remote_clone(), remote_clone_root(), remote_clone_url()]
    return [os.getpid(), *clone, os.getcwd()]


@pytest.mark.uncoded_output("said once")
def test_records_marks_and_what_is_said_once_cross_the_two(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    given = "https://example.org/r"
    with caplog.at_level(logging.INFO), reading_remote_clone(str(tmp_path), url=given):
        pid, in_clone, root, url, cwd = _call("told", x="é")
        _call("told", x="2")
    assert pid != os.getpid() and in_clone and cwd == os.getcwd() and url == given
    assert root is not None and os.path.samefile(root, tmp_path)
    said = [(r.name, r.levelno, r.getMessage()) for r in caplog.records]
    assert said == [
        ("pitloom.test", logging.WARNING, _LINE % "é"),
        ("pitloom.test", logging.INFO, "said once"),
        ("other", logging.WARNING, "a library's"),
        ("pitloom.test", logging.WARNING, _LINE % "2"),
        ("other", logging.WARNING, "a library's"),
    ]
    assert getattr(caplog.records[0], CODE_ATTR) == "over-cap"


def waits(argument: Mapping[str, Any]) -> None:
    Path(argument["mark"]).write_text(str(os.getpid()), encoding="utf-8")
    time.sleep(60)


def test_the_limit_ends_the_process_and_its_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made: list[str] = []
    real = tempfile.mkdtemp

    def mkdtemp(prefix: str) -> str:
        made.append(real(prefix=prefix, dir=tmp_path))
        return made[-1]

    monkeypatch.setattr(tempfile, "mkdtemp", mkdtemp)
    started = time.monotonic()
    with pytest.raises(TooLongError) as raised:
        _call("waits", 1.5, mark=str(tmp_path / "mark"))
    assert raised.value.stopped and time.monotonic() - started < 40
    assert len(made) == 1 and not os.path.lexists(made[0])


def leaves(argument: Mapping[str, Any]) -> None:
    os._exit(argument["status"])  # pylint: disable=protected-access


def fails(_argument: Mapping[str, Any]) -> None:
    raise InternalError("a rule of ours")


def test_an_end_without_an_answer_is_said_as_that() -> None:
    with pytest.raises(ProcessEndedError, match="ended with status 3"):
        _call("leaves", status=3)
    with pytest.raises(InternalError, match="a rule of ours"):
        _call("fails")


@pytest.mark.parametrize(
    ("name", "error"),
    [
        ("start", RuntimeError("can't start new thread")),
        ("start", ValueError("no")),
        ("start", TypeError("no")),
        ("capture_started", RuntimeError("can't start new thread")),
    ],
    ids=["thread", "value", "type", "reader-thread"],
)
def test_any_failure_to_start_is_said_as_that(
    monkeypatch: pytest.MonkeyPatch, name: str, error: Exception
) -> None:
    def refuses(*_args: object, **_options: object) -> None:
        raise error

    monkeypatch.setattr(bounded_run, name, refuses)
    with pytest.raises(NotStartedError, match=str(error)):
        _call("big")


def test_an_entry_of_the_path_that_is_no_string_is_left_out() -> None:
    entries: list[Any] = [Path(_ROOT), None, _ROOT, *filter(None, sys.path)]
    found = call_in_own_process(
        "tests.core.test_own_process:big", {}, math.inf, path=entries
    )
    assert found == big({})


def modes(_argument: Mapping[str, Any]) -> list[Any]:
    return [sys.flags.utf8_mode, sys.getfilesystemencoding(), tempfile.gettempdir()]


@pytest.mark.parametrize(
    "variables",
    [
        {"PYTHONUTF8": "0", "LC_ALL": "C"},
        {
            "PYTHONUTF8": "0",
            "PYTHONCOERCECLOCALE": "0",
            "LANG": "C",
            "LC_ALL": "",
            "LC_CTYPE": "",  # which this process, coerced itself, exported
        },
        {"PYTHONUTF8": "1"},
        {"PYTHONUTF8": "0"},
    ],
    ids=["C", "C-kept", "utf8", "off"],
)
def test_file_names_are_decoded_as_in_this_process(variables: dict[str, str]) -> None:
    script = (
        "from tests.core.test_own_process import _call, modes;"
        "here = modes({}); there = _call('modes');"
        "assert here[:2] == there[:2], (here, there)"
    )
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, sys.path))}
    done = subprocess.run(
        [sys.executable, "-c", script],
        env={**env, **variables},
        cwd=_ROOT,
        capture_output=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")


@pytest.mark.parametrize("own", [True, False])
def test_the_temporary_directory_is_its_own_unless_it_is_to_be_left(own: bool) -> None:
    found = call_in_own_process(
        "tests.core.test_own_process:modes",
        {},
        60.0,
        path=[_ROOT, *filter(None, sys.path)],
        own_temp=own,
    )[2]
    assert os.path.exists(found) is not own


def big(_argument: Mapping[str, Any]) -> str:
    return "x" * 10_000


def test_an_answer_that_is_too_large_is_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(own_process, "_MAX_ANSWER_BYTES", 1000)
    with pytest.raises(ProcessEndedError, match="too large"):
        _call("big")
    # It may have ended by itself, all written, before it was stopped.
    done = bounded_run.Captured(0, None, b"", 0)
    monkeypatch.setattr(own_process, "_run", lambda *_args: done)
    with pytest.raises(ProcessEndedError, match="too large"):
        _call("big")


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("executable", ""),
        ("executable", os.path.join(_ROOT, "no-such-python")),
        ("frozen", True),
    ],
    ids=["none", "gone", "frozen"],
)
def test_without_an_interpreter_nothing_starts(
    monkeypatch: pytest.MonkeyPatch, name: str, value: object
) -> None:
    monkeypatch.setattr(sys, name, value, raising=False)
    with pytest.raises(NotStartedError):
        _call("big")


def test_a_program_that_is_not_pitloom_is_not_started(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(own_process, "_BOOT", "print('something else')")
    with pytest.raises(NotStartedError, match="status 0"):
        _call("big")


def writes(_argument: Mapping[str, Any]) -> None:
    sys.stderr.write("from the project\n")


def test_a_projects_own_output_is_written_as_it_is(
    capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    _call("writes", as_is=True)
    assert "from the project\n" in capsys.readouterr().err
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        _call("writes")
    assert capsys.readouterr().err.count("from the project") <= 1
    assert "own process: from the project" in caplog.text


def writes_much(argument: Mapping[str, Any]) -> None:
    for number in range(6000):
        print(f"line {number:05d} \u00e9", file=sys.stderr)
    sys.stderr.write("50%\r100%\n")
    Path(argument["mark"]).touch()
    if argument["then"] == "waits":
        time.sleep(120)


@pytest.mark.parametrize("then", ["ends", "waits"])
def test_all_of_a_projects_output_is_written(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, then: str
) -> None:
    """More than is kept for a log, from its first line, killed or not."""
    mark = tmp_path / "mark"
    if then == "ends":
        _call("writes_much", as_is=True, mark=str(mark), then=then)
    else:
        with pytest.raises(TooLongError):
            _call("writes_much", 5.0, as_is=True, mark=str(mark), then=then)
        if not mark.exists():
            pytest.skip("the machine was too slow for the limit")
    err = capsys.readouterr().err
    assert len(err) > own_process._STDERR_BYTES  # pylint: disable=protected-access
    numbers = [line.split()[1] for line in err.split("\n") if line.startswith("line")]
    assert numbers == [f"{number:05d}" for number in range(6000)]
    assert "50%\r100%\n" in err


def test_the_last_of_a_librarys_output_is_kept(
    caplog: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    """Where a fault says what it was."""
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        _call("writes_much", mark=str(tmp_path / "mark"), then="ends")
    assert "line 05999" in caplog.text and "line 00000" not in caplog.text


class _Closed(io.StringIO):
    def write(self, _text: str, /) -> int:
        raise BrokenPipeError


@pytest.mark.parametrize("to", [None, _Closed()], ids=["none", "refused"])
def test_an_output_that_nobody_takes_is_read_to_its_end(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, to: io.StringIO | None
) -> None:
    mark = tmp_path / "mark"
    monkeypatch.setattr(sys, "stderr", to)
    _call("writes_much", as_is=True, mark=str(mark), then="ends")
    assert mark.exists()


@pytest.mark.parametrize("linesep", ["\n", "\r\n"], ids=["posix", "windows"])
def test_a_line_end_is_written_once_and_no_byte_is_lost(
    monkeypatch: pytest.MonkeyPatch, linesep: str
) -> None:
    """A block may end within a character or a line end."""
    monkeypatch.setattr(_stderr_relay, "_LINE_END", linesep)
    monkeypatch.setattr(_stderr_relay, "getpreferredencoding", _utf8)
    blocks = [b"a \xc3", b"\xa9\r", b"\nb \xff\rc\n"]
    monkeypatch.setattr(_stderr_relay, "blocks", lambda _stream: iter(blocks))
    to = io.StringIO(newline="")
    _stderr_relay.pass_on(io.BytesIO(), to)
    end = "\n" if linesep == "\r\n" else "\r\n"
    assert to.getvalue() == f"a \u00e9{end}b \\xff\rc\n"


def _utf8(_do_setlocale: bool = True) -> str:
    return "utf-8"


@pytest.mark.parametrize(
    ("system", "locale_name", "stated", "given"),
    [
        ("posix", "C", "", "C"),
        ("posix", "C", "xx_XX.UTF-8", "xx_XX.UTF-8"),  # one not installed
        ("posix", "C.UTF-8", "", ""),
        ("nt", "C", "", ""),
    ],
    ids=["C", "stated", "other", "windows"],
)
def test_only_a_c_locale_that_names_files_is_passed_on(
    monkeypatch: pytest.MonkeyPatch,
    system: str,
    locale_name: str,
    stated: str,
    given: str,
) -> None:
    """On Windows it would only reach the programs the project's code starts."""
    monkeypatch.setenv("LC_ALL", stated)
    here = SimpleNamespace(name=system, environ=os.environ)
    kept = SimpleNamespace(LC_CTYPE=0, setlocale=lambda _category: locale_name)
    monkeypatch.setattr(own_process, "os", here)
    monkeypatch.setattr(own_process, "locale", kept)
    with own_process._environment(False) as env:  # pylint: disable=protected-access
        assert env.get("LC_ALL") == given


def test_a_process_whose_caller_is_gone_ends_itself(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Its caller asks for less than it waits, as one that was killed does."""
    assert _own_process_child.GRACE_SECONDS > 0
    boot = own_process._BOOT  # pylint: disable=protected-access
    grace = "import pitloom.core._own_process_child as c;c.GRACE_SECONDS=1.0;"
    monkeypatch.setattr(own_process, "_BOOT", boot.replace("from ", grace + "from "))
    monkeypatch.setattr(
        bounded_run,
        "capture_started",
        _patient(bounded_run.capture_started),
    )
    started = time.monotonic()
    with pytest.raises(ProcessEndedError, match="ended with status 1"):
        _call("waits", 0.5, mark=str(tmp_path / "mark"))
    assert time.monotonic() - started < 40


def _patient(real: Any) -> Any:
    return lambda proc, _seconds, **options: real(proc, 50.0, **options)
