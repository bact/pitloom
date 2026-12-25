# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The outcome sweep's classes (``scripts/content_sweep/_cs_outcome_classes``):
the class of each difference, with a counter-example that must stay
``unexplained``.

See also: ``test_content_sweep_outcome_run.py`` (the records of a run, the
runner, the driver), ``test_content_sweep_outcome_cases.py`` (the cases,
read in process).
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest

pytestmark = pytest.mark.platform  # runs a child process, writes files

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
_ZIPFILE = f"{_HEAD} | Outcome: failed | Reason: tool-incompatible | Note: zipfile"
_OUTCOME = "outcome/statement/ai_AIPackage/m.gguf"
_LINE = "line/WARNING: FORMAT=gguf FILE=m.gguf: larger than the 5-byte x cap; y"
_ENTRY = "entry/field/ai_AIPackage/"
_CLAIM = {"asserter": "originator", "basis": "declared", "source": "m.gguf"}
_COUNT = {
    "asserter": "sbom-tool",
    "basis": "not-measured",
    "reason": "over-reader-field-limit",
    "technique": "tensor-element-sum",
}
_COMMENT_CLAIM = "Source: m.gguf | Asserter: originator | Basis: declared"
_COMMENT_COUNT = (
    "Source: m.gguf | Technique: tensor-element-sum | Basis: not-measured | "
    "Reason: over-reader-field-limit"
)


def _json(record: dict[str, Any], **more: Any) -> str:
    return json.dumps({**record, **more}, sort_keys=True)


