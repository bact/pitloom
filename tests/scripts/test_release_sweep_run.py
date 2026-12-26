# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The release sweep (``scripts/release_sweep``): its corpus, its bisection,
the tool, and one real run of this tree against itself.

See also: ``test_release_sweep.py`` (the facts, kinds, rules and report).
"""

import importlib
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

pytestmark = pytest.mark.platform

REPO = Path(__file__).resolve().parents[2]


def _git(folder: Path, *args: str) -> str:
    who = ["-c", "user.name=a", "-c", "user.email=a@example.org"]
    who += ["-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"]
    git = shutil.which("git") or "git"
    said = subprocess.run(
        [git, "-C", str(folder), *who, *args], check=True, capture_output=True
    )
    return said.stdout.decode().strip()


@pytest.fixture(name="history")
def history_fixture(tmp_path: Path) -> Path:
    """A repository whose ``src/n`` goes 0 to 4: four merges of pull requests
    #11 to #14, #13 by a branch that had merged the main line itself and that
    the line was then moved to."""
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")

    def commit(number: int) -> None:
        (repo / "src" / "n").write_bytes(str(number).encode())
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", f"to {number}")

    commit(0)
    _git(repo, "tag", "old")
    for number in (1, 2, 3, 4):
        _git(repo, "switch", "-qc", f"b{number}")
        commit(number)
        _git(repo, "switch", "-q", "main")
        said = f"Merge pull request #{10 + number} from a/b{number}"
        _git(repo, "merge", "-q", "--no-ff", "-m", said, f"b{number}")
        if number == 3:
            _git(repo, "switch", "-qc", "side", "old")
            _git(repo, "commit", "-q", "--allow-empty", "-m", "on the side")
            said = "Merge remote-tracking branch 'origin/main' into side"
            _git(repo, "merge", "-q", "-m", said, "main")
            _git(repo, "branch", "-qf", "main", "side")
            _git(repo, "switch", "-q", "main")
    return repo


def test_the_merges_follow_the_main_line(rs: SimpleNamespace, history: Path) -> None:
    found = rs.trace.merges(history, "old", "main")
    assert [pull for _, pull in found] == [11, 12, 13, 14]
    assert [_git(history, "show", f"{c}:src/n") for c, _ in found] == list("1234")
    assert rs.trace.merges(history, "main", "main") == []
    nothing = rs.trace.Tracer(history, ("main", "main"), None, {})
    assert nothing.trace({"x": None}) == {}


def test_each_kind_is_traced_to_the_merge_that_brought_it(
    rs: SimpleNamespace, history: Path, tmp_path: Path
) -> None:
    """``run`` stands for the program: a line from 1, 3 and 4 on."""
    asked: list[tuple[str, tuple[str, ...]]] = []
    shown = {1: "INFO: one", 3: "INFO: three", 4: "INFO: four"}

    def run(label: str, tree: Path, only: Any = None) -> dict[str, Any]:
        number = int((tree / "src" / "n").read_text(encoding="ascii"))
        asked.append((label, tuple(sorted(only))))
        lines = [w for n, w in shown.items() if number >= n]
        return {r: rs.diff.Outcome(0, "\n".join(lines), None) for r in only}

    corpus = SimpleNamespace(run=run, setting=SimpleNamespace(where=tmp_path / "w"))
    base = {r: rs.diff.Outcome(0, "", None) for r in ("a", "b")}
    tracer = rs.trace.Tracer(history, ("old", "main"), corpus, base)
    chosen = {
        f"message INFO {word} added": rs.diff.Difference("k", at, "", "", "")
        for word, at in (("one", "a"), ("three", "b"), ("four", "a"))
    }
    assert tracer.trace(chosen) == {
        "message INFO one added": 11,
        "message INFO three added": 13,
        "message INFO four added": 14,
    }
    assert len(asked) == len(set(asked)), "a run is made once"


def test_the_corpus_holds_every_part_under_both_settings(
    rs: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case = rs.corpus.Case("one", "loom", tmp_path)
    for name in ("content_corpus", "project_corpus", "remote_corpus"):
        monkeypatch.setattr(rs.corpus, name, lambda *_: [case])
    ran: list[tuple[list[str], bool]] = []

    def run_tree(_tree: Any, runs: list[Any], setting: Any) -> dict[str, Any]:
        ran.append(([r[2] for r in runs], setting.loopback is not None))
        files = SimpleNamespace(
            exit_code=3, stderr=b"\xff", sbom=b"s", stdout=b"A=1", timed_out=late[0]
        )
        return {r[2]: files for r in runs}

    late = [False]
    monkeypatch.setattr(rs.corpus, "run_tree", run_tree)
    monkeypatch.setattr(rs.corpus, "preflight", lambda *_: None)
    servers = SimpleNamespace(git="", base="")
    fake = importlib.import_module("_cs_remote_fake")

    class _Served:
        def __enter__(self) -> Any:
            return servers

        def __exit__(self, *_: object) -> None:
            return None

    monkeypatch.setattr(fake, "serving_corpus", lambda _: _Served())
    only = ["*one/*", "cli-embed-wheel/*"]
    with rs.corpus.serving(REPO, tmp_path / "out", only, 2) as corpus:
        assert corpus.ids == [
            "cli-embed-wheel/default",
            *(f"{p}one/{c}" for p in ("", "p-", "r-") for c in ("full", "minimal")),
        ]
        got = corpus.run("x", tmp_path, frozenset({"r-one/full", "one/full"}))
        late[0] = True
        with pytest.raises(rs.main.SweepError, match="time limit"):
            corpus.run("x", tmp_path, frozenset({"one/full"}))
    assert got["one/full"] == rs.diff.Outcome(3, "\ufffd", b"s", "A=1")
    assert ran[:2] == [(["one/full"], False), (["r-one/full"], True)]
    with rs.corpus.serving(REPO, tmp_path / "all", ["*"], 2) as corpus:
        scenarios = {run for run in corpus.ids if run.startswith("cli-")}
    assert scenarios == {f"cli-{name}/default" for name in rs.cli_driver.SCENARIOS}


def test_every_scenario_can_be_set_up(
    rs: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each makes its files and names commands, none run here."""
    ran: list[list[str]] = []
    codes: list[int] = []

    def run(argv: list[str]) -> SimpleNamespace:
        ran.append(argv)
        return SimpleNamespace(returncode=codes.pop() if codes else 0)

    monkeypatch.setattr(rs.cli_driver.subprocess, "run", run)
    commands = {}
    for name in rs.cli_driver.SCENARIOS:
        (tmp_path / name).mkdir()
        monkeypatch.chdir(tmp_path / name)
        ran.clear()
        assert rs.cli_driver.main([str(REPO), name]) == 0
        commands[name] = [argv[1:] for argv in ran]
    assert all(commands.values())
    assert [argv[2] for argv in commands["enrich-merge"]] == [
        "model",
        "enrich",
        "merge",
    ]
    assert commands["loom-script"] == [["train.py"]]
    # The commands after one that fails are not run, and its status is given.
    (tmp_path / "again").mkdir()
    monkeypatch.chdir(tmp_path / "again")
    ran.clear()
    codes[:] = [5, 0]
    assert rs.cli_driver.main([str(REPO), "enrich-merge"]) == 5
    assert len(ran) == 2
    held = (tmp_path / "merge-old-hand" / "in").glob("*.json")
    created = {
        node["created"]
        for path in held
        for node in json.loads(path.read_bytes())["@graph"]
        if node["type"] == "CreationInfo"
    }
    assert created == {"2026-01-01T00:00:00Z"}


