# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The words of a closed list that a later Pitloom added: what a reader of
others' data lets through (step 9, Q5 C, ruled).

For merge readers and the conflict parser only; a test holds the list of
importers. The checks (:mod:`pitloom.core.claim._check`,
:mod:`pitloom.core.claim._check_conflict`) and every writer stay closed: a
word Pitloom itself writes wrongly is still refused.

A word is taken for a later one (:func:`is_later_word`) when it is
kebab-case, of at most :data:`MAX_LATER_WORD` characters and in no closed
list of the claim model: a word known under another key is misplaced, not
new (rule R2 gives a word one vocabulary), and so is a misspelt one that is
not kebab-case. :func:`standing` removes from a reader's problems those that
come from such a word alone; any other problem stands.

See also: :mod:`pitloom.core.claim.class_problems` (the other problems a
reader passes over) and
:mod:`pitloom.assemble.spdx3._fragments_later_words` (the merge's line).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from pitloom.core.claim import _vocab as v
from pitloom.core.claim._check import source_part_problems
from pitloom.core.claim._check_vocabulary import is_kebab_case
from pitloom.core.claim._outcome import OUTCOME_KEY_ORDER, outcome_text_problems
from pitloom.core.claim._problems import ClaimProblem, problem
from pitloom.core.claim._string import SegmentReader
from pitloom.core.claim._techniques import TECHNIQUES
from pitloom.core.run_settings import APPLIES_TO_WORDS

__all__ = [
    "MAX_LATER_WORD",
    "LaterWord",
    "claim_record_words",
    "claim_string_words",
    "conflict_words",
    "is_later_word",
    "later_outcome",
    "outcome_words",
    "standing",
]

#: The longest word taken for a later one.
MAX_LATER_WORD: Final = 64

#: Every word of every closed list, the technique registry's too.
_KNOWN: Final[frozenset[str]] = frozenset(
    word for words in v.VOCABULARIES.values() for word in words
) | frozenset(one.name for one in TECHNIQUES)

#: The keys of a claim whose value is one word of a closed list, as a record
#: spells them, and as a claim string does.
_CLAIM_KEYS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "asserter": "Asserter",
        "basis": "Basis",
        "kind": "Kind",
        "method": "Method",
        "technique": "Technique",
        "reason": "Reason",
        "rule": "Rule",
    }
)
_AGREES_WORD_KEYS: Final = ("asserter", "basis", "kind", "method", "technique")
_OUTCOME_KEYS: Final[Mapping[str, str]] = MappingProxyType(
    {"kind": "Kind", "outcome": "Outcome", "reason": "Reason"}
)

#: The problems that follow from a word of a key being unknown, beside
#: ``value-not-in-list`` and ``facet-missing`` at the key itself.
_DERIVED: Final[Mapping[str, frozenset[str]]] = MappingProxyType(
    {
        "asserter": frozenset({"licence-slot-wrong"}),
        "basis": frozenset({"reason-not-allowed"}),
        "method": frozenset(
            {
                "technique-without-method",
                "technique-wrong-class",
                "tool-basis-by-method",
                "tool-declared",
                "reference-not-matched",
            }
        ),
        "kind": frozenset({"kind-missing", "asserter-not-tool", "licence-slot-wrong"}),
        "change": frozenset({"written-form-only"}),
        "technique": frozenset({"technique-unregistered"}),
        "reason": frozenset(
            {"reason-unknown", "reason-not-of-outcome", "reason-not-naming"}
        ),
        "rule": frozenset({"rule-unknown", "coexisting-rule-wrong"}),
        "eligibility_rule": frozenset({"rule-not-eligibility"}),
        "status": frozenset(
            {"slot-missing", "why-not-passed-over", "coexisting-rule-wrong"}
        ),
        "no_conclusion": frozenset({"no-conclusion-unknown"}),
    }
)
#: Problems of a whole record, whatever candidate or slot holds the word.
_OF_RECORD: Final[frozenset[str]] = frozenset({"coexisting-rule-wrong"})


@dataclass(frozen=True, order=True)
class LaterWord:
    """A *word* this version does not know, at the key *key* of the part
    *scope* (``""``, ``agrees[<i>]``, ``candidate[<i>]``, ``grade[<i>]``,
    ``rule[<i>]``), as a problem's place names it."""

    scope: str
    key: str
    word: str


def is_later_word(key: str, value: object) -> bool:
    """Whether *value*, of the key *key*, is taken for a word a later
    Pitloom added (see the module)."""
    known = APPLIES_TO_WORDS if key == "applies_to" else _KNOWN
    return (
        isinstance(value, str)
        and len(value) <= MAX_LATER_WORD
        and is_kebab_case(value)
        and value not in known
    )


def _one(scope: str, key: str, value: object) -> list[LaterWord]:
    if isinstance(value, str) and is_later_word(key, value):
        return [LaterWord(scope, key, value)]
    return []


