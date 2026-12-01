# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Model Provenance Kit report reader: every captured report as the kit
wrote it, and hostile shapes built here.

See also: :mod:`tests.enrich.provenance_kit.test_binding` and
:mod:`tests.enrich.provenance_kit.test_enricher`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import errno
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any

import pytest

from pitloom.enrich.provenance_kit import (
    _report,
    load_report,
    load_reports,
    read_report,
)
from pitloom.enrich.provenance_kit._report import (
    PROVENANCE_REPORT_MAX_BYTES,
    finding_provenance,
    read_run_report,
)
from pitloom.enrich.provenance_kit._shape import REPORT_ENTRIES_MAX
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import code_of
from tests._provenance_kit import CAPTURES, capture, capture_json

pytestmark = pytest.mark.platform

#: capture -> (kind, candidates, confirmed, (score key, spelling)).
_EXPECTED: dict[str, tuple[str, int, int, tuple[str, str | None]]] = {
    "compare-config-inconsistent.json": ("compare", 1, 0, ("tfv", "0.925")),
    "compare-finetune-confirmed.json": ("compare", 1, 1, ("pipeline_score", "0.8293")),
    "compare-local-folders.json": ("compare", 1, 1, ("voa", "0.0")),
    "compare-unrelated-not-matched.json": ("compare", 1, 0, ("nlf", None)),
    "scan-base-not-in-database.json": ("scan", 3, 0, ("wvc", "0.1638")),
    "scan-confirmed.json": ("scan", 3, 1, ("mfi_score", "1.0")),
    "scan-metadata-only.json": ("scan", 3, 0, ("eas", None)),
}


def _scan(**match: Any) -> dict[str, Any]:
    """A minimal scan report with one match."""
    return {
        "model_info": {"model_path": "acme/m"},
        "matches": [{"model_id": "gpt2", **match}],
    }


def _read(data: object) -> Any:
    return read_report(json.dumps(data).encode("utf-8"), "r.json")


def test_every_capture_is_covered() -> None:
    assert set(CAPTURES) == set(_EXPECTED)


@pytest.mark.parametrize("name", CAPTURES)
def test_a_capture_reads_as_stated(name: str) -> None:
    kind, count, confirmed, (key, spelling) = _EXPECTED[name]
    report = read_report(capture(name), f"reports/{name}")
    assert (report.kind, report.name, report.shown) == (kind, name, f"reports/{name}")
    assert report.sha256 == hashlib.sha256(capture(name)).hexdigest()
    assert len(report.candidates) == count  # every candidate, confirmed or not
    assert sum(c.confirmed for c in report.candidates) == confirmed
    assert report.candidates[0].scores[key] == spelling
    # Timing is left out: the capture holds it, the record does not.
    data = capture_json(name)
    timing = data.get("time_seconds", data.get("elapsed_ms"))
    assert timing is not None
    assert str(timing) not in repr(report)


_SCAN_SHA = "9e7bb626f5a639f5847af396fb04110bb8cae551fb53bd8c53e66ac89100fcbf"
_RUN_SHA = "c96122cdc5f04b90ae9cbd2c6a8b926ca268ae0877b9e68566128b6902e2b56f"


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        pytest.param(
            "1.2.0",
            "Source: Model Provenance Kit | Method: provenancekit scan m"
            " | Tool: cisco-ai-provenance-kit==1.2.0 | Value: sha256:" + _RUN_SHA,
            id="run-with-version",
        ),
        pytest.param(
            None,
            "Source: Model Provenance Kit | Method: provenancekit scan m"
            " | Value: sha256:" + _RUN_SHA,
            id="run-no-version-no-tool",
        ),
    ],
)
def test_a_run_s_provenance_string_is_pinned(
    version: str | None, expected: str
) -> None:
    run = read_run_report(
        capture("scan-confirmed.json"),
        "run",
        command="provenancekit scan m",
        version=version,
    )
    assert finding_provenance(run) == expected


