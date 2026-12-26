# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The schema of a claim record: its keys, their closed lists and the
rules of :func:`pitloom.core.claim.claim_problems` that JSON Schema can
say.

The lists come from the registries; a table the checks keep private is
read from the public function that stands for it
(:func:`pitloom.core.claim.default_basis`,
:func:`pitloom.core.claim.effective_method`). A list is open: a rule
names the words it refuses, never those it allows, and a rule that would
read a word registered later as the opposite of a known one names the
known words it is about. The shape of each rule is
written here by hand, and ``tests/scripts/test_claim_schemas_rules.py``
holds it to the checks over a grid of claims.

See also: :mod:`scripts.claim_schemas.records` (the statements that hold
a claim record) and :mod:`scripts.claim_schemas.checks`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import fields
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.claim.agrees import AGREES_KEY, AGREES_VOCABULARIES
from pitloom.core.claim.technique_names import TECHNIQUE_MERKLE_ROOT
from scripts.claim_schemas.parts import (
    TEXT,
    Rule,
    Schema,
    closed,
    has,
    holds,
    known,
    lacks,
    never,
    none_of,
    numbered_texts,
    same_keys,
    texts,
    when,
    without,
    word,
)

__all__ = [
    "PLAIN_KEYS",
    "claim_properties",
    "claim_rules",
    "claim_schema",
    "facet_rules",
    "own_methods",
    "reason_words",
    "rule_words",
    "techniques",
]


#: The keys of a claim record whose value is any string. A key of
#: :data:`pitloom.core.claim.KEY_ORDER` that is neither here nor given a
#: type in :func:`claim_properties` stops the generator.
PLAIN_KEYS: Final[tuple[str, ...]] = (
    "source",
    "listed",
    "container",
    "package",
    "tool",
    "reference",
    "budget",
    "count",
    "written",
    "superseded",
    "value",
    "note",
)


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


def reason_words() -> list[str]:
    """Every word a key of the code holds a reason with: the reasons of a
    source, those of no claim and those of no conclusion. A key refuses
    the ones that are another key's."""
    return [
        word
        for name in ("reason", "no-claim-reason", "no-conclusion-reason")
        for word in cm.VOCABULARIES[name]
    ]


def rule_words() -> list[str]:
    """Every rule of a claim: those of a selection and of a conclusion."""
    return [*cm.SELECTION_RULES, *cm.CONCLUSION_RULES]


def own_methods() -> list[cm.MethodClass]:
    """The method classes whose value is Pitloom's own determination:
    those that give an ``sbom-tool`` claim its basis."""
    return [
        method
        for method in cm.METHOD_CLASSES
        if cm.default_basis(cm.SBOM_TOOL, method) is not None
    ]


def _agreeing() -> Schema:
    """An entry of ``agrees``: the keys of
    :class:`pitloom.core.claim.Agreeing`, ``source`` always, a word for
    each closed list of
    :data:`pitloom.core.claim.agrees.AGREES_VOCABULARIES` and for
    ``technique``, which the check asks to be kebab-case only. Its
    Asserter-Basis pair meets the rules of a claim's.

    Raises:
        ValueError: The entry's keys and the code's differ.
    """
    entry: Schema = {
        "source": {"type": "string", "minLength": 1},
        "technique": word(),
        "tool": TEXT,
    }
    entry.update({key: word() for key in AGREES_VOCABULARIES})
    same_keys("agrees entry", entry, [f.name for f in fields(cm.Agreeing)])
    return closed(entry, ["source"], _pair_rules())