#: (group, key, base, head) -> class: each class once as ruled, then the
#: nearest differences that are not it.
_CLASSIFIED: list[tuple[str, str, str, str | None, str | None, str]] = [
    (
        "setting",
        "control",
        "setting/reader_field_limit",
        None,
        "fixed",
        "setting-added",
    ),
    ("setting", "M", "setting/reader_model_limit", None, "fixed", "setting-added"),
    ("setting-value", "M", "setting/reader_model_limit", None, "5 B", "unexplained"),
    ("setting-moved", "M", "setting/reader_model_limit", "all", "fixed", "unexplained"),
    ("setting-other", "M", "setting/model_reader", None, "fixed", "unexplained"),
    ("refused", "M", _OUTCOME, None, _REFUSED, "outcome-refused"),
    ("refused-on-F", "F", _OUTCOME, None, _REFUSED, "unexplained"),
    (
        "refused-no-note",
        "M",
        _OUTCOME,
        None,
        _REFUSED.split(" | Note", maxsplit=1)[0],
        "unexplained",
    ),
    ("refused-control", "control", _OUTCOME, None, _REFUSED, "unexplained"),
    ("refused-changed", "M", _OUTCOME, _FAILED, _REFUSED, "unexplained"),
    ("outcome-lost", "M", _OUTCOME, _REFUSED, None, "unexplained"),
    ("partial", "F", _OUTCOME, None, _PARTIAL, "outcome-partial"),
    ("partial-on-M", "M", _OUTCOME, None, _PARTIAL, "unexplained"),
    (
        "partial-reason",
        "F",
        _OUTCOME,
        None,
        _PARTIAL.replace("field", "x"),
        "unexplained",
    ),
    ("failed", "E", _OUTCOME, None, _FAILED, "outcome-failed"),
    ("failed-other", "other", _OUTCOME, None, _ZIPFILE, "outcome-failed"),
    (
        "refused-classed",
        "M",
        _OUTCOME,
        None,
        _REFUSED.replace(
            "over-reader-model-limit", "over-reader-model-limit | Reason-Class: limit"
        ),
        "outcome-refused",
    ),
    (
        "partial-classed",
        "F",
        _OUTCOME,
        None,
        _PARTIAL.replace(
            "over-reader-field-limit", "over-reader-field-limit | Reason-Class: limit"
        ),
        "outcome-partial",
    ),
    (
        "failed-classed",
        "E",
        _OUTCOME,
        None,
        _FAILED.replace("source-malformed", "source-malformed | Reason-Class: fault"),
        "outcome-failed",
    ),
    (
        "failed-zipfile-classed",
        "other",
        _OUTCOME,
        None,
        _ZIPFILE.replace(
            "tool-incompatible", "tool-incompatible | Reason-Class: unable"
        ),
        "outcome-failed",
    ),
    ("failed-reason", "E", _OUTCOME, None, _FAILED + "-x", "unexplained"),
    ("failed-bare-tool", "E", _OUTCOME, None, _ZIPFILE[:-17], "unexplained"),
    ("failed-on-F", "F", _OUTCOME, None, _FAILED, "unexplained"),
    (
        "variant-M",
        "M",
        _LINE,
        "over-cap",
        "over-cap/reader-model-limit",
        "code-variant",
    ),
    (
        "variant-F",
        "F",
        _LINE,
        "over-cap",
        "over-cap/reader-field-limit",
        "code-variant",
    ),
    (
        "variant-crossed",
        "M",
        _LINE,
        "over-cap",
        "over-cap/reader-field-limit",
        "unexplained",
    ),
    ("variant-from", "F", _LINE, "x", "over-cap/reader-field-limit", "unexplained"),
    (
        "variant-on-E",
        "E",
        _LINE,
        "over-cap",
        "over-cap/reader-field-limit",
        "unexplained",
    ),
    ("line-added", "F", _LINE, None, "over-cap/reader-field-limit", "unexplained"),
    (
        "info-line",
        "F",
        "line/INFO: x",
        "over-cap",
        "over-cap/reader-field-limit",
        "unexplained",
    ),
    (
        "cut",
        "F",
        _ENTRY + "dataset#0",
        _json(_CLAIM),
        _json(_CLAIM, change=["cut"]),
        "change-cut",
    ),
    (
        "cut-after-split",
        "F",
        _ENTRY + "originator#0",
        _json(_CLAIM, change=["split"]),
        _json(_CLAIM, change=["split", "cut"]),
        "change-cut",
    ),
    (
        "cut-comment",
        "F",
        "entry/comment/2/ai_AIPackage/dataset#0",
        _COMMENT_CLAIM + " | Change: split",
        _COMMENT_CLAIM + " | Change: split, cut",
        "change-cut",
    ),
    (
        "cut-comment-first",
        "F",
        "entry/comment/2/ai_AIPackage/dataset#0",
        _COMMENT_CLAIM,
        _COMMENT_CLAIM + " | Change: cut",
        "change-cut",
    ),
    (
        "cut-and-more",
        "F",
        _ENTRY + "dataset#0",
        _json(_CLAIM),
        _json(_CLAIM, change=["cut"], basis="inferred"),
        "unexplained",
    ),
    (
        "cut-not-last",
        "F",
        _ENTRY + "originator#0",
        _json(_CLAIM, change=["split"]),
        _json(_CLAIM, change=["cut", "split"]),
        "unexplained",
    ),
    (
        "cut-on-M",
        "M",
        _ENTRY + "dataset#0",
        _json(_CLAIM),
        _json(_CLAIM, change=["cut"]),
        "unexplained",
    ),
    ("entry-lost", "F", _ENTRY + "dataset#0", _json(_CLAIM), None, "unexplained"),
    (
        "count",
        "F",
        _ENTRY + "parameter_count#0",
        None,
        _json(_COUNT),
        "count-not-measured",
    ),
    (
        "count-comment",
        "F",
        "entry/comment/2/ai_AIPackage/parameter_count#0",
        None,
        _COMMENT_COUNT,
        "count-not-measured",
    ),
    (
        "count-reason",
        "F",
        _ENTRY + "parameter_count#0",
        None,
        _json(_COUNT, reason="source-malformed"),
        "unexplained",
    ),
    (
        "count-basis",
        "F",
        _ENTRY + "parameter_count#0",
        None,
        _json(_COUNT, basis="measured"),
        "unexplained",
    ),
    (
        "count-technique",
        "F",
        _ENTRY + "parameter_count#0",
        None,
        _json(_COUNT, technique="element-count"),
        "unexplained",
    ),
    (
        "count-comment-reason",
        "F",
        "entry/comment/2/ai_AIPackage/parameter_count#0",
        None,
        _COMMENT_COUNT.replace("field", "model"),
        "unexplained",
    ),
    ("count-other-field", "F", _ENTRY + "name#0", None, _json(_COUNT), "unexplained"),
    (
        "entry-not-a-record",
        "F",
        _ENTRY + "parameter_count#0",
        None,
        "[1]",
        "unexplained",
    ),
    ("rest", "M", "rest", "aa", "bb", "unexplained"),
    ("exit", "E", "exit", "0", "1", "unexplained"),
]


@pytest.mark.parametrize(
    ("group", "key", "base", "head", "expected"),
    [row[1:] for row in _CLASSIFIED],
    ids=[row[0] for row in _CLASSIFIED],
)
def test_a_difference_is_of_its_class_or_unexplained(
    mods: SimpleNamespace,
    group: str,
    key: str,
    base: str | None,
    head: str | None,
    expected: str,
) -> None:
    assert mods.classes.classify(group, key, base, head) == expected


def test_every_class_has_a_case_and_a_counter_example(mods: SimpleNamespace) -> None:
    met = {row[5] for row in _CLASSIFIED}
    assert met == set(mods.classes.CLASSES)
    assert set(mods.classes.RULINGS) | {"unexplained"} == met
    assert all("row 3.4 item" in ruling for ruling in mods.classes.RULINGS.values())
