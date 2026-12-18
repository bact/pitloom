# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What bounds the read of a Model Provenance Kit report, whatever a
hostile one holds: its nesting (refused past a fixed depth, checked
without recursion, so no walk runs out of stack), its numbers (a
non-finite one is no score) and its lists (cut, said once).

See also: :mod:`tests.enrich.provenance_kit.test_report` (the shapes).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging

import pytest

from pitloom.core.kit_report import KitReport
from pitloom.enrich.provenance_kit import _report
from pitloom.enrich.provenance_kit._report import read_report
from pitloom.enrich.provenance_kit._shape import (
    REPORT_DEPTH_MAX,
    REPORT_ENTRIES_MAX,
    SCAN_MATCHES_MAX,
)
from pitloom.logging_config import CODE_ATTR

_MALFORMED = "provenance-report-malformed"
_SHOWN = "provenancekit scan m"
_TOO_DEEP = (
    f"FILE={_SHOWN}: output nests objects and lists deeper than "
    f"{REPORT_DEPTH_MAX} levels; nothing read"
)


def _read(data: object, *, base: str | None = None) -> KitReport | None:
    return read_report(json.dumps(data).encode("utf-8"), _SHOWN, base=base)


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str | None, str]]:
    return [
        (r.levelname, getattr(r, CODE_ATTR, None), r.getMessage())
        for r in caplog.records
        if r.levelno >= logging.INFO
    ]


def _scan_holding(value: str) -> bytes:
    """A scan report whose first ``config_inconsistent`` entry declares the
    JSON text *value*: the top-level object is level 1, *value* level 5."""
    return (
        b'{"model_info": {"config_inconsistent": [{"field": "f", "declared": '
        + value.encode("ascii")
        + b', "observed": []}]}, "matches": []}'
    )


def _nested(levels: int, kind: str = "[") -> str:
    """JSON text nesting *levels* lists (or objects) around ``1``."""
    if kind == "[":
        return "[" * levels + "1" + "]" * levels
    return '{"k":' * levels + "1" + "}" * levels


