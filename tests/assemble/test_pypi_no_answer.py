# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A PyPI that gives no answer: it is asked no more, said once, on every
surface, and the SBOM is the one failed lookups give.

See also: tests/core/test_bounded_calls.py (the bounds themselves).
"""

from __future__ import annotations

import http.server
import json
import logging
import socket
import threading
import time
from collections.abc import Iterator
from contextvars import ContextVar
from pathlib import Path
from typing import cast

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3 import deps_pypi
from pitloom.core.bounded_calls import CallLimits, NoAnswerError
from pitloom.extract import _extract_utils
from pitloom.extract._extract_utils import fetch_json
from pitloom.extract.dataset import croissant
from pitloom.messages import CodedValueError, code_of
from pitloom.messages.network import DOWNLOAD_TIMEOUT, PYPI_NO_ANSWER
from tests._author_routes import CREATED, isolate
from tests._git_say_repos import printed
from tests._loopback_server import ThreadingLoopbackHTTPServer
from tests.assemble.conftest import _make_dummy_wheel
from tests.assemble.embed_surfaces_shared import RUNNERS, run_cli

_real_fetch = deps_pypi._fetch_pypi_release_info  # pylint: disable=protected-access
_RECORD = {"info": {"name": "demo"}}


class _Pypi(ThreadingLoopbackHTTPServer):
    """A PyPI whose answer about a package is the first letter of its name:
    ``o`` its record, ``e`` HTTP 500, ``n`` HTTP 404, ``b`` no JSON, ``d`` a
    connection dropped, a byte each 50 ms without end of ``s`` the body, ``h`` a
    header, ``c`` the size of a chunk, ``i`` one cut short of its size."""

    #: What comes before the bytes without end.
    before = {
        "h": b"HTTP/1.1 200 OK\r\nX-Slow: ",
        "i": b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n9\r\n{",
        "c": b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n1;",
    }

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.asked: list[str] = []
        self.stopping = threading.Event()


class _Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        """Say nothing."""

    def do_GET(self) -> None:  # pylint: disable=invalid-name
        """Answer as the name asked for says."""
        name = self.path.strip("/")
        server = cast(_Pypi, self.server)
        server.asked.append(name)
        self.close_connection = True
        if name[0] == "d":
            return
        if name[0] in _Pypi.before:
            self.wfile.write(_Pypi.before[name[0]])
        else:
            self.send_response({"e": 500, "n": 404}.get(name[0], 200))
            self.end_headers()
        while name[0] in "shc" and not server.stopping.wait(0.05):
            self.wfile.write(b" ")
            self.wfile.flush()
        if name[0] == "i":
            return
        self.wfile.write(b"{" if name[0] == "b" else json.dumps(_RECORD).encode())

    def handle(self) -> None:
        """Serve; the client may have left."""
        try:
            super().handle()
        except OSError:
            pass


def _ask_at(monkeypatch: pytest.MonkeyPatch, base: str) -> None:
    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", _real_fetch)
    monkeypatch.setattr(deps_pypi, "pypi_json_url", lambda name, _v: f"{base}/{name}")


@pytest.fixture(name="pypi")
def _pypi(monkeypatch: pytest.MonkeyPatch) -> Iterator[_Pypi]:
    with _Pypi() as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        _ask_at(monkeypatch, f"http://127.0.0.1:{server.server_port}")
        yield server
        server.stopping.set()
        server.shutdown()
        thread.join()


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return printed(caplog, PYPI_NO_ANSWER.code)


def _line(limit: int, number: int) -> str:
    return (
        f"WARNING: URL=https://pypi.org/pypi/: no answer to {limit} requests; "
        f"stopped asking, {number} dependencies without PyPI metadata; use "
        "--offline, or run again later [download-network-failed/pypi-metadata]"
    )


@pytest.mark.loopback
@pytest.mark.parametrize(
    ("script", "asked", "lost", "limit"),
    [
        ("d" * 12, 8, 12, 8),
        ("i" * 9, 8, 9, 8),
        ("eeeenbbbeenn", 12, 0, 0),
        ("ddddd" + "o" * 5 + "dd", 12, 0, 0),
        ("dddddddoddddddd", 15, 0, 0),
        ("oooo" + "d" * 12, 12, 12, 8),
        ("ddddddde" + "d" * 9, 16, 16, 8),
        ("dddddddo" * 6, 45, 43, 40),
    ],
    ids=[
        "dead",
        "cut-short",
        "statuses",
        "recovers",
        "seven",
        "dies",
        "status-between",
        "now-and-then",
    ],
)
def test_requests_without_an_answer_stop_it_8_in_a_row_or_40_in_all(
    pypi: _Pypi,
    caplog: pytest.LogCaptureFixture,
    script: str,
    asked: int,
    lost: int,
    limit: int,
) -> None:
    """Asked one at a time, in the order of *script*: each package's version
    keeps its place, and its name says how the server answers."""
    pairs = [(kind, f"{place:02}") for place, kind in enumerate(script)]
    names = [f"{kind}{version}" for kind, version in pairs]
    order = {name: f"{place:02}-{name}" for place, name in enumerate(names)}
    # The lookups are made in the order of the names.
    with pytest.MonkeyPatch.context() as patch, caplog.at_level(logging.WARNING):
        base = f"http://127.0.0.1:{pypi.server_port}"
        patch.setattr(
            deps_pypi, "pypi_json_url", lambda name, _v: f"{base}/{name.split('-')[1]}"
        )
        # pylint: disable-next=protected-access
        found = deps_pypi._prefetch_pypi_release_infos(
            [(key, "1") for key in order.values()],
            limits=deps_pypi.PYPI_LIMITS._replace(at_once=1, seconds=60.0),
        )
    assert pypi.asked == names[:asked]
    assert _warnings(caplog) == ([_line(limit, lost)] if limit else [])
    assert len(found) == len(script)
    answered = {key for key, info in found.items() if info == _RECORD}
    assert answered == {(order[n], "1") for n in names[:asked] if n[0] == "o"}


@pytest.mark.loopback
@pytest.mark.parametrize("kind", ["accepts", "slow", "refuses"])
def test_a_host_that_never_answers_costs_two_rounds_at_most(
    pypi: _Pypi,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    kind: str,
) -> None:
    """Never a byte, a byte at a time without end, or a closed port."""
    limits = CallLimits(4, 0.2, 4, 40)
    with socket.create_server(("127.0.0.1", 0)) as mute:
        if kind != "slow":
            _ask_at(monkeypatch, f"http://127.0.0.1:{mute.getsockname()[1]}")
        if kind == "refuses":
            mute.close()
        began = time.monotonic()
        with caplog.at_level(logging.WARNING):
            # pylint: disable-next=protected-access
            found = deps_pypi._prefetch_pypi_release_infos(
                [(f"s{place}", "1") for place in range(1500)], limits=limits
            )
    assert time.monotonic() - began < 30  # each to its limit, 4 at once: 75 s
    assert len(pypi.asked) <= limits.stop_after + limits.at_once
    assert set(found.values()) == {None}
    assert _warnings(caplog) == [_line(4, 1500)]


@pytest.mark.loopback
def test_a_socket_that_times_out_is_no_answer(
    pypi: _Pypi, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A firewall that drops packets, long before the total of a lookup."""
    monkeypatch.setattr(deps_pypi, "_PYPI_TIMEOUT_SECONDS", 0.05)
    with socket.create_server(("127.0.0.1", 0)) as mute:
        _ask_at(monkeypatch, f"http://127.0.0.1:{mute.getsockname()[1]}")
        # pylint: disable-next=protected-access
        deps_pypi._prefetch_pypi_release_infos(
            [(f"s{place}", "1") for place in range(20)],
            limits=deps_pypi.PYPI_LIMITS._replace(seconds=600.0),
        )
    assert not pypi.asked and _warnings(caplog) == [_line(8, 20)]


