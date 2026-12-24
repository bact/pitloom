# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rule of a conflict record of a field that holds a list
(:data:`pitloom.core.claim.conflict.LIST_FIELDS`), whose values can stand
beside each other (``coexisting``).

See also: :mod:`scripts.claim_schemas.records` (the conflict record) and
``tests/core/claim/test_check_list_field.py``.
"""

from __future__ import annotations

from typing import Final

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import LIST_FIELDS
from scripts.claim_schemas.parts import (
    Rule,
    Schema,
    has,
    holds,
    none_of,
    when,
    without,
)

__all__ = [
    "CONFLICT_DEFS",
    "every_candidate",
    "has_status",
    "list_field_rule",
    "with_candidate",
]

#: The definition of the rules this version knows that choose a value.
_CHOSE: Final = "rule_that_chose"
#: What the schema of a conflict record names once: a candidate of each
#: status, and a rule that chose.
CONFLICT_DEFS: Final[Schema] = {
    **{status: holds(status=status) for status in cm.CANDIDATE_STATUSES},
    _CHOSE: {
        "enum": without((*cm.SELECTION_RULES, *cm.CONCLUSION_RULES), [cm.RULE_NO_RULE])
    },
}


def has_status(status: str) -> Schema:
    """The candidate has *status*, one this version knows."""
    return {"$ref": f"#/$defs/{status}"}


def with_candidate(candidate: Schema) -> Schema:
    """The conflict statement has a candidate that *candidate* holds of."""
    return {
        "properties": {"candidate": {"contains": candidate}},
        "required": ["candidate"],
    }


def every_candidate(candidate: Schema) -> Schema:
    """*candidate* holds of every candidate of the conflict statement."""
    return {"properties": {"candidate": {"items": candidate}}}


def list_field_rule() -> Rule:
    """The rule of a conflict statement of a field that holds a list where a
    candidate is ``coexisting``: none is ``selected`` beside it, and the
    field's slot has a rule, one that chose with a ``passed-over``
    candidate, ``no-rule`` when every candidate is ``coexisting``. Of a
    candidate whose status is registered later, nothing more is said."""

    def rules_are(value: Schema) -> Schema:
        return {"properties": {"rule": {"additionalProperties": value}}}

    stands = has_status(cm.COEXISTING)
    beside = with_candidate(stands)
    beside["properties"]["field"] = holds(field=LIST_FIELDS)["properties"]["field"]
    beside["required"] = ["field", "candidate"]
    then: Schema = {
        "properties": {"candidate": {"items": {"not": has_status(cm.SELECTED)}}},
        **has("rule"),
        "allOf": [
            when(
                with_candidate(has_status(cm.PASSED_OVER)),
                rules_are(none_of([cm.RULE_NO_RULE])),
            ),
            when(
                every_candidate(stands),
                rules_are({"not": {"$ref": f"#/$defs/{_CHOSE}"}}),
            ),
            *(
                when(holds(field=field), {"properties": {"rule": has(field)}})
                for field in LIST_FIELDS
            ),
        ],
    }
    codes = ("coexisting-with-selected", "coexisting-rule-wrong")
    return Rule(codes, when(beside, then))
