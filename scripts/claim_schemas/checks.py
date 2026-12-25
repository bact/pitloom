# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which problem code of :data:`pitloom.core.claim.PROBLEM_CODES` the
generated schemas say, which in part and which they cannot.

A code is said by a conditional rule (read from the rules themselves),
by a keyword (:data:`BY_KEYWORD`), in part (:data:`IN_PART`) or not at
all (:data:`NOT_SAID`). A code in none of the four stops the generator:
a new check is classified before its page is written.

See also: :mod:`scripts.claim_schemas.claim` and
:mod:`scripts.claim_schemas.records` (the rules).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import LIST_FIELDS
from scripts.claim_schemas.claim import claim_rules
from scripts.claim_schemas.records import record_rules

__all__ = [
    "BY_KEYWORD",
    "IN_PART",
    "NOT_SAID",
    "OTHER_LIMITS",
    "code_rows",
    "rule_codes",
]

_CLOSED: Final = "`additionalProperties` false: a key outside the record's own"
_TYPE: Final = "`type`"
_LATER: Final = (
    "a kebab-case word outside the list passes, as a later release may "
    "register it (the term pages list the words of this one)"
)
_SPELLING: Final = (
    f"the `pattern` of a word refuses one that is not kebab-case; {_LATER}"
)
_KNOWN_SLOT: Final = (
    "a known slot of a licence that is wrong here is refused, and one that is "
    "not snake_case; another slot passes, as a later release may name it"
)
_ONE_LINE: Final = (
    "the `pattern` of a source outcome refuses it; the one-line string of a "
    "claim has no schema"
)
_VOCABULARY: Final = "a rule of the vocabularies themselves, not of a record"

