# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The candidates of one conflict record of a merge: each value once, by the
document that says most of it, and the record of them.

See also: :mod:`pitloom.assemble.spdx3._fragments_conflicts` (the records of a
merge) and :mod:`pitloom.assemble.spdx3._fragments_stated` (one candidate).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from pitloom.assemble.spdx3._fragments_equal import same_json
from pitloom.assemble.spdx3._fragments_props import _paths_suffix_match
from pitloom.core import claim as cm
from pitloom.export._spdx3_credentials import masked_record_value

__all__ = ["Candidates", "selected_value"]


def selected_value(record: cm.ConflictRecord) -> str | None:
    """The value ``selected`` in *record*."""
    for one in record.candidates:
        if one.status == cm.SELECTED:
            return one.claim.value
    return None


def _says(candidate: cm.Candidate) -> tuple[bool, bool]:
    """How much *candidate* says, to compare: that its value is the document's
    merged into, then that somebody states it."""
    return candidate.fragment is None, candidate.claim.asserter is not None


class Candidates:
    """The candidates of the field *name*. *masks* holds each value read, as
    a record is written, across the fields of a merge."""

    def __init__(self, name: str, masks: dict[str, str]) -> None:
        self.found: list[cm.Candidate] = []
        self._name = name
        self._masks = masks
        self._texts: dict[str, int] = {}
        self._shown_texts: dict[str, int] = {}

    def _shown(self, text: str) -> str:
        """*text* with its credentials masked."""
        shown = self._masks.get(text)
        if shown is None:
            shown = self._masks[text] = masked_record_value(text)
        return shown

    def find(self, text: str | None) -> int | None:
        """Where the candidate of the value *text* is. Two values are one when
        the merge says no difference of them (equal, one JSON in two
        spellings, one name at two depths of a path), and when one is the
        other with its credentials masked, as an earlier merge wrote it. Two
        that differ in a credential alone are two."""
        if text is None:
            return None
        for at in (self._texts.get(text), self._shown_texts.get(text)):
            if at is not None:
                return at
        at = self._texts.get(self._shown(text))
        if at is not None:
            return at
        for index, one in enumerate(self.found):
            value = one.claim.value or ""
            if same_json(value, text) or (
                self._name == "name" and _paths_suffix_match(value, text)
            ):
                return index
        return None

    def add(self, new: cm.Candidate) -> None:
        """Add *new*; of a value held, it takes the place of a candidate that
        says less (:func:`_says`), else the first stays."""
        text = new.claim.value or ""
        at = self.find(text)
        if at is None:
            at = len(self.found)
            self.found.append(new)
        elif _says(new) > _says(self.found[at]):
            self.found[at] = new
        self._texts.setdefault(text, at)
        self._shown_texts.setdefault(self._shown(text), at)

    def standing(self, text: str | None) -> int | None:
        """Where the candidate of *text*, the value the element has, is; it
        takes that spelling. So a value whose credential an earlier merge
        masked states it, and the exporter masks both."""
        at = self.find(text)
        if at is None or text is None:
            return at
        if self.found[at].claim.value != text:
            claim = replace(self.found[at].claim, value=text)
            self.found[at] = replace(self.found[at], claim=claim)
        return at

    def are_those_of(
        self,
        record: cm.ConflictRecord,
        named: Iterable[cm.Candidate],
        standing: int | None,
    ) -> bool:
        """Whether *record* says all of this, the candidate at *standing*
        ``selected``; *named*, its candidates as they were added."""
        if len(record.candidates) != len(self.found):
            return False
        if self.find(selected_value(record)) != standing:
            return False
        return all(
            (one.claim, one.fragment)
            in ((held.claim, held.fragment) for held in self.found)
            for one in named
        )

    def record(self, standing: int | None, *, ties: bool) -> cm.ConflictRecord:
        """The record, with the candidate at *standing* ``selected``: by
        ``source-order``, or by ``tie-break`` over the other files of a
        directory (*ties*). With ``None`` (what stands is a placeholder) no
        rule is named."""
        marked = [replace(o, status=cm.PASSED_OVER, slot=None) for o in self.found]
        rules: tuple[tuple[str, str], ...] = ()
        if standing is not None:
            chosen = marked[standing]
            marked[standing] = replace(chosen, status=cm.SELECTED, slot=self._name)
            tie = ties and chosen.fragment is not None
            rule = cm.RULE_TIE_BREAK if tie else cm.RULE_SOURCE_ORDER
            rules = ((self._name, rule),)
        return cm.ConflictRecord(
            field=self._name, candidates=tuple(marked), rules=rules
        )
