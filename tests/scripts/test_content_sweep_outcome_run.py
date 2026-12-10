# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The outcome sweep's reader, runner and driver
(``scripts/content_sweep/_cs_outcome_*``): what a run leaves as records,
the runner's exit status, a case run in process and as a script.

See also: ``test_content_sweep_outcome.py`` (the class of a difference).
"""

from __future__ import annotations

import argparse
import json
import runpy
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

pytestmark = pytest.mark.platform  # runs a child process, writes files

_REPO = Path(__file__).resolve().parents[2]
_HEAD = "Source: m.gguf | Kind: artifact-content"
_REFUSED = (
    f"{_HEAD} | Outcome: refused | Reason: over-reader-model-limit | "
    "Note: GGUF header, byte limit 5"
)
_PARTIAL = (
    f"{_HEAD} | Outcome: partial | Reason: over-reader-field-limit | "
    "Note: name, character limit 16; per field, entry limit 3"
)
_FAILED = f"{_HEAD} | Outcome: failed | Reason: source-malformed"
_OUTCOME = "outcome/statement/ai_AIPackage/m.gguf"
_LINE = "line/WARNING: FORMAT=gguf FILE=m.gguf: larger than the 5-byte x cap; y"
_CLAIM = {"asserter": "originator", "basis": "declared", "source": "m.gguf"}


def _json(record: dict[str, Any], **more: Any) -> str:
    return json.dumps({**record, **more}, sort_keys=True)


def _note(subject: Any, statement: Any) -> dict[str, Any]:
    return {"type": "Annotation", "subject": subject, "statement": statement}


def _sbom() -> bytes:
    model = "https://x/d#M-1"
    fields = {
        "kind": "fields",
        "field": {"name": _CLAIM},
        "source_outcome": [_REFUSED],
    }
    run = {"kind": "run", "setting": {"model_reader": "all"}}
    comment = (
        "A note.\nSource outcome/1: " + _PARTIAL + "\n"
        "Metadata provenance/2: name: Source: m.gguf | Kind: artifact-content"
    )
    graph: list[Any] = [
        {"type": "ai_AIPackage", "spdxId": model, "comment": comment},
        {"type": "software_File", "spdxId": 7},
        "not an object",
        _note(model, json.dumps(fields)),
        _note(model, json.dumps(run)),
        _note(model, json.dumps({"kind": "run", "setting": "no map"})),
        _note(model, json.dumps({"kind": "fields", "source_outcome": "no list"})),
        _note(model, "not JSON"),
        _note(model, "[1]"),
        _note(model, 3),
    ]
    return json.dumps({"@graph": graph}).encode("ascii")


def test_the_records_of_a_run(mods: SimpleNamespace) -> None:
    found = mods.read.records(_sbom(), 0)
    rest = found.pop("rest")
    assert len(rest) == 64
    assert found == {
        "exit": "0",
        "sbom": "yes",
        "setting/model_reader": "all",
        "outcome/statement/ai_AIPackage/m.gguf": _REFUSED,
        "outcome/comment/ai_AIPackage/m.gguf": _PARTIAL,
        "entry/field/ai_AIPackage/name#0": _json(_CLAIM)
        .replace(", ", ",")
        .replace(": ", ":"),
        "entry/comment/2/ai_AIPackage/name#0": "Source: m.gguf | "
        "Kind: artifact-content",
    }
    assert mods.read.records(None, None) == {"exit": "None", "sbom": "no"}


def test_the_rest_ignores_provenance_and_nothing_else(mods: SimpleNamespace) -> None:
    """The digest of the rest is the same with another outcome, entry or
    setting, and another with one other byte."""
    one = mods.read.records(_sbom(), 0)["rest"]
    moved = _sbom().replace(b"refused", b"failed").replace(b"limit 16", b"limit 17")
    assert moved != _sbom()
    assert mods.read.records(moved, 0)["rest"] == one
    other = _sbom().replace(b"A note.", b"B note.")
    assert mods.read.records(other, 0)["rest"] != one


def test_stderr_lines_are_keyed_without_their_code(mods: SimpleNamespace) -> None:
    text = (
        "WARNING: FILE=/w/run/m.gguf: over [over-cap/reader-model-limit]\n"
        "INFO: wrote 3 elements\n"
        "INFO: wrote 3 elements\n"
        "Traceback (most recent call last):\n"
        "ERROR: FILE=/c/x: gone [input-not-found]\n"
    )
    masks = [("/w/run", "<work>"), ("/c", "<corpus>")]
    assert mods.read.stderr_records(text, masks) == {
        "line/WARNING: FILE=<work>/m.gguf: over": "over-cap/reader-model-limit",
        "line/INFO: wrote 3 elements": ",",
        "line/ERROR: FILE=<corpus>/x: gone": "input-not-found",
    }
    assert mods.read.outcome_source(_FAILED) == "m.gguf"


def test_compare_classifies_and_misses_no_outcome(mods: SimpleNamespace) -> None:
    base = {"exit": "0", _LINE: "over-cap"}
    head = {"exit": "0", _LINE: "over-cap/reader-model-limit", _OUTCOME: _REFUSED}
    found = mods.main.compare("M1/annotation", "M", base, head)
    assert [(f.key, f.cls) for f in found] == [
        (_LINE, "code-variant"),
        (_OUTCOME, "outcome-refused"),
    ]
    # A limit case that recorded no outcome on the head is a finding.
    (missing,) = mods.main.compare("M1/annotation", "M", {"exit": "0"}, {"exit": "0"})
    assert (missing.key, missing.cls) == ("outcome/none", "unexplained")
    assert not mods.main.compare(
        "c/annotation", "control", {"exit": "0"}, {"exit": "0"}
    )


def test_an_input_that_lost_every_record_is_listed(mods: SimpleNamespace) -> None:
    base = {
        "a": {"entry/x": "1"},
        "b": {"outcome/x": "1"},
        "c": {"exit": "0"},
        "d": {"entry/x": "1"},
    }
    head = {"a": {"exit": "0"}, "b": {"outcome/x": "2"}, "c": {}, "d": {"sbom": "no"}}
    assert mods.main.lost_inputs(base, head) == ["a", "d"]


def test_a_pattern_that_matches_no_run_is_an_error(mods: SimpleNamespace) -> None:
    runs = mods.main.plan(["M1-*/annotation"])
    assert runs == [
        ("M1-safetensors-header", "annotation", "M1-safetensors-header/annotation")
    ]
    assert len(mods.main.plan(["*"])) == 2 * len(mods.cases.CASES)
    with pytest.raises(Exception, match="no run matches 'nope'"):
        mods.main.plan(["*", "nope"])


def _args(out: Path, only: list[str] | None) -> argparse.Namespace:
    return argparse.Namespace(
        base=_REPO,
        head=_REPO,
        out=out,
        corpus_root=_REPO,
        only=only,
        jobs=1,
        timeout=60,
    )


def _canned(
    mods: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    base: dict[str, str],
    head: dict[str, str],
) -> None:
    """Make every run of a tree leave *base* or *head*, no process run."""

    def run_tree(
        label: str, _root: Path, runs: list[Any], _args: Any
    ) -> dict[str, dict[str, str]]:
        return {item[2]: dict(base if label == "base" else head) for item in runs}

    monkeypatch.setattr(mods.main, "_run_tree", run_tree)


@pytest.mark.parametrize(
    ("head", "only", "status", "said"),
    [
        ({"exit": "0"}, ["control-*"], 0, "0 unexplained, 0 inputs lost"),
        ({"exit": "1"}, ["control-*"], 1, "14 unexplained"),
        ({"exit": "0"}, None, 2, "no difference of the class setting-added"),
    ],
    ids=["same", "unexplained", "vacuous"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_exit_status_says_what_was_found(
    mods: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    head: dict[str, str],
    only: list[str] | None,
    status: int,
    said: str,
) -> None:
    _canned(mods, monkeypatch, {"exit": "0", "entry/x": "1"}, {**head, "entry/x": "1"})
    assert mods.main.sweep(_args(tmp_path / "out", only)) == status
    captured = capsys.readouterr()
    assert said in captured.err
    page = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
    assert "## Not proved by this sweep" in page
    assert all(f"- {text}" in page for text in mods.main.NOT_PROVED)
    rows = (tmp_path / "out" / "findings.jsonl").read_text(encoding="ascii")
    assert len(rows.splitlines()) == len(captured.out.splitlines())
    if status == 1:
        assert 'CHANGE=unexplained RUN=control-crfsuite/annotation KEY="exit"' in (
            captured.out
        )
        assert '`control-gguf/comment` `exit`: "0" -> "1"' in page


def test_a_lost_input_fails_the_sweep(
    mods: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _canned(mods, monkeypatch, {"entry/x": "1"}, {})
    assert mods.main.sweep(_args(tmp_path / "out", ["control-numpy/comment"])) == 1
    assert "ERROR: control-numpy/comment: lost every record" in capsys.readouterr().err
    page = (tmp_path / "out" / "summary.md").read_text(encoding="utf-8")
    assert "- `control-numpy/comment`" in page


def test_a_run_is_saved_and_read_back(
    mods: SimpleNamespace, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One real run on each side of one tree: the child reads the model,
    the files are kept by tree, and the same tree twice differs nowhere."""
    out = tmp_path / "out"
    assert mods.main.sweep(_args(out, ["control-numpy/annotation"])) == 0
    assert capsys.readouterr().out == ""
    for label in ("base", "head"):
        kept = out / label / "control-numpy.annotation"
        assert json.loads((kept / "sbom.json").read_bytes())["@graph"]
        assert (kept / "stderr.txt").is_file()
    assert not list((out / "work").iterdir())