class _Fake:
    """A corpus of one run, its outcomes given."""

    ids = ["one/full"]

    def __init__(self, out: Path, base: Any, head: Any) -> None:
        self._out = out
        self._gives = {"base": base, "head": head}

    def __enter__(self) -> "_Fake":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def run(self, label: str, _root: Path) -> dict[str, Any]:
        """The outcome of the side *label*."""
        gave = self._gives[label]
        folder = self._out / label / "one" / "full"
        folder.mkdir(parents=True)
        for name, text in (("exit", gave.exit_code), ("stderr", gave.stderr)):
            (folder / f"{name}.txt").write_bytes(str(text).encode())
        (folder / "stdout.txt").write_bytes(b"")
        return {"one/full": gave}


@pytest.fixture(name="tool")
def tool_fixture(rs: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Runs the tool on given standard errors: ``tool(base, head, *argv)``."""

    def run(base: str, head: str, *argv: str) -> int:
        gives = [rs.diff.Outcome(0, text, None) for text in (base, head)]
        monkeypatch.setattr(rs.main, "serving", lambda _, out, *__: _Fake(out, *gives))
        monkeypatch.setattr(rs.main, "_source", lambda commit, _: commit * 9)
        monkeypatch.setattr(rs.main, "stale_rules", lambda *_: [])
        monkeypatch.setattr(rs.main, "changed", lambda *_: [])
        monkeypatch.setattr(rs.main.sys, "argv", ["release_sweep", *argv])
        status = rs.main.main()
        assert isinstance(status, int)
        return status

    return run


def test_the_tool_tells_kinds_of_no_rule(
    rs: SimpleNamespace,
    tool: Any,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # pylint: disable-next=too-few-public-methods
    class _Traced:
        def __init__(self, *_: object) -> None:
            pass

        def trace(self, chosen: dict[str, Any]) -> dict[str, int]:
            """Each kind is of pull request #7."""
            return dict.fromkeys(chosen, 7)

    monkeypatch.setattr(rs.main, "Tracer", _Traced)
    out = str(tmp_path / "out")
    kind = "message INFO never seen added"
    assert tool("", "INFO: never seen", "--base", "v", "--out", out, "--trace") == 1
    assert capsys.readouterr().out == f"PR=7 RUNS=1 RUN=one/full KIND={kind}\n"
    first = (tmp_path / "out" / "report.md").read_bytes()
    assert (tmp_path / "out" / "unshown.txt").is_file()
    said = json.loads((tmp_path / "out" / "kinds.jsonl").read_bytes())
    assert said == {"kind": kind, "pull": 7, "count": 1, "lost": 0}
    # Not empty: refused, but for --again, which runs nothing.
    assert tool("", "", "--base", "v", "--out", out) == 2
    assert "is not an empty folder" in capsys.readouterr().err
    page = tmp_path / "page.md"
    page.write_bytes(
        b"<!-- release-sweep: begin (written by scripts/release_sweep) -->\n"
        b"<!-- release-sweep: end -->\n"
    )
    assert tool("", "", "--again", "--out", out, "--report", str(page)) == 1
    assert (tmp_path / "out" / "report.md").read_bytes() == first
    assert first in page.read_bytes()


def test_a_stale_rule_and_a_clean_sweep_give_their_status(
    rs: SimpleNamespace, tool: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = str(tmp_path / "out")
    assert tool("", "", "--base", "v", "--out", out, "--trace") == 0
    monkeypatch.setattr(rs.main, "stale_rules", lambda *_: ["a rule"])
    monkeypatch.setattr(rs.main.sys, "argv", ["x", "--again", "--out", out])
    assert rs.main.main() == 1


def test_unread_tells_what_the_rules_name_too(
    rs: SimpleNamespace,
    tool: Any,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rule = rs.rules.Rule("Area", "all", (1,), "", ("*",))
    monkeypatch.setattr(rs.rules, "RULES", (rule,))
    monkeypatch.setattr(rs.report, "RULES", (rule,))
    traced: list[str] = []

    def trace(chosen: dict[str, Any]) -> dict[str, int]:
        traced.extend(chosen)
        return {}

    tracer = SimpleNamespace(trace=trace)
    monkeypatch.setattr(rs.main, "Tracer", lambda *_: tracer)
    out = str(tmp_path / "out")
    said = ("", "INFO: some words", "--base", "v", "--trace")
    assert tool(*said, "--out", out) == 0
    assert capsys.readouterr().out == "" and not traced
    assert tool(*said, "--out", f"{out}2", "--unread") == 1
    assert "KIND=message INFO some words added" in capsys.readouterr().out
    assert traced == ["message INFO some words added"]
    assert not (tmp_path / "out2" / "report.md").exists()
    # A stale rule is of no matter then.
    monkeypatch.setattr(rs.main, "stale_rules", lambda *_: ["a rule"])
    argv = ["x", "--again", "--unread", "--out", out]
    monkeypatch.setattr(rs.main.sys, "argv", argv)
    assert rs.main.main() == 1 and "a rule" not in capsys.readouterr().err
    for argv in (["--unread", "--report", "x"], ["--unread", "--accept"]):
        with pytest.raises(SystemExit, match="2"):
            tool("", "", "--again", "--out", out, *argv)


def test_differences_not_read_are_told(
    rs: SimpleNamespace,
    tool: Any,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With a rule for the kind too, until they are accepted."""
    rule = rs.rules.Rule("Area", "all", (1,), "", ("*",))
    monkeypatch.setattr(rs.rules, "RULES", (rule,))
    monkeypatch.setattr(rs.report, "RULES", (rule,))
    monkeypatch.setattr(rs.main, "SEEN", tmp_path / "seen.jsonl")
    out = str(tmp_path / "out")
    assert tool("", "INFO: some words", "--base", "v", "--out", out) == 0
    monkeypatch.setattr(rs.main, "changed", rs.seen.changed)
    argv = ["x", "--again", "--out", out]
    monkeypatch.setattr(rs.main.sys, "argv", argv)
    assert rs.main.main() == 1
    said = capsys.readouterr().err
    assert "WARNING: KIND=message INFO some words added: " in said
    assert "not_as_read=1" in said
    monkeypatch.setattr(rs.main.sys, "argv", [*argv, "--accept"])
    assert rs.main.main() == 0
    monkeypatch.setattr(rs.main.sys, "argv", argv)
    assert rs.main.main() == 0
    with pytest.raises(SystemExit, match="2"):
        tool("", "", "--again", "--out", out, "--accept", "--only", "x")


def test_a_sweep_that_cannot_be_made_exits_2(
    tool: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = ["--out", str(tmp_path / "out")]
    page = tmp_path / "page.md"
    assert tool("", "", "--base", "v", *out, "--report", str(page)) == 2
    page.write_bytes(b"no marks")
    assert tool("", "", "--base", "v", *out, "--report", str(page)) == 2
    said = capsys.readouterr().err
    assert said.count("ERROR: ") == 2 and "has no line" in said
    # Refused before a run.
    assert not (tmp_path / "out").exists()
    assert tool("", "", "--again", "--out", str(tmp_path / "none")) == 2
    with pytest.raises(SystemExit, match="2"):
        tool("", "", *out)


def test_a_commit_git_does_not_know_is_told(
    rs: SimpleNamespace, tmp_path: Path
) -> None:
    with pytest.raises(rs.main.SweepError, match="no-such-tag"):
        rs.main._source("no-such-tag", tmp_path)  # pylint: disable=protected-access


@pytest.mark.loopback
def test_this_commit_against_itself_differs_in_nothing(
    rs: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Real runs: an enrichment merged, and a Hub model."""
    out = tmp_path / "out"
    argv = ["--base", "HEAD", "--head", "HEAD", "--out", str(out)]
    for only in ("cli-enrich-merge/*", "r-hub-full/full"):
        argv += ["--only", only]
    monkeypatch.setattr(rs.main.sys, "argv", ["release_sweep", *argv])
    monkeypatch.setattr(rs.main, "stale_rules", lambda *_: [])
    monkeypatch.setattr(rs.main, "changed", lambda *_: [])
    assert rs.main.main() == 0
    said = json.loads((out / "sweep.json").read_bytes())
    assert said["runs"] == ["cli-enrich-merge/default", "r-hub-full/full"]
    assert said["base"][1] == _git(REPO, "rev-parse", "HEAD")
    for run in said["runs"]:
        assert b'"ai_AIPackage"' in (out / "head" / run / "sbom.json").read_bytes()
