# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The content-facts sweep (``scripts/content_sweep``): the corpus (the
hostile folder is never listed), the runs, the report and the exit
codes, and one real run of this tree against itself.

See also: ``test_content_sweep.py`` (the facts and the diff).
"""

import json
import runpy
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "content_sweep"
PHI = "model-safetensors-phi-tiny-random.safetensors"


def _tree(root: Path, hostile: bool = True) -> Path:
    """A small checkout: two model formats, and a hostile folder with a
    file that must never be listed."""
    models = root / "tests" / "fixtures" / "aimodels"
    for fmt, name in (("gguf", "a.gguf"), ("onnx", "b.onnx"), ("onnx", "notes.md")):
        (models / fmt).mkdir(parents=True, exist_ok=True)
        (models / fmt / name).write_bytes(b"x")
    (models / "onnx" / ".gitkeep").write_bytes(b"")
    (models / "details").mkdir()
    (models / "details" / "gguf.md").write_bytes(b"doc")
    if hostile:
        (models / "hostile").mkdir()
        (models / "hostile" / "evil.pt").write_bytes(b"never")
    return root


def test_the_corpus_never_lists_the_hostile_folder(
    content_sweep: dict[str, ModuleType],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    corpus = content_sweep["_cs_corpus"]
    root = _tree(tmp_path / "root")
    listed: list[str] = []
    real = Path.iterdir

    def spy(self: Path) -> Any:
        listed.append(self.name)
        return real(self)

    monkeypatch.setattr(Path, "iterdir", spy)
    files = corpus.model_files(root)
    cases = corpus.build_corpus(root, None)
    assert [p.name for p in files] == ["a.gguf", "b.onnx"]
    assert [c.id for c in cases] == ["model-gguf-a.gguf", "model-onnx-b.onnx"]
    assert "hostile" not in listed
    assert not any("hostile" in str(case.source) for case in cases)


def test_the_weights_of_an_openvino_model_are_no_model_of_their_own(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    folder = tmp_path / "tests" / "fixtures" / "aimodels" / "openvino"
    folder.mkdir(parents=True)
    for name in ("m.xml", "m.bin", "alone.bin"):
        (folder / name).write_bytes(b"x")
    files = content_sweep["_cs_corpus"].model_files(tmp_path)
    assert [path.name for path in files] == ["alone.bin", "m.xml"]


def test_a_case_under_the_hostile_folder_is_refused(
    content_sweep: dict[str, ModuleType],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    corpus = content_sweep["_cs_corpus"]
    evil = Path("tests", "fixtures", "aimodels", "hostile", "evil.pt")
    monkeypatch.setattr(corpus, "model_files", lambda _root: [evil])
    with pytest.raises(corpus.SweepError, match="hostile"):
        corpus.build_corpus(tmp_path, None)


def test_no_checkout_means_no_models(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    assert content_sweep["_cs_corpus"].build_corpus(tmp_path, None) == []


def test_this_checkouts_corpus_is_complete_and_its_wheel_is_stable(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    corpus = content_sweep["_cs_corpus"]
    cases = corpus.build_corpus(REPO, tmp_path / "one")
    ids = [c.id for c in cases]
    assert ids == sorted(ids) and len(set(ids)) == len(ids)
    assert {
        PHI,
        "wheel-sweepdemo-0.1.0",
        "merge-fragments",
        "sdist-cachetools-7.1.8",
    } <= set(ids)
    assert {c.command for c in cases} == {
        "model",
        "project",
        "wheel",
        "merge",
        "loom",
    }
    assert not any("hostile" in str(c.source).casefold() for c in cases)
    assert not any(i.startswith("cap-") for i in ids)


def test_the_files_the_tool_writes_for_the_corpus_are_the_same_bytes(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    corpus = content_sweep["_cs_corpus"]
    for name in ("one", "two"):
        corpus.build_corpus(REPO, tmp_path / name)
    one = sorted(p.relative_to(tmp_path / "one") for p in (tmp_path / "one").rglob("*"))
    two = sorted(p.relative_to(tmp_path / "two") for p in (tmp_path / "two").rglob("*"))
    assert one == two
    assert {p.name for p in one} >= {"big.gguf", "weights.bin", "pyproject.toml"}
    for rel in one:
        if (tmp_path / "one" / rel).is_file():
            assert (tmp_path / "one" / rel).read_bytes() == (
                tmp_path / "two" / rel
            ).read_bytes()


def test_plan_names_each_run_by_case_and_config(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    run = content_sweep["_cs_run"]
    cases = content_sweep["_cs_corpus"].build_corpus(REPO, tmp_path)
    everything = run.plan(cases, ["*"])
    assert [r[2] for r in everything] == sorted(r[2] for r in everything)
    assert f"{PHI}/both-minimal" in {r[2] for r in everything}
    assert [r[2] for r in run.plan(cases, ["merge-*"])] == ["merge-fragments/default"]
    assert len(run.plan(cases, [PHI + "/*"])) == 4
    assert run.plan(cases, ["merge-*", PHI + "/both-full"])[-1][2].endswith("both-full")


def _sbom_bytes(count: str, annotation: str = "a", size: bool = True) -> bytes:
    pkg = "https://x/d#P-1"
    graph = [
        {
            "type": "ai_AIPackage",
            "spdxId": pkg,
            "verifiedUsing": [{"algorithm": "sha256", "hashValue": "aa"}],
            "ai_hyperparameter": [{"key": "parameters", "value": count}],
            **({"dataset_datasetSize": 7} if size else {}),
        },
        {
            "type": "Annotation",
            "subject": pkg,
            "statement": json.dumps(
                {
                    "kind": "fields",
                    "fields": {"parameter_count": {"source": annotation}},
                }
            ),
        },
    ]
    return json.dumps({"@graph": graph}).encode("ascii")


def _fake_runner(cs: dict[str, ModuleType], made: Mapping[str, bytes | None]) -> Any:
    """A ``run_tree`` that answers from *made* (tree label to SBOM)."""

    def run_tree(tree: Any, runs: list[Any], _setting: Any) -> dict[str, Any]:
        sbom = made[tree.label]
        return {r[2]: cs["_cs_diff"].RunFiles(0, b"", b"", sbom) for r in runs}

    return run_tree


def _main(
    cs: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    made: Mapping[str, bytes | None],
    *flags: str,
    name: str = "out",
) -> int:
    main = cs["main"]
    monkeypatch.setattr(main, "run_tree", _fake_runner(cs, made))
    monkeypatch.setattr(main, "preflight", lambda tree, _where: str(tree.root / "p"))
    argv = ["--base", str(REPO), "--head", str(REPO), "--same-tree"]
    argv += ["--out", str(tmp_path / name)]
    only = ["--only", PHI + "/both-minimal", "--expect-writers", ""]
    return int(main.main([*argv, *only, *flags]))


def test_identical_runs_exit_0_and_print_nothing(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    same = {"base": _sbom_bytes("5"), "head": _sbom_bytes("5")}
    assert _main(content_sweep, monkeypatch, tmp_path, same) == 0
    shown = capsys.readouterr()
    assert shown.out == ""
    assert "INFO: kind=count base_records=1 head_records=1" in shown.err
    assert "Result: identical" in (tmp_path / "out" / "summary.md").read_text("utf-8")


@pytest.mark.parametrize(
    ("head", "line"),
    [
        (_sbom_bytes("6"), "CHANGE=value-changed"),
        (_sbom_bytes("5", "b"), "CHANGE=provenance-changed"),
        (b'{"@graph": [{"type": "Tool"}]}', "CHANGE=record-lost"),
    ],
    ids=["value", "provenance", "lost"],
)
def test_a_difference_exits_1_unless_one_is_expected(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    head: bytes | None,
    line: str,
) -> None:
    made = {"base": _sbom_bytes("5"), "head": head}
    assert _main(content_sweep, monkeypatch, tmp_path, made) == 1
    shown = capsys.readouterr().out
    assert line in shown
    assert f"RUN={PHI}/both-minimal" in shown or line.startswith("LOST_INPUT")
    assert (
        _main(content_sweep, monkeypatch, tmp_path, made, "--expect-diff", name="o2")
        == 0
    )
    assert line in capsys.readouterr().out


def test_expecting_a_difference_that_is_not_there_warns(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    same = {"base": _sbom_bytes("5"), "head": _sbom_bytes("5")}
    assert _main(content_sweep, monkeypatch, tmp_path, same, "--expect-diff") == 0
    assert (
        "WARNING: --expect-diff was given but nothing differs"
        in capsys.readouterr().err
    )


def test_a_kind_with_no_base_record_fails_the_sweep(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    same = {
        "base": _sbom_bytes("5", size=False),
        "head": _sbom_bytes("5", size=False),
    }
    assert _main(content_sweep, monkeypatch, tmp_path, same) == 2
    assert "ERROR: no base record of kind size" in capsys.readouterr().err
    assert (
        _main(
            content_sweep,
            monkeypatch,
            tmp_path,
            same,
            "--expect-kinds",
            "digest,count",
            name="b",
        )
        == 0
    )
    graph = b'{"@graph": [{"type": "Tool"}]}'
    empty = {"base": graph, "head": graph}
    status = _main(
        content_sweep,
        monkeypatch,
        tmp_path,
        empty,
        "--expect-kinds",
        "digest",
        name="c",
    )
    assert status == 2
    assert "kind digest" in capsys.readouterr().err


def test_a_report_is_the_same_bytes_run_twice(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    made = {"base": _sbom_bytes("5"), "head": _sbom_bytes("6", "b")}
    outputs = []
    for name in ("one", "two"):
        _main(
            content_sweep,
            monkeypatch,
            tmp_path,
            made,
            "--expect-kinds",
            "digest",
            name=name,
        )
        folder = tmp_path / name
        files = sorted(p.name for p in folder.iterdir())
        outputs.append(
            (
                capsys.readouterr().out,
                [
                    (n, (folder / n).read_bytes())
                    for n in files
                    if (folder / n).is_file()
                ],
            )
        )
    assert outputs[0] == outputs[1]
    assert outputs[0][0] and len(outputs[0][1]) == 5


@pytest.mark.parametrize(
    "argv",
    [
        ["--base", "{none}", "--head", "{repo}"],
        ["--base", "{repo}", "--head", "{none}"],
        [
            "--base",
            "{repo}",
            "--head",
            "{repo}",
            "--same-tree",
            "--expect-kinds",
            "digest,weight",
        ],
        ["--base", "{repo}", "--head", "{repo}", "--same-tree", "--only", "no-such*"],
    ],
    ids=["no-base", "no-head", "unknown-kind", "no-run"],
)
def test_a_usage_error_exits_2(
    content_sweep: dict[str, ModuleType],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> None:
    given = [a.format(none=tmp_path / "none", repo=REPO) for a in argv]
    assert content_sweep["main"].main([*given, "--out", str(tmp_path / "out")]) == 2
    assert capsys.readouterr().err.startswith("ERROR: ")


def test_a_folder_that_is_not_empty_is_refused(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "old.txt").write_bytes(b"x")
    argv = ["--base", str(REPO), "--head", str(REPO), "--same-tree"]
    argv += ["--out", str(tmp_path / "out")]
    assert content_sweep["main"].main(argv) == 2
    assert (tmp_path / "out" / "old.txt").read_bytes() == b"x"


def test_a_tree_whose_pitloom_is_another_checkouts_is_refused(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    run, sweep_run = content_sweep["_cs_run"], sys.modules["_sweep_run"]
    (tmp_path / "src").mkdir()
    with pytest.raises(sweep_run.SweepError, match="not"):
        run.preflight(sweep_run.Tree("base", tmp_path), tmp_path)


def test_a_run_that_cannot_start_is_a_sweep_failure(
    content_sweep: dict[str, ModuleType],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, sweep_run = content_sweep["_cs_run"], sys.modules["_sweep_run"]
    case = content_sweep["_cs_corpus"].Case("c", "model", tmp_path / "m.bin")
    setting = run.Setting(tmp_path / "out", tmp_path / "stage", tmp_path, 1)

    def boom(*_a: Any, **_k: Any) -> None:
        raise OSError("cannot start")

    monkeypatch.setattr(run.subprocess, "Popen", boom)
    with pytest.raises(sweep_run.SweepError, match="c/both-minimal"):
        run.run_one(
            sweep_run.Tree("base", REPO),
            (case, "both-minimal", "c/both-minimal"),
            setting,
        )
    assert not (tmp_path / "out" / "base" / "c" / "both-minimal" / "work").exists()


def test_a_scrubbed_stream_loses_its_paths_and_keeps_bytes_it_cannot_read(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    run = content_sweep["_cs_run"]
    masks = [(str(tmp_path), "<corpus>")]
    said = f"at {tmp_path}/x\n".encode()
    scrubbed = run._scrub(said, masks)  # pylint: disable=protected-access
    assert scrubbed == b"at <corpus>/x\n"
    bad = b"\xff\xfe" + str(tmp_path).encode()
    assert run._scrub(bad, masks) == bad  # pylint: disable=protected-access


def test_the_tool_sweeps_this_tree_against_itself_and_finds_nothing(
    content_sweep: dict[str, ModuleType],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = tmp_path / "out"
    argv = ["--base", str(REPO), "--head", str(REPO), "--same-tree"]
    argv += ["--out", str(out), "--jobs", "2"]
    pointer = "model-lfs-pointer-bert-tiny/both-minimal"
    for pattern in (
        PHI + "/both-minimal",
        "merge-fragments/*",
        pointer,
        "loom-plain/*",
        "project-lfs-pointer/both-minimal",
        "model-gguf-array-over-bound/both-minimal",
    ):
        argv += ["--only", pattern]
    argv += ["--expect-writers", "W1,W3,W6,W7,W8"]
    assert content_sweep["main"].main(argv) == 0
    shown = capsys.readouterr()
    assert shown.out == ""
    assert "INFO: runs=6 " in shown.err
    summary = (out / "summary.md").read_text("utf-8")
    assert "Result: identical" in summary
    assert "<head>/src/pitloom/__init__.py" in summary
    saved = sorted(out.joinpath("base", PHI, "both-minimal").iterdir())
    assert [p.name for p in saved] == [
        "exit.txt",
        "sbom.json",
        "stderr.txt",
        "stdout.txt",
    ]
    for path in out.joinpath("head").rglob("*"):
        if path.is_file():
            data = path.read_bytes()
            assert str(REPO).encode() not in data
    refused = out / "base" / "model-lfs-pointer-bert-tiny" / "both-minimal"
    assert (refused / "exit.txt").read_bytes() == b"1"
    assert not (refused / "sbom.json").exists()
    assert b"[lfs-pointer]" in (refused / "stderr.txt").read_bytes()
    records = (out / "records-head.jsonl").read_text("ascii").splitlines()
    # "outcome": the GGUF over its array bound is read in part (``partial``).
    kinds = {json.loads(line)["kind"] for line in records}
    assert kinds == {"digest", "count", "size", "outcome"}


def test_a_stream_that_is_not_json_has_no_facts(
    content_sweep: dict[str, ModuleType],
) -> None:
    runs = {
        "a": content_sweep["_cs_diff"].RunFiles(0, b"", b"", b"not json"),
        "b": content_sweep["_cs_diff"].RunFiles(0, b"", b"", None),
    }
    assert content_sweep["main"]._facts(runs) == []  # pylint: disable=protected-access


def test_python_that_cannot_start_is_a_sweep_failure(
    content_sweep: dict[str, ModuleType],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sweep_run = sys.modules["_sweep_run"]

    def boom(*_a: Any, **_k: Any) -> None:
        raise OSError("no python")

    monkeypatch.setattr(content_sweep["_cs_run"].subprocess, "run", boom)
    with pytest.raises(sweep_run.SweepError, match="cannot start Python"):
        content_sweep["_cs_run"].preflight(sweep_run.Tree("head", REPO), tmp_path)


@pytest.mark.usefixtures("content_sweep")
def test_run_as_a_script_it_exits_with_its_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["content_sweep", "--help"])
    with pytest.raises(SystemExit) as stopped:
        runpy.run_path(str(SCRIPT / "__main__.py"), run_name="__main__")
    assert stopped.value.code == 0


def test_the_script_answers_help() -> None:
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--help"],
        capture_output=True,
        check=False,
        timeout=60,
    )
    assert done.returncode == 0
    assert b"--expect-diff" in done.stdout
