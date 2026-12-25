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
list of the claim model, ``applies_to`` among them: a word known under
another key is misplaced, not new (rule R2 gives a word one vocabulary), and
so is a misspelt one that is not kebab-case. :func:`standing` removes from a
reader's problems those that come from such a word alone, and
:func:`made_in_claim` and :func:`made_by_reading` those that hang on the
other facets of the claim or candidate too; any other problem stands.

See also: :mod:`pitloom.core.claim.class_problems` (the other problems a
reader passes over) and
:mod:`pitloom.assemble.spdx3._fragments_later_words` (the merge's line).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Final

from pitloom.core.claim import _vocab as v
from pitloom.core.claim._candidate_json import candidate_text
from pitloom.core.claim._check import source_part_problems
from pitloom.core.claim._check_vocabulary import is_kebab_case
from pitloom.core.claim._outcome import OUTCOME_KEY_ORDER, outcome_text_problems
from pitloom.core.claim._problems import ClaimProblem, problem
from pitloom.core.claim._records import Candidate
from pitloom.core.claim._string import SegmentReader
from pitloom.core.claim._techniques import TECHNIQUE_MERKLE_ROOT, TECHNIQUES
from pitloom.core.run_settings import APPLIES_TO_WORDS

__all__ = [
    "MAX_LATER_WORD",
    "LaterWord",
    "claim_record_words",
    "claim_string_words",
    "conflict_words",
    "is_later_word",
    "later_outcome",
    "made_by_reading",
    "made_in_claim",
    "outcome_words",
    "standing",
    "unread_agreeing",
]

#: The longest word taken for a later one.
MAX_LATER_WORD: Final = 64

#: Every word of every closed list, the technique registry's and
#: ``applies_to``'s too.
_KNOWN: Final[frozenset[str]] = (
    frozenset(word for words in v.VOCABULARIES.values() for word in words)
    | frozenset(one.name for one in TECHNIQUES)
    | frozenset(APPLIES_TO_WORDS)
)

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
        "asserter": frozenset({"licence-slot-wrong", "technique-without-method"}),
        "basis": frozenset({"reason-not-allowed"}),
        "method": frozenset(
            {
                "technique-wrong-class",
                "tool-declared",
                "reference-not-matched",
            }
        ),
        "kind": frozenset({"kind-missing", "asserter-not-tool"}),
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


def is_later_word(value: object) -> bool:
    """Whether *value* is taken for a word a later Pitloom added (see the
    module)."""
    return (
        isinstance(value, str)
        and len(value) <= MAX_LATER_WORD
        and is_kebab_case(value)
        and value not in _KNOWN
    )


def _one(scope: str, key: str, value: object) -> list[LaterWord]:
    if isinstance(value, str) and is_later_word(value):
        return [LaterWord(scope, key, value)]
    return []


def _changes(scope: str, items: list[str]) -> list[LaterWord]:
    """The later kinds of the list ``change``: none when a bad item of it
    is no later word, or an item is given twice."""
    bad = [item for item in items if item not in v.CHANGE_KINDS]
    if len(set(items)) != len(items) or not all(map(is_later_word, bad)):
        return []
    return [LaterWord(scope, "change", item) for item in bad]


def _never_excused(record: Mapping[Any, Any], scope: str) -> set[str]:
    """The keys of *record* at which no word is taken for a later one: its
    asserter may have there none of what the record holds, whatever the
    word. An ``sbom-author`` or ``ai-agent`` claim has no method; a claim
    (not a candidate, which has a *scope*) of an asserter that is never
    ``not-measured`` has no reason."""
    asserter = record.get("asserter")
    never: set[str] = set()
    if asserter in (v.SBOM_AUTHOR, v.AI_AGENT):
        never.add("method")
    if not scope and record.get("reason") is not None:
        if asserter in (v.ORIGINATOR, v.OTHER_PARTY, v.SBOM_AUTHOR, v.AI_AGENT):
            never.add("basis")
    return never


def claim_record_words(record: object, scope: str = "") -> list[LaterWord]:
    """The later words of *record*, a claim record as read from JSON, its
    ``agrees`` too. One at a key where the asserter may have nothing
    (:func:`_never_excused`) is none: the record is refused as before."""
    if not isinstance(record, Mapping):
        return []
    found: list[LaterWord] = []
    never = _never_excused(record, scope)
    for key in _CLAIM_KEYS:
        if key not in never:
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


def conflict_words(statement: Mapping[Any, Any]) -> list[LaterWord]:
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


def _comes_of(found: ClaimProblem, held: Mapping[str, set[str]]) -> bool:
    """Whether *found* comes of an unknown word, *held* being the keys that
    have one, by scope."""
    scope, key = _placed(found.place)
    keys = held.get(scope, set())
    if found.code in ("value-not-in-list", "facet-missing"):
        return key.lower() in keys
    return any(found.code in _DERIVED.get(one, ()) for one in keys)


def standing(
    problems: Iterable[ClaimProblem], words: Iterable[LaterWord]
) -> tuple[ClaimProblem, ...]:
    """The problems of *problems* that no word of *words* accounts for."""
    held: dict[str, set[str]] = {}
    of_record: set[str] = set()
    for word in words:
        held.setdefault(word.scope, set()).add(word.key)
        of_record |= _OF_RECORD & _DERIVED.get(word.key, frozenset())
    return tuple(
        p for p in problems if p.code not in of_record and not _comes_of(p, held)
    )


def _of_candidates(
    words: Iterable[LaterWord],
) -> dict[str, set[tuple[str, str, str]]]:
    """The words of each candidate, by its place, the scope of each relative
    to it."""
    found: dict[str, set[tuple[str, str, str]]] = {}
    for word in words:
        place, _, within = word.scope.partition(".")
        found.setdefault(place, set()).add((within, word.key, word.word))
    return found


def _made(record: Mapping[str, object], keys: set[str]) -> set[tuple[str, str]]:
    """The ``(code, key)`` of each problem of *record*, a claim record or a
    candidate, that the later words at its *keys* account for with what it
    has at others."""
    asserter, method = record.get("asserter"), record.get("method")
    made: set[tuple[str, str]] = set()
    # The originator's licence text matched is still the originator's: the
    # technique says which match is of that sort.
    if "technique" in keys and (asserter, method) == (v.ORIGINATOR, v.MATCHED):
        if record.get("kind") != v.KIND_LINKED_DOCUMENT:
            made.add(("asserter-not-tool", "asserter"))
    # A value of the tool's own needs no source by one method or technique.
    if (asserter == v.SBOM_TOOL or "asserter" in keys) and (
        method == v.SYNTHESIZED
        or record.get("technique") == TECHNIQUE_MERKLE_ROOT
        or keys & {"method", "technique"}
    ):
        made.add(("source-missing", "source"))
    # Of an SBOM author, one kind of source alone may state a declared licence.
    if "kind" in keys and asserter == v.SBOM_AUTHOR:
        if record.get("slot") == v.LICENSE_DECLARED_SLOT:
            made.add(("licence-slot-wrong", "slot"))
    return made


def made_in_claim(
    problems: Iterable[ClaimProblem],
    record: Mapping[str, object],
    words: Iterable[LaterWord],
) -> tuple[ClaimProblem, ...]:
    """The problems of *problems*, those of the claim read from *record*, less
    the ones that a later word of *words* accounts for with the other facets:
    ``asserter-not-tool`` where a later technique may be one that leaves a
    matched value the originator's, and ``source-missing`` where the method or
    technique may be one that needs no source."""
    made = _made(record, {word.key for word in words if not word.scope})
    return tuple(p for p in problems if (p.code, p.place) not in made)


def made_by_reading(
    problems: Iterable[ClaimProblem],
    candidates: Sequence[Candidate],
    entries: Sequence[Mapping[str, object]],
    words: Iterable[LaterWord],
) -> tuple[ClaimProblem, ...]:
    """The problems of *problems*, those of a conflict record read from
    *entries*, less the ones that reading a later word of *words* as none
    made: ``candidate-repeated`` of a candidate that no earlier one with the
    same later words reads as, those of a claim (:func:`made_in_claim`), and
    ``licence-slot-wrong`` of an SBOM author's declared licence of a later
    kind."""
    held = _of_candidates(words)
    seen: set[tuple[str, frozenset[tuple[str, str, str]]]] = set()
    made: set[tuple[str, str]] = set()
    for index, (candidate, entry) in enumerate(zip(candidates, entries, strict=True)):
        place = f"candidate[{index}]"
        own = frozenset(held.get(place, ()))
        written = (candidate_text(candidate), own)
        if written not in seen:
            made.add(("candidate-repeated", place))
        seen.add(written)
        keys = {key for within, key, _ in own if not within}
        made |= {(code, f"{place}.{key}") for code, key in _made(entry, keys)}
    return tuple(p for p in problems if (p.code, p.place) not in made)


def unread_agreeing(words: Iterable[LaterWord]) -> bool:
    """Whether a word of *words* keeps an entry of ``agrees`` from being
    read: one of a closed type, so a writer of the record would lose the
    entry. A technique is kept as written."""
    return any("agrees[" in w.scope and w.key != "technique" for w in words)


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