def test_a_read_report_s_provenance_string_is_pinned() -> None:
    report = read_report(capture("scan-confirmed.json"), "reports/scan-confirmed.json")
    assert finding_provenance(report) == (
        "Source: Model Provenance Kit | File: scan-confirmed.json"
        " | Value: sha256:" + _SCAN_SHA
    )


def test_the_two_spellings_of_the_fingerprint_match_kind_are_one_field() -> None:
    scan = read_report(capture("scan-confirmed.json"), "s.json").candidates[0]
    compare = read_report(capture("compare-finetune-confirmed.json"), "c.json")
    assert scan.mfi_match == compare.candidates[0].mfi_match == "exact"
    assert scan.match_type == "exact_arch" and scan.other.family_id == (
        "openaicommunity--gpt"
    )
    assert compare.candidates[0].label == "High-Confidence Match"  # as stated
    assert compare.subjects == (
        "distilbert/distilgpt2",
        "bkwalsh/distilgpt2-finetuned-wikitext2",
    )


def test_model_info_and_config_entries_are_kept() -> None:
    scan = read_report(capture("scan-confirmed.json"), "s.json")
    assert scan.model_info is not None
    assert scan.model_info.architectures == ("GPT2LMHeadModel",)
    assert scan.model_info.num_parameters == 137022720
    assert scan.model_info.hidden_act is None  # null
    assert scan.model_info.has_weight_signals is True
    entries = read_report(capture("compare-config-inconsistent.json"), "c.json")
    assert [
        (e.field, e.declared, e.observed, e.model) for e in entries.config_inconsistent
    ] == [
        ("vocab_size", "32000", ("50257",), "tampered"),
        ("num_hidden_layers", "12", ("6",), "tampered"),
    ]


def test_an_unknown_verification_is_kept_and_never_confirmed() -> None:
    report = _read(
        _scan(
            provenance_decision="Confirmed Match",
            scores={"verification": "weights_agree_v2", "mfi_match_type": "new"},
            future_key={"nested": [1, 2]},  # an unknown key is ignored
        )
    )
    (candidate,) = report.candidates
    assert candidate.verification == "weights_agree_v2"
    assert candidate.mfi_match == "new"
    assert not candidate.confirmed


def _run_digest(folder: str, seconds: float, other: str = "acme/m") -> str:
    data = _scan(model_path=other)
    data["model_info"] = {"model_path": folder, "config": folder + "/config.json"}
    data["time_seconds"] = seconds
    raw = json.dumps(data).encode("utf-8")
    report = read_run_report(
        raw, "run", command="provenancekit scan m", version=None, folder=(folder, "m")
    )
    return report.sha256


def test_a_run_digest_holds_no_folder_location_and_no_timing() -> None:
    first = _run_digest("/a/m", 1.0)
    assert first == _run_digest("/elsewhere/deep/m", 2.5)
    # A sibling whose path only starts with the folder's is another path,
    # and a value that differs still tells.
    assert _run_digest("/a/m", 1.0, other="/a/m2") != _run_digest(
        "/a/m", 1.0, other="m2"
    )
    assert _run_digest("/a/m", 1.0, other="/a/m") != first


def test_a_byte_order_mark_is_read_past() -> None:
    raw = b"\xef\xbb\xbf" + capture("scan-confirmed.json")
    assert read_report(raw, "bom.json").candidates[0].confirmed


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        (b"not json", "json-malformed"),
        (b"[]", "json-malformed"),
        (b'{"model_a": "\xff"}', "json-malformed"),  # no UTF-8
        (b"[" * 100_000, "json-malformed"),  # too deep to parse
        (b"{}", "provenance-report-malformed"),
    ],
    ids=["text", "array", "not-utf8", "deep", "empty-object"],
)
def test_bytes_that_are_no_report_are_refused(raw: bytes, code: str) -> None:
    with pytest.raises(ValueError) as caught:
        read_report(raw, "bad.json")
    assert code_of(caught.value) == code
    assert "FILE=bad.json" in str(caught.value)