def _changes(scope: str, items: list[str]) -> list[LaterWord]:
    """The later kinds of the list ``change``: none when a bad item of it
    is no later word, or an item is given twice."""
    bad = [item for item in items if item not in v.CHANGE_KINDS]
    if len(set(items)) != len(items) or not all(
        is_later_word("change", item) for item in bad
    ):
        return []
    return [LaterWord(scope, "change", item) for item in bad]


def claim_record_words(record: object, scope: str = "") -> list[LaterWord]:
    """The later words of *record*, a claim record as read from JSON, its
    ``agrees`` too."""
    if not isinstance(record, Mapping):
        return []
    found: list[LaterWord] = []
    for key in _CLAIM_KEYS:
        found += _one(scope, key, record.get(key))
    change = record.get("change")
    if isinstance(change, list) and all(isinstance(i, str) for i in change):
        found += _changes(scope, change)
    agrees = record.get("agrees")
    prefix = f"{scope}." if scope else ""
    for index, entry in enumerate(agrees if isinstance(agrees, list) else ()):
        if isinstance(entry, Mapping):
            for key in _AGREES_WORD_KEYS:
                found += _one(f"{prefix}agrees[{index}]", key, entry.get(key))
    return found


def claim_string_words(text: str) -> list[LaterWord]:
    """The later words of *text*, a claim string."""
    reader = SegmentReader()
    reader.read(text)
    found: list[LaterWord] = []
    for key, name in _CLAIM_KEYS.items():
        found += _one("", key, reader.text(name))
    change = reader.text("Change")
    if change is not None:
        found += _changes("", [item.strip() for item in change.split(",")])
    return found


def outcome_words(text: str) -> list[LaterWord]:
    """The later words of *text*, a source outcome string."""
    reader = SegmentReader(OUTCOME_KEY_ORDER)
    reader.read(text)
    found: list[LaterWord] = []
    for key, name in _OUTCOME_KEYS.items():
        found += _one("", key, reader.text(name))
    return found


def conflict_words(statement: Mapping[object, object]) -> list[LaterWord]:
    """The later words of *statement*, a conflict statement as read from
    JSON."""
    found = _one("", "no_conclusion", statement.get("no_conclusion"))
    candidates = statement.get("candidate")
    for index, entry in enumerate(candidates if isinstance(candidates, list) else ()):
        if isinstance(entry, Mapping):
            scope = f"candidate[{index}]"
            found += claim_record_words(entry, scope)
            for key in ("status", "eligibility_rule"):
                found += _one(scope, key, entry.get(key))
    grades = statement.get("grade")
    for index, entry in enumerate(grades if isinstance(grades, list) else ()):
        if isinstance(entry, Mapping):
            found += _one(f"grade[{index}]", "grade", entry.get("grade"))
    rules = statement.get("rule")
    if isinstance(rules, Mapping):
        slots = sorted(
            (slot for slot in rules if isinstance(slot, str)),
            key=lambda slot: slot.encode("utf-16-be", "surrogatepass"),
        )
        for index, slot in enumerate(slots):
            found += _one(f"rule[{index}]", "rule", rules[slot])
    return found


def _placed(place: str) -> tuple[str, str]:
    """The ``(scope, key)`` of a problem's *place*."""
    parts = [p for p in place.split(".") if not p.startswith("segment[")]
    if not parts:
        return "", ""
    last = parts[-1]
    for stem in ("grade", "rule"):
        if last.startswith(f"{stem}["):
            return ".".join(parts), stem
    if last.endswith("]"):
        return ".".join(parts), ""
    return ".".join(parts[:-1]), last


def _comes_of(found: ClaimProblem, word: LaterWord) -> bool:
    """Whether *found* comes of *word* being unknown."""
    scope, key = _placed(found.place)
    if found.code in _OF_RECORD and found.code in _DERIVED.get(word.key, ()):
        return True
    if found.code == "candidate-repeated":
        # Two candidates that differ only in words read as none are one.
        return word.scope == scope
    if word.scope != scope:
        return False
    if found.code in ("value-not-in-list", "facet-missing"):
        return key.lower() == word.key
    return found.code in _DERIVED.get(word.key, ())


def standing(
    problems: Iterable[ClaimProblem], words: Iterable[LaterWord]
) -> tuple[ClaimProblem, ...]:
    """The problems of *problems* that no word of *words* accounts for."""
    known = tuple(words)
    return tuple(p for p in problems if not any(_comes_of(p, w) for w in known))


def later_outcome(text: str) -> tuple[ClaimProblem, ...]:
    """The problems of *text* as an outcome string
    (:func:`~pitloom.core.claim.outcome_text_problems`) that no later word
    accounts for. An unknown ``Outcome`` leaves the rules that do not hang on
    it: those of the source."""
    problems = outcome_text_problems(text)
    words = outcome_words(text)
    if not words:
        return problems
    if any(word.key == "outcome" for word in words):
        reader = SegmentReader(OUTCOME_KEY_ORDER)
        reader.read(text)
        source = reader.source()
        if source is not None:
            problems += tuple(source_part_problems(source))
            if source.kind is None:
                problems += (problem("kind-missing", "kind"),)
    return standing(problems, words)
