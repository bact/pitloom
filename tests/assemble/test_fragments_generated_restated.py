# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance of a fragment that restates a value Pitloom generated for
a base model: it goes with the base's when another fragment's value replaces
the generated one, and stays whenever the value it describes is the one kept.

See also: tests/assemble/test_fragments_generated.py (the replacement itself)
and tests/assemble/test_fragments_generated_provenance.py (the base's
provenance).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from tests.assemble.test_fragments_generated import _NS, _base, _levels, _merge

_GENERATED = "generated_from_labels"
_LINE = "Metadata provenance: "
_CLAIM = f"description: Source: m | Method: {_GENERATED}"
_OWN_CLAIM = f"description: Source: f | Method: {_GENERATED}"
_FOREIGN = '{"fields": {"description": {"method": "generated_from_labels"}}}'


def _fields(annotations: list[dict[str, Any]], fragment: int) -> list[str] | None:
    """The fields of the ``fields`` Annotation fragment number *fragment*
    brought, or ``None`` when the output has no such Annotation."""
    for annotation in annotations:
        if annotation["spdxId"] == f"{_NS}#FA-{fragment}":
            return sorted(json.loads(annotation["statement"])["fields"])
    return None


def _in_order(order: str, **fragments: dict[str, Any]) -> list[dict[str, Any]]:
    """The fragments named by each letter of *order*."""
    return [fragments[letter] for letter in order]


@pytest.mark.parametrize("order", ["RC", "CR"])
@pytest.mark.parametrize(
    ("restated", "comment_left", "fields_left"),
    [
        ({"_provenance": {"description": _GENERATED}}, "", None),
        ({"comment": _LINE + _CLAIM}, "", None),  # the base's own line
        ({"comment": _LINE + _OWN_CLAIM}, "", None),
        (
            {
                "comment": f"note\n{_LINE}{_CLAIM}; framework: Source: f",
                "_provenance": {"description": _GENERATED, "framework": None},
            },
            f"note\n{_LINE}framework: Source: f",
            ["framework"],
        ),
    ],
    ids=["annotation", "comment", "comment-own-source", "other-fields-stay"],
)
def test_a_restating_fragments_provenance_goes_with_the_replaced_value(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    order: str,
    restated: dict[str, Any],
    comment_left: str,
    fields_left: list[str] | None,
) -> None:
    """A fragment that says again what Pitloom generated, with its own claim
    that it was generated, keeps no claim of it once another fragment's value
    replaced it, before or after: only that field's entry goes, an Annotation
    left with no field goes whole, and the replacing fragment's own provenance
    of its value stays."""
    base = _base({"description": _GENERATED})
    fragments = _in_order(
        order,
        R={"description": "generated", **restated},
        C={"description": "curated", "_provenance": {"description": None}},
    )
    model, records, annotations = _merge(tmp_path, caplog, base, fragments)
    assert (model["description"], _levels(records)) == ("curated", [logging.INFO])
    assert _GENERATED not in json.dumps([model, annotations])
    assert model.get("comment", "") == comment_left
    assert _fields(annotations, order.index("R")) == fields_left
    assert _fields(annotations, order.index("C")) == ["description"]


@pytest.mark.parametrize("order", ["AB", "BA"])
@pytest.mark.parametrize(
    ("first", "second", "kept"),
    [
        # Nothing replaces the generated value: the restated claim is true.
        ("generated", None, "generated"),
        # The fragment's own generated value replaces the base's.
        ("generated anew", "generated anew", "generated anew"),
        # A claim for the value another fragment gives too.
        ("curated", "curated", "curated"),
    ],
    ids=["not-replaced", "own-value-wins", "equal-to-the-kept"],
)
def test_a_fragments_claim_for_the_value_kept_stays(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    order: str,
    first: str,
    second: str | None,
    kept: str,
) -> None:
    claims = {
        "description": first,
        "comment": _LINE + _OWN_CLAIM,
        "_provenance": {"description": _GENERATED},
    }
    other = {} if second is None else {"description": second}
    fragments = _in_order(order, A=claims, B=other)
    model, records, annotations = _merge(
        tmp_path, caplog, _base({"description": _GENERATED}), fragments
    )
    assert model["description"] == kept
    assert logging.WARNING not in _levels(records)
    assert _OWN_CLAIM in model["comment"]
    assert _fields(annotations, order.index("A")) == ["description"]


@pytest.mark.parametrize("order", ["RC", "CR"])
def test_a_restating_fragments_other_annotation_is_untouched(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, order: str
) -> None:
    """An Annotation that is no Pitloom ``fields`` statement is not read as
    provenance, whatever it names."""
    fragments = _in_order(
        order,
        R={"description": "generated", "_provenance": _FOREIGN},
        C={"description": "curated"},
    )
    model, _, annotations = _merge(
        tmp_path, caplog, _base({"description": _GENERATED}), fragments
    )
    assert model["description"] == "curated"
    assert [a["statement"] for a in annotations] == [_FOREIGN]
