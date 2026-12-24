# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The content-facts sweep with ``--network``: the two cases that reach a
real Hub model and PyPI wheel, the one exception to the network block, and
the guards around a failed fetch. Nothing here reaches the network (the
child process result is faked); the real run is in
``test_content_sweep_network_live.py``.

See also: ``test_content_sweep_run.py`` (the sweep without the flag).
"""

import importlib
import json
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pitloom.extract.remote._hub_claims import HUB_API

pytestmark = pytest.mark.platform

REPO = Path(__file__).resolve().parents[2]
PHI = "model-safetensors-phi-tiny-random.safetensors"
HUB = "network-hub-openai-community-gpt2"
PYPI = "network-pypi-six-1.16.0"
SHA = "a" * 40
WHEEL = "https://files.pythonhosted.org/packages/ab/cd/six-1.16.0-py2.py3-none-any.whl"
BLOCK = "LICENCE_SWEEP_NETGUARD"


def _hub_sbom(sha: str = SHA, entry: bool = True) -> bytes:
    """A Hub model SBOM: a count whose entry is the Hub's own, as a claim."""
    pkg = "https://x/d#P-1"
    fields = {
        "parameter_count": {
            "source": HUB_API,
            "location": "#/safetensors/total",
            "basis": "detected",
        }
    }
    graph: list[dict[str, Any]] = [
        {
            "type": "ai_AIPackage",
            "spdxId": pkg,
            "software_packageUrl": f"pkg:huggingface/o/m@{sha}",
            "ai_hyperparameter": [{"key": "parameters", "value": "5"}],
        }
    ]
    if entry:
        statement = json.dumps({"kind": "fields", "fields": fields})
        graph.append({"type": "Annotation", "subject": pkg, "statement": statement})
    return json.dumps({"@graph": graph}).encode("ascii")


def _pypi_sbom(url: str = WHEEL, entry: bool = True) -> bytes:
    """A wheel SBOM: with *entry*, as a tree before step 6 wrote it, the
    digest the tool measured and the one PyPI declared."""
    pkg = "https://x/d#P-2"
    fields = {
        "sha256": {"evidence": "measured_read", "value": "ab", "source": "file"},
        "sha256_declared": {"evidence": "declared", "value": "ab", "source": "PyPI"},
    }
    graph: list[dict[str, Any]] = [
        {
            "type": "software_Package",
            "spdxId": pkg,
            "software_downloadLocation": url,
            "verifiedUsing": [
                {"type": "Hash", "algorithm": "sha256", "hashValue": "c"}
            ],
        }
    ]
    if entry:
        statement = json.dumps({"kind": "fields", "fields": fields})
        graph.append({"type": "Annotation", "subject": pkg, "statement": statement})
    return json.dumps({"@graph": graph}).encode("ascii")


def _tree() -> Any:
    return importlib.import_module("_sweep_run").Tree("head", REPO)


