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

from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field, replace

from pitloom.assemble.spdx3._fragments_equal import json_key
from pitloom.assemble.spdx3._fragments_props import _paths_suffix_match
from pitloom.core import claim as cm
from pitloom.core.claim.agrees import sound_agrees
from pitloom.export._spdx3_credentials import masked_record_value

__all__ = ["Candidates"]


#: What a candidate is found by: a kind of likeness and what is alike.
_Likeness = tuple[str, object]


def _says(candidate: cm.Candidate) -> tuple[bool, bool]:
    """How much *candidate* says, to compare: that its value is the document's
    merged into, then that somebody states it."""
    return candidate.fragment is None, candidate.claim.asserter is not None


def _with_value(candidate: cm.Candidate, value: str) -> cm.Candidate:
    """*candidate* with its value spelt *value*."""
    return replace(candidate, claim=replace(candidate.claim, value=value))


def _with_agrees(stays: cm.Claim, held: cm.Claim, new: cm.Claim) -> cm.Claim:
    """*stays*, one of *held* and *new*; when the two differ in who agrees
    alone and *new* has a sound source *held* has not, with the sources of
    both. Each bad entry comes along, to be said where it is left out."""
    if replace(held, agrees=()) != replace(new, agrees=()) or all(
        one in held.agrees for one in sound_agrees(new)[0].agrees
    ):
        return stays
    return replace(stays, agrees=tuple(dict.fromkeys((*held.agrees, *new.agrees))))


@dataclass
class _Used:
    """The *places* of the candidates one record's have joined, and of each
    likeness looked up the places not gone through yet (*rest*)."""

    places: set[int] = field(default_factory=set)
    rest: dict[_Likeness, Iterator[int]] = field(default_factory=dict)