def claim_properties() -> Schema:
    """Each key of a claim record with its type, a word for a closed list,
    in the order of :data:`pitloom.core.claim.KEY_ORDER`.

    Raises:
        ValueError: A key of the code is neither in :data:`PLAIN_KEYS` nor
            given a type here, or one of them is not a key of the code.
    """
    typed: Schema = dict.fromkeys(PLAIN_KEYS, TEXT)
    typed.update(
        {
            "asserter": word(),
            "basis": word(),
            "kind": word(),
            "method": word([cm.READ]),
            "technique": word(cm.STAND_IN_TECHNIQUES),
            "reason": word(without(reason_words(), cm.REASONS)),
            "rule": word(cm.ELIGIBILITY_RULES),
            "reason_class": word(),
            "change": {
                "type": "array",
                "items": word(),
                "minItems": 1,
                "uniqueItems": True,
            },
            "location": {"anyOf": [TEXT, texts(2)]},
            AGREES_KEY: {"type": "array", "items": _agreeing(), "minItems": 1},
        }
    )
    for stem in sorted(cm.NUMBERED_KEYS):
        typed[stem.lower()] = numbered_texts()
    keys = [key.lower().replace("-", "_") for key in cm.KEY_ORDER]
    same_keys("claim record", typed, keys)
    return {key: typed[key] for key in keys}


def _other_methods(method: str) -> list[str]:
    """The method classes a record writes but *method*."""
    return without(_written_methods(), [method])


def _method_is(method: str) -> Schema:
    """The object has a ``method``, and it is *method* or a class
    registered later. ``read`` is another class too: an ``agrees`` entry
    may carry it."""
    return {
        "properties": {"method": none_of(without(cm.METHOD_CLASSES, [method]))},
        **has("method"),
    }


def _pair_rules() -> list[Rule]:
    """R3, R4: the bases no claim of each asserter has, and of
    ``sbom-tool`` by its method class; ``declared`` is ``sbom-tool``'s
    with the method ``derived`` only."""
    rules = [
        Rule(
            ("asserter-basis-pair", "basis-tool-only"),
            never(asserter=asserter, basis=without(cm.BASES, allowed)),
        )
        for asserter, allowed in cm.ALLOWED_PAIRS.items()
        if without(cm.BASES, allowed)
    ]
    rules.append(
        Rule(
            ("tool-declared",),
            when(
                holds(asserter=cm.SBOM_TOOL, basis=cm.DECLARED),
                _method_is(cm.DERIVED),
            ),
        )
    )
    by_method = {
        method: cm.default_basis(cm.SBOM_TOOL, method) for method in own_methods()
    }
    rules += [
        Rule(
            ("tool-basis-by-method",),
            never(
                asserter=cm.SBOM_TOOL,
                method=method,
                basis=[b for b in cm.BASES if b in by_method.values() and b != basis],
            ),
        )
        for method, basis in by_method.items()
    ]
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
                    "allOf": [
                        holds(
                            asserter=[cm.ORIGINATOR, cm.OTHER_PARTY],
                            method=own_methods(),
                        ),
                        # A kind registered later may carry the claims of
                        # others, as a fragment does.
                        known(kind=without(cm.SOURCE_KINDS, [cm.KIND_FRAGMENT])),
                    ]
                },
                {
                    "properties": {
                        "asserter": none_of([cm.OTHER_PARTY]),
                        "method": none_of(without(own_methods(), [cm.MATCHED])),
                        # One of another class: technique-wrong-class.
                        "technique": none_of(
                            without(techniques(cm.MATCHED), [cm.TECHNIQUE_LICENSE_TEXT])
                        ),
                        "kind": none_of([cm.KIND_LINKED_DOCUMENT]),
                    },
                    **has("technique"),
                },
            ),
        ),
        Rule(
            ("technique-wrong-class",),
            when(
                holds(
                    asserter=reads,
                    technique=without(techniques(), techniques(cm.READ)),
                ),
                has("method"),
            ),
        ),
    ]
    rules += [
        Rule(
            ("technique-wrong-class",),
            never(technique=techniques(method), method=_other_methods(method)),
        )
        for method in cm.METHOD_CLASSES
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
                    "listed": ["source"],
                }
            },
        ),
    ]
    if source:
        rules.append(
            Rule(
                ("source-missing",),
                when(
                    {
                        # A word registered later may have no source, as a
                        # synthesized value and a Merkle root of the tool.
                        **known(
                            asserter=cm.ASSERTERS,
                            method=_written_methods(),
                            technique=[*techniques(), *cm.STAND_IN_TECHNIQUES],
                        ),
                        # A candidate that nobody is known to state has none.
                        **has("asserter"),
                        "not": {
                            **holds(asserter=cm.SBOM_TOOL),
                            "anyOf": [
                                holds(method=cm.SYNTHESIZED),
                                holds(technique=TECHNIQUE_MERKLE_ROOT),
                            ],
                        },
                    },
                    has("source"),
                ),
            )
        )
    return rules


