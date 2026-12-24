# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The schema of each record kind: the ``fields`` statement, the run
record, the conflict record and the enrichment record, and every schema
by its file.

The keys of each statement are written here beside their types and held
to the code's own key set (:func:`scripts.claim_schemas.parts.same_keys`),
so a key the code adds or renames stops the generator until it is given
a type. The enrichment record has no key set in the code: its keys are
listed here, and a test holds them to its writer.

See also: :mod:`scripts.claim_schemas.claim` (a claim record),
:mod:`scripts.claim_schemas.list_field` (a field that holds a list),
:mod:`scripts.claim_schemas.no_claim` (the records that hold no claim),
:mod:`scripts.claim_schemas.outcome` (a source outcome) and
``tests/scripts/test_claim_schemas_records.py``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from pitloom.assemble.spdx3.provenance import (
    ARTIFACT_METADATA_SCHEMA_URL,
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
    CANDIDATE_OWN_KEYS,
    CONFLICT_STATEMENT_KEYS,
    LIST_FIELDS,
)
from pitloom.core.run_settings import (
    RUN_RECORD_ID_PATTERN,
    RUN_RECORD_TEXT_MAX,
    RUN_SETTING_NAMES,
)
from scripts.claim_schemas.claim import (
    claim_properties,
    claim_rules,
    claim_schema,
    class_rules,
    reason_words,
    rule_words,
    techniques,
)
from scripts.claim_schemas.list_field import (
    CONFLICT_DEFS,
    every_candidate,
    has_status,
    list_field_rule,
    with_candidate,
)
from scripts.claim_schemas.no_claim import (
    artifact_metadata,
    unclaimed_candidate,
    unification,
)
from scripts.claim_schemas.outcome import source_outcome
from scripts.claim_schemas.parts import (
    DRAFT,
    NOTE,
    TEXT,
    WORD,
    Rule,
    Schema,
    closed,
    has,
    holds,
    lacks,
    never,
    none_of,
    same_keys,
    spelt,
    when,
    without,
    word,
)

__all__ = ["SOURCE_OUTCOME_FILE", "record_rules", "schemas"]

#: The file of the schema of a source outcome, which has no marker.
SOURCE_OUTCOME_FILE: Final = "source-outcome.schema.json"
#: The ``kind`` of an enrichment record, as its writer spells it.
_ENRICHMENT_KIND: Final = "enrichment"
#: The slots of a licence this version knows.
_LICENCE_SLOTS: Final = (cm.LICENSE_DECLARED_SLOT, cm.LICENSE_CONCLUDED_SLOT)
#: A licence slot is named by its spelling, so that one a later release
#: names is accepted: snake_case, as the two of today and as a setting.
_SLOT_NAME: Final[Schema] = spelt(UNKNOWN_SETTING_PATTERN)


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
            "additionalProperties": word(techniques()),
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
        "$defs": {
            "claim": claim_schema(),
            "source_outcome": source_outcome(),
            **WORD,
        },
    }


def _run() -> Schema:
    one_id: Final[Schema] = {
        "type": "string",
        "minLength": 1,
        "maxLength": RUN_RECORD_TEXT_MAX,
        "pattern": f"^(?:{RUN_RECORD_ID_PATTERN})$",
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
                **spelt(UNKNOWN_SETTING_PATTERN),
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
        "items": word(),
        "minItems": 1,
        "uniqueItems": True,
    }
    return {
        **closed(properties, required),
        "$defs": {
            "default": claim_schema(source=False, applies_to=applies_to),
            **WORD,
        },
    }


