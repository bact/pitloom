# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The schema of a claim record: its keys, their closed lists and the
rules of :func:`pitloom.core.claim.claim_problems` that JSON Schema can
say.

The lists come from the registries; a table the checks keep private is
read from the public function that stands for it
(:func:`pitloom.core.claim.default_basis`,
:func:`pitloom.core.claim.effective_method`). The shape of each rule is
written here by hand, and ``tests/scripts/test_claim_schemas_rules.py``
holds it to the checks over a grid of claims.

See also: :mod:`scripts.claim_schemas.records` (the statements that hold
a claim record) and :mod:`scripts.claim_schemas.checks`.
"""

from __future__ import annotations

from pitloom.core import claim as cm
from scripts.claim_schemas.parts import (
    TEXT,
    Rule,
    Schema,
    closed,
    has,
    holds,
    lacks,
    ordered,
    texts,
    when,
    words,
)

__all__ = [
    "claim_properties",
    "claim_rules",
    "claim_schema",
    "facet_rules",
    "own_methods",
    "rule_words",
    "techniques",
]


def _written_methods() -> list[str]:
    """The method classes a record writes: ``read`` is never written."""
    return [method for method in cm.METHOD_CLASSES if method != cm.READ]


def techniques(method: str | None = None) -> list[str]:
    """The techniques a claim may name, of *method* when given, in the
    order of the registry: a stand-in is no claim's technique."""
    return [
        entry.name
        for entry in cm.TECHNIQUES
        if entry.name not in cm.STAND_IN_TECHNIQUES
        and method in (None, entry.method_class)
    ]


def rule_words() -> list[str]:
    """The values of ``rule``: the selection rules, then the conclusion
    rules."""
    return [*cm.SELECTION_RULES, *cm.CONCLUSION_RULES]


def own_methods() -> list[cm.MethodClass]:
    """The method classes whose value is Pitloom's own determination:
    those that give an ``sbom-tool`` claim its basis."""
    return [
        method
        for method in cm.METHOD_CLASSES
        if cm.default_basis(cm.SBOM_TOOL, method) is not None
    ]


def claim_properties() -> Schema:
    """Each key of a claim record with its type and closed list."""
    properties: Schema = {key.lower(): TEXT for key in cm.KEY_ORDER}
    properties.update(
        {
            "asserter": words(cm.ASSERTERS),
            "basis": words(cm.BASES),
            "kind": words(cm.SOURCE_KINDS),
            "method": words(_written_methods()),
            "technique": words(techniques()),
            "reason": words(cm.REASONS),
            "rule": words(rule_words()),
            "change": {
                "type": "array",
                "items": words(cm.CHANGE_KINDS),
                "minItems": 1,
                "uniqueItems": True,
            },
            "location": {"anyOf": [TEXT, texts(2)]},
        }
    )
    for stem in sorted(cm.NUMBERED_KEYS):
        properties[stem.lower()] = texts()
    return properties


def _pair_rules() -> list[Rule]:
    """R3, R4: the bases of each asserter, and of ``sbom-tool`` by its
    method class."""
    rules = [
        Rule(
            ("asserter-basis-pair", "basis-tool-only", "tool-declared"),
            when(
                holds(asserter=asserter),
                {"properties": {"basis": words(ordered(allowed, cm.BASES))}},
            ),
        )
        for asserter, allowed in cm.ALLOWED_PAIRS.items()
    ]
    by_method = {
        method: cm.default_basis(cm.SBOM_TOOL, method) for method in own_methods()
    }
    for method, basis in by_method.items():
        others = [b for b in cm.BASES if b in by_method.values() and b != basis]
        rules.append(
            Rule(
                ("tool-basis-by-method",),
                when(
                    holds(asserter=cm.SBOM_TOOL, method=method),
                    {"properties": {"basis": {"not": {"enum": others}}}},
                ),
            )
        )
    return rules


