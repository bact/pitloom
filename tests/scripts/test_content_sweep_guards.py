# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The content-facts sweep (``scripts/content_sweep``): what makes it fail
rather than pass quietly: a run that did not end as its case expects, a
``--only`` pattern that matches nothing, one directory given as both
trees, a writer that is told from a word it does not write, and the
``INFO:`` lines on stderr.

See also: ``test_content_sweep_writers.py`` (the writers and their guard),
``test_content_sweep_run.py`` (the corpus and the exit codes).
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pitloom.extract.remote._hub_claims import HUB_API

pytestmark = pytest.mark.platform

REPO = Path(__file__).resolve().parents[2]
PHI = "model-safetensors-phi-tiny-random.safetensors/both-minimal"
POINTER = "model-lfs-pointer-bert-tiny/both-minimal"
NONE = ["--expect-kinds", "", "--expect-writers", ""]
EL = "https://x/d#P-1"


def _sbom() -> bytes:
    element = {
        "type": "ai_AIPackage",
        "spdxId": EL,
        "verifiedUsing": [{"algorithm": "sha256", "hashValue": "aa"}],
        "ai_hyperparameter": [{"key": "parameters", "value": "5"}],
    }
    return json.dumps({"@graph": [element]}).encode("ascii")


def _drive(
    cs: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    out: Path,
    ends: dict[str, tuple[int, bool]],
    *flags: str,
    only: str = PHI,
) -> int:
    """Run the tool on a fake that ends each tree's runs as *ends* says
    (label to exit status and whether an SBOM is written)."""
    main = cs["main"]

    def run_tree(tree: Any, runs: list[Any], _setting: Any) -> dict[str, Any]:
        code, has_sbom = ends[tree.label]
        files = cs["_cs_diff"].RunFiles(code, b"", b"", _sbom() if has_sbom else None)
        return {r[2]: files for r in runs}

    monkeypatch.setattr(main, "run_tree", run_tree)
    monkeypatch.setattr(main, "preflight", lambda tree, _where: str(tree.root))
    argv = ["--base", str(REPO), "--head", str(REPO), "--same-tree"]
    argv += ["--out", str(out), "--only", only, *NONE, *flags]
    return int(main.main(argv))


