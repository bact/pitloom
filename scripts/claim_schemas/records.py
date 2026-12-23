# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The schema of each record kind: the ``fields`` statement, the run
record, a source outcome, the conflict record, the unification record
and the enrichment record.

The keys of each statement are written here beside their types and held
to the code's own key set (:func:`scripts.claim_schemas.parts.same_keys`),
so a key the code adds or renames stops the generator until it is given
a type. The unification and the enrichment record have no key set in the
code: their keys are listed here, and a test holds them to their writers.

See also: :mod:`scripts.claim_schemas.claim` (a claim record) and
``tests/scripts/test_claim_schemas_records.py``.
"""

from __future__ import annotations

from typing import Final

from pitloom.assemble.spdx3.provenance import (
    ENRICHMENT_SCHEMA_URL,
    UNIFICATION_SCHEMA_URL,
)
from pitloom.assemble.spdx3.run_record_check import (
    ASKED_KEY,
    ASKED_KEYS,
    DEFAULT_FIELDS,
    RUN_RECORD_KEYS,
    SCOPE_KEYS,
    SETTING_VALUE_SHAPES,
    UNKNOWN_SETTING_MAX,
    UNKNOWN_SETTING_PATTERN,
)
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import (
    CANDIDATE_CLAIM_KEYS,
    CANDIDATE_OWN_KEYS,
    CONFLICT_STATEMENT_KEYS,
)
from pitloom.core.run_settings import (
    APPLIES_TO_WORDS,
    RUN_RECORD_TEXT_MAX,
    RUN_SETTING_NAMES,
)
from scripts.claim_schemas.claim import (
    claim_properties,
    claim_schema,
    facet_rules,
    rule_words,
)
from scripts.claim_schemas.parts import (
    DRAFT,
    NOTE,
    TEXT,
    Rule,
    Schema,
    closed,
    has,
    holds,
    lacks,
    same_keys,
    texts,
    when,
    words,
)

__all__ = ["SOURCE_OUTCOME_FILE", "outcome_pattern", "record_rules", "schemas"]

#: The file of the schema of a source outcome, which has no marker.
SOURCE_OUTCOME_FILE: Final = "source-outcome.schema.json"
#: The ``kind`` of a unification record, as its writer spells it.
_UNIFICATION_KIND: Final = "unification"
#: The ``kind`` of an enrichment record, as its writer spells it.
_ENRICHMENT_KIND: Final = "enrichment"
#: A value of the string form: no ``|`` (the sanitiser writes ``/``) and
#: no line break (escaped).
_VALUE: Final = r"[^|\n\r]*"
_JOIN: Final = r" \| "


def _file(marker: str) -> str:
    """The file of the schema of the statement *marker* names."""
    return marker.removeprefix(cm.SCHEMA_BASE).replace("/", "-") + ".schema.json"


def _document(title: str, marker: str | None, body: Schema) -> Schema:
    """*body* as a schema document; its address is *marker* and
    ``/schema.json`` (none for a record with no marker)."""
    head: Schema = {"$schema": DRAFT, "$comment": NOTE, "title": title}
    if marker is not None:
        head["$id"] = marker + "/schema.json"
    return {**head, **body}


def _outcome_ends() -> list[str]:
    """Each way an outcome string may end its ``Outcome`` and ``Reason``:
    asked of :func:`pitloom.core.claim.outcome_problems`, one outcome and
    one reason at a time."""
    probe = cm.SourceRef(label="s", kind=cm.SOURCE_KINDS[0])
    reasons: list[str] = []
    for outcome in cm.OUTCOMES:
        reasons += [r for r in cm.reasons_of_outcome(outcome) if r not in reasons]
    by_reasons: dict[tuple[str | None, ...], list[str]] = {}
    for outcome in cm.OUTCOMES:
        allowed = tuple(
            reason
            for reason in (None, *reasons)
            if not cm.outcome_problems(
                cm.SourceOutcome(source=probe, outcome=outcome, reason=reason)
            )
        )
        if allowed:
            by_reasons.setdefault(allowed, []).append(outcome)
    ends: list[str] = []
    for allowed, outcomes in by_reasons.items():
        named = "|".join(reason for reason in allowed if reason is not None)
        end = f"(?:{'|'.join(outcomes)})"
        if named:
            reason = f"{_JOIN}Reason: (?:{named})"
            end += f"(?:{reason})?" if None in allowed else reason
        ends.append(end)
    return ends


def outcome_pattern() -> str:
    """The pattern of an outcome string
    (:func:`pitloom.core.claim.outcome_string`): its keys in their one
    order, ``Source`` and ``Kind`` always, the outcomes that are recorded,
    each with the reasons it may carry."""
    segments: Final = {
        "Source": f"Source: {_VALUE}",
        "Kind": f"{_JOIN}Kind: (?:{'|'.join(cm.SOURCE_KINDS)})",
        "Location": f"(?:{_JOIN}Location: {_VALUE})?",
        "Container": f"(?:{_JOIN}Container: {_VALUE})?",
        "Listed": f"(?:{_JOIN}Listed: {_VALUE})?",
        "Outcome": f"{_JOIN}Outcome: (?:{'|'.join(_outcome_ends())})",
        "Reason": "",
        "Note": f"(?:{_JOIN}Note: {_VALUE})?",
    }
    same_keys("source outcome", segments, cm.OUTCOME_KEY_ORDER)
    return "^" + "".join(segments[key] for key in cm.OUTCOME_KEY_ORDER) + "$"


def _source_outcome() -> Schema:
    return {"type": "string", "pattern": outcome_pattern()}


def _field_map(claim: Schema) -> Schema:
    """A map from a field to its claim record *claim*, or a list of two or
    more."""
    return {
        "type": "object",
        "minProperties": 1,
        "additionalProperties": {
            "anyOf": [claim, {"type": "array", "items": claim, "minItems": 2}]
        },
    }


def _fields() -> Schema:
    properties: Schema = {
        "schema": {"const": cm.FIELDS_SCHEMA_V2},
        "kind": {"const": cm.FIELDS_KIND},
        "field": _field_map({"$ref": "#/$defs/claim"}),
        "legacy": {
            "type": "object",
            "minProperties": 1,
            "additionalProperties": {
                "type": "object",
                # The notes, each exact: a list, never joined (ruling 1A).
                "properties": {
                    "note": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 1,
                    }
                },
            },
        },
        cm.STAND_IN_MAP: {
            "type": "object",
            "minProperties": 1,
            "additionalProperties": words(cm.STAND_IN_TECHNIQUES),
        },
        cm.SOURCE_OUTCOME_KEY: {
            "type": "array",
            "items": {"$ref": "#/$defs/source_outcome"},
            "minItems": 1,
        },
    }
    same_keys("fields statement", properties, cm.V2_STATEMENT_KEYS)
    return {
        **closed(properties, ["schema", "kind"]),
        "$defs": {"claim": claim_schema(), "source_outcome": _source_outcome()},
    }


def _run() -> Schema:
    one_id: Final[Schema] = {
        "type": "string",
        "minLength": 1,
        "maxLength": RUN_RECORD_TEXT_MAX,
        "pattern": "^[ -~]*$",
    }
    same_keys("run setting", SETTING_VALUE_SHAPES, RUN_SETTING_NAMES)
    settings: Schema = {
        name: {
            "type": "string",
            "pattern": f"^(?:{SETTING_VALUE_SHAPES[name].pattern})$",
        }
        for name in RUN_SETTING_NAMES
    }
    defaults: Schema = {
        field: {"$ref": "#/$defs/default"} for field in sorted(DEFAULT_FIELDS)
    }
    scope: Schema = {"namespace": one_id, "element": {"type": "array", "items": one_id}}
    same_keys("run scope", scope, SCOPE_KEYS)
    one_text: Final[Schema] = {
        "type": "string",
        "minLength": 1,
        "maxLength": RUN_RECORD_TEXT_MAX,
    }
    asked: Schema = {"target": one_text, "version": one_text, "revision": one_text}
    same_keys("run asked", asked, ASKED_KEYS)
    properties: Schema = {
        "schema": {"const": cm.RUN_SCHEMA},
        "kind": {"const": cm.RUN_KIND},
        # Open: a new setting keeps the schema's version, and a merge
        # adopts a record that holds one it does not know.
        "setting": {
            "type": "object",
            "properties": settings,
            "propertyNames": {
                "pattern": f"^{UNKNOWN_SETTING_PATTERN}$",
                "maxLength": UNKNOWN_SETTING_MAX,
            },
            "additionalProperties": one_text,
        },
        "default": closed(defaults, []),
        "scope": closed(scope, []),
        ASKED_KEY: closed(asked, ["target"]),
    }
    same_keys("run record", properties, RUN_RECORD_KEYS)
    required: Final = [key for key in properties if key != ASKED_KEY]
    applies_to: Final[Schema] = {
        "type": "array",
        "items": words(APPLIES_TO_WORDS),
        "minItems": 1,
        "uniqueItems": True,
    }
    return {
        **closed(properties, required),
        "$defs": {"default": claim_schema(source=False, applies_to=applies_to)},
    }


def _slot_is(slot: str | None) -> Schema:
    """The object's ``slot``, when it has one, is *slot*; none for
    ``None``."""
    if slot is None:
        return lacks("slot")
    return {"properties": {"slot": {"const": slot}}}


def _licence_slot_rules() -> list[Rule]:
    """R14: the slot of a licence candidate by its asserter and the kind
    of its source, asked of :func:`pitloom.core.claim.licence_slot`."""
    rules: list[Rule] = []
    for asserter in cm.ASSERTERS:
        usual = cm.licence_slot(asserter, None)
        apart: dict[str | None, list[str]] = {}
        for kind in cm.SOURCE_KINDS:
            slot = cm.licence_slot(asserter, kind)
            if slot != usual:
                apart.setdefault(slot, []).append(kind)
        condition = holds(asserter=asserter)
        if apart:
            kinds = [kind for found in apart.values() for kind in found]
            condition = {**condition, "not": holds(kind=kinds)}
        rules.append(Rule(("licence-slot-wrong",), when(condition, _slot_is(usual))))
        rules += [
            Rule(
                ("licence-slot-wrong",),
                when(holds(asserter=asserter, kind=kinds), _slot_is(slot)),
            )
            for slot, kinds in apart.items()
        ]
    return rules


def _candidate_rules() -> list[Rule]:
    """R15: the status, the slot and the why of a candidate, after the
    rules it shares with a claim."""
    declared: Final = cm.DECLARED_LICENSE_SLOT
    return [
        *facet_rules(),
        Rule(
            ("slot-missing", "passed-over-with-slot"),
            {
                "if": holds(status=cm.PASSED_OVER),
                "then": lacks("slot"),
                "else": has("slot"),
            },
        ),
        Rule(
            ("coexisting-wrong-slot",),
            when(holds(status=cm.COEXISTING), _slot_is(declared)),
        ),
        Rule(
            ("why-not-passed-over",),
            when({"anyOf": [has("rule"), has("reason")]}, holds(status=cm.PASSED_OVER)),
        ),
        Rule(("rule-and-reason",), {"not": has("rule", "reason")}),
    ]


def _candidate() -> Schema:
    of_claim = claim_properties()
    properties: Schema = {key: of_claim[key] for key in sorted(CANDIDATE_CLAIM_KEYS)}
    properties["rule"] = words(cm.SELECTION_RULES)
    properties["reason"] = words(cm.NAMING_NO_CLAIM_REASONS)
    own: Schema = {
        "status": words(cm.CANDIDATE_STATUSES),
        "slot": TEXT,
        "ref": TEXT,
        "value_type": TEXT,
        "fragment": TEXT,
    }
    same_keys("candidate", own, CANDIDATE_OWN_KEYS)
    required = ["asserter", "basis", "status", "value"]
    return closed({**properties, **own}, required, _candidate_rules())


def _selected_as_declared() -> Schema:
    """A candidate ``selected`` as the declared licence."""
    return holds(status=cm.SELECTED, slot=cm.DECLARED_LICENSE_SLOT)


def _selected_elsewhere() -> Schema:
    """A candidate ``selected`` in any other slot."""
    return {
        **holds(status=cm.SELECTED),
        "not": holds(slot=cm.DECLARED_LICENSE_SLOT),
    }


def _with_candidate(candidate: Schema) -> Schema:
    """The conflict statement has a candidate that *candidate* holds of."""
    return {
        "properties": {"candidate": {"contains": candidate}},
        "required": ["candidate"],
    }


def _conflict_rules() -> list[Rule]:
    """The rules of a conflict statement that reach over its keys."""
    declared: Final = cm.DECLARED_LICENSE_SLOT
    slots: Final = [cm.DECLARED_LICENSE_SLOT, cm.CONCLUDED_LICENSE_SLOT]
    return [
        Rule(
            ("no-conclusion-with-selected",),
            when(_with_candidate(_selected_elsewhere()), lacks("no_conclusion")),
        ),
        Rule(
            ("selected-in-declared-slot",),
            when(
                _with_candidate(_selected_as_declared()),
                {
                    "properties": {
                        "rule": {
                            "properties": {
                                declared: {"not": {"const": cm.RULE_NO_RULE}}
                            },
                            "required": [declared],
                        }
                    },
                    "required": ["rule"],
                },
            ),
        ),
        Rule(
            ("licence-slot-wrong", "rule-slot-not-of-field"),
            when(
                holds(field=cm.LICENSE_FIELD),
                {
                    "properties": {
                        "candidate": {"items": {"$ref": "#/$defs/licence_candidate"}},
                        "rule": {"propertyNames": {"enum": slots}},
                    }
                },
            ),
        ),
    ]


def _conflict() -> Schema:
    pair: Final[Schema] = {
        "type": "array",
        "items": {"type": "integer", "minimum": 0},
        "minItems": 2,
        "maxItems": 2,
        "uniqueItems": True,
    }
    properties: Schema = {
        "schema": {"const": cm.CONFLICT_SCHEMA},
        "kind": {"const": cm.CONFLICT_KIND},
        "field": TEXT,
        "candidate": {
            "type": "array",
            "items": {"$ref": "#/$defs/candidate"},
            "minItems": 2,
            "uniqueItems": True,
            "allOf": [
                {"contains": one, "minContains": 0, "maxContains": 1}
                for one in (_selected_as_declared(), _selected_elsewhere())
            ],
        },
        "rule": {
            "type": "object",
            "minProperties": 1,
            "additionalProperties": words(rule_words()),
        },
        "grade": {
            "type": "array",
            "items": closed(
                {"pair": pair, "grade": words(cm.GRADES)}, ["pair", "grade"]
            ),
            "minItems": 1,
        },
        "no_conclusion": words(cm.NO_CONCLUSION_REASONS),
    }
    same_keys("conflict record", properties, CONFLICT_STATEMENT_KEYS)
    required: Final = ["schema", "kind", "field", "candidate"]
    return {
        **closed(properties, required, _conflict_rules()),
        "$defs": {
            "candidate": _candidate(),
            "licence_candidate": {
                "allOf": [rule.schema for rule in _licence_slot_rules()]
            },
        },
    }


def _unification() -> Schema:
    properties: Schema = {
        "schema": {"const": UNIFICATION_SCHEMA_URL},
        "kind": {"const": _UNIFICATION_KIND},
        "criterion": TEXT,
        "unified": texts(0),
        "fragment": texts(0),
    }
    return closed(properties, properties)


def _enrichment() -> Schema:
    """The ``field`` map of a ``fields`` statement, each claim with its
    value."""
    properties: Schema = {
        "schema": {"const": ENRICHMENT_SCHEMA_URL},
        "kind": {"const": _ENRICHMENT_KIND},
        "field": _field_map({"$ref": "#/$defs/added"}),
    }
    added: Schema = {"allOf": [{"$ref": "#/$defs/claim"}, has("value")]}
    return {
        **closed(properties, properties),
        "$defs": {"added": added, "claim": claim_schema()},
    }


def record_rules() -> list[Rule]:
    """Every rule of a conflict record and of its candidates, beyond
    those of a claim."""
    return [*_candidate_rules(), *_conflict_rules(), *_licence_slot_rules()]


def schemas() -> dict[str, Schema]:
    """Every schema, by the name of its file."""
    return {
        _file(cm.FIELDS_SCHEMA_V2): _document(
            "Pitloom provenance: fields statement", cm.FIELDS_SCHEMA_V2, _fields()
        ),
        _file(cm.RUN_SCHEMA): _document(
            "Pitloom provenance: run record", cm.RUN_SCHEMA, _run()
        ),
        _file(cm.CONFLICT_SCHEMA): _document(
            "Pitloom provenance: conflict record", cm.CONFLICT_SCHEMA, _conflict()
        ),
        _file(UNIFICATION_SCHEMA_URL): _document(
            "Pitloom provenance: unification record",
            UNIFICATION_SCHEMA_URL,
            _unification(),
        ),
        _file(ENRICHMENT_SCHEMA_URL): _document(
            "Pitloom provenance: enrichment record",
            ENRICHMENT_SCHEMA_URL,
            _enrichment(),
        ),
        SOURCE_OUTCOME_FILE: _document(
            "Pitloom provenance: source outcome", None, _source_outcome()
        ),
    }
