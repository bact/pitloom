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
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.scripts._content_sweep_network import (
    HUB,
    LOCATED,
    PYPI,
    REPO,
    WHEEL,
    hub_sbom,
    pypi_sbom,
)

pytestmark = pytest.mark.platform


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


_SAID = "WARNING: URL=https://x: {}; config.json not read [{}]"


@pytest.mark.parametrize(
    ("line", "answered"),
    [
        (_SAID.format("HTTP Error 429: Too Many", "download-network-failed"), False),
        (_SAID.format("HTTP Error 408: Timeout", "download-network-failed"), False),
        (_SAID.format("HTTP Error 503: Busy", "download-network-failed"), False),
        (_SAID.format("connection reset", "download-network-failed"), False),
        (_SAID.format("30 s", "download-timeout"), False),
        (_SAID.format("HTTP Error 400: Bad", "download-network-failed"), True),
        (_SAID.format("HTTP Error 401: Who", "download-network-failed"), True),
        ("INFO: config.json read", True),
    ],
    ids=["429", "408", "503", "reset", "timeout", "400", "401", "other-line"],
)
def test_a_request_not_answered_is_a_failed_fetch_and_a_refusal_is_not(
    content_sweep: dict[str, ModuleType], line: str, answered: bool
) -> None:
    """The run ends well either way; the line of the cause is shown."""
    net, diff = content_sweep["_cs_network"], content_sweep["_cs_diff"]
    refused = _SAID.format("HTTP Error 404: No", "download-network-failed")
    said = f"INFO: x\n{refused}\n{line}\n".encode()
    files = diff.RunFiles(0, b"", said, hub_sbom(entry=False))
    assert net.not_answered(files) == (None if answered else line)
    run = f"{HUB}/both-full"
    failed = net.failed_runs({HUB: "W5"}, {"head": {run: files}})
    fetch = [f"{run} head: the fetch failed ({line})"]
    assert failed == (([], [_ended_well(run, "head")]) if answered else (fetch, []))


@pytest.mark.parametrize(
    ("failing", "network", "tries"),
    [(0, True, 1), (1, True, 2), (9, True, 3), (9, False, 1)],
    ids=["answered", "second-try", "never", "not-a-network-sweep"],
)
def test_a_network_run_not_answered_is_tried_again(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    failing: int,
    network: bool,
    tries: int,
) -> None:
    run, corpus = content_sweep["_cs_run"], content_sweep["_cs_corpus"]
    cases = {c.id: c for c in corpus.build_corpus(REPO, tmp_path / "s", network=True)}
    waited: list[float] = []
    made: list[Path] = []

    def execute(_command: Any, _env: Any, cwd: Path, _t: Any) -> Any:
        assert not (cwd / "sbom.json").exists()
        (cwd / "sbom.json").write_bytes(b"{}")
        made.append(cwd)
        line = _SAID.format("HTTP Error 429: Too Many", "download-network-failed")
        return 0, b"", line.encode() if len(made) <= failing else b"", False

    monkeypatch.setattr(run, "execute", execute)
    monkeypatch.setattr(run, "sleep", waited.append)
    tree = importlib.import_module("_sweep_run").Tree("head", REPO)
    setting = run.Setting(tmp_path / "o", tmp_path / "s", REPO, network=network)
    item = (cases[HUB], "both-minimal", f"{HUB}/both-minimal")
    files = run.run_one(tree, item, setting)
    assert len(made) == tries
    assert waited == list(content_sweep["_cs_network"].RETRY_AFTER[: tries - 1])
    assert bool(files.stderr) is (failing >= tries)
    assert not made[0].exists()