@pytest.mark.parametrize(
    "raw",
    [
        _nested(600, "{").encode("ascii"),
        _nested(600).encode("ascii"),
        _scan_holding(_nested(900)),
        _scan_holding(_nested(900, "{")),
        _scan_holding(_nested(REPORT_DEPTH_MAX - 3)),
        _nested(100_000).encode("ascii"),
        b"[" * 100_000,
    ],
    ids=[
        "600-objects",
        "600-lists",
        "900-declared",
        "900-objects",
        "one-too-deep",
        "deeper-than-any-parse",
        "never-closed",
    ],
)
def test_output_nested_too_deep_is_one_warning_never_an_error(
    raw: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    """JSON a few hundred levels deep parses, and no later walk may then
    run out of stack: it is refused whole, by a count of its brackets made
    before the parse, which does not recurse."""
    assert read_report(raw, _SHOWN) is None
    assert _said(caplog) == [("WARNING", _MALFORMED, _TOO_DEEP)]


def test_a_report_at_the_depth_allowed_is_read(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The boundary: a declared value whose innermost list is level
    :data:`REPORT_DEPTH_MAX` is read, as JSON text."""
    declared = _nested(REPORT_DEPTH_MAX - 4)
    report = read_report(_scan_holding(declared), _SHOWN)
    assert report is not None and _said(caplog) == []
    assert report.config_inconsistent[0].declared == declared


def test_a_walk_that_runs_out_of_stack_is_a_warning_too(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Every walk of a report is inside the guarded block: with the depth
    check out of the way, the deep walk is still no error."""
    monkeypatch.setattr(_report, "json_nests_over", lambda _raw, _limit: False)
    assert read_report(_scan_holding(_nested(900)), _SHOWN) is None
    ((level, code, line),) = _said(caplog)
    assert (level, code) == ("WARNING", _MALFORMED)
    assert "output could not be parsed as JSON; " in line


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
@pytest.mark.parametrize("place", ["score", "ignored-key"])
def test_a_constant_that_is_no_json_number_makes_the_output_no_json(
    constant: str, place: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Python's parser takes them and JSON has none: no ``Note`` states a
    score of ``NaN``, wherever the constant is."""
    held = '"scores": {"mfi_score": ' if place == "score" else '"elapsed_ms": '
    close = "}" if place == "score" else ""
    raw = (
        '{"model_info": {}, "matches": [{"model_id": "gpt2", '
        + held
        + constant
        + close
        + "}]}"
    )
    assert read_report(raw.encode("ascii"), _SHOWN) is None
    ((level, code, line),) = _said(caplog)
    assert (level, code) == ("WARNING", _MALFORMED)
    assert f"output could not be parsed as JSON; {constant} is no JSON number" in line


@pytest.mark.parametrize(
    ("number", "kept"),
    [
        ("1e999", "refused"),
        ("-1e999", "refused"),
        ("1e308", "1e308"),
        ("0.8293", "0.8293"),
        ("-0.5", "-0.5"),
        ("17", "17"),
        ("1" * 32, "1" * 32),
        ("1" * 33, None),
        ("1" + "0" * 400, None),
    ],
    ids=["inf", "-inf", "huge", "score", "negative", "int", "32", "33", "long"],
)
def test_a_score_is_a_finite_number_as_spelt(
    number: str, kept: str | None, caplog: pytest.LogCaptureFixture
) -> None:
    """The kit's source fixes no range for a score (its models type them
    ``float``), so none is enforced: a finite number is kept as spelt, one
    over 32 characters is no score (``null``), and one no float holds
    makes the report malformed, naming its key."""
    raw = (
        '{"model_info": {}, "matches": [{"model_id": "gpt2", "scores": '
        '{"mfi_score": ' + number + "}}]}"
    )
    report = read_report(raw.encode("ascii"), _SHOWN)
    if kept == "refused":
        assert report is None
        ((_, code, line),) = _said(caplog)
        assert code == _MALFORMED
        assert "; matches[0].scores.mfi_score is missing or of the wrong type" in line
        return
    assert report is not None and _said(caplog) == []
    assert report.candidates[0].scores == {"mfi_score": kept}


@pytest.mark.parametrize("extra", [0, 1, 990], ids=["at-the-cap", "one-over", "many"])
def test_a_scan_keeps_its_first_matches_only(
    extra: int, caplog: pytest.LogCaptureFixture
) -> None:
    """The kit lists three matches; a report listing more than
    :data:`SCAN_MATCHES_MAX` is cut to the first ones, in report order,
    said once."""
    count = SCAN_MATCHES_MAX + extra
    data = {"model_info": {}, "matches": [{"model_id": f"m{i}"} for i in range(count)]}
    report = _read(data)
    assert report is not None
    assert [c.model_id for c in report.candidates] == [
        f"m{i}" for i in range(SCAN_MATCHES_MAX)
    ]
    if not extra:
        assert _said(caplog) == []
        return
    ((level, code, line),) = _said(caplog)
    assert (level, code) == ("WARNING", "over-cap")
    assert line == (
        f"FILE={_SHOWN}: larger than the {SCAN_MATCHES_MAX}-entry "
        f"provenance-report cap; the first {SCAN_MATCHES_MAX} of matches kept"
    )


def test_another_hostile_list_is_cut(caplog: pytest.LogCaptureFixture) -> None:
    entries = [
        {"field": f"f{i}", "observed": []} for i in range(REPORT_ENTRIES_MAX + 5)
    ]
    report = _read({"model_info": {"config_inconsistent": entries}, "matches": []})
    assert report is not None
    assert len(report.config_inconsistent) == REPORT_ENTRIES_MAX
    assert report.config_inconsistent[-1].field == f"f{REPORT_ENTRIES_MAX - 1}"
    ((level, code, line),) = _said(caplog)
    assert (level, code) == ("WARNING", "over-cap")
    assert (
        f"the first {REPORT_ENTRIES_MAX} of model_info.config_inconsistent kept" in line
    )