class Candidates:
    """The candidates of the field *name*. *masks* holds each value read, as
    a record is written, across the fields of a merge."""

    def __init__(self, name: str, masks: dict[str, str]) -> None:
        self.found: list[cm.Candidate] = []
        self._name = name
        self._masks = masks
        #: A run of parts, and the part above it -> the longer run's number.
        self._steps: dict[tuple[int, str], int] = {}
        #: Likeness -> the places in :attr:`found`, as an ordered set, one
        #: whose value or file changed last.
        self._places: dict[_Likeness, dict[int, None]] = {}

    def _shown(self, text: str) -> str:
        """*text* with its credentials masked."""
        shown = self._masks.get(text)
        if shown is None:
            shown = self._masks[text] = masked_record_value(text)
        return shown

    def _likenesses(self, text: str) -> list[_Likeness]:
        """What a candidate of the value *text* is found by: its text, its
        text masked, the JSON it is, and of a name the path and each path it
        ends in."""
        found: list[_Likeness] = [("text", text), ("shown", self._shown(text))]
        key = json_key(text)
        if key is not None:
            found.append(("json", key))
        if self._name == "name":
            *above, whole = self._path(text)
            found += [("file", whole), *(("ends", step) for step in above)]
        return found

    def _path(self, text: str) -> list[int]:
        """A number for each run of parts the path *text* ends in, the last
        part's first, the same for every path: one comparison says that two
        paths share an end, however many do."""
        steps = [0]
        for part in reversed(text.split("/")):
            steps.append(
                self._steps.setdefault((steps[-1], part), len(self._steps) + 1)
            )
        return steps[1:]

    def _moved(self, at: int, before: cm.Candidate | None) -> None:
        """Let the candidate at *at*, which was *before*, be found by what it
        is now."""
        now = self.found[at]
        if before is not None:
            old = (before.claim.value, before.fragment)
            if old == (now.claim.value, now.fragment):
                return  # a long path is gone through once
            for kind, alike in self._likenesses(before.claim.value or ""):
                del self._places[kind, alike][at]
                del self._places[kind, (alike, before.fragment)][at]
        for kind, alike in self._likenesses(now.claim.value or ""):
            self._places.setdefault((kind, alike), {})[at] = None
            self._places.setdefault((kind, (alike, now.fragment)), {})[at] = None

    def _first(self, likeness: _Likeness, used: _Used) -> int | None:
        """The first held place of *likeness* not in *used*."""
        rest = used.rest.get(likeness)
        if rest is None:
            rest = used.rest[likeness] = iter(self._places.get(likeness, ()))
        return next((at for at in rest if at not in used.places), None)

    def _find(
        self, text: str, fragment: str | None, used: _Used, *, own: bool = False
    ) -> int | None:
        """Where the candidate of the value *text* is, *fragment*'s first, or
        *fragment*'s alone (*own*), but for those *used*. Two values are one
        when the merge says no difference of them (equal, one JSON in two
        spellings, one name at two depths of a path), and when one is the
        other with its credentials masked, as an earlier merge wrote it. Two
        that differ in a credential alone are two."""
        shown = self._shown(text)
        likenesses: list[_Likeness] = [("shown", text)]
        if shown != text:  # it states a credential: that one, else a mask
            likenesses = [("text", text), ("text", shown)]
        key = json_key(text)
        if key is not None:
            likenesses.append(("json", key))
        if self._name == "name":
            *above, whole = self._path(text)
            likenesses += [("ends", whole), *(("file", step) for step in above)]
        for kind, alike in likenesses:
            for of in ((alike, fragment),) if own else ((alike, fragment), alike):
                at = self._first((kind, of), used)
                if at is not None:
                    return at
        return None

    def _put(self, new: cm.Candidate, at: int | None) -> int:
        """Hold *new*, whose value the candidate at *at* has, and return where.
        Of the two stays the one that says more (:func:`_says`), else the one
        held; a value that states a credential goes before its mask, so that
        the exporter masks it wherever the SBOM has it."""
        if at is None:
            self.found.append(new)
            return len(self.found) - 1
        held = self.found[at]
        old, text = held.claim.value or "", new.claim.value or ""
        stays = new if _says(new) > _says(held) else held
        stays = replace(stays, claim=_with_agrees(stays.claim, held.claim, new.claim))
        if old == self._shown(text):
            stays = _with_value(stays, text)
        elif text == self._shown(old):
            stays = _with_value(stays, old)
        self.found[at] = stays
        return at

    def add(self, new: cm.Candidate) -> int:
        """Add *new*, unless its value is held (:meth:`_put`); where it is."""
        at = self._find(new.claim.value or "", new.fragment, _Used())
        before = None if at is None else self.found[at]
        at = self._put(new, at)
        self._moved(at, before)
        return at

    def add_record(self, candidates: Iterable[cm.Candidate]) -> int | None:
        """Add the *candidates* of one record, and return where its
        ``selected`` one is. Each is of another value, though two may be alike
        once masked: none is found for the next."""
        used = _Used()
        before: dict[int, cm.Candidate | None] = {}
        selected: int | None = None
        rest: list[cm.Candidate] = []
        for own in (True, False):  # those of a file it has first
            for new in candidates if own else rest:
                at = self._find(new.claim.value or "", new.fragment, used, own=own)
                if at is None and own:
                    rest.append(new)
                    continue
                held = None if at is None else self.found[at]
                at = self._put(new, at)
                before[at] = held
                used.places.add(at)
                if new.status == cm.SELECTED:
                    selected = at
        for at in sorted(before):
            self._moved(at, before[at])
        return selected

    def standing(
        self, text: str, near: int | None, own: cm.Candidate | None
    ) -> int | None:
        """Where the candidate of *text*, the value the element has, is: of
        two alike, that of the file of the one at *near*. It takes the
        element's spelling, but keeps the credential the element has masked.
        When the element has a path at another depth, which its file does not
        state, *own*, the candidate of who gave the element the value, takes
        its place; with ``None``, as the value claims nothing, none stands."""
        near_file = None if near is None else self.found[near].fragment
        at = self._find(text, near_file, _Used())
        if at is None:
            return None if own is None else self.add(own)
        held = self.found[at]
        value = held.claim.value or ""
        if text in (value, self._shown(value)):
            return at
        if not _paths_suffix_match(value, text):
            own = _with_value(held, text)
        if own is None:
            return None
        self.found[at] = own
        self._moved(at, held)
        return at

    def are(self, candidates: Sequence[cm.Candidate]) -> bool:
        """Whether *candidates* are all of these, each as it is here."""
        if len(candidates) != len(self.found):
            return False
        held = Counter((one.claim, one.fragment) for one in self.found)
        return held == Counter((one.claim, one.fragment) for one in candidates)

    def _apart(self, standing: int | None) -> list[int]:
        """The places of the candidates that are still two as a record is
        written: of two of one file that differ in a credential alone, the one
        at *standing*, else the first."""
        seen: dict[cm.Candidate, int] = {}
        for at, one in enumerate(self.found):
            shown = _with_value(one, self._shown(one.claim.value or ""))
            shown = replace(shown, status=cm.PASSED_OVER, slot=None)
            if at == standing or shown not in seen:
                seen[shown] = at
        return sorted(seen.values())

    def record(self, standing: int | None, *, ties: bool) -> cm.ConflictRecord:
        """The record, with the candidate at *standing* ``selected``: by
        ``source-order``, or by ``tie-break`` over the other files of a
        directory (*ties*). With ``None`` (what stands is a placeholder) no
        rule is named."""
        marked = [replace(o, status=cm.PASSED_OVER, slot=None) for o in self.found]
        stays = self._apart(standing)
        rules: tuple[tuple[str, str], ...] = ()
        if standing is not None:
            chosen = marked[standing]
            marked[standing] = replace(
                chosen,
                claim=replace(chosen.claim, reason=None),  # why it was passed over
                eligibility_rule=None,
                status=cm.SELECTED,
                slot=self._name,
            )
            tie = ties and chosen.fragment is not None
            rule = cm.RULE_TIE_BREAK if tie else cm.RULE_SOURCE_ORDER
            rules = ((self._name, rule),)
        return cm.ConflictRecord(
            field=self._name,
            candidates=tuple(marked[at] for at in stays),
            rules=rules,
        )