def test_the_corpus_adds_the_two_network_cases_only_when_asked(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    corpus = content_sweep["_cs_corpus"]
    plain = corpus.build_corpus(REPO, tmp_path / "a")
    with_net = corpus.build_corpus(REPO, tmp_path / "b", network=True)
    assert not any(case.network for case in plain)
    assert [c.id for c in with_net if c.network] == [HUB, PYPI]
    assert {c.id for c in with_net} - {c.id for c in plain} == {HUB, PYPI}
    assert [c.id for c in plain] == [c.id for c in with_net if not c.network]
    hub, pypi = (c for c in with_net if c.network)
    assert (hub.command, hub.address) == ("model", "openai-community/gpt2")
    assert (pypi.command, pypi.address) == (
        "wheel",
        "https://pypi.org/project/six/1.16.0/",
    )
    assert not any("hostile" in str(c.source).casefold() for c in with_net)


def test_a_network_case_is_planned_under_the_four_settings(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    run, corpus = content_sweep["_cs_run"], content_sweep["_cs_corpus"]
    cases = corpus.build_corpus(REPO, tmp_path, network=True)
    runs = run.plan(cases, ["network-*"])
    assert len(runs) == 8 and {r[0].id for r in runs} == {HUB, PYPI}
    without = corpus.build_corpus(REPO, tmp_path / "x")
    with pytest.raises(corpus.SweepError, match="network-"):
        run.plan(without, ["network-*"])


def test_the_target_given_to_pitloom_is_the_address(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    run, corpus = content_sweep["_cs_run"], content_sweep["_cs_corpus"]
    cases = {c.id: c for c in corpus.build_corpus(REPO, tmp_path, network=True)}
    setting = run.Setting(where=tmp_path, stage=tmp_path, corpus_root=REPO)
    # pylint: disable-next=protected-access
    hub = run._argv(cases[HUB], "both-minimal", tmp_path, setting)
    # pylint: disable-next=protected-access
    pypi = run._argv(cases[PYPI], "both-minimal", tmp_path, setting)
    assert hub[-1] == "openai-community/gpt2" and hub[3] == "model"
    assert pypi[-1] == "https://pypi.org/project/six/1.16.0/" and pypi[3] == "wheel"
    # pylint: disable-next=protected-access
    local = run._argv(cases[PHI], "both-minimal", tmp_path, setting)
    assert local[-1] == str(cases[PHI].source)


def test_a_network_environment_loses_the_block_and_the_hub_settings(
    content_sweep: dict[str, ModuleType],
) -> None:
    open_network = content_sweep["_cs_network"].open_network
    env = {
        "PYTHONPATH": os.pathsep.join(["/t/src", "/guard"]),
        BLOCK: "/net.log",
        "HF_HUB_OFFLINE": "1",
        "HF_ENDPOINT": "https://elsewhere",
        "HF_TOKEN": "secret",
        "HF_TOKEN_PATH": "/t/token",
        "HUGGING_FACE_HUB_TOKEN": "secret",
        "SOURCE_DATE_EPOCH": "5",
    }
    opened = open_network(env, Path("/t/src"))
    assert opened == {
        "PYTHONPATH": str(Path("/t/src")),
        "SOURCE_DATE_EPOCH": "5",
        "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
    }
    assert BLOCK in env  # the argument is not changed


def test_a_network_case_sends_no_token_even_with_a_stored_login(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    """A login kept in ``$HF_HOME/token`` is read by the Hub client when no
    variable names a token; Pitloom's own ``hub_token()`` must see none in
    the environment a network case gets."""
    home = tmp_path / "hf"
    home.mkdir()
    (home / "token").write_text("hf_stored_login", encoding="ascii")
    code = "from pitloom.extract.remote._hub_files import hub_token; print(hub_token())"
    src = REPO / "src"

    def token_seen(env: Mapping[str, str]) -> str:
        done = subprocess.run(
            [sys.executable, "-c", code],
            env=dict(env),
            capture_output=True,
            check=True,
            timeout=120,
        )
        return done.stdout.decode("ascii").strip()

    base = {"HF_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home)}
    base.update({k: v for k, v in os.environ.items() if k == "SYSTEMROOT"})
    unopened = {**base, "PYTHONPATH": str(src)}
    assert token_seen(unopened) == "hf_stored_login"  # the login is there to find
    assert token_seen(content_sweep["_cs_network"].open_network(base, src)) == "None"


@pytest.mark.parametrize(
    ("case_id", "flag", "open_"),
    [(HUB, True, True), (HUB, False, False), (PHI, True, False)],
    ids=["network-case-with-flag", "network-case-without-flag", "other-case-with-flag"],
)
def test_the_network_is_open_for_a_network_case_with_the_flag_only(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    case_id: str,
    flag: bool,
    open_: bool,
) -> None:
    run, corpus = content_sweep["_cs_run"], content_sweep["_cs_corpus"]
    cases = {c.id: c for c in corpus.build_corpus(REPO, tmp_path / "s", network=True)}
    seen: list[Mapping[str, str]] = []

    def execute(_command: Any, env: Any, *_rest: Any) -> tuple[int, bytes, bytes, bool]:
        seen.append(env)
        return 0, b"", b"", False

    monkeypatch.setattr(run, "execute", execute)
    work = tmp_path / "w"
    work.mkdir()
    setting = run.Setting(tmp_path, tmp_path / "s", REPO, network=flag)
    # pylint: disable-next=protected-access
    run._run_child(_tree(), cases[case_id], "both-minimal", work, setting)
    assert (BLOCK not in seen[0]) is open_
    assert ("HF_HUB_OFFLINE" not in seen[0]) is open_


def test_every_run_of_a_network_case_must_show_what_it_is_run_for(
    content_sweep: dict[str, ModuleType],
) -> None:
    net, diff = content_sweep["_cs_network"], content_sweep["_cs_diff"]

    def files(sbom: bytes | None, code: int = 0) -> Any:
        return diff.RunFiles(code, b"", b"", sbom)

    def runs(hub: bytes | None, pypi: bytes | None, setting: str = "both-full") -> Any:
        return {
            f"{HUB}/{setting}": files(hub),
            f"{PYPI}/{setting}": files(pypi),
            "other/x": files(None),
        }

    wanted = net.SHOWN_BY
    assert set(wanted) == {HUB, PYPI} and wanted[HUB] == "W5"
    good = runs(_hub_sbom(), _pypi_sbom())
    assert net.failed_runs(wanted, {"base": good, "head": good}) == ([], [])
    # One run short of it is reported, on each side it happens.
    no_url = _pypi_sbom("https://pypi.org/project/six/1.16.0/")
    short = runs(_hub_sbom(entry=False), no_url, "comment-full")
    short.update({f"{HUB}/both-full": files(_hub_sbom())})
    got = net.failed_runs(wanted, {"base": short, "head": short})
    assert got == (
        [],
        sorted(f"{r}/comment-full {s}" for r in (HUB, PYPI) for s in ("base", "head")),
    )
    # A failed fetch is told from a run that ended well without it.
    bad = runs(files(None).sbom, _pypi_sbom())
    bad[f"{HUB}/both-minimal"] = files(_hub_sbom(), code=1)
    assert net.failed_runs(wanted, {"head": bad}) == (
        [f"{HUB}/both-full head", f"{HUB}/both-minimal head"],
        [],
    )
    # So is a run that went on without an answer to one of its requests.
    for code in (b"download-network-failed", b"download-timeout"):
        said = b"WARNING: URL=https://x: 429; config.json not read [" + code + b"]\n"
        part = {**good, f"{HUB}/both-full": diff.RunFiles(0, b"", said, _hub_sbom())}
        assert net.failed_runs(wanted, {"base": good, "head": part}) == (
            [f"{HUB}/both-full head"],
            [],
        )
    assert net.failed_runs(wanted, {"base": {}}) == (
        [f"{HUB} base", f"{PYPI} base"],
        [],
    )


def test_what_was_fetched_is_read_from_the_sbom_of_each_tree(
    content_sweep: dict[str, ModuleType],
) -> None:
    net, diff = content_sweep["_cs_network"], content_sweep["_cs_diff"]

    def side(hub: bytes, pypi: bytes | None) -> dict[str, Any]:
        return {
            f"{HUB}/a": diff.RunFiles(0, b"", b"", hub),
            f"{PYPI}/a": diff.RunFiles(0, b"", b"", pypi),
            "other/a": diff.RunFiles(0, b"", b"", hub),
        }

    same = {
        "base": side(_hub_sbom(), _pypi_sbom()),
        "head": side(_hub_sbom(), _pypi_sbom()),
    }
    lines = net.fetched_objects(same)
    assert lines[0] == f"Hub model `openai-community/gpt2`, revision {SHA}"
    assert lines[1] == f"PyPI file {WHEEL} (release {net.PYPI_RELEASE})"
    other = "b" * 40
    moved = {
        "base": side(_hub_sbom(), _pypi_sbom()),
        "head": side(_hub_sbom(other), b""),
    }
    assert f"base {SHA}, head {other}" in net.fetched_objects(moved)[0]
    none = {"base": side(_hub_sbom().replace(b"pkg:huggingface", b"pkg:x"), b"{}")}
    unknown = net.fetched_objects(none)
    assert "revision not found" in unknown[0] and "not found" in unknown[1]
    bare = net.fetched_objects(
        {"base": side(_hub_sbom().replace(f"@{SHA}".encode(), b""), _pypi_sbom())}
    )
    assert "revision not found" in bare[0]
    assert net.fetched_objects({}) == net.fetched_objects({"base": {}})


def _drive(
    cs: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    out: Path,
    made: Mapping[str, tuple[int, bytes | None]],
    *flags: str,
) -> int:
    """The tool on a fake child that answers by case (the case id before
    the ``/`` to its exit status and SBOM), the same for both trees."""
    main = cs["main"]

    def run_tree(_tree: Any, runs: list[Any], _setting: Any) -> dict[str, Any]:
        return {
            r[2]: cs["_cs_diff"].RunFiles(
                *made[r[0].id][:1], b"", b"", made[r[0].id][1]
            )
            for r in runs
        }

    monkeypatch.setattr(main, "run_tree", run_tree)
    monkeypatch.setattr(main, "preflight", lambda tree, _where: str(tree.root))
    argv = ["--base", str(REPO), "--head", str(REPO), "--same-tree", "--out", str(out)]
    argv += ["--only", "network-*", "--expect-kinds", "digest,count", *flags]
    return int(main.main(argv))


GOOD = {HUB: (0, _hub_sbom()), PYPI: (0, _pypi_sbom(entry=False))}
#: What a user gives for the network cases alone.
NET = ("--network", "--expect-writers", "W5")


def test_with_the_flag_w5_is_expected_reached_and_the_run_says_so(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert _drive(content_sweep, monkeypatch, tmp_path / "o", GOOD, *NET) == 0
    error = capsys.readouterr().err
    assert "INFO: writer=W5 base_records=4 base_with_entry=4\n" in error
    assert error.count("not reached") == 1
    assert "INFO: writer=W9 not reached: retired" in error
    assert (
        f"INFO: network used; fetched Hub model openai-community/gpt2, revision {SHA}\n"
        in error
    )
    assert f"INFO: network used; fetched PyPI file {WHEEL} " in error
    summary = (tmp_path / "o" / "summary.md").read_text("utf-8")
    assert "## Network" in summary and "while those objects exist" in summary
    assert f"| W5 | {HUB} (--network) |" in summary
    assert "- W5: " not in summary.split("Writers the corpus cannot reach:")[1]


def test_without_the_flag_nothing_of_the_network_is_said(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = _drive(
        content_sweep, monkeypatch, tmp_path / "o", GOOD, "--expect-writers", ""
    )
    # No flag: the network cases are not in the corpus, so none matches.
    assert code == 2
    assert "--only: no run matches 'network-*'" in capsys.readouterr().err


def test_the_default_writers_are_those_the_corpus_reaches_and_with_the_flag_w5(
    content_sweep: dict[str, ModuleType],
) -> None:
    main = content_sweep["main"]

    def expected(*flags: str) -> list[str]:
        args = main._parser().parse_args(  # pylint: disable=protected-access
            ["--base", ".", "--out", "o", *flags]
        )
        return list(main.expected_writers(args))

    plain, net = expected(), expected("--network")
    given = expected("--network", "--expect-writers", "W1")
    assert plain == ["W1", "W2", "W3", "W4", "W6", "W7", "W8"]
    assert net == [*plain, "W5"] and given == ["W1"]


@pytest.mark.parametrize(
    ("made", "text"),
    [
        ({HUB: GOOD[HUB], PYPI: (0, None)}, f"{PYPI}/both-full head: the fetch failed"),
        ({HUB: GOOD[HUB], PYPI: (1, None)}, "side=base exit=1 sbom=no"),
    ],
    ids=["no-sbom", "non-zero-exit"],
)
def test_a_failed_fetch_is_exit_2_with_a_hint_to_run_again(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    made: dict[str, tuple[int, bytes | None]],
    text: str,
) -> None:
    code = _drive(content_sweep, monkeypatch, tmp_path / "o", made, *NET)
    error = capsys.readouterr().err
    assert code == 2
    assert text in error
    assert error.count("run the sweep again") == 1
    assert error.rstrip("\n").splitlines()[-1].startswith("INFO: a network case failed")


def test_the_digest_entries_of_an_older_base_are_counted(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    made = {HUB: GOOD[HUB], PYPI: (0, _pypi_sbom())}
    assert _drive(content_sweep, monkeypatch, tmp_path / "o", made, *NET) == 0
    error = capsys.readouterr().err
    assert "INFO: writer=W9 base_records=8 base_with_entry=8\n" in error
    assert "not reached" not in error


def test_a_run_that_ended_well_without_its_writer_is_exit_2_and_no_hint_to_run_again(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    made = {HUB: (0, _hub_sbom(entry=False)), PYPI: GOOD[PYPI]}
    code = _drive(content_sweep, monkeypatch, tmp_path / "o", made, *NET)
    error = capsys.readouterr().err
    assert code == 2
    assert f"ERROR: network run {HUB}/both-minimal base: ended well" in error
    assert "no longer writes it" in error and "fetch failed" not in error
    assert "run the sweep again" not in error


def test_a_local_run_that_fails_has_no_network_hint(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    main = content_sweep["main"]

    def run_tree(_tree: Any, runs: list[Any], _setting: Any) -> dict[str, Any]:
        done = content_sweep["_cs_diff"].RunFiles
        return {
            r[2]: done(1, b"", b"", None)
            if r[0].id == PHI
            else done(0, b"", b"", _hub_sbom() if r[0].id == HUB else _pypi_sbom())
            for r in runs
        }

    monkeypatch.setattr(main, "run_tree", run_tree)
    monkeypatch.setattr(main, "preflight", lambda tree, _where: str(tree.root))
    argv = ["--base", str(REPO), "--head", str(REPO), "--same-tree", "--network"]
    argv += ["--out", str(tmp_path / "o"), "--only", PHI + "/both-minimal"]
    argv += ["--only", "network-*", "--expect-kinds", "digest,count"]
    argv += ["--expect-writers", "W5"]
    assert main.main(argv) == 2
    assert "run the sweep again" not in capsys.readouterr().err


def test_an_unknown_writer_is_refused_with_or_without_the_flag(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    argv = ["--base", str(REPO), "--out", str(tmp_path / "o"), "--network"]
    assert content_sweep["main"].main([*argv, "--expect-writers", "W99"]) == 2