def _method_rules() -> list[Rule]:
    """R6, R7, R8: who may have a method, whose a value got by Pitloom's
    own method is, and the class of a technique."""
    reads = [a for a in cm.ASSERTERS if cm.effective_method(a, None) == cm.READ]
    none = [a for a in cm.ASSERTERS if cm.effective_method(a, None) is None]
    rules = [
        Rule(
            ("method-not-allowed", "technique-without-method"),
            when(holds(asserter=none), lacks("method", "technique")),
        ),
        Rule(
            ("asserter-not-tool",),
            when(
                {
                    **holds(
                        asserter=[cm.ORIGINATOR, cm.OTHER_PARTY], method=own_methods()
                    ),
                    "not": holds(kind=cm.KIND_FRAGMENT),
                },
                {
                    "properties": {
                        "asserter": {"const": cm.ORIGINATOR},
                        "method": {"const": cm.MATCHED},
                        "technique": {"const": cm.TECHNIQUE_LICENSE_TEXT},
                        "kind": {"not": {"const": cm.KIND_LINKED_DOCUMENT}},
                    },
                    "required": ["technique"],
                },
            ),
        ),
        Rule(
            ("technique-wrong-class",),
            when(
                {**holds(asserter=reads), "not": has("method")},
                {"properties": {"technique": words(techniques(cm.READ))}},
            ),
        ),
    ]
    rules += [
        Rule(
            ("technique-wrong-class",),
            when(
                holds(method=method),
                {"properties": {"technique": words(techniques(method))}},
            ),
        )
        for method in _written_methods()
    ]
    return rules


def _tool_and_source_rules(source: bool) -> list[Rule]:
    """R9, R10: when ``tool`` is written, and ``source`` with its
    ``kind``; *source* false for a record that has no source by its
    nature (a default)."""
    rules = [
        Rule(("tool-missing-matched",), when(holds(method=cm.MATCHED), has("tool"))),
        Rule(
            ("tool-missing-license-name",),
            when(
                holds(method=cm.PARSED, technique=cm.TECHNIQUE_LICENSE_NAME),
                has("tool"),
            ),
        ),
        Rule(
            ("kind-missing", "no-source"),
            {
                "dependentRequired": {
                    "source": ["kind"],
                    "kind": ["source"],
                    "location": ["source"],
                    "container": ["source"],
                }
            },
        ),
    ]
    if source:
        rules.append(
            Rule(
                ("source-missing",),
                {
                    "if": holds(asserter=cm.SBOM_TOOL, method=cm.SYNTHESIZED),
                    "else": has("source"),
                },
            )
        )
    return rules


def facet_rules(source: bool = True) -> list[Rule]:
    """The rules a claim and a candidate share
    (``pitloom.core.claim._check.facet_problems``)."""
    return [*_pair_rules(), *_method_rules(), *_tool_and_source_rules(source)]


def _claim_only_rules() -> list[Rule]:
    """R11, R12, R13 and the ``tool`` of a change step: the rules of a
    claim that a candidate has not."""
    bounded = [cm.LOWER_BOUND, cm.NOT_MEASURED]
    by_tool = [cm.CHANGE_RESPELLED, cm.CHANGE_EXPANDED]
    beyond_form = [kind for kind in cm.CHANGE_KINDS if kind != cm.CHANGE_FORM]
    return [
        Rule(("budget-missing",), when(holds(basis=cm.LOWER_BOUND), has("budget"))),
        Rule(("value-not-allowed",), when(holds(basis=bounded), lacks("value"))),
        Rule(
            ("reason-missing", "reason-not-allowed"),
            {
                "if": holds(basis=cm.NOT_MEASURED),
                "then": has("reason"),
                "else": lacks("reason"),
            },
        ),
        Rule(
            ("tool-missing-change",),
            when(
                {
                    "properties": {"change": {"contains": {"enum": by_tool}}},
                    "required": ["change"],
                },
                has("tool"),
            ),
        ),
        Rule(
            ("written-form-only",),
            when(
                has("written"),
                {
                    "properties": {"change": {"contains": {"enum": beyond_form}}},
                    "required": ["change"],
                },
            ),
        ),
        Rule(("written-matched",), when(holds(method=cm.MATCHED), lacks("written"))),
    ]


def claim_rules(source: bool = True) -> list[Rule]:
    """Every rule of a claim record; *source* as for :func:`facet_rules`."""
    return [*facet_rules(source), *_claim_only_rules()]


def claim_schema(source: bool = True, **more: Schema) -> Schema:
    """A claim record, with the keys of *more* as well, each required;
    *source* as for :func:`facet_rules`."""
    properties = {**claim_properties(), **more}
    return closed(properties, ["asserter", "basis", *more], claim_rules(source))