@pytest.mark.parametrize(
    ("data", "key"),
    [
        ({"model_a": 3, "model_b": "b", "scores": {}}, "model_a"),
        ({"model_a": "", "model_b": "b", "scores": {}}, "model_a"),
        ({"model_a": "a", "model_b": "b"}, "scores"),
        ({"model_a": "a", "model_b": "b", "scores": {"eas": "0.5"}}, "scores.eas"),
        (
            {"model_a": "a", "model_b": "b", "scores": {"verification": 1}},
            "scores.verification",
        ),
        ({"model_a": "a", "model_b": "b", "scores": {}, "signals": []}, "signals"),
        ({"model_info": {"model_path": "m"}, "matches": {}}, "matches"),
        ({"model_info": [], "matches": []}, "model_info"),
        ({"matches": []}, "model_info"),
        ({"model_info": {"model_path": "m"}, "matches": [3]}, "matches[0]"),
        (_scan(scores={"eas": True}), "matches[0].scores.eas"),
        (_scan(model_id=None), "matches[0].model_id"),
        (
            {"model_info": {"model_path": "m", "hidden_size": 1.5}, "matches": []},
            "model_info.hidden_size",
        ),
        (
            {"model_info": {"model_path": "m", "architectures": [1]}, "matches": []},
            "model_info.architectures",
        ),
        (
            {
                "model_info": {"model_path": "m", "has_weight_signals": "yes"},
                "matches": [],
            },
            "model_info.has_weight_signals",
        ),
        (
            {
                "model_info": {"model_path": "m", "tie_word_embeddings": 1},
                "matches": [],
            },
            "model_info.tie_word_embeddings",
        ),
        (
            {
                "model_info": {
                    "model_path": "m",
                    "config_inconsistent": [{"field": "x", "observed": 6}],
                },
                "matches": [],
            },
            "model_info.config_inconsistent[0].observed",
        ),
    ],
    ids=lambda v: v if isinstance(v, str) else None,
)
def test_a_value_of_the_wrong_type_names_its_key(data: object, key: str) -> None:
    with pytest.raises(ValueError) as caught:
        _read(data)
    assert code_of(caught.value) == "provenance-report-malformed"
    assert f"; {key} is missing or of the wrong type" in str(caught.value)


def test_a_hostile_matches_list_is_cut(caplog: pytest.LogCaptureFixture) -> None:
    data = {
        "model_info": {"model_path": "m"},
        "matches": [{"model_id": f"m{i}"} for i in range(REPORT_ENTRIES_MAX + 5)],
    }
    with caplog.at_level(logging.WARNING):
        report = _read(data)
    assert len(report.candidates) == REPORT_ENTRIES_MAX
    assert report.candidates[-1].other.model_id == f"m{REPORT_ENTRIES_MAX - 1}"
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert f"the first {REPORT_ENTRIES_MAX} of matches kept" in record.getMessage()


def test_text_in_ids_stays_text() -> None:
    """Control characters, a newline and ``|`` in an id are kept as stated
    (the writers of the SBOM and the messages escape them)."""
    hostile = "a|b\n\x1b[31m::error::"
    report = _read(_scan(model_id=hostile, family_name=hostile))
    assert report.candidates[0].other.model_id == hostile


def test_a_file_over_the_cap_is_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "big.json"
    with path.open("wb") as handle:
        handle.write(b"{")
        handle.truncate(PROVENANCE_REPORT_MAX_BYTES + 1)  # sparse
    with caplog.at_level(logging.WARNING):
        assert load_report(path) is None
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert "provenance-report cap; not read" in record.getMessage()


def test_a_file_at_the_cap_is_read(tmp_path: Path) -> None:
    raw = capture("scan-confirmed.json")
    path = tmp_path / "at-cap.json"
    path.write_bytes(raw + b" " * (PROVENANCE_REPORT_MAX_BYTES - len(raw)))
    assert os.path.getsize(path) == PROVENANCE_REPORT_MAX_BYTES
    report = load_report(path)
    assert report is not None and report.name == "at-cap.json"


