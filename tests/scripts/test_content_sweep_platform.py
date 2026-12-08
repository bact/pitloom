# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The content-facts sweep (``scripts/content_sweep``): an SBOM that is not
usable, the cases a platform leaves out and the shapes the guard then
expects, and shapes the head has lost (a run that times out:
``test_content_sweep_timeout.py``).

See also: ``test_content_sweep_guards.py`` (the run statuses and the
writers' words), ``test_content_sweep_writers.py`` (the guard by writer).
"""

import json
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform

REPO = Path(__file__).resolve().parents[2]
LOOM = "loom-plain/default"
PHI = "model-safetensors-phi-tiny-random.safetensors/both-minimal"
NONE = ["--expect-kinds", ""]
P = "https://x/d#P-"
OVER = ("verified_using", {"evidence": "not_measured", "reason": "over-cap"})
STAT = ("byte_size", {"evidence": "measured_stat", "source": "b"})
POINTER = ("verified_using", {"method": "lfs_pointer", "source": "p"})
UNREADABLE = (
    "verified_using",
    {"evidence": "not_measured", "reason": "file-unreadable"},
)
UNLISTABLE = (
    "verified_using",
    {"evidence": "not_measured", "reason": "dir-unlistable"},
)
MEASURED = ("properties.t.length", {"method": "array_length", "source": "g"})
DECLARED = (
    "properties.u.length",
    {"method": "array_length", "evidence": "declared", "source": "g"},
)
BAD = [
    b"",
    b"not json",
    b"[]",
    b"{}",
    b'{"@graph": []}',
    b'{"@graph": 1}',
    b"[" * 100000,
]
BAD_IDS = ["empty", "text", "list", "no-graph", "empty-graph", "graph-int", "deep"]


def _sbom(*entries: tuple[str, dict[str, Any]]) -> bytes:
    """An SBOM with one element for each provenance entry (key, entry)."""
    graph: list[dict[str, Any]] = []
    for number, (key, entry) in enumerate(entries):
        element: dict[str, Any] = {"type": "Package", "spdxId": f"{P}{number}"}
        if key == "byte_size":
            element["dataset_datasetSize"] = 7
        elif key == "verified_using":
            element["verifiedUsing"] = [{"algorithm": "sha256", "hashValue": "aa"}]
        statement = {"kind": "fields", "fields": {key: entry}}
        note = {"type": "Annotation", "subject": element["spdxId"]}
        graph += [element, {**note, "statement": json.dumps(statement)}]
    return json.dumps({"@graph": graph or [{"type": "Tool"}]}).encode("ascii")


# pylint: disable-next=too-many-arguments
def _drive(
    cs: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    out: Path,
    sboms: Mapping[str, bytes | None],
    *flags: str,
    only: tuple[str, ...] = (LOOM,),
    posix: bool = True,
    code: int = 0,
) -> int:
    """Run the tool on a fake that gives each tree the SBOM of *sboms*."""
    main = cs["main"]

    def run_tree(tree: Any, runs: list[Any], _setting: Any) -> dict[str, Any]:
        files = cs["_cs_diff"].RunFiles(code, b"", b"", sboms[tree.label])
        return {r[2]: files for r in runs}

    monkeypatch.setattr(main, "run_tree", run_tree)
    monkeypatch.setattr(main, "preflight", lambda tree, _where: str(tree.root))
    monkeypatch.setattr(main, "can_chmod", lambda: posix)
    argv = ["--base", str(REPO), "--head", str(REPO), "--same-tree", "--out", str(out)]
    for pattern in only:
        argv += ["--only", pattern]
    return int(main.main([*argv, *flags]))


@pytest.mark.parametrize(
    ("raw", "usable"),
    [
        (b'{"@graph": [1]}', True),
        (b'{"@graph": [{}], "x": 1}', True),
        *[(raw, False) for raw in BAD],
        (None, False),
    ],
    ids=["one", "extra-key", *BAD_IDS, "none"],
)
def test_what_a_usable_sbom_is(
    content_sweep: dict[str, ModuleType], raw: bytes | None, usable: bool
) -> None:
    found = content_sweep["_cs_facts"].usable_sbom(raw)
    assert (found is not None) is usable


@pytest.mark.parametrize("raw", BAD, ids=BAD_IDS)
@pytest.mark.parametrize(
    ("bad_sides", "sides"),
    [(("base", "head"), "base"), (("base",), "base"), (("head",), "head")],
    ids=["both", "base-only", "head-only"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_an_sbom_that_is_not_usable_is_an_unexpected_status_on_either_side(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    raw: bytes,
    bad_sides: tuple[str, ...],
    sides: str,
) -> None:
    good = _sbom(OVER)
    sboms = {label: raw if label in bad_sides else good for label in ("base", "head")}
    assert _drive(content_sweep, monkeypatch, tmp_path / "o", sboms, *NONE) == 2
    error = capsys.readouterr().err
    assert f"ERROR: run={LOOM} side={sides} exit=0 sbom=unusable" in error
    assert "Result: run failed" in (tmp_path / "o" / "summary.md").read_text("utf-8")


def test_a_failure_that_is_the_output_may_leave_junk_but_is_no_sbom(
    content_sweep: dict[str, ModuleType],
) -> None:
    diff = content_sweep["_cs_diff"]
    junk = diff.RunFiles(1, b"", b"", b"not json")
    found = diff.run_statuses({"base": {"m": junk}}, {"m": 1})
    assert [(s.sbom, s.as_expected) for s in found] == [("unusable", True)]


@pytest.mark.parametrize("posix", [True, False], ids=["posix", "windows"])
def test_the_cases_a_platform_skips_are_named(
    content_sweep: dict[str, ModuleType], tmp_path: Path, posix: bool
) -> None:
    corpus = content_sweep["_cs_corpus"]
    ids = [c.id for c in corpus.build_corpus(REPO, tmp_path, posix)]
    assert ("loom-posix" in ids) is posix
    assert set(corpus.skipped_cases(posix)) == (set() if posix else {"loom-posix"})


def test_the_shapes_expected_follow_the_cases_planned(
    content_sweep: dict[str, ModuleType],
) -> None:
    shapes = content_sweep["_cs_shapes"]
    plain = ["loom-plain", "model-gguf-stories260K.gguf"]
    windows = shapes.expected_shapes(plain, ["W7", "W8", "W3"])
    assert windows == [
        "W3:measured",
        "W7:lfs_pointer",
        "W8:measured_stat",
        "W8:not_measured/over-cap",
    ]
    posix = shapes.expected_shapes([*plain, "loom-posix"], ["W7", "W8", "W3"])
    assert set(posix) - set(windows) == {
        "W8:not_measured/file-unreadable",
        "W8:not_measured/dir-unlistable",
    }
    assert shapes.expected_shapes(plain, ["W1"]) == []
    declared = shapes.expected_shapes(["model-gguf-array-over-bound"], ["W3"])
    assert declared == ["W3:declared"]
    assert shapes.expected_shapes(plain + ["model-gguf-array-over-bound"], ["W3"]) == [
        "W3:declared",
        "W3:measured",
    ]
    assert shapes.uncovered_shapes(plain, ["loom-posix"], ["W8"]) == [
        "W8:not_measured/dir-unlistable",
        "W8:not_measured/file-unreadable",
    ]
    assert shapes.uncovered_shapes([*plain, "loom-posix"], ["loom-posix"], ["W8"]) == []


def test_each_shape_is_told_from_a_record(content_sweep: dict[str, ModuleType]) -> None:
    facts, shapes = content_sweep["_cs_facts"], content_sweep["_cs_shapes"]
    found = facts.facts_of(LOOM, json.loads(_sbom(OVER, STAT, POINTER, UNREADABLE)))
    assert shapes.shapes_of(found) == {
        "W8:not_measured/over-cap",
        "W8:measured_stat",
        "W7:lfs_pointer",
        "W8:not_measured/file-unreadable",
    }
    assert (
        shapes.shape_of(facts.Fact("m/x", P, "name", "count", None, None, None)) is None
    )
    gguf = facts.facts_of("model-gguf-a/x", json.loads(_sbom(MEASURED, DECLARED)))
    assert shapes.shapes_of(gguf) == {"W3:measured", "W3:declared"}
    fallback = facts.Fact("m/x", P, "parameter_count", "count", "5", "Method: x", None)
    assert shapes.shape_of(fallback) is None  # no writer for the method
    entry = facts.Fact(
        "m/x", P, "sha256", "digest", "1", "Value: a | Evidence: declared", None
    )
    assert shapes.shape_of(entry) == "W9:declared"


FULL = (OVER, STAT, POINTER)
WINDOWS_ENDS = {"base": _sbom(*FULL), "head": _sbom(*FULL)}


def test_on_windows_the_expectation_shrinks_openly(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    flags = ["--expect-writers", "W7,W8"]
    status = _drive(
        content_sweep, monkeypatch, tmp_path / "o", WINDOWS_ENDS, *NONE, *flags,
        only=("loom-*",), posix=False,
    )  # fmt: skip
    error = capsys.readouterr().err
    assert status == 0
    assert "INFO: case=loom-posix skipped: a file cannot be made unreadable" in error
    assert "INFO: shapes not covered on this platform: " in error
    assert "W8:not_measured/dir-unlistable, W8:not_measured/file-unreadable" in error
    summary = (tmp_path / "o" / "summary.md").read_text("utf-8")
    assert "## Cases skipped on this platform" in summary
    assert "- `loom-posix`: a file cannot be made unreadable" in summary


def test_on_posix_a_missing_shape_is_exit_2_and_a_present_one_passes(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    flags = ["--expect-writers", "W7,W8"]
    status = _drive(
        content_sweep,
        monkeypatch,
        tmp_path / "a",
        WINDOWS_ENDS,
        *NONE,
        *flags,
        only=("loom-*",),
    )
    error = capsys.readouterr().err
    assert status == 2
    assert "no base record of shape W8:not_measured/dir-unlistable" in error
    assert "W8:not_measured/file-unreadable" in error
    assert "case=loom-posix skipped" not in error
    every = _sbom(*FULL, UNREADABLE, UNLISTABLE)
    ends = {"base": every, "head": every}
    status = _drive(
        content_sweep,
        monkeypatch,
        tmp_path / "b",
        ends,
        *NONE,
        *flags,
        only=("loom-*",),
    )
    assert status == 0
    assert "shapes not covered" not in capsys.readouterr().err


def test_a_declared_array_length_is_a_shape_of_its_own(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    only = ("model-gguf-array-over-bound/*", "model-gguf-stories260K.gguf/*")
    flags = ["--expect-writers", "W3"]
    measured = {"base": _sbom(MEASURED), "head": _sbom(MEASURED)}
    status = _drive(
        content_sweep, monkeypatch, tmp_path / "a", measured, *NONE, *flags, only=only
    )
    assert status == 2
    assert "no base record of shape W3:declared" in capsys.readouterr().err
    both = _sbom(MEASURED, DECLARED)
    status = _drive(
        content_sweep, monkeypatch, tmp_path / "b", {"base": both, "head": both},
        *NONE, *flags, only=only,
    )  # fmt: skip
    assert status == 0


@pytest.mark.parametrize(
    ("flags", "status"),
    [
        ([], 1),
        (["--expect-diff"], 1),
        (["--expect-diff", "--expect-shape-loss"], 0),
        (["--expect-shape-loss"], 1),
    ],
    ids=["plain", "flip", "flip-with-loss-named", "loss-named-only"],
)
def test_a_shape_the_head_lost_is_reported_and_exit_0_needs_it_named(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    flags: list[str],
    status: int,
) -> None:
    ends = {"base": _sbom(OVER, STAT), "head": _sbom(OVER)}
    got = _drive(
        content_sweep, monkeypatch, tmp_path / "o", ends, *NONE,
        "--expect-writers", "", *flags,
    )  # fmt: skip
    error = capsys.readouterr().err
    assert got == status
    assert "INFO: shape lost on head: W8:measured_stat\n" in error
    assert "INFO: writer lost on head" not in error
    summary = (tmp_path / "o" / "summary.md").read_text("utf-8")
    assert "## Shapes lost on head\n\n- shape `W8:measured_stat`" in summary
    assert ("shapes of record lost on head" in error) is (
        status == 1 and "--expect-diff" in flags and "--expect-shape-loss" not in flags
    )


def test_a_writer_with_no_shape_left_on_the_head_is_named(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ends = {"base": _sbom(OVER, POINTER), "head": _sbom(OVER)}
    flags = ["--expect-writers", "", "--expect-diff", "--expect-shape-loss"]
    assert _drive(content_sweep, monkeypatch, tmp_path / "o", ends, *NONE, *flags) == 0
    error = capsys.readouterr().err
    assert "INFO: writer lost on head: W7\n" in error
    summary = (tmp_path / "o" / "summary.md").read_text("utf-8")
    assert "- writer W7: no shape left" in summary


def test_nothing_lost_says_none(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    ends = {"base": _sbom(OVER), "head": _sbom(OVER)}
    flags = ["--expect-writers", ""]
    assert _drive(content_sweep, monkeypatch, tmp_path / "o", ends, *NONE, *flags) == 0
    summary = (tmp_path / "o" / "summary.md").read_text("utf-8")
    assert "## Shapes lost on head\n\nNone." in summary
    assert "## Cases skipped on this platform\n\nNone." in summary


def test_a_timeout_is_never_the_expected_end(
    content_sweep: dict[str, ModuleType],
) -> None:
    status = content_sweep["_cs_diff"].RunStatus
    stopped = status("r", "base", 124, "no", 124, True)
    assert not stopped.as_expected and not stopped.clean
    assert status("r", "base", 124, "no", 124).as_expected