def facet_rules(source: bool = True) -> list[Rule]:
    """The rules of a claim that read its facets together
    (``pitloom.core.claim._check``)."""
    return [*_pair_rules(), *_method_rules(), *_tool_and_source_rules(source)]


def _claim_only_rules() -> list[Rule]:
    """R11, R12, R13 and the ``tool`` of a change step: the rules of a
    claim that read its other keys."""
    bounded = [cm.LOWER_BOUND, cm.NOT_MEASURED]
    by_tool = [cm.CHANGE_RESPELLED, cm.CHANGE_EXPANDED]
    return [
        Rule(("budget-missing",), when(holds(basis=cm.LOWER_BOUND), has("budget"))),
        Rule(("value-not-allowed",), when(holds(basis=bounded), lacks("value"))),
        Rule(("reason-missing",), when(holds(basis=cm.NOT_MEASURED), has("reason"))),
        # Of the known bases only: one registered later may have a reason.
        Rule(
            ("reason-not-allowed",),
            when(
                holds(basis=without(cm.BASES, [cm.NOT_MEASURED])),
                lacks("reason"),
            ),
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
                    "properties": {"change": {"contains": none_of([cm.CHANGE_FORM])}},
                    "required": ["change"],
                },
            ),
        ),
        Rule(("written-matched",), when(holds(method=cm.MATCHED), lacks("written"))),
        Rule(
            ("reference-not-matched",),
            when(has("reference"), _method_is(cm.MATCHED)),
        ),
    ]


def reasons_by_class(reasons: Sequence[str]) -> dict[str, list[str]]:
    """*reasons* that have a class, by class, in the order of the classes."""
    found = {
        name: [r for r in reasons if cm.reason_class(r) == name]
        for name in cm.REASON_CLASSES
    }
    return {name: words for name, words in found.items() if words}


def class_rules(key: str, reasons: Sequence[str]) -> list[Rule]:
    """``reason_class`` beside *key*, whose known *reasons* have one: the
    class of the reason, and no class with no *key*."""
    rules = [
        Rule(
            ("reason-class-missing", "reason-class-wrong"),
            when(
                holds(**{key: found}),
                {
                    "properties": {
                        "reason_class": none_of(without(cm.REASON_CLASSES, [name]))
                    },
                    **has("reason_class"),
                },
            ),
        )
        for name, found in reasons_by_class(reasons).items()
    ]
    rules.append(
        Rule(
            ("reason-class-without-reason",),
            {"dependentRequired": {"reason_class": [key]}},
        )
    )
    return rules


def claim_rules(source: bool = True) -> list[Rule]:
    """Every rule of a claim record; *source* as for :func:`facet_rules`."""
    return [
        *facet_rules(source),
        *_claim_only_rules(),
        *class_rules("reason", cm.REASONS),
    ]


def claim_schema(source: bool = True, **more: Schema) -> Schema:
    """A claim record, with the keys of *more* as well, each required;
    *source* as for :func:`facet_rules`."""
    properties = {**claim_properties(), **more}
    return closed(properties, ["asserter", "basis", *more], claim_rules(source))
