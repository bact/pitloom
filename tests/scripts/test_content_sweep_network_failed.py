# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A run of the sweep's network cases that failed: a fetch with a request
not answered, tried again, is told from a run that ended well and whose
SBOM lacks what the case is run for.

See also: ``test_content_sweep_network.py`` (the rest of ``--network``).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import importlib
import logging
from collections.abc import Callable
from email.message import Message
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.error import HTTPError

import pytest
from huggingface_hub import hf_raise_for_status
from huggingface_hub.errors import HfHubHTTPError

from pitloom.extract.remote._hub_api import say_hub_failure
from pitloom.logging_config import configure_logging
from tests.scripts._content_sweep_network import (
    HUB,
    LOCATED,
    PHI,
    PYPI,
    REPO,
    WHEEL,
    hub_sbom,
    pypi_sbom,
)

pytestmark = pytest.mark.platform


#: Statuses that ask to come back later, and refusals.
_BUSY = (408, 429, 503)
_REFUSALS = (400, 403, 404, 410)
_LIMITED = "WARNING: URL=x: HTTP Error 429: Too Many; y [download-network-failed]"
_LACKS = {
    HUB: "has no entry for the Hub's parameter count",
    PYPI: "does not name the wheel with an entry saying PyPI gave its URL",
}


def _ended_well(run: str, side: str) -> str:
    lacks = _LACKS[run.partition("/")[0]]
    return (
        f"{run} {side}: ended well, but its SBOM {lacks}; the tree no longer writes it"
    )


def test_every_run_of_a_network_case_must_show_what_it_is_run_for(
    content_sweep: dict[str, ModuleType],
) -> None:
    net, diff = content_sweep["_cs_network"], content_sweep["_cs_diff"]

    def files(sbom: bytes | None, code: int = 0, said: bytes = b"") -> Any:
        return diff.RunFiles(code, b"", said, sbom)

    wanted = net.SHOWN_BY
    assert set(wanted) == {HUB, PYPI} and wanted[HUB] == "W5"
    good = {f"{HUB}/a": files(hub_sbom()), f"{PYPI}/a": files(pypi_sbom(entry=False))}
    good["other/x"] = files(None)
    old = {**good, f"{PYPI}/a": files(pypi_sbom())}
    assert net.failed_runs(wanted, {"base": old, "head": good}) == ([], [])
    # One run short of it is reported, on each side it happens.
    short = {**good, f"{HUB}/b": files(hub_sbom(entry=False))}
    bare = pypi_sbom().replace(LOCATED.encode(), b"Source: METADATA")
    for name, sbom in {
        "page": pypi_sbom("https://pypi.org/project/six/1.16.0/"),
        "release": pypi_sbom(WHEEL.replace("1.16.0", "1.17.0")),
        "entry": bare,
    }.items():
        short[f"{PYPI}/{name}"] = files(sbom)
    runs = (f"{HUB}/b", *(f"{PYPI}/{n}" for n in ("entry", "page", "release")))
    assert net.failed_runs(wanted, {"base": short, "head": short}) == (
        [],
        sorted(_ended_well(r, side) for r in runs for side in ("base", "head")),
    )
    # A failed fetch is told from a run that ended well without it.
    bad = {**good, f"{HUB}/a": files(None), f"{HUB}/b": files(hub_sbom(), code=1)}
    assert net.failed_runs(wanted, {"head": bad}) == (
        [f"{HUB}/a head: the fetch failed", f"{HUB}/b head: the fetch failed"],
        [],
    )
    assert net.failed_runs(wanted, {"base": {}}) == (
        [f"{HUB} base: the fetch failed", f"{PYPI} base: the fetch failed"],
        [],
    )


_URL = "https://huggingface.co/api/models/o/m"


def _served(status: int) -> Exception:
    """The error ``urllib`` raises for *status*."""
    return HTTPError(_URL, status, "Reason", Message(), None)


def _hub(status: int) -> Exception:
    """The error ``huggingface_hub`` raises for *status*, with a response of
    the HTTP client it uses."""
    client = importlib.import_module(
        HfHubHTTPError.__mro__[1].__module__.split(".", 1)[0]
    )
    response = client.Response(status, request=client.Request("GET", _URL))
    with pytest.raises(HfHubHTTPError) as raised:
        hf_raise_for_status(response)
    return raised.value


