# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The content-facts sweep (``scripts/content_sweep``) by writer: which
writer of the plan a record is told to come from, the guard that fails a
sweep whose corpus reaches no record with an entry for a writer expected,
and the files and the loom driver the corpus builds for the writers.

See also: ``test_content_sweep.py`` (the facts and the diff),
``test_content_sweep_run.py`` (the corpus, the runs, the exit codes).
"""

import importlib.util
import itertools
import json
import os
import runpy
import struct
import sys
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

pytestmark = pytest.mark.platform

REPO = Path(__file__).resolve().parents[2]
DRIVER = REPO / "scripts" / "content_sweep" / "_cs_loom_driver.py"
CAN_CHMOD = os.name == "posix" and getattr(os, "geteuid", lambda: 1)() != 0
EL = "https://x/d#P-1"
EPOCH = "1767225600"  # 2026-01-01T00:00:00Z, as the sweep pins it


def _fact(cs: dict[str, ModuleType], run: str, field: str, kind: str, **kw: Any) -> Any:
    entries = {"value": "5", "annotation": None, "comment": None, **kw}
    return cs["_cs_facts"].Fact(
        run,
        EL,
        field,
        kind,
        entries["value"],
        entries["annotation"],
        entries["comment"],
    )


_PC, _SHA, _LOOM = "parameter_count", "verifiedUsing.sha256", "loom-plain/default"
_ARCH, _LEN = "properties.archive_member_count", "properties.t.length"
_HUB = "Source: Hugging Face Hub | Method: tensor_element_sum"
_HASH, _SIZE = "digest", "size"
_W9 = "Source: downloaded file | Value: ab | Evidence: measured_read"
_NOT_MEASURED = '{"evidence":"not_measured","reason":"over-cap"}'
_CASES = [
    ("m/x", _PC, "count", '{"method":"tensor_element_sum"}', "W1"),
    ("m/x", _PC, "count", _HUB, "W5"),
    ("m/x", _PC, "count", "Method: one_weight_per_feature", "W2"),
    ("m/x", _PC, "count", "Method: other", "unattributed"),
    ("m/x", _LEN, "count", "Method: array_length | Evidence: declared", "W3"),
    ("m/x", _LEN, "count", "Method: other", "unattributed"),
    ("m/x", _ARCH, "count", "Method: member_count", "W4"),
    ("m/x", _ARCH, "count", "Method: other", "unattributed"),
    ("m/x", "properties.GGUF.kv_count", "count", "Field: kv", "unattributed"),
    ("project-p/x", _SHA, _HASH, "Method: lfs_pointer", "W6"),
    (_LOOM, _SHA, _HASH, "Method: lfs_pointer", "W7"),
    ("m/x", "sha256_declared", _HASH, _W9, "W9"),
    (_LOOM, "verifiedUsing", _HASH, _NOT_MEASURED, "W8"),
    (_LOOM, "dataset_datasetSize", _SIZE, "Evidence: measured_stat", "W8"),
    ("m/x", _SHA, _HASH, "Source: f", "unattributed"),
]
_IDS = [
    "w1", "w5", "w2", "param-other", "w3", "length-other", "w4", "member-other",
    "kv-count", "w6", "w7", "w9", "w8-hash", "w8-size", "hash-other",
]  # fmt: skip


@pytest.mark.parametrize(("run", "field", "kind", "text", "writer"), _CASES, ids=_IDS)
def test_the_writer_is_told_from_the_field_the_words_and_the_route(
    content_sweep: dict[str, ModuleType],
    run: str,
    field: str,
    kind: str,
    text: str,
    writer: str,
) -> None:
    writers = content_sweep["_cs_writers"]
    for form in ("annotation", "comment"):
        fact = _fact(content_sweep, run, field, kind, **{form: text})
        assert writers.writer_of(fact) == writer


def test_a_record_with_no_entry_has_no_writer(
    content_sweep: dict[str, ModuleType],
) -> None:
    fact = _fact(content_sweep, "m/x", "parameter_count", "count")
    assert content_sweep["_cs_writers"].writer_of(fact) == "no-entry"


def test_writers_are_counted_with_and_without_an_entry(
    content_sweep: dict[str, ModuleType],
) -> None:
    writers = content_sweep["_cs_writers"]
    facts = [
        _fact(
            content_sweep, "r", _PC, "count", annotation="Method: tensor_element_sum"
        ),
        _fact(content_sweep, "s", _PC, "count", comment="Method: tensor_element_sum"),
        _fact(content_sweep, "t", _SHA, _HASH),
    ]
    counts = writers.writer_counts(facts)
    assert tuple(counts) == (
        *writers.WRITERS,
        "no-entry",
        "unattributed",
        "source-outcome",
    )
    assert counts["W1"] == (2, 2)
    assert counts["no-entry"] == (1, 0)
    assert counts["W8"] == (0, 0)
    assert writers.missing_writers(counts, ["W1", "W8", "W3"]) == ["W8", "W3"]
    assert writers.missing_writers(counts, ["W1", "W99"]) == ["W99"]


def test_the_writers_the_corpus_cannot_reach_have_a_reason_and_the_rest_a_case(
    content_sweep: dict[str, ModuleType],
) -> None:
    writers = content_sweep["_cs_writers"]
    assert [w for w, case in writers.REACHED_BY.items() if case is None] == list(
        writers.UNREACHABLE
    )
    assert set(writers.DEFAULT_EXPECTED) == set(writers.WRITERS) - {"W5", "W9"}
    assert writers.WRITERS == tuple(f"W{n}" for n in range(1, 10))


def _sbom(method: str | None, size: bool = True) -> bytes:
    """An SBOM with a digest, a size and a count whose entry names *method*
    (none: an entry with no method)."""
    entry = {"source": "m"} if method is None else {"method": method, "source": "m"}
    element = {
        "type": "ai_AIPackage",
        "spdxId": EL,
        "verifiedUsing": [{"algorithm": "sha256", "hashValue": "aa"}],
        "ai_hyperparameter": [{"key": "parameters", "value": "5"}],
        **({"dataset_datasetSize": 7} if size else {}),
    }
    note = {
        "type": "Annotation",
        "subject": EL,
        "statement": json.dumps(
            {"kind": "fields", "fields": {"parameter_count": entry}}
        ),
    }
    return json.dumps({"@graph": [element, note]}).encode("ascii")


def _sweep(
    cs: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    sbom: bytes,
    *flags: str,
) -> int:
    main = cs["main"]

    def run_tree(_tree: Any, runs: list[Any], _setting: Any) -> dict[str, Any]:
        return {r[2]: cs["_cs_diff"].RunFiles(0, b"", b"", sbom) for r in runs}

    monkeypatch.setattr(main, "run_tree", run_tree)
    monkeypatch.setattr(main, "preflight", lambda tree, _where: str(tree.root))
    name = f"out{len(list(tmp_path.iterdir()))}"
    argv = ["--base", str(REPO), "--head", str(REPO), "--same-tree"]
    argv += ["--out", str(tmp_path / name)]
    only = ["--only", "model-safetensors-phi-tiny-random.safetensors/both-minimal"]
    return int(main.main([*argv, *only, *flags]))


@pytest.mark.parametrize(
    ("method", "writers", "status"),
    [
        ("tensor_element_sum", "W1", 0),
        ("tensor_element_sum", "W1,W3", 2),
        (None, "W1", 2),
        ("tensor_element_sum", "", 0),
        ("tensor_element_sum", "W1,W10", 2),
    ],
    ids=["reached", "one-of-two-missing", "no-method", "none-expected", "unknown"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_writer_expected_needs_a_record_with_an_entry_on_the_base_side(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    method: str | None,
    writers: str,
    status: int,
) -> None:
    flags = ["--expect-writers", writers]
    assert _sweep(content_sweep, monkeypatch, tmp_path, _sbom(method), *flags) == status
    error = capsys.readouterr().err
    assert ("ERROR: " in error) is (status == 2)
    if writers == "W1,W3":
        assert "entry for writer W3: " in error
        assert "W1" not in "".join(
            x for x in error.splitlines() if x.startswith("ERROR")
        )


def test_a_writer_with_a_record_but_no_entry_is_still_missing(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    bare = json.dumps(json.loads(_sbom("tensor_element_sum"))["@graph"][:1])
    sbom = ('{"@graph": ' + bare + "}").encode("ascii")
    status = _sweep(
        content_sweep, monkeypatch, tmp_path, sbom, "--expect-writers", "W1"
    )
    assert status == 2
    assert (
        "no base record with a provenance entry for writer W1"
        in capsys.readouterr().err
    )


def test_the_default_expects_every_writer_the_corpus_reaches(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    status = _sweep(content_sweep, monkeypatch, tmp_path, _sbom("tensor_element_sum"))
    assert status == 2
    assert "writer W2, W3, W4, W6, W7, W8" in capsys.readouterr().err
    assert (tmp_path / "out0" / "summary.md").is_file()  # written before the guard


def test_the_summary_tells_each_writer_and_those_it_cannot_reach(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    sbom = _sbom("tensor_element_sum")
    assert (
        _sweep(content_sweep, monkeypatch, tmp_path, sbom, "--expect-writers", "W1")
        == 0
    )
    text = (tmp_path / "out0" / "summary.md").read_text("utf-8")
    assert "| W1 | " in text and "| 1 | 1 | 1 | 1 |" in text
    assert "| W5 | not reached | 0 | 0 | 0 | 0 |" in text
    assert "Writers the corpus cannot reach:" in text
    assert "- W5: needs a Hugging Face Hub" in text
    assert "- W9: retired" in text
    assert "`unattributed` (0 on the base side)" in text


def test_the_wheel_the_project_and_the_gguf_file_are_built_to_a_pattern(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    syn = content_sweep["_cs_synthetic"]
    wheel = syn.wheel_bytes(b"model")
    assert wheel == syn.wheel_bytes(b"model") != syn.wheel_bytes(b"other")
    path = tmp_path / "w.whl"
    path.write_bytes(wheel)
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert names[1] == "sweepdemo/model.safetensors"
        assert names[-1] == "sweepdemo-0.1.0.dist-info/RECORD"
        assert {i.date_time for i in archive.infolist()} == {(2026, 1, 1, 0, 0, 0)}
        assert b"model.safetensors,sha256=" in archive.read(names[-1])
    project = syn.lfs_project(tmp_path / "p", b"pointer text")
    assert (project / "src" / "lfsdemo" / "weights.bin").read_bytes() == b"pointer text"
    assert b"hatchling" in (project / "pyproject.toml").read_bytes()
    big = syn.gguf_over_bound(tmp_path / "big.gguf")
    head = big.read_bytes()[:50]
    assert head[:4] == b"GGUF"
    assert struct.unpack("<IQQ", head[4:24]) == (3, 0, 1)
    assert big.stat().st_size == 24 + 8 + 7 + 16 + 8 * 4_194_305


@pytest.mark.parametrize(
    ("name", "euid", "expected"),
    [("nt", None, False), ("posix", 0, False), ("posix", 1000, True)],
    ids=["windows", "root", "user"],
)
def test_a_file_is_made_unreadable_only_where_that_holds(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    euid: int | None,
    expected: bool,
) -> None:
    corpus = content_sweep["_cs_corpus"]
    fake = SimpleNamespace(name=name)
    if euid is not None:
        fake.geteuid = lambda: euid
    monkeypatch.setattr(corpus, "os", fake)
    assert corpus.can_chmod() is expected


@pytest.mark.parametrize("allowed", [True, False], ids=["posix", "windows"])
def test_the_loom_cases_follow_what_the_system_allows(
    content_sweep: dict[str, ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    allowed: bool,
) -> None:
    corpus = content_sweep["_cs_corpus"]
    monkeypatch.setattr(corpus, "can_chmod", lambda: allowed)
    ids = [c.id for c in corpus.build_corpus(REPO, tmp_path) if c.command == "loom"]
    assert ids == (["loom-plain", "loom-posix"] if allowed else ["loom-plain"])


def _driver() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_cs_loom_driver_under_test", DRIVER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _moving_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    """The clock the fragment's creation time falls back to, later by an
    hour at every call: a run not pinned to ``SOURCE_DATE_EPOCH`` differs."""
    from pitloom.assemble.spdx3 import creation_info  # pylint: disable=C0415

    ticks = itertools.count()
    monkeypatch.setattr(
        creation_info,
        "spdx3_utc_now",
        lambda: (
            datetime(2026, 12, 8, tzinfo=timezone.utc) + timedelta(hours=next(ticks))
        ),
    )


def _drive(mode: str, folder: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    from pitloom import _loom_active_run  # pylint: disable=import-outside-toplevel

    monkeypatch.setattr(_loom_active_run, "uuid4", uuid.uuid4)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1")  # the driver sets it; restored
    _moving_clock(monkeypatch)
    folder.mkdir()
    monkeypatch.chdir(folder)
    try:
        assert _driver().main([str(REPO), mode, EPOCH]) == 0
    finally:
        sys.modules.pop("_cs_loom_driver_under_test", None)
    loaded: dict[str, Any] = json.loads((folder / "sbom.json").read_bytes())
    return loaded


def _entries(sbom: dict[str, Any]) -> dict[str, str]:
    """Subject name to the statements of its fields Annotations."""
    names = {e.get("spdxId"): e.get("name", "") for e in sbom["@graph"]}
    return {
        names[e["subject"]]: e["statement"]
        for e in sbom["@graph"]
        if e.get("type") == "Annotation" and "verified_using" in e["statement"]
    }


def test_the_loom_driver_writes_the_same_bytes_and_reaches_w7_and_w8(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    first = _drive("plain", tmp_path / "a", monkeypatch)
    second = _drive("plain", tmp_path / "b", monkeypatch)
    assert (tmp_path / "a" / "sbom.json").read_bytes() == (
        tmp_path / "b" / "sbom.json"
    ).read_bytes()
    entries = _entries(first)
    assert second == first
    assert '"technique":"pointer-oid"' in entries["pointer.parquet"]
    assert '"technique":"pointer-oid"' in entries["pointer"]
    assert '"reason":"over-dataset-hash-size"' in entries["big.bin"]
    assert '"technique":"file-stat"' in entries["big.bin"]
    assert '"technique":"content-hash"' in entries["data.csv"]
    assert '"tool":"pitloom.loom"' in entries["data.csv"]
    for folder in ("a", "b"):
        text = (tmp_path / folder / "sbom.json").read_text("utf-8")
        assert '"created": "2026-01-01T00:00:00Z"' in text


@pytest.mark.skipif(not CAN_CHMOD, reason="a file cannot be made unreadable here")
def test_the_loom_driver_in_posix_mode_leaves_files_it_may_not_read(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    entries = _entries(_drive("posix", tmp_path / "p", monkeypatch))
    assert '"reason":"file-unreadable"' in entries["secret.bin"]
    assert '"reason":"dir-unlistable"' in entries["sealed"]
    assert (tmp_path / "p" / "secret.bin").stat().st_mode & 0o600 == 0o600
    assert (tmp_path / "p" / "sealed").stat().st_mode & 0o700 == 0o700


def test_a_checkout_without_the_wheel_model_or_the_pointer_has_no_such_cases(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    models = tmp_path / "root" / "tests" / "fixtures" / "aimodels" / "gguf"
    models.mkdir(parents=True)
    (models / "a.gguf").write_bytes(b"x")
    ids = [
        c.id
        for c in content_sweep["_cs_corpus"].build_corpus(
            tmp_path / "root", tmp_path / "stage"
        )
    ]
    assert not [i for i in ids if i.startswith(("wheel-", "project-lfs"))]
    assert {"model-gguf-a.gguf", "model-gguf-array-over-bound", "loom-plain"} <= set(
        ids
    )


def test_the_loom_driver_runs_as_a_script(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from pitloom import _loom_active_run  # pylint: disable=import-outside-toplevel

    monkeypatch.setattr(_loom_active_run, "uuid4", uuid.uuid4)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", [str(DRIVER), str(REPO), "plain", EPOCH])
    with pytest.raises(SystemExit) as stopped:
        runpy.run_path(str(DRIVER), run_name="__main__")
    assert stopped.value.code == 0
    assert (tmp_path / "sbom.json").is_file()
