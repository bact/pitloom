# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The terms of each vocabulary of the claim model, as the registries
hold them: a term, its class and its definition where the code has one,
and whether its name is provisional.

A definition is the technique registry's own sentence, or, for the
closed lists and the classes of a reason,
:data:`pitloom.core.claim.definitions.DEFINITIONS`; :func:`undefined`
lists each term with neither.

See also: ``scripts/generate_claim_schemas.py`` (the pages).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.claim.definitions import DEFINITIONS
from pitloom.core.claim.outcome_names import OUTCOME_UNAVAILABLE, OUTCOME_USED
from pitloom.core.claim.technique_names import TECHNIQUE_TEMPLATE_COMPOSITION

__all__ = [
    "REASON_CLASS",
    "TECHNIQUE",
    "UNWRITTEN",
    "Term",
    "Vocabulary",
    "undefined",
    "vocabularies",
]

#: The vocabulary of the technique registry, its stand-ins apart (they
#: are a closed list of their own).
TECHNIQUE: Final = "technique"
#: The vocabulary of the classes of a reason.
REASON_CLASS: Final = "reason-class"

#: The words a reader may meet in a statement of another tool, or of an
#: agent or a user, and that Pitloom writes in none of its own, by their
#: vocabulary. A writer of one takes it off here.
UNWRITTEN: Final[Mapping[str, frozenset[str]]] = {
    "asserter": frozenset({cm.AI_AGENT}),
    "basis": frozenset({cm.LOWER_BOUND}),
    "change-kind": frozenset({cm.CHANGE_ESCAPED}),
    "method-class": frozenset({cm.READ}),
    "outcome": frozenset({OUTCOME_UNAVAILABLE, OUTCOME_USED}),
    "selection-rule": frozenset({cm.RULE_SYNTHESIZED_YIELDS}),
    "source-kind": frozenset({cm.KIND_LINKED_DOCUMENT, cm.KIND_SESSION}),
    "stand-in-technique": frozenset({cm.STAND_IN_CREATED, cm.STAND_IN_VERSION}),
    TECHNIQUE: frozenset({cm.TECHNIQUE_LICENSE_NAME, TECHNIQUE_TEMPLATE_COMPOSITION}),
}


@dataclass(frozen=True)
class Term:
    """One term: its *name*, its *group* (the class of a reason, the
    method class of a technique; ``None`` where the code has none), its
    *definition* (``None``: none in the code) and whether the name is
    *provisional*."""

    name: str
    group: str | None
    definition: str | None
    provisional: bool


@dataclass(frozen=True)
class Vocabulary:
    """One vocabulary: its *name* and its *terms*, in the order of the
    registry."""

    name: str
    terms: tuple[Term, ...]

    @property
    def undefined(self) -> tuple[str, ...]:
        """The names of its terms with no definition."""
        return tuple(term.name for term in self.terms if term.definition is None)


def _term(vocabulary: str, name: str) -> Term:
    registered = cm.TECHNIQUES_BY_NAME.get(name)
    return Term(
        name=name,
        group=cm.reason_class(name) or cm.technique_class(name),
        definition=(
            DEFINITIONS.get(vocabulary, {}).get(name)
            if registered is None
            else registered.definition
        ),
        provisional=name in cm.PROVISIONAL,
    )


def vocabularies() -> list[Vocabulary]:
    """Every vocabulary, sorted by name: the closed lists, the technique
    registry and the classes of a reason."""
    named: dict[str, tuple[str, ...]] = dict(cm.VOCABULARIES)
    named[TECHNIQUE] = tuple(
        entry.name
        for entry in cm.TECHNIQUES
        if entry.name not in cm.STAND_IN_TECHNIQUES
    )
    named[REASON_CLASS] = cm.REASON_CLASSES
    return [
        Vocabulary(name, tuple(_term(name, word) for word in values))
        for name, values in sorted(named.items())
    ]


def undefined() -> list[tuple[str, str]]:
    """Each term with no definition in the code, as ``(vocabulary,
    term)``, in the order of the pages."""
    return [
        (vocabulary.name, name)
        for vocabulary in vocabularies()
        for name in vocabulary.undefined
    ]