def _licence_slot_rules() -> list[Rule]:
    """R14: the slots a licence candidate does not fill, by its asserter
    and the kind of its source, asked of
    :func:`pitloom.core.claim.licence_slot`: those no kind gives the
    asserter, whatever the kind, then those one kind does not."""
    by_asserter: dict[tuple[str, ...], list[str]] = {}
    wrong: list[Schema] = []
    for asserter in cm.ASSERTERS:
        kinds: dict[str | None, list[str]] = {}
        for kind in cm.SOURCE_KINDS:
            kinds.setdefault(cm.licence_slot(asserter, kind), []).append(kind)
        unfilled = tuple(without(_LICENCE_SLOTS, kinds))
        by_asserter.setdefault(unfilled, []).append(asserter)
        for slot, found in kinds.items():
            others = without(_LICENCE_SLOTS, [*unfilled, slot or ""])
            if others:
                wrong.append(never(asserter=asserter, kind=found, slot=others))
    wrong += [
        never(asserter=who, slot=slots) for slots, who in by_asserter.items() if slots
    ]
    return [Rule(("licence-slot-wrong",), schema) for schema in wrong]


def _claim_only(rule: Rule) -> bool:
    """Whether *rule*, of a claim's ``reason``, is not a candidate's."""
    codes = " ".join(rule.codes)
    return "reason-not-allowed" in codes or "reason-class-" in codes


def _candidate_rules() -> list[Rule]:
    """R15: the status, the slot and the why of a candidate, after the
    rules of its claim but that of a claim's ``reason``
    (``pitloom.core.claim._check_conflict._claim``)."""
    declared: Final = cm.LICENSE_DECLARED_SLOT
    # The known ones: a status registered later may go with a slot or
    # with none, and with a why.
    not_passed: Final = without(cm.CANDIDATE_STATUSES, [cm.PASSED_OVER])
    return [
        *(rule for rule in claim_rules() if not _claim_only(rule)),
        # A candidate's reason is one that names no licence.
        *class_rules("reason", cm.NAMING_NO_CLAIM_REASONS),
        Rule(("facet-missing",), unclaimed_candidate()),
        Rule(
            ("passed-over-with-slot",),
            when(holds(status=cm.PASSED_OVER), lacks("slot")),
        ),
        Rule(
            ("slot-missing", "why-not-passed-over"),
            when(
                holds(status=not_passed),
                {**has("slot"), **lacks("eligibility_rule", "reason")},
            ),
        ),
        Rule(
            ("coexisting-wrong-slot",),
            never(status=cm.COEXISTING, slot=without(_LICENCE_SLOTS, [declared])),
        ),
        Rule(
            ("eligibility-rule-and-reason",),
            {"not": has("eligibility_rule", "reason")},
        ),
    ]


def _candidate() -> Schema:
    properties = claim_properties()
    properties["reason"] = word(without(reason_words(), cm.NAMING_NO_CLAIM_REASONS))
    own: Schema = {
        "status": word(),
        "slot": TEXT,
        "ref": TEXT,
        "value_type": TEXT,
        "fragment": TEXT,
        "eligibility_rule": word(rule_words()),
    }
    same_keys("candidate", own, CANDIDATE_OWN_KEYS)
    required = ["status", "value"]
    return closed({**properties, **own}, required, _candidate_rules())


def _selected(slots: Sequence[str] | None) -> Schema:
    """One ``selected`` candidate at most in each of *slots*, and none in
    the last of them beside ``no_conclusion``; ``None``: one in all, a
    field with one slot."""
    each: Final = (
        [has_status(cm.SELECTED)]
        if slots is None
        else [holds(status=cm.SELECTED, slot=slot) for slot in slots]
    )
    counts: Final[list[Schema]] = [
        {"contains": one, "minContains": 0, "maxContains": 1} for one in each
    ]
    concluded: Final = with_candidate(each[-1])
    return {
        "properties": {"candidate": {"allOf": counts}},
        "not": {**concluded, **has("candidate", "no_conclusion")},
    }


