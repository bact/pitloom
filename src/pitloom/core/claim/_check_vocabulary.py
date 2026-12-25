# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules the vocabularies of the claim model keep: every value
kebab-case (R1), no value or word of a value in two vocabularies (R2).

See also: :mod:`pitloom.core.claim._check` (the rules of a claim and of a
source outcome).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pitloom.core.claim import _vocab as v
from pitloom.core.claim._problems import ClaimProblem, problem
from pitloom.core.claim._techniques import TECHNIQUES

if TYPE_CHECKING:
    from collections.abc import Iterable

__all__ = ["SHARED_WORDS", "is_kebab_case", "vocabulary_problems"]

_KEBAB: Final = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

#: Words that are a whole value of one vocabulary and a hyphen-separated
#: word of a value of another (rule R2), each with why it is let through.
#: All were found by :func:`vocabulary_problems` and wait for a review.
SHARED_WORDS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "synthesized": "found: method class, in the rule synthesized-yields",
        "environment": "found: source kind, in the rule running-environment",
        "pointer": "found: source kind, in the reason lfs-pointer and the "
        "technique pointer-oid",
        "failed": "found: outcome, in the reason download-network-failed",
        "caller": "found: source kind, in the technique caller-frame",
        "split": "found: change kind, in the technique list-split",
        "incompatible": "found: grade, in the reason tool-incompatible",
        "refused": "found: outcome, in the reason address-refused",
        "partial": "found: outcome, in the no-claim reason partial-notice",
    }
)


def is_kebab_case(value: str) -> bool:
    """Whether *value* is lower-case words joined by one hyphen (README,
    rule 3)."""
    return _KEBAB.fullmatch(value) is not None


def _default_vocabularies() -> dict[str, tuple[str, ...]]:
    vocabularies = dict(v.VOCABULARIES)
    vocabularies["technique"] = tuple(
        t.name for t in TECHNIQUES if t.name not in v.STAND_IN_TECHNIQUES
    )
    return vocabularies


def vocabulary_problems(
    vocabularies: Mapping[str, Iterable[str]] | None = None,
) -> tuple[ClaimProblem, ...]:
    """The rules the *vocabularies* break (default: every closed vocabulary
    and the technique registry, its stand-ins counted once): R1, every value
    kebab-case; R2, no value in two vocabularies, and no value that is a word
    of another vocabulary's value unless :data:`SHARED_WORDS` lets it
    through. A problem is at ``<vocabulary>[<n>]``: the value's place in
    its vocabulary, counted from 0; for R2, its first place in the first
    by name of the vocabularies that hold it."""
    named = {
        name: tuple(values)
        for name, values in (vocabularies or _default_vocabularies()).items()
    }
    problems = [
        problem("vocabulary-not-kebab", f"{name}[{index}]")
        for name, values in named.items()
        for index, value in enumerate(values)
        if not is_kebab_case(value)
    ]
    owners: dict[str, set[str]] = {}
    words: dict[str, set[str]] = {}
    for name, values in named.items():
        for value in values:
            owners.setdefault(value, set()).add(name)
            parts = value.split("-")
            for word in parts if len(parts) > 1 else ():
                words.setdefault(word, set()).add(name)
    for value in sorted(owners):
        owner = min(owners[value])
        place = f"{owner}[{named[owner].index(value)}]"
        if len(owners[value]) > 1:
            problems.append(problem("value-in-two-lists", place))
        elif (
            value in words
            and value not in SHARED_WORDS
            and words[value] - owners[value]
        ):
            problems.append(problem("value-is-word-of-other", place))
    return tuple(problems)
