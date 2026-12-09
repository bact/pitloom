# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Classify each base -> head difference of one run (``--remote``).

Every record (``_cs_remote_records.py``) that one side lacks or that
differs gets exactly one class of :data:`~_cs_remote_rules.CLASSES`; what
no class explains is ``UNEXPLAINED``. A base entry and the head claim it
moved to are one difference. A class checks where a value is said to come
from and which key says it, never the facets of a claim (asserter, basis,
method, technique): those are proved by the literal tests of the routes.

See also: ``_cs_remote_rules.py`` (the classes), ``_cs_remote_main.py``.
"""

from __future__ import annotations

import re
from typing import Any

import _cs_remote_rules as r
from _cs_project_rules import UNEXPLAINED, Finding
from _cs_remote_corpus import HUB_TARGETS, HUB_TIMEOUTS
from _cs_remote_records import RUN, Key

__all__ = ["classify_run", "entry_count"]

Records = dict[Key, str]
#: Today's entries -> the claims of the same place.
LEGACY = {"statement.legacy": "statement.field", "comment.v1": "comment.v2"}
CLAIMS = tuple(LEGACY.values())
REFERENCE_PART = "statement.field"
_OUTCOME_PART = "statement.source_outcome"
_COMMENT_LINE = "comment.line"
_STREAMS = ("stdout", "stderr", "exit", "sbom")
_ANNOTATION = "Annotation of "
_NUMBER = re.compile(r" #\d+$")
_LOCATION_PROP = "software_downloadLocation"
_LOCATION_ENTRY = "download_location"


def _field(key: str) -> str:
    """*key* without the number a repeated key is given."""
    return _NUMBER.sub("", key)


def _type(element: str) -> str:
    return element.split(" ", 1)[0]


def _place(claim: dict[str, Any]) -> tuple[str, str, str]:
    """Where *claim* says its value is from; a location of several
    pointers as a comment writes it."""
    location = claim.get("location", "")
    if isinstance(location, list):
        location = ", ".join(str(item) for item in location)
    return str(claim.get("source")), str(claim.get("kind")), str(location)


def entry_count(records: Records) -> int:
    """How many provenance entries *records* hold, in either form."""
    return sum(1 for _, part, _ in records if part in LEGACY or part in CLAIMS)


class _Run:
    """The compare of one run; *reference* is the head's records of the
    same input at ``annotation-full`` (``None`` for that run itself)."""

    def __init__(self, run: str, sides: tuple[Records, Records], reference: Any):
        self.run = run
        self.base, self.head = sides
        self.reference: Records | None = reference
        self.minimal = run.endswith("-minimal")
        #: The model id the run's case types, if it is a Hub case.
        self.target = HUB_TARGETS.get(run.split("/", 1)[0])
        #: The socket time limit of a Hub case's run ("" the default; None:
        #: not a Hub case, or one run outside the driver).
        self.timeout = HUB_TIMEOUTS.get(run.split("/", 1)[0])
        if self.target is not None and self.timeout is None:
            self.timeout = ""
        self.found: list[Finding] = []
        #: The head keys a base entry was matched to: each matches one.
        self.matched: set[Key] = set()
        #: The reference's keys a base entry left out of a comment used.
        self.used: set[Key] = set()
        #: The elements with an explained entry of a statement.
        self.explained: set[str] = set()
        keys = set(self.base) | set(self.head)
        self.diff = sorted(k for k in keys if self.base.get(k) != self.head.get(k))
        #: The head's new refusal lines.
        self.refusals = [
            key[2]
            for key in self.diff
            if key[0] == "stderr" and key not in self.base and r.is_refusal(key[2])
        ]
        self.refused = bool(self.refusals)

    def add(self, cls: str, key: Key, detail: str, head_key: Key | None = None) -> None:
        """Record the difference at *key* (its head side at *head_key*
        when the claim has another key)."""
        other = head_key or key
        sides = []
        for records, one in ((self.base, key), (self.head, other)):
            text = records.get(one, "-")
            sides.append(one[2] if text == "present" else text)
        marks = (self.base.get(key), self.head.get(other))
        fld = key[1] if "present" in marks or not key[2] else key[2]
        if cls != UNEXPLAINED and key[1].startswith(("statement", "comment")):
            self.explained.add(key[0])
        where = f"{key[0]} | {key[1]}: {detail}"
        self.found.append(Finding(cls, self.run, _field(fld), where, *sides))

    def claims(
        self, records: Records, element: str, part: str, fld: str, prefix: bool = False
    ) -> list[tuple[Key, dict[str, Any]]]:
        """Each claim of *element* under *fld* (or under a key that starts
        with it) in *part* of *records*, with its key."""
        out = []
        for key in sorted(records):
            name = _field(key[2])
            if key[:2] == (element, part) and (
                name.startswith(fld) if prefix else name == fld
            ):
                out += [(key, claim) for claim in r.claims_of_text(records[key])]
        return out

    def new_claims(
        self, element: str, part: str, fld: str, prefix: bool = False
    ) -> list[tuple[Key, dict[str, Any]]]:
        """The head's claims of :meth:`claims` that the base lacks and no
        base entry was matched to yet."""
        found = self.claims(self.head, element, part, fld, prefix)
        return [
            (key, claim)
            for key, claim in found
            if key not in self.base and key not in self.matched
        ]

    def written(self, element: str, fld: str) -> bool:
        """Whether the head writes an entry of *fld* on *element*."""
        return any(
            key[0] == element and (key[1] in LEGACY or key[1] in CLAIMS)
            for key in self.head
            if _field(key[2]) == fld
        )

    def match(self, cls: str, key: Key, detail: str, keys: list[Key]) -> None:
        self.matched.update(keys)
        self.add(cls, key, detail, keys[0] if keys else None)

    # --- today's entries ---------------------------------------------------

    def legacy(self, key: Key) -> None:
        """A difference in an entry of today's form."""
        element, _, name = key
        fld = _field(name)
        if key in self.head:
            how = "changed" if key in self.base else "added"
            self.add(UNEXPLAINED, key, f"entry of today's form {how}")
        elif fld == r.LIST_TABLE:
            self._list_table(key)
        elif fld in r.DROPPED_FIELDS.get(_type(element), ()):
            self._dropped(key)
        else:
            self._moved(key)

    def _dropped(self, key: Key) -> None:
        if self.written(key[0], _field(key[2])):
            self.add(UNEXPLAINED, key, "dropped entry still written")
        else:
            self.add(r.DROPPED, key, "entry dropped")

    def _list_table(self, key: Key) -> None:
        """The list table's one entry gone: each part has its own, of the
        part's own source; where transparent claims are left out, every
        part of the reference's that the head lacks is transparent."""
        element, part, _ = key
        parts = [
            (k, claim)
            for k, claim in self.new_claims(element, LEGACY[part], r.LIST_PARTS, True)
            if r.part_source(_field(k[2]), claim)
        ]
        held = {_field(k[2]) for k, _ in parts}
        missing = [
            claim
            for k, claim in self._reference_keys(element, r.LIST_PARTS, prefix=True)
            if _field(k[2]) not in held
        ]
        if any(not r.is_transparent(claim) for claim in missing):
            self.add(UNEXPLAINED, key, "a part the full run holds is missing")
        elif parts:
            self.match(r.SINGULAR, key, "an entry for each part", [k for k, _ in parts])
        elif missing:
            self.add(r.SINGULAR, key, "each part's entry is left out as transparent")
        else:
            self.add(UNEXPLAINED, key, "list table's entry lost, no part's entry")

    def _reference_keys(
        self, element: str, fld: str, prefix: bool = False
    ) -> list[tuple[Key, dict[str, Any]]]:
        if self.reference is None:
            return []
        return self.claims(self.reference, element, REFERENCE_PART, fld, prefix)

    def _reference_claims(
        self, element: str, fld: str, prefix: bool = False
    ) -> list[dict[str, Any]]:
        return [claim for _, claim in self._reference_keys(element, fld, prefix)]

    def _moved(self, key: Key) -> None:
        """A base entry the head lacks in today's form: its claim."""
        element, part, name = key
        fld = r.CLAIM_KEYS.get(_field(name), _field(name))
        renamed = r.renamed_key(_type(element), fld)
        fld = renamed or fld
        entry = r.claims_of_text(self.base[key])[0]
        found = self.new_claims(element, LEGACY[part], fld)
        invoked = [
            k
            for k, claim in found
            if fld == r.INVOCATION_FIELD
            and r.is_invocation(claim)
            and r.invocation_place(self.run, element, entry, self.target)
        ]
        same = [
            k
            for k, claim in found
            if r.same_source(entry, claim) and r.is_complete(claim)
        ]
        if invoked:
            self.match(*self._invocation(key), invoked[:1])
        elif same:
            claims = [claim for k, claim in found if k == same[0]]
            cls, _, detail = self._plain(key, part, claims)
            if renamed and cls == r.CLAIM_FORM:
                cls, detail = r.RENAMED, "claim under the singular key"
            self.match(cls, key, detail, same[:1])
        elif found:
            self.add(UNEXPLAINED, key, "the claim names another source", found[0][0])
        elif self._short(key, entry, fld):
            cls = r.RENAMED if renamed else r.OMITTED
            self.add(cls, key, "transparent claim left out of the comment")
        else:
            self.add(UNEXPLAINED, key, "entry lost, no claim")

    def _plain(
        self, key: Key, part: str, claims: list[dict[str, Any]]
    ) -> tuple[str, Key, str]:
        """The class of a matched claim: unexplained where every claim is
        transparent and the place leaves those out."""
        left_out = self.minimal or LEGACY[part] != REFERENCE_PART
        if left_out and all(r.is_transparent(claim) for claim in claims):
            return UNEXPLAINED, key, "transparent claim written where left out"
        return r.CLAIM_FORM, key, "claim of the same source"

    def _short(self, key: Key, entry: dict[str, Any], fld: str) -> bool:
        """Whether the comment of a ``full`` run leaves the claim of the
        base entry out: the reference holds it, of the same source, under
        a key no other base entry was left out for, and every claim of the
        field there is transparent."""
        if self.minimal or key[1] not in LEGACY or LEGACY[key[1]] == REFERENCE_PART:
            return False
        found = self._reference_keys(key[0], fld)
        if not all(r.is_transparent(claim) for _, claim in found):
            return False
        free = [
            k
            for k, claim in found
            if k not in self.used and r.same_source(entry, claim)
        ]
        self.used.update(free[:1])
        return bool(free)

    def _invocation(self, key: Key) -> tuple[str, Key, str]:
        """The class of a ``name`` claim of the invocation: explained
        only where no claim says the Hub answered with that id."""
        if self.written(key[0], r.HUB_ID_FIELD):
            return UNEXPLAINED, key, "invocation claim beside the Hub's id"
        return r.INVOCATION, key, "the name is the target typed"

    # --- claims ------------------------------------------------------------

    def claim(self, key: Key) -> None:
        """A difference in a claim no base entry was matched to."""
        element, _, name = key
        fld = _field(name)
        if key not in self.head:
            if fld in r.DROPPED_FIELDS.get(_type(element), ()):
                self._dropped(key)
            else:
                self.add(UNEXPLAINED, key, "claim lost")
        elif key in self.base:
            self._changed(key)
        else:
            self._added(key, fld)

    def _changed(self, key: Key) -> None:
        """A claim changed in place: only its source's label and pointer."""
        base = r.claims_of_text(self.base[key])
        head = r.claims_of_text(self.head[key])
        rest = [
            {k: v for k, v in claim.items() if k not in ("source", "location")}
            for claim in (base[0], head[0])
        ]
        if len(base) == len(head) == 1 and rest[0] == rest[1]:
            if r.same_source(base[0], head[0]) and r.is_complete(head[0]):
                self.add(r.CLAIM_FORM, key, "source label and pointer")
                return
        self.add(UNEXPLAINED, key, "claim changed")

    def _added(self, key: Key, fld: str) -> None:
        claims = r.claims_of_text(self.head[key])
        if (
            fld == r.INVOCATION_FIELD
            and any(r.is_invocation(c) for c in claims)
            and r.invocation_place(self.run, key[0], None, self.target)
            and not self._base_entry(key[0], fld)
        ):
            self.add(*self._invocation(key))
        elif fld.startswith((r.TABLE_PARTS, r.LIST_PARTS)):
            self._part(key, fld, claims)
        elif self.minimal and not self._base_entry(key[0], fld):
            if all(r.is_transparent(claim) for claim in claims):
                self.add(UNEXPLAINED, key, "transparent claim written at minimal")
            elif not all(r.is_complete(claim) for claim in claims):
                self.add(UNEXPLAINED, key, "claim with no asserter or basis")
            elif not self._in_reference(key[0], fld, claims):
                self.add(UNEXPLAINED, key, "claim at minimal that full lacks")
            else:
                self.add(r.KEPT, key, "claim kept at minimal")
        else:
            self.add(UNEXPLAINED, key, "claim with no base entry")

    def _in_reference(
        self, element: str, fld: str, claims: list[dict[str, Any]]
    ) -> bool:
        """Whether the reference holds each of *claims* under *fld*, by
        source, kind and location (its own run classes them)."""
        held = [_place(claim) for claim in self._reference_claims(element, fld)]
        return all(_place(claim) in held for claim in claims)

    def _base_entry(self, element: str, fld: str) -> bool:
        return any(
            key[0] == element and (key[1] in LEGACY or key[1] in CLAIMS)
            for key in self.base
            if _field(key[2]) == fld
        )

    def _part(self, key: Key, fld: str, claims: list[dict[str, Any]]) -> None:
        """A part of a table with its own entry no base entry was matched
        to: of the part's own source, written where its run writes it
        (a transparent one not where those are left out; elsewhere than
        the reference only as the reference holds it); a part of
        ``extra_data`` while the table's entry is kept."""
        left_out = self.minimal or key[1] != REFERENCE_PART
        if not all(r.part_source(fld, claim) for claim in claims):
            self.add(UNEXPLAINED, key, "a part's claim of another source")
        elif left_out and all(r.is_transparent(claim) for claim in claims):
            self.add(UNEXPLAINED, key, "transparent claim written where left out")
        elif self.reference is not None and not self._in_reference(key[0], fld, claims):
            self.add(UNEXPLAINED, key, "a part the full run lacks")
        elif not fld.startswith(r.TABLE_PARTS):
            if self.minimal and not self._base_entry(key[0], r.LIST_TABLE):
                self.add(r.KEPT, key, "claim kept at minimal")
            else:
                self.add(UNEXPLAINED, key, "a part with no base entry")
        elif any(k[0] == key[0] and _field(k[2]) == r.TABLE for k in self.diff):
            self.add(UNEXPLAINED, key, "the table's own entry is not kept")
        else:
            self.add(r.TABLE_PART, key, "an entry for a part of the table")

    # --- the rest ----------------------------------------------------------

    def outcome(self, key: Key) -> None:
        if key not in self.base and r.is_outcome(key[2]):
            self.add(r.OUTCOME, key, "source outcome")
        else:
            self.add(UNEXPLAINED, key, "line or item")

    def note_form(self, key: Key) -> None:
        """A base outcome whose head twin differs only in its note's form."""
        for other in self.diff:
            fresh = other not in self.base and other not in self.matched
            if other[:2] == key[:2] and fresh and r.note_form_changed(key[2], other[2]):
                self.add(r.NOTE_FORM, key, "limit note form", other)
                self.matched.update((key, other))
                return

    def run_record(self, key: Key) -> None:
        if key[1] == r.RUN_SETTING_MAP and key not in self.base:
            if key[2] in r.READER_SETTING_NAMES and self.head[key] == "fixed":
                return self.add(r.READER_SETTINGS, key, "reader setting, fixed")
            if key[2] in r.HUB_SETTING_NAMES and self._hub_settings(key[0]):
                self.add(r.HUB_SETTINGS, key, "Hub setting of a Hub run, in force")
                return
        if key not in self.base and key[2] in r.RUN_RECORD_KEYS.get(key[1], ()):
            self.add(r.RUN_RECORD, key, "new key of the run record")
        else:
            self.add(UNEXPLAINED, key, "run record")

    def _hub_settings(self, element: str) -> bool:
        """Whether the head gained both Hub settings, each with the value
        the run had, where the base held neither."""
        keys = [(element, r.RUN_SETTING_MAP, name) for name in r.HUB_SETTING_NAMES]
        return all(
            key not in self.base
            and self.head.get(key) == r.hub_setting(key[2], self.timeout)
            for key in keys
        )

    def prop(self, key: Key) -> None:
        """A property: the download location may become the URL the base
        entry of the file fetched names."""
        element, _, name = key
        urls = {
            claim.get("value")
            for part in LEGACY
            for _, claim in self.claims(self.base, element, part, _LOCATION_ENTRY)
        }
        if name == _LOCATION_PROP and self.head.get(key) in urls:
            self.add(r.LOCATION, key, "the URL of the file fetched")
        else:
            self.add(UNEXPLAINED, key, "property, element or line")

    def output(self, key: Key) -> None:
        """Stdout, stderr, the exit status, whether an SBOM was written."""
        stream, _, text = key
        if stream == "stderr" and key not in self.base and r.is_refusal(text):
            self.add(r.REFUSAL, key, "new refusal")
        elif stream == "stderr" and key not in self.head and self._replaced(text):
            self.add(r.REFUSAL, key, "the error the refusal replaces")
        elif stream in ("exit", "sbom") and self._ends_refused():
            self.add(r.REFUSAL, key, "the run ends at the refusal")
        else:
            self.add(UNEXPLAINED, key, "output")

    def _replaced(self, line: str) -> bool:
        """Whether the base's *line* is the error a head refusal replaces:
        about the same code or address (:func:`_cs_remote_rules.replaces`)."""
        return line.startswith("ERROR: ") and any(
            r.replaces(line, refusal) for refusal in self.refusals
        )

    def _ends_refused(self) -> bool:
        return (
            self.refused
            and self.head.get(("exit", "status", "")) != "0"
            and self.head.get(("sbom", "written", "")) == "no"
        )

    def header(self, key: Key) -> None:
        """A statement's own keys and its Annotation's properties."""
        subject = key[0].removeprefix(_ANNOTATION)
        if key not in self.base and subject in self.explained:
            self.add(r.STATEMENT, key, "statement the base did not write")
        else:
            self.add(UNEXPLAINED, key, "statement or Annotation")


def _is_outcome_key(key: Key) -> bool:
    return key[1] == _OUTCOME_PART or (
        key[1] == _COMMENT_LINE and key[2].startswith(r.OUTCOME_LINE)
    )


def _is_header(key: Key) -> bool:
    return key[0].startswith(_ANNOTATION) or key[1] == "statement"


def classify_run(
    run: str, sides: tuple[Records, Records], reference: Records | None
) -> list[Finding]:
    """The classified differences of *run* (``<case>/<config>``) between
    the base's and the head's records, sorted."""
    compare = _Run(run, sides, reference)
    for key in compare.diff:
        if key[1] in LEGACY:
            compare.legacy(key)
        elif _is_outcome_key(key) and key not in compare.head:
            compare.note_form(key)
    later = []
    for key in compare.diff:
        if key[1] in LEGACY or key in compare.matched:
            continue
        if _is_header(key):
            later.append(key)
        elif key[0] in _STREAMS:
            compare.output(key)
        elif key[0] == RUN:
            compare.run_record(key)
        elif key[1] in CLAIMS:
            compare.claim(key)
        elif _is_outcome_key(key):
            compare.outcome(key)
        else:
            compare.prop(key)
    for key in later:
        compare.header(key)
    return sorted(compare.found)