def _conflict_rules() -> list[Rule]:
    """The rules of a conflict statement that reach over its keys. A
    licence has several slots, and may have one registered later, so a
    rule that counts or weighs a ``selected`` licence names the slot; for
    another field every ``selected`` candidate is in its one slot."""
    declared: Final = cm.LICENSE_DECLARED_SLOT
    of_licence: Final = _selected([declared, cm.LICENSE_CONCLUDED_SLOT])
    of_licence["properties"]["candidate"]["items"] = {
        "$ref": "#/$defs/licence_candidate"
    }
    of_licence["properties"]["rule"] = {"propertyNames": _SLOT_NAME}
    return [
        Rule(
            (
                "selected-repeated",
                "no-conclusion-with-selected",
                "licence-slot-wrong",
                "rule-slot-not-of-field",
            ),
            {
                "if": holds(field=cm.LICENSE_FIELD),
                "then": of_licence,
                "else": _selected(None),
            },
        ),
        list_field_rule(),
        Rule(
            ("facet-missing",),
            {
                "anyOf": [
                    with_candidate(has("fragment")),
                    every_candidate(has("asserter", "basis")),
                ]
            },
        ),
        Rule(
            ("coexisting-wrong-slot",),
            {
                "if": {"not": holds(field=[cm.LICENSE_FIELD, *LIST_FIELDS])},
                "then": every_candidate({"not": has_status(cm.COEXISTING)}),
            },
        ),
        Rule(
            ("selected-in-declared-slot",),
            when(
                with_candidate(holds(status=cm.SELECTED, slot=declared)),
                {
                    "properties": {
                        "rule": {
                            "properties": {declared: none_of([cm.RULE_NO_RULE])},
                            "required": [declared],
                        }
                    },
                    "required": ["rule"],
                },
            ),
        ),
    ]


def _no_conclusion_class_rules() -> list[Rule]:
    """``reason_class`` beside ``no_conclusion``: that of a no-claim
    reason, none for a conclusion's own value."""
    return [
        *class_rules("no_conclusion", cm.NO_CLAIM_REASONS),
        Rule(
            ("reason-class-without-reason",),
            when(holds(no_conclusion=cm.NO_CONCLUSION_OWN), lacks("reason_class")),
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
        },
        "rule": {
            "type": "object",
            "minProperties": 1,
            "additionalProperties": word(cm.ELIGIBILITY_RULES),
        },
        "grade": {
            "type": "array",
            "items": closed({"pair": pair, "grade": word()}, ["pair", "grade"]),
            "minItems": 1,
        },
        "no_conclusion": word(without(reason_words(), cm.NO_CONCLUSION_REASONS)),
        "reason_class": word(),
    }
    same_keys("conflict record", properties, CONFLICT_STATEMENT_KEYS)
    required: Final = ["schema", "kind", "field", "candidate"]
    return {
        **closed(
            properties, required, [*_conflict_rules(), *_no_conclusion_class_rules()]
        ),
        "$defs": {
            "candidate": _candidate(),
            "licence_candidate": {
                "properties": {"slot": _SLOT_NAME},
                "allOf": [rule.schema for rule in _licence_slot_rules()],
            },
            **CONFLICT_DEFS,
            **WORD,
        },
    }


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
        "$defs": {"added": added, "claim": claim_schema(), **WORD},
    }


def record_rules() -> list[Rule]:
    """Every rule of a conflict record and of its candidates, beyond
    those of a claim."""
    return [
        *_candidate_rules(),
        *_conflict_rules(),
        *_no_conclusion_class_rules(),
        *_licence_slot_rules(),
    ]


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
            unification(),
        ),
        _file(ARTIFACT_METADATA_SCHEMA_URL): _document(
            "Pitloom provenance: artefact metadata",
            ARTIFACT_METADATA_SCHEMA_URL,
            artifact_metadata(),
        ),
        _file(ENRICHMENT_SCHEMA_URL): _document(
            "Pitloom provenance: enrichment record",
            ENRICHMENT_SCHEMA_URL,
            _enrichment(),
        ),
        SOURCE_OUTCOME_FILE: _document(
            "Pitloom provenance: source outcome", None, source_outcome()
        ),
    }
