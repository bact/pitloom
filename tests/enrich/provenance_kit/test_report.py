# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The reader of a Model Provenance Kit run's output: every captured
report as the kit wrote it, and hostile shapes built here. Output that is
no report is one ``WARNING:`` and nothing read, never an error.

See also: :mod:`tests.enrich.provenance_kit.test_enricher` (what a report
read becomes) and ``tests/fixtures/provenance-kit/README.md``.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from pitloom.core.kit_report import KitReport
from pitloom.enrich.provenance_kit._report import read_report
from pitloom.enrich.provenance_kit._shape import REPORT_ENTRIES_MAX
from pitloom.logging_config import CODE_ATTR
from tests._provenance_kit import CAPTURES, capture, capture_json

_MALFORMED = "provenance-report-malformed"
_SHOWN = "provenancekit scan m"

#: capture -> (kind, candidates, confirmed, same architecture, the scores
#: of the first candidate).
_EXPECTED: dict[str, tuple[str, int, int, int, dict[str, str | None]]] = {
    "compare-config-inconsistent.json": (
        "compare",
        1,
        0,
        0,
        {"pipeline_score": "1.0", "identity_score": "1.0", "mfi_score": "0.8351"},
    ),
    "compare-finetune-confirmed.json": (
        "compare",
        1,
        1,
        1,
        {"pipeline_score": "0.8293", "identity_score": "0.8293", "mfi_score": "1.0"},
    ),
    "compare-local-folders.json": ("compare", 1, 1, 1, {}),
    "compare-unrelated-not-matched.json": ("compare", 1, 0, 0, {}),
    "scan-base-not-in-database.json": ("scan", 3, 0, 0, {}),
    "scan-confirmed.json": (
        "scan",
        3,
        1,
        1,
        {"pipeline_score": "1.0", "identity_score": "1.0", "mfi_score": "1.0"},
    ),
    "scan-metadata-only.json": ("scan", 3, 0, 0, {}),
}


def _base(name: str) -> str | None:
    return "acme/base" if name.startswith("compare") else None


def _scan(**match: Any) -> dict[str, Any]:
    """A minimal scan report with one match."""
    return {
        "model_info": {"model_path": "acme/m"},
        "matches": [{"model_id": "gpt2", **match}],
    }


def _compare(**top: Any) -> dict[str, Any]:
    return {"model_a": "a", "model_b": "b", "scores": {}, **top}


def _read(data: object, *, base: str | None = None) -> KitReport | None:
    return read_report(json.dumps(data).encode("utf-8"), _SHOWN, base=base)


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str | None, str]]:
    return [
        (r.levelname, getattr(r, CODE_ATTR, None), r.getMessage())
        for r in caplog.records
        if r.levelno >= logging.INFO
    ]


def test_every_capture_is_covered() -> None:
    assert set(CAPTURES) == set(_EXPECTED)


@pytest.mark.parametrize("name", CAPTURES)
def test_a_capture_reads_as_stated(name: str, caplog: pytest.LogCaptureFixture) -> None:
    kind, count, confirmed, same, scores = _EXPECTED[name]
    report = read_report(capture(name), _SHOWN, base=_base(name))
    assert report is not None and _said(caplog) == []
    assert report.kind == kind
    assert len(report.candidates) == count  # every candidate, confirmed or not
    assert sum(c.confirmed for c in report.candidates) == confirmed
    assert sum(c.same_architecture for c in report.candidates) == same
    if scores:
        assert dict(report.candidates[0].scores) == scores
    # Timing is left out: the capture holds it, the record does not.
    data = capture_json(name)
    timing = data.get("time_seconds", data.get("elapsed_ms"))
    assert timing is not None and str(timing) not in repr(report)


def test_a_scan_names_each_match_and_a_compare_the_base_it_ran_against() -> None:
    scan = read_report(capture("scan-confirmed.json"), _SHOWN)
    assert scan is not None
    first = scan.candidates[0]
    assert (first.model_id, first.family_id) == ("gpt2", "openaicommunity--gpt")
    assert (first.mfi_match, first.verification, first.decision) == (
        "exact",
        "weights_agree",
        "Confirmed Match",
    )
    assert [c.not_matched for c in scan.candidates] == [False, True, True]
    compare = read_report(
        capture("compare-finetune-confirmed.json"), _SHOWN, base="acme/base"
    )
    assert compare is not None
    # The operands as typed (the model's folder among them) name nothing.
    (only,) = compare.candidates
    assert (only.model_id, only.family_id, only.mfi_match) == (
        "acme/base",
        None,
        "exact",
    )