def test_a_run_that_does_not_end_or_reaches_the_network_is_recorded(
    mods: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    tree = SimpleNamespace(label="head", root=_REPO)
    item = ("control-numpy", "annotation", "control-numpy/annotation")
    monkeypatch.setattr(mods.main, "child_env", lambda _tree, _log: {})

    def hangs(command: list[str], **kwargs: Any) -> None:
        (Path(kwargs["cwd"]) / "net.log").write_text("pypi.org\n", encoding="ascii")
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setattr(mods.main.subprocess, "run", hangs)
    found = mods.main.run_one(tree, item, tmp_path, (_REPO, 1.0))
    assert found == {"exit": "None", "sbom": "no", "network": "pypi.org\n"}


def test_the_driver_runs_a_case_in_this_process(
    mods: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "0")
    monkeypatch.setattr(sys, "argv", list(sys.argv))
    argv = [str(_REPO), "control-numpy", "comment", "full", "1767225600"]
    assert mods.driver.main(argv) == 0
    found = mods.read.records((tmp_path / "sbom.json").read_bytes(), 0)
    assert found["setting/reader_model_limit"] == "fixed"
    assert not [key for key in found if key.startswith("outcome/")]


def test_the_driver_is_a_script(
    mods: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "0")
    script = str(mods.driver.__file__)
    argv = [script, str(_REPO), "control-numpy", "annotation", "full", "1767225600"]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as done:
        runpy.run_path(script, run_name="__main__")
    assert done.value.code == 0
    assert (tmp_path / "sbom.json").is_file()


def test_a_plain_patch_sets_and_removes(mods: SimpleNamespace) -> None:
    target = SimpleNamespace(limit=5)
    patch = mods.cases.PlainPatch()
    patch.setattr(target, "limit", 1)
    assert target.limit == 1
    patch.delattr(target, "limit")
    assert not hasattr(target, "limit")


def test_the_main_entry_has_the_mode(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    main = content_sweep["main"]
    seen: list[argparse.Namespace] = []

    def sweep(args: argparse.Namespace) -> int:
        seen.append(args)
        return 0

    monkeypatch.setattr(main, "outcome_sweep", sweep)
    argv = [
        "--outcome",
        "--base",
        str(_REPO),
        "--same-tree",
        "--out",
        str(tmp_path / "o"),
    ]
    assert main.main(argv) == 0
    assert seen and seen[0].outcome


@pytest.mark.parametrize("flag", ["--project", "--dependencies", "--remote"])
def test_the_outcome_mode_goes_with_no_other_mode(
    content_sweep: dict[str, ModuleType],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    flag: str,
) -> None:
    out = tmp_path / "out"
    argv = ["--outcome", flag, "--base", str(_REPO), "--same-tree"]
    assert content_sweep["main"].main([*argv, "--out", str(out)]) == 2
    assert "--outcome goes with no other sweep mode" in capsys.readouterr().err
    assert not out.exists()