#: The codes a keyword says, with the keyword.
BY_KEYWORD: Final[Mapping[str, str]] = {
    "technique-not-kebab": "the `pattern` of a word",
    "technique-stand-in": "`not` one of the four stand-ins",
    "change-empty": (
        "`minItems` 1 of `change` refuses `change: []`, the one way a record "
        "holds an empty change (the reader's code for it: `value-not-in-list`)"
    ),
    "change-repeated": "`uniqueItems` of `change`",
    "location-not-several": "`minItems` 2 of a list `location`",
    "outcome-unavailable": "a pattern a source outcome does `not` match",
    "outcome-missing": "the `pattern` of a source outcome",
    "candidates-too-few": "`minItems` 2 of `candidate`",
    "candidate-repeated": "`uniqueItems` of `candidate`",
    "record-kind-wrong": "`const` of `kind`",
    "record-schema-wrong": "`const` of `schema`",
    "facet-missing": "`required`",
    "method-read-written": "`not` the word `read` in `method`",
    "unknown-key": _CLOSED,
    "legacy-key": _CLOSED,
    "statement-key-unknown": _CLOSED,
    "value-not-string": _TYPE,
    "statement-schema-wrong": "`const` of `schema`",
    "statement-kind-wrong": "`const` of `kind`",
    "map-not-object": _TYPE,
    "map-empty": "`minProperties` 1",
    "entry-not-object": _TYPE,
    "list-not-array": _TYPE,
    "list-empty": "`minItems` 1",
    "key-missing": "`required`",
    "pair-not-places": "`type`, `minItems` and `maxItems` of `pair`",
}
#: The codes said in part, with the part said and the part not said.
IN_PART: Final[Mapping[str, str]] = {
    "value-not-in-list": _SPELLING,
    "technique-unregistered": _SPELLING,
    "rule-unknown": f"the known eligibility rule is refused, and {_SPELLING}",
    "reason-unknown": (
        "a known word that is no reason of a claim is refused (one of no "
        "claim, of no conclusion, `entry-unsupported`), and one that is not "
        f"kebab-case; {_LATER}"
    ),
    "reason-not-of-outcome": (
        "patterns a source outcome does `not` match: a known outcome with no "
        "reason where it has one, or with a known reason that is not its own; "
        f"{_LATER}"
    ),
    "reason-class-wrong": (
        "another known class is refused, and a word that is not kebab-case; "
        f"{_LATER}. The reader of this version says any other word is wrong, "
        "and reads past it"
    ),
    "reason-class-malformed": (
        "`type` refuses one that is no string, and the `pattern` of a source "
        "outcome a segment given twice or badly written; the one-line string "
        "of a claim has no schema"
    ),
    "rule-not-eligibility": f"`not` one of the rules of a claim; {_LATER}",
    "reason-not-naming": (
        f"`not` one of the known reasons that name no licence; {_LATER}"
    ),
    "no-conclusion-unknown": (
        "a known reason of a source that gave nothing is refused, and a word "
        f"that is not kebab-case; {_LATER}"
    ),
    "coexisting-wrong-slot": (
        "for a field that is neither `license` nor one that holds a list "
        f"({', '.join(f'`{field}`' for field in LIST_FIELDS)}) every "
        f"`coexisting` candidate is refused; {_KNOWN_SLOT}"
    ),
    "coexisting-rule-wrong": (
        "for a field that holds a list: with a `passed-over` candidate the "
        "rule is named and is not `no-rule`; with every candidate "
        f"`coexisting` it is named and no other known rule; {_LATER}"
    ),
    "licence-slot-wrong": _KNOWN_SLOT,
    "no-conclusion-with-selected": (
        "a `selected` candidate beside `no_conclusion` is refused in the slot "
        "`license_concluded`, and for a field other than `license` in any; a "
        "licence `selected` in a slot a later release names passes"
    ),
    "rule-slot-not-of-field": (
        "a key of a licence's `rule` that is not snake_case is refused, and "
        "one this version does not know passes; for another field the key is "
        "the field's own name, which a schema cannot compare"
    ),
    "selected-repeated": (
        "`maxContains` 1: for the field `license` one `selected` candidate at "
        "most in each slot this version knows, for another field one in a "
        "record; two in a slot a later release names pass"
    ),
    "grade-pair-invalid": (
        "two places that differ, none below 0; a place past the last "
        "candidate is not said"
    ),
    "empty-string": _ONE_LINE,
    "bad-separator": _ONE_LINE,
    "no-key": _ONE_LINE,
    "repeated-key": _ONE_LINE,
}
#: The codes no schema says, with why.
NOT_SAID: Final[Mapping[str, str]] = {
    "vocabulary-not-kebab": _VOCABULARY,
    "value-in-two-lists": _VOCABULARY,
    "value-is-word-of-other": _VOCABULARY,
    "tool-differs": "a record writes one `tool`",
    "rule-repeated": "a JSON object holds a key once",
    "key-not-string": "a JSON key is a string",
    "slot-not-of-field": "compares a candidate's `slot` with the `field`",
    "candidate-field-differs": "a candidate writes no field: it is the record's",
    "candidate-names-element": "no key of a candidate names the element",
    "grade-pair-repeated": "compares the pairs of two grades, in either order",
    "key-in-both-maps": "compares the keys of two maps",
    "numbering-gap": "the one-line string of a claim has no schema",
    "listed-same-as-source": "compares `listed` with `source`",
    "listed-not-of-source": "compares the NFC form of `listed` with `source`",
}
#: What else the schemas do not say, or say more narrowly than the
#: reader; none has a problem code.
OTHER_LIMITS: Final[tuple[str, ...]] = (
    "A closed list is open to a word registered later: any kebab-case word "
    "is accepted, a word of another list too, but for a known word that "
    "belongs to another key of the same name. A rule is said of the words "
    "this version knows; of a record that holds another word where the rule "
    "or its exception reads one, the rule says nothing.",
    "The value of a setting this version knows keeps its closed shape: "
    "`model_reader` is one of two words.",
    "The order of an object's keys (RFC 8785) and of a sorted list "
    "(`applies_to`, `scope.element`, `unified`, `fragment`, the candidates "
    "of a conflict record): JSON Schema has no keyword for an order.",
    "A `Location` of several keys in a source outcome has two at least: "
    "the string joins the keys into one text.",
    "The `criterion` of a unification record is any string: the code has "
    "no closed list of it.",
    "An entry of `legacy` is any object: the old form, which leaves with its writers.",
    "An `asked` text of a run record, and the value of a setting this "
    "version does not know, is any string of its length: the check also "
    "refuses one with a character that is not printable "
    "(`str.isprintable`), which JSON Schema has no keyword for.",
    "Narrower than the reader: an empty `resolution` or `expansion` list is "
    "refused (the reader takes it; none is written).",
    "Narrower than the reader: a number such as `1.0` is an integer to "
    "JSON Schema and no place of a `pair` to the reader.",
)


#: The keywords a conditional rule is written with.
_RULE_KEYWORDS: Final = ("if", "dependentRequired", "not")


def rule_codes() -> dict[str, str]:
    """The codes a conditional rule says, each with the keywords of its
    rules."""
    found: dict[str, set[str]] = {}
    for rule in (*claim_rules(), *record_rules()):
        keywords = {f"`{word}`" for word in _RULE_KEYWORDS if word in rule.schema}
        for code in rule.codes:
            found.setdefault(code, set()).update(keywords)
    return {code: ", ".join(sorted(words)) for code, words in found.items()}


def code_rows() -> list[tuple[str, str, str, str]]:
    """Each problem code, sorted, with its rule, whether the schemas say
    it (``yes``, ``in part``, ``no``) and how or why not.

    Raises:
        ValueError: A code is in no table and in no rule.
    """
    by_rule = rule_codes()
    rows: list[tuple[str, str, str, str]] = []
    for code, rule in sorted(cm.PROBLEM_CODES.items()):
        if code in IN_PART:
            rows.append((code, rule, "in part", IN_PART[code]))
        elif code in NOT_SAID:
            rows.append((code, rule, "no", NOT_SAID[code]))
        elif code in BY_KEYWORD:
            rows.append((code, rule, "yes", BY_KEYWORD[code]))
        elif code in by_rule:
            rows.append((code, rule, "yes", f"a rule: {by_rule[code]}"))
        else:
            raise ValueError(
                f"problem code {code}: say in scripts/claim_schemas/checks.py "
                "whether a schema says it"
            )
    return rows