def test_null_scores_are_kept_as_none_and_an_overlong_one_dropped() -> None:
    report = read_report(
        capture("compare-unrelated-not-matched.json"), _SHOWN, base="a/b"
    )
    assert report is not None
    assert set(report.candidates[0].scores) <= {
        "pipeline_score",
        "identity_score",
        "mfi_score",
    }
    raw = (
        b'{"model_info": {}, "matches": [{"model_id": "m", "scores": '
        b'{"pipeline_score": 0.' + b"9" * 40 + b', "identity_score": null, '
        b'"mfi_score": 0.50, "eas": 1}}]}'
    )
    crafted = read_report(raw, _SHOWN)
    assert crafted is not None
    assert dict(crafted.candidates[0].scores) == {
        "pipeline_score": None,
        "identity_score": None,
        "mfi_score": "0.50",  # as spelt
    }


def test_a_compare_s_scores_come_from_scores_before_signals() -> None:
    report = _read(
        _compare(
            scores={"pipeline_score": 0.5},
            signals={"pipeline_score": 9, "mfi_score": 1},
        ),
        base="a/b",
    )
    assert report is not None
    assert dict(report.candidates[0].scores) == {
        "pipeline_score": "0.5",
        "mfi_score": "1",
    }


def test_config_entries_are_kept_and_the_base_model_s_left_out() -> None:
    raw = capture("compare-config-inconsistent.json")
    entries = read_report(raw, _SHOWN, base="acme/base")
    assert entries is not None
    assert [
        (e.field, e.declared, e.observed, e.model) for e in entries.config_inconsistent
    ] == [
        ("vocab_size", "32000", ("50257",), "tampered"),
        ("num_hidden_layers", "12", ("6",), "tampered"),
    ]
    # An entry of the other side of the compare says nothing of this model.
    other = read_report(raw, _SHOWN, base="tampered")
    assert other is not None and not other.config_inconsistent


def test_an_unknown_verification_is_kept_and_never_confirmed() -> None:
    report = _read(
        _scan(
            provenance_decision="Confirmed Match",
            scores={"verification": "weights_agree_v2", "mfi_match_type": "new"},
            future_key={"nested": [1, 2]},  # an unknown key is ignored
        )
    )
    assert report is not None
    (candidate,) = report.candidates
    assert (candidate.verification, candidate.mfi_match) == ("weights_agree_v2", "new")
    assert not candidate.confirmed and not candidate.same_architecture


def test_a_byte_order_mark_is_read_past() -> None:
    report = read_report(b"\xef\xbb\xbf" + capture("scan-confirmed.json"), _SHOWN)
    assert report is not None and report.candidates[0].confirmed


@pytest.mark.parametrize(
    ("raw", "said"),
    [
        (b"not json", "output could not be parsed as JSON; "),
        (b'{"model_a": "\xff"}', "output could not be parsed as JSON; "),
        (b"[" * 100_000, "output could not be parsed as JSON; "),
        (b"[]", "output holds no JSON object at its top level; nothing read"),
        (b'"x"', "output holds no JSON object at its top level; nothing read"),
        (b"{}", "model_info is missing or of the wrong type; nothing read"),
    ],
    ids=["text", "not-utf8", "deep", "array", "string", "empty-object"],
)
def test_output_that_is_no_report_is_one_warning(
    raw: bytes, said: str, caplog: pytest.LogCaptureFixture
) -> None:
    assert read_report(raw, _SHOWN) is None
    ((level, code, line),) = _said(caplog)
    assert (level, code) == ("WARNING", _MALFORMED)
    assert line.startswith(f"FILE={_SHOWN}: ") and said in line