def test_an_expected_failure_is_reported_and_is_no_error(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ends = {"base": (1, False), "head": (1, False)}
    assert _drive(content_sweep, monkeypatch, tmp_path / "o", ends, only=POINTER) == 0
    error = capsys.readouterr().err
    for side in ("base", "head"):
        line = f"INFO: run={POINTER} side={side} exit=1 sbom=no expected_exit=1\n"
        assert line in error
    summary = (tmp_path / "o" / "summary.md").read_text("utf-8")
    assert f"| `{POINTER}` | base | 1 | no | 1 | yes |" in summary
    assert "Result: identical" in summary


@pytest.mark.parametrize(
    ("only", "base", "head", "side"),
    [
        (PHI, (1, False), (1, False), "base"),
        (PHI, (0, True), (1, False), "head"),
        (PHI, (0, True), (0, False), "head"),
        (POINTER, (0, True), (1, False), "base"),
        (POINTER, (1, False), (0, True), "head"),
        (POINTER, (1, False), (1, True), "head"),
        (POINTER, (2, False), (2, False), "base"),
    ],
    ids=["both-fail", "head-fails", "no-sbom", "now-succeeds-base", "now-succeeds-head",
         "sbom-with-failure", "other-code"],
)  # fmt: skip
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_run_not_ending_as_its_case_expects_exits_2(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    only: str,
    base: tuple[int, bool],
    head: tuple[int, bool],
    side: str,
) -> None:
    ends = {"base": base, "head": head}
    assert _drive(content_sweep, monkeypatch, tmp_path / "o", ends, only=only) == 2
    error = capsys.readouterr().err
    assert f"ERROR: run={only} side={side} " in error
    assert "UNEXPECTED" in error
    assert "Result: run failed" in (tmp_path / "o" / "summary.md").read_text("utf-8")


def test_a_run_that_fails_the_same_on_both_sides_is_not_called_identical(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ends = {"base": (1, False), "head": (1, False)}
    _drive(content_sweep, monkeypatch, tmp_path / "o", ends)
    summary = (tmp_path / "o" / "summary.md").read_text("utf-8")
    assert f"| `{PHI}` | base | 1 | no | 0 | NO |" in summary
    assert "Result: identical" not in summary
    assert capsys.readouterr().out == ""


def test_the_statuses_of_the_runs(content_sweep: dict[str, ModuleType]) -> None:
    diff = content_sweep["_cs_diff"]
    ok = diff.RunFiles(0, b"", b"", b'{"@graph": [1]}')
    refused = diff.RunFiles(1, b"", b"", None)
    found = diff.run_statuses(
        {"head": {"b": refused, "a": ok}, "base": {"b": refused, "a": ok}}, {"b": 1}
    )
    assert [(s.run, s.side, s.as_expected, s.clean) for s in found] == [
        ("b", "base", True, False),
        ("b", "head", True, False),
    ]
    assert diff.run_statuses({"base": {"a": ok}}, {}) == []
    assert diff.run_statuses({"base": {"a": ok}}, {"a": 1})[0].as_expected is False


@pytest.mark.parametrize(
    ("patterns", "named"),
    [
        (["no-such*"], ["no-such*"]),
        ([PHI, "no-such*"], ["no-such*"]),
        (["dead-1", PHI, "dead-2"], ["dead-1", "dead-2"]),
    ],
    ids=["one-dead", "live-and-dead", "two-dead"],
)
def test_a_pattern_that_matches_nothing_is_an_error_naming_it(
    content_sweep: dict[str, ModuleType],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    patterns: list[str],
    named: list[str],
) -> None:
    argv = ["--base", str(REPO), "--head", str(REPO), "--same-tree"]
    argv += ["--out", str(tmp_path / "o"), *NONE]
    for pattern in patterns:
        argv += ["--only", pattern]
    assert content_sweep["main"].main(argv) == 2
    error = capsys.readouterr().err
    assert error.startswith("ERROR: --only: no run matches ")
    for pattern in named:
        assert repr(pattern) in error
    assert PHI not in error
    assert not (tmp_path / "o" / "summary.md").exists()


def test_the_plan_raises_for_a_dead_pattern_whatever_the_others_match(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    run, corpus = content_sweep["_cs_run"], content_sweep["_cs_corpus"]
    cases = corpus.build_corpus(REPO, tmp_path)
    with pytest.raises(content_sweep["_cs_corpus"].SweepError, match="'zz'"):
        run.plan(cases, ["*", "zz"])
    assert run.plan(cases, ["merge-*"])[0][2] == "merge-fragments/default"
    with pytest.raises(corpus.SweepError, match="'x'"):
        run.plan([], ["x"])


def test_one_directory_given_as_both_trees_is_refused_unless_said(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    main = content_sweep["main"]
    spelt = REPO / "scripts" / ".."
    for head in (REPO, spelt):
        argv = ["--base", str(REPO), "--head", str(head), "--out", str(tmp_path / "x")]
        assert main.main(argv) == 2
        assert "--same-tree" in capsys.readouterr().err
    assert not (tmp_path / "x").exists()
    ends = {"base": (0, True), "head": (0, True)}
    assert _drive(content_sweep, monkeypatch, tmp_path / "ok", ends) == 0
    other = tmp_path / "other"
    (other / "src" / "pitloom").mkdir(parents=True)
    monkeypatch.setattr(main, "preflight", lambda tree, _where: str(tree.root))
    argv = ["--base", str(other), "--head", str(REPO), "--out", str(tmp_path / "y")]
    # Two trees: the pair is not refused.
    parsed = main._parser().parse_args(argv)  # pylint: disable=protected-access
    assert main.check_args(parsed) == []


_NET = "--network goes with none of --project, --dependencies, --outcome"
_SCRATCH = "--scratch-inputs goes only with --project or --dependencies"
_ONLY = (
    ": only the content-facts sweep reads it, not --project, --dependencies, "
    "--outcome or --remote"
)


@pytest.mark.parametrize(
    ("flags", "problem"),
    [
        (["--outcome", "--network"], _NET),
        (["--dependencies", "--network"], _NET),
        (["--project", "--network"], _NET),
        (["--scratch-inputs", "s"], _SCRATCH),
        (["--scratch-inputs", "s", "--outcome"], _SCRATCH),
        (["--scratch-inputs", "s", "--remote"], _SCRATCH),
        (["--scratch-inputs", "s", "--network"], _SCRATCH),
        (["--network"], None),
        (["--outcome", "--expect-diff"], "--expect-diff" + _ONLY),
        (["--remote", "--expect-shape-loss"], "--expect-shape-loss" + _ONLY),
        (["--project", "--expect-kinds", ""], "--expect-kinds" + _ONLY),
        (
            ["--dependencies", "--expect-writers", "W1", "--expect-diff"],
            "--expect-writers, --expect-diff" + _ONLY,
        ),
        (["--expect-kinds", "", "--expect-diff", "--expect-shape-loss"], None),
        (["--project", "--scratch-inputs", "s"], None),
        (["--dependencies", "--scratch-inputs", "s"], None),
    ],
    ids=lambda v: "-".join(v).replace("--", "") if isinstance(v, list) else None,
)
def test_a_flag_its_mode_does_not_read_is_refused_not_ignored(
    content_sweep: dict[str, ModuleType],
    tmp_path: Path,
    flags: list[str],
    problem: str | None,
) -> None:
    main = content_sweep["main"]
    argv = ["--base", str(REPO), "--same-tree", "--out", str(tmp_path / "o")]
    parsed = main._parser().parse_args(  # pylint: disable=protected-access
        [*argv, *flags]
    )
    assert main.check_args(parsed) == ([problem] if problem else [])


def test_the_writers_the_corpus_cannot_reach_are_said_on_every_run(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ends = {"base": (0, True), "head": (0, True)}
    assert _drive(content_sweep, monkeypatch, tmp_path / "o", ends) == 0
    error = capsys.readouterr().err
    assert "INFO: writer=W5 not reached: needs a Hugging Face Hub" in error
    assert "INFO: writer=W9 not reached: retired" in error
    assert "INFO: writer=W1 base_records=0 base_with_entry=0\n" in error


def test_a_writer_with_records_but_no_entry_is_missing(
    content_sweep: dict[str, ModuleType],
) -> None:
    writers = content_sweep["_cs_writers"]
    counts = {"W1": writers.WriterCount(3, 0), "W2": writers.WriterCount(3, 1)}
    assert writers.missing_writers(counts, ["W1", "W2"]) == ["W1"]


_PC, _SHA, _LOOM, _SIZE = (
    "parameter_count",
    "verifiedUsing.sha256",
    "loom-plain/default",
    "size",
)
_SUM = "Method: tensor_element_sum"
_NM = "Evidence: not_measured"
_W9 = "Source: downloaded file | Value: ab | Evidence: "
_CASES = [
    ("m/x", _PC, "count", "Source: s | Field: evidence", "unattributed"),
    ("m/x", _PC, "count", "Source: Hugging Face Hubs | " + _SUM, "W1"),
    ("m/x", _PC, "count", "stray words | " + _SUM, "W1"),
    ("m/x", _PC, "count", "Source: Hugging Face Hub | " + _SUM, "W5"),
    ("m/x", _PC, "count", f"Source: {HUB_API} | Basis: detected", "W5"),
    (_LOOM, _SHA, "digest", _NM, "unattributed"),
    (_LOOM, _SHA, "digest", "Source: f | Field: evidence log", "unattributed"),
    (_LOOM, "dataset_datasetSize", _SIZE, _NM + " | Reason: over-cap", "W8"),
    (_LOOM, _SHA, "digest", "Evidence: measured_stat", "unattributed"),
    ("m/x", _SHA, "digest", _NM + " | Reason: over-cap", "unattributed"),
    ("m/x", "dataset_datasetSize", _SIZE, "Evidence: measured_stat", "unattributed"),
    ("m/x", "sha256", "digest", "Evidence: measured_read", "unattributed"),
    ("m/x", "sha256", "digest", "Value: ab | " + _NM, "unattributed"),
    ("m/x", "sha256", "digest", _W9 + "declared", "W9"),
    ("m/x", _PC, "count", "Source: m | Method: lfs_pointer", "unattributed"),
]
_IDS = [
    "word-in-field", "hub-lookalike", "stray-words", "hub", "hub-claim", "no-reason",
    "word-in-text", "w8-size",
    "stat-on-hash", "w8-off-route", "stat-off-route", "w9-no-value", "w9-not-read",
    "w9-declared", "count-lfs",
]  # fmt: skip


@pytest.mark.parametrize(("run", "field", "kind", "text", "writer"), _CASES, ids=_IDS)
def test_a_writer_is_told_from_what_it_writes_not_from_a_word_in_the_text(
    content_sweep: dict[str, ModuleType],
    run: str,
    field: str,
    kind: str,
    text: str,
    writer: str,
) -> None:
    facts = content_sweep["_cs_facts"]
    fact = facts.Fact(run, EL, field, kind, "5", None, text)
    assert content_sweep["_cs_writers"].writer_of(fact) == writer
    as_annotation = fact._replace(annotation=text, comment=None)
    assert content_sweep["_cs_writers"].writer_of(as_annotation) == writer


def _created(*times: str) -> bytes:
    graph = [{"type": "CreationInfo", "created": t} for t in times]
    return json.dumps({"@graph": [*graph, {"type": "Tool"}]}).encode("ascii")


@pytest.mark.parametrize(
    ("sbom", "stray"),
    [
        (_created("2026-01-01T00:00:00Z"), None),
        (_created("2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z"), None),
        (_created("2026-01-01T00:00:00Z", "2026-12-08T06:57:23Z"), "06:57:23"),
        (_created("2026-12-08T06:57:23Z"), "06:57:23"),
        (b"{}", None),
        (b"not json", None),
        (None, None),
    ],
    ids=["pinned", "twice", "one-stray", "all-stray", "no-graph", "not-json", "none"],
)
def test_a_creation_time_that_is_not_the_pinned_one_fails_the_run(
    content_sweep: dict[str, ModuleType], sbom: bytes | None, stray: str | None
) -> None:
    run = content_sweep["_cs_run"]
    case = content_sweep["_cs_corpus"].Case("c", "model", REPO)
    assert content_sweep["_cs_constants"].PINNED_CREATED == "2026-01-01T00:00:00Z"
    if stray is None:
        run._require_pinned_time(case, "r/x", sbom)  # pylint: disable=W0212
        return
    with pytest.raises(sys.modules["_sweep_run"].SweepError, match=stray):
        run._require_pinned_time(case, "r/x", sbom)  # pylint: disable=W0212


def test_a_merge_may_keep_the_times_its_fragments_hold(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    folder = tmp_path / "frags"
    folder.mkdir()
    (folder / "a.json").write_bytes(_created("2026-03-01T10:00:00Z"))
    (folder / "bad.json").write_bytes(b"not json")
    run = content_sweep["_cs_run"]
    case = content_sweep["_cs_corpus"].Case("m", "merge", folder, True, (), False)
    kept = _created("2026-01-01T00:00:00Z", "2026-03-01T10:00:00Z")
    run._require_pinned_time(case, "m/default", kept)  # pylint: disable=W0212
    with pytest.raises(sys.modules["_sweep_run"].SweepError, match="06:57:23"):
        stray = _created("2026-03-01T10:00:00Z", "2026-12-08T06:57:23Z")
        run._require_pinned_time(case, "m/default", stray)  # pylint: disable=W0212


def test_the_pinned_time_is_the_epoch_every_run_gets(
    content_sweep: dict[str, ModuleType],
) -> None:
    constants = content_sweep["_cs_constants"]
    pinned = datetime.fromtimestamp(int(constants.EPOCH), timezone.utc)
    assert pinned.strftime("%Y-%m-%dT%H:%M:%SZ") == constants.PINNED_CREATED
    sweep_run = sys.modules["_sweep_run"]
    env = sweep_run.child_env(sweep_run.Tree("head", REPO), REPO / "net.log")
    assert env["SOURCE_DATE_EPOCH"] == constants.EPOCH


def test_a_run_whose_sbom_carries_the_clock_is_refused(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    run, sweep_run = content_sweep["_cs_run"], sys.modules["_sweep_run"]
    case = content_sweep["_cs_corpus"].Case("c", "model", tmp_path / "m.bin")
    setting = run.Setting(tmp_path / "out", tmp_path / "stage", tmp_path, 1)

    def writes_now(_command: Any, _env: Any, cwd: Path, _timeout: float) -> Any:
        (cwd / "sbom.json").write_bytes(_created("2026-12-08T06:57:23Z"))
        return 0, b"", b"", False

    monkeypatch.setattr(run, "execute", writes_now)
    with pytest.raises(sweep_run.SweepError, match="c/both-minimal: creation time"):
        tree = sweep_run.Tree("base", REPO)
        run.run_one(tree, (case, "both-minimal", "c/both-minimal"), setting)