def test_the_limits_are_those_the_documentation_gives() -> None:
    assert deps_pypi.PYPI_LIMITS == CallLimits(8, 20.0, 8, 40)


def test_an_interrupt_in_a_lookup_ends_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    def interrupted(_name: str, _version: str | None) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", interrupted)
    with pytest.raises(KeyboardInterrupt):
        # pylint: disable-next=protected-access
        deps_pypi._prefetch_pypi_release_infos([("a", "1")])


@pytest.mark.parametrize("answers", [False, True], ids=["dead", "answers"])
def test_the_wheels_of_one_command_are_one_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answers: bool,
) -> None:
    """Three wheels of five dependencies, one of them in each wheel."""
    asked: list[str] = []

    def answer(name: str, _version: str | None) -> dict[str, object]:
        asked.append(name)
        if not answers:
            raise NoAnswerError
        return dict(_RECORD)

    isolate(tmp_path, monkeypatch)
    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", answer)
    monkeypatch.setattr(
        deps_pypi, "PYPI_LIMITS", deps_pypi.PYPI_LIMITS._replace(at_once=1)
    )
    wheels = [
        _make_dummy_wheel(
            tmp_path,
            f"demo{wheel}",
            requires_dist=("a-shared-dep", *(f"dep-{wheel}-{n}" for n in range(4))),
        )
        for wheel in "abc"
    ]
    run_cli(["embed-wheel", *map(str, wheels), "--no-offline"], monkeypatch)
    said = capsys.readouterr().err
    assert len(asked) == len(set(asked)) == (13 if answers else 8)
    assert said.count(f"[{PYPI_NO_ANSWER.code}]") == (0 if answers else 1)
    assert answers or _line(8, 13) in said