@pytest.mark.parametrize(
    ("data", "base", "key"),
    [
        (_compare(model_a=3), "b", "model_a"),
        (_compare(model_a=""), "b", "model_a"),
        (_compare(model_b=None), "b", "model_b"),
        ({"model_a": "a", "model_b": "b"}, "b", "scores"),
        (_compare(scores={"mfi_score": "0.5"}), "b", "scores.mfi_score"),
        (_compare(scores={"verification": 1}), "b", "scores.verification"),
        (_compare(signals=[]), "b", "signals"),
        (_compare(config_inconsistent={}), "b", "config_inconsistent"),
        ({"model_info": {}, "matches": {}}, None, "matches"),
        ({"model_info": {}}, None, "matches"),
        ({"model_info": [], "matches": []}, None, "model_info"),
        ({"model_info": {}, "matches": [3]}, None, "matches[0]"),
        (_scan(scores={"mfi_score": True}), None, "matches[0].scores.mfi_score"),
        (_scan(scores=[]), None, "matches[0].scores"),
        (_scan(model_id=None), None, "matches[0].model_id"),
        (_scan(model_id=" "), None, "matches[0].model_id"),
        (_scan(family_id=1), None, "matches[0].family_id"),
        (_scan(provenance_decision=[]), None, "matches[0].provenance_decision"),
        (
            {
                "model_info": {"config_inconsistent": [{"field": "x", "observed": 6}]},
                "matches": [],
            },
            None,
            "model_info.config_inconsistent[0].observed",
        ),
        (
            {"model_info": {"config_inconsistent": [{"observed": []}]}, "matches": []},
            None,
            "model_info.config_inconsistent[0].field",
        ),
        (
            {"model_info": {"config_inconsistent": [1]}, "matches": []},
            None,
            "model_info.config_inconsistent[0]",
        ),
    ],
    ids=lambda v: v if isinstance(v, str) else None,
)
def test_a_value_of_the_wrong_type_names_its_key(
    data: object, base: str | None, key: str, caplog: pytest.LogCaptureFixture
) -> None:
    assert _read(data, base=base) is None
    ((level, code, line),) = _said(caplog)
    assert (level, code) == ("WARNING", _MALFORMED)
    assert f"; {key} is missing or of the wrong type; nothing read" in line


def test_a_hostile_matches_list_is_cut(caplog: pytest.LogCaptureFixture) -> None:
    data = {
        "model_info": {},
        "matches": [{"model_id": f"m{i}"} for i in range(REPORT_ENTRIES_MAX + 5)],
    }
    report = _read(data)
    assert report is not None and len(report.candidates) == REPORT_ENTRIES_MAX
    assert report.candidates[-1].model_id == f"m{REPORT_ENTRIES_MAX - 1}"
    ((level, code, line),) = _said(caplog)
    assert (level, code) == ("WARNING", "over-cap")
    assert f"the first {REPORT_ENTRIES_MAX} of matches kept" in line


def test_text_in_ids_stays_text() -> None:
    """Control characters, a newline and ``|`` in an id are kept as stated:
    the enricher refuses a name that is no Hub id, and the writers of the
    SBOM and the messages escape the rest."""
    hostile = "a|b\n\x1b[31m::error::"
    report = _read(_scan(model_id=hostile, family_id=hostile))
    assert report is not None
    assert report.candidates[0].model_id == hostile


def test_a_lone_surrogate_is_written_as_text_numbers_kept(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """In a key and in strings: each as \\udXXX, said once; a number beside
    one is still a number (the score as spelt), and output that is no
    report says only its refusal."""
    data = _scan(
        family_id="\ud800",
        scores={"mfi_score": 0.9181, "verification": "\udc00x"},
        **{"\ud800key": 1},
    )
    report = _read(data)
    assert report is not None
    (candidate,) = report.candidates
    assert (candidate.family_id, candidate.verification) == ("\\ud800", "\\udc00x")
    assert candidate.scores["mfi_score"] == "0.9181"
    assert [code for _, code, _ in _said(caplog)] == ["text-malformed"]
    caplog.clear()
    assert _read({"model_info": {"model_path": "\ud800"}, "matches": "x"}) is None
    assert [code for _, code, _ in _said(caplog)] == [_MALFORMED]


def test_a_config_entry_s_values_are_kept_as_json_text() -> None:
    """A declared or observed list or object: its numbers as spelt (a huge
    or non-finite one too), its keys sorted, a ``|`` or a newline escaped
    by JSON, so one entry stays one line; ``null`` declared is none."""
    raw = (
        b'{"model_info": {"config_inconsistent": [{"field": "f",'
        b' "declared": {"b": [1, 2.50, 1e999, NaN, null], "a|b\\n": "x"},'
        b' "observed": [[1, "s"], {"k": null}, true, "t|u", -Infinity]},'
        b' {"field": "a", "declared": null, "observed": []},'
        b' {"field": "b", "declared": "", "observed": [""]}]},'
        b' "matches": []}'
    )
    report = read_report(raw, _SHOWN)
    assert report is not None
    first, null, blank = report.config_inconsistent
    assert first.declared == '{"a|b\\n":"x","b":[1,2.50,1e999,NaN,null]}'
    assert first.observed == ('[1,"s"]', '{"k":null}', "true", '"t|u"', "-Infinity")
    assert (null.declared, null.observed) == (None, ())
    assert (blank.declared, blank.observed) == ('""', ('""',))