@pytest.mark.parametrize(
    ("error", "answered", "limited"),
    [
        *[(make(s), False, s == 429) for make in (_served, _hub) for s in _BUSY],
        *[(make(s), True, False) for make in (_served, _hub) for s in _REFUSALS],
        (OSError("connection reset"), False, False),
        (TimeoutError(), False, False),
    ],
    ids=[
        *[f"{of}-{s}" for of in ("urllib", "hub") for s in _BUSY],
        *[f"{of}-{s}" for of in ("urllib", "hub") for s in _REFUSALS],
        "reset",
        "timeout",
    ],
)
def test_a_request_not_answered_is_a_failed_fetch_and_a_refusal_is_not(
    content_sweep: dict[str, ModuleType],
    capsys: pytest.CaptureFixture[str],
    error: Exception,
    answered: bool,
    limited: bool,
) -> None:
    """By the line Pitloom writes for it; the run ends well either way."""
    configure_logging()
    log = logging.getLogger("pitloom.test_sweep")
    say_hub_failure(log, error, url=_URL, outcome="not read", seconds=30)
    (line,) = capsys.readouterr().err.splitlines()
    net, diff = content_sweep["_cs_network"], content_sweep["_cs_diff"]
    files = diff.RunFiles(0, b"", f"INFO: x\n{line}\n".encode(), hub_sbom(entry=False))
    assert net.not_answered(files) == (None if answered else line)
    assert net.rate_limited(files) == (line if limited else None)
    assert net.rate_limited(files._replace(timed_out=True)) is None
    run = f"{HUB}/both-full"
    failed = net.failed_runs({HUB: "W5"}, {"head": {run: files}})
    fetch = [f"{run} head: the fetch failed ({line})"]
    assert failed == (([], [_ended_well(run, "head")]) if answered else (fetch, []))


def test_the_error_that_ended_a_run_is_shown(
    content_sweep: dict[str, ModuleType],
) -> None:
    net, diff = content_sweep["_cs_network"], content_sweep["_cs_diff"]
    said = b"ERROR: first\nERROR: PYPI=six: HTTP Error 403 [x]\nINFO: end\n"
    runs = {"base": {f"{PYPI}/a": diff.RunFiles(1, b"", said, None)}}
    assert net.failed_runs({PYPI: net.FILE_URL}, runs) == (
        [f"{PYPI}/a base: the fetch failed (ERROR: PYPI=six: HTTP Error 403 [x])"],
        [],
    )


@pytest.fixture(name="limited_run")
def _limited_run(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> Callable[[int, str, bool], tuple[list[Path], list[float], Any]]:
    """Run a case whose first tries are rate-limited: the folder of each
    try, the waits, and the files kept."""
    run, corpus = content_sweep["_cs_run"], content_sweep["_cs_corpus"]
    cases = {c.id: c for c in corpus.build_corpus(REPO, tmp_path / "s", network=True)}
    waited: list[float] = []
    made: list[Path] = []

    def drive(
        failing: int, case_id: str, network: bool
    ) -> tuple[list[Path], list[float], Any]:
        def execute(_command: Any, _env: Any, cwd: Path, _t: Any) -> Any:
            assert not (cwd / "sbom.json").exists()
            (cwd / "sbom.json").write_bytes(b"{}")
            made.append(cwd)
            said = _LIMITED.encode() if len(made) <= failing else b""
            return 0, b"", said, False

        monkeypatch.setattr(run, "execute", execute)
        monkeypatch.setattr(run, "sleep", waited.append)
        tree = importlib.import_module("_sweep_run").Tree("head", REPO)
        setting = run.Setting(tmp_path / "o", tmp_path / "s", REPO, network=network)
        item = (cases[case_id], "both-minimal", f"{case_id}/both-minimal")
        return made, waited, run.run_one(tree, item, setting)

    return drive


@pytest.mark.parametrize(
    ("failing", "case_id", "network", "tries"),
    [
        (0, HUB, True, 1),
        (1, HUB, True, 2),
        (9, HUB, True, 3),
        (9, HUB, False, 1),
        (9, PHI, True, 1),
    ],
    ids=["answered", "second-try", "never", "not-a-network-sweep", "local-case"],
)
def test_a_rate_limited_network_run_is_tried_again(
    limited_run: Callable[[int, str, bool], tuple[list[Path], list[float], Any]],
    capsys: pytest.CaptureFixture[str],
    failing: int,
    case_id: str,
    network: bool,
    tries: int,
) -> None:
    made, waited, files = limited_run(failing, case_id, network)
    assert waited == [15.0, 45.0][: tries - 1]
    assert bool(files.stderr) is (failing >= tries)
    assert len(made) == len(set(made)) == tries
    assert not any(folder.exists() for folder in made)
    said = [
        f"INFO: network run {case_id}/both-minimal head: try {n} after {w} s "
        f"({_LIMITED})\n"
        for n, w in ((2, 15), (3, 45))
    ]
    assert capsys.readouterr().err == "".join(said[: tries - 1])