@pytest.mark.loopback
def test_a_croissant_url_is_read_within_its_total(
    pypi: _Pypi, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(croissant, "_FETCH_TOTAL_SECONDS", 0.2)
    with pytest.raises(CodedValueError) as raised:
        croissant.read_croissant(f"http://127.0.0.1:{pypi.server_port}/s")
    assert code_of(raised.value) == DOWNLOAD_TIMEOUT.code


def test_a_fetch_with_a_total_keeps_the_context_of_its_caller(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Lines said in it go where the caller's do (``lines_kept_in``)."""
    kept: ContextVar[str] = ContextVar("kept", default="lost")
    token = kept.set("mine")

    def read(*_args: object) -> bytes:
        return json.dumps({"kept": kept.get()}).encode()

    monkeypatch.setattr(_extract_utils, "_read_url", read)
    found = fetch_json("https://example.org/", total_seconds=60, use="for a test")
    kept.reset(token)
    assert found == {"kept": "mine"}


@pytest.mark.loopback
def test_two_dead_addresses_before_a_good_one_still_give_the_record(
    pypi: _Pypi, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A machine whose IPv6 packets are lost: each address to its timeout."""
    dead = ["127.0.0.8", "127.0.0.9"]
    port = pypi.server_port
    tried: list[str] = []
    connect = socket.socket.connect

    def connect_or_time_out(sock: socket.socket, address: tuple[str, int]) -> None:
        tried.append(address[0])
        if address[0] in dead:
            raise TimeoutError
        connect(sock, address)

    def three_addresses(*_args: object, **_kwargs: object) -> list[object]:
        kind = (socket.AF_INET, socket.SOCK_STREAM, 6, "")
        return [(*kind, (host, port)) for host in (*dead, "127.0.0.1")]

    monkeypatch.setattr(socket, "getaddrinfo", three_addresses)
    monkeypatch.setattr(socket.socket, "connect", connect_or_time_out)
    # pylint: disable-next=protected-access
    found = deps_pypi._prefetch_pypi_release_infos(
        [("o1", "1")], limits=deps_pypi.PYPI_LIMITS._replace(seconds=60.0)
    )
    assert list(found.values()) == [_RECORD] and not _warnings(caplog)
    assert tried == [*dead, "127.0.0.1"]
    # The time those two take, and as much again for the one that answers.
    # pylint: disable-next=protected-access
    each = deps_pypi._PYPI_TIMEOUT_SECONDS
    assert deps_pypi.PYPI_LIMITS.seconds >= 2 * len(dead) * each


@pytest.mark.loopback
@pytest.mark.parametrize("part", ["s", "h", "c"], ids=["body", "header", "chunk-size"])
def test_an_answer_that_never_ends_is_stopped_at_its_total(
    pypi: _Pypi, part: str
) -> None:
    """Each byte well inside the timeout of a read; the total is the one the
    line names."""
    url = f"http://127.0.0.1:{pypi.server_port}/{part}"
    with pytest.raises(CodedValueError) as raised:
        fetch_json(url, timeout=30, total_seconds=0.2, use="for the Croissant document")
    assert code_of(raised.value) == DOWNLOAD_TIMEOUT.code
    assert "within 1 second" in str(raised.value)


@pytest.mark.loopback
def test_an_answer_within_its_total_is_the_one_without_a_total(pypi: _Pypi) -> None:
    base = f"http://127.0.0.1:{pypi.server_port}"
    use = "for the Croissant document"
    assert fetch_json(f"{base}/o", total_seconds=60, use=use) == _RECORD
    failures = []
    for seconds in (None, 60):
        with pytest.raises(CodedValueError) as raised:
            fetch_json(f"{base}/e", total_seconds=seconds, use=use)
        failures.append(str(raised.value))
    assert failures[0] == failures[1] and "500" in failures[0]


def _no_answer(_name: str, _version: str | None) -> None:
    raise NoAnswerError


@pytest.mark.parametrize("runner", sorted(RUNNERS))
def test_every_surface_says_it_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    runner: str,
) -> None:
    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", _no_answer)
    monkeypatch.setattr(deps_pypi, "PYPI_LIMITS", CallLimits(1, 60.0, 1, 1))
    RUNNERS[runner](tmp_path, monkeypatch, "", None, None, offline=False)
    assert capsys.readouterr().err.count(f"[{PYPI_NO_ANSWER.code}]") == 1


def test_the_sbom_is_the_one_failed_lookups_give(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """No fact and no "absent" for a dependency not asked about."""
    isolate(tmp_path, monkeypatch)
    names = [f"no-such-package-{place}==1" for place in range(20)]
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\n'
        f"dependencies = {json.dumps(names)}\n",
        encoding="utf-8",
    )
    failed = generate_project_sbom(tmp_path, creation_metadata=CREATED)
    assert not _warnings(caplog)
    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", _no_answer)
    silent = generate_project_sbom(tmp_path, creation_metadata=CREATED)
    assert _warnings(caplog) == [_line(8, 20)]
    assert silent == failed and "no-such-package-19" in silent