@pytest.mark.parametrize("kind", ["missing", "directory"])
def test_a_report_that_is_no_file_is_not_found(tmp_path: Path, kind: str) -> None:
    path = tmp_path / "r.json"
    if kind == "directory":
        path.mkdir()
    with pytest.raises(FileNotFoundError) as caught:
        load_report(path)
    assert code_of(caught.value) == "input-not-found"


def test_a_lone_surrogate_is_written_as_text_numbers_kept(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """In a key and in strings: each as \\udXXX, said once; a number beside
    one is still a number (the score as spelt), and a malformed report
    says only its refusal."""
    data = _scan(
        family_name="\ud800",
        scores={"eas": 0.9181, "verification": "\udc00x"},
        **{"\ud800key": 1},
    )
    report = _read(data)
    (candidate,) = report.candidates
    assert candidate.other.family_name == "\\ud800"
    assert candidate.verification == "\\udc00x"
    assert candidate.scores["eas"] == "0.9181"
    codes = [getattr(r, CODE_ATTR, None) for r in caplog.records]
    assert codes == ["text-malformed"]
    caplog.clear()
    with pytest.raises(ValueError):
        _read({"model_info": {"model_path": "\ud800"}, "matches": "x"})
    assert [getattr(r, CODE_ATTR, None) for r in caplog.records] == []


def test_a_config_entry_s_values_are_kept_as_json_text() -> None:
    """A declared or observed list or object: its numbers as spelt (a huge
    or non-finite one too), its keys sorted, a ``|`` or a newline escaped
    by JSON, so one entry stays one line."""
    raw = (
        b'{"model_info": {"model_path": "m", "config_inconsistent": [{"field": "f",'
        b' "declared": {"b": [1, 2.50, 1e999, NaN, null], "a|b\\n": "x"},'
        b' "observed": [[1, "s"], {"k": null}, true, "t|u", -Infinity]}]},'
        b' "matches": []}'
    )
    report = read_report(raw, "r.json")
    (entry,) = report.config_inconsistent
    assert entry.declared == '{"a|b\\n":"x","b":[1,2.50,1e999,NaN,null]}'
    assert entry.observed == ('[1,"s"]', '{"k":null}', "true", '"t|u"', "-Infinity")
    assert "\n" not in (entry.declared or "")


def test_a_blank_declared_value_is_text_and_a_null_one_is_none() -> None:
    entries = _read(
        {
            "model_info": {
                "model_path": "m",
                "config_inconsistent": [
                    {"field": "a", "declared": None, "observed": []},
                    {"field": "b", "declared": "", "observed": [""]},
                ],
            },
            "matches": [],
        }
    ).config_inconsistent
    assert [(e.declared, e.observed) for e in entries] == [
        (None, ()),
        ('""', ('""',)),
    ]


def test_a_report_over_the_cap_is_left_out_of_the_reports_given(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    big = tmp_path / "big.json"
    with big.open("wb") as handle:
        handle.write(b"{")
        handle.truncate(PROVENANCE_REPORT_MAX_BYTES + 1)  # sparse
    good = tmp_path / "good.json"
    good.write_bytes(capture("scan-confirmed.json"))
    with caplog.at_level(logging.WARNING):
        reports = load_reports([big.name, good.name], base_dir=tmp_path)
    assert [r.name for r in reports] == ["good.json"]
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert "big.json" in record.getMessage()


@pytest.mark.parametrize(
    ("number", "exc_type", "code"),
    [
        (errno.ENOENT, FileNotFoundError, "input-not-found"),
        (errno.EIO, ValueError, "file-unreadable"),
    ],
    ids=["gone-since-the-look", "unreadable"],
)
def test_a_report_that_cannot_be_opened_is_said_by_why(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    number: int,
    exc_type: type[Exception],
    code: str,
) -> None:
    """It is a file when looked at, then the open fails."""
    path = tmp_path / "r.json"
    path.write_bytes(capture("scan-confirmed.json"))

    def fail(*_args: object, **_kwargs: object) -> None:
        raise OSError(number, "refused")

    monkeypatch.setattr(_report, "open", fail, raising=False)
    with pytest.raises(exc_type) as caught:
        load_report(path)
    assert code_of(caught.value) == code
