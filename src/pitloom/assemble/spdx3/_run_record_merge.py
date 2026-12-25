# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The run records of a merge (RR-3, RR-4, O-11, O-18).

A record reaches only elements that came in with it, and the set follows
the merge (:class:`RunReach`):

- When a fragment is opened, each of its records is checked
  (:func:`~pitloom.assemble.spdx3._run_record_check.run_record_is_valid`):
  a malformed one is left out of the merge, so no default reaches its
  run's elements, with a ``fragment-invalid/provenance`` line. A setting
  this version does not know is kept as written, with one
  ``fragment-unsupported/setting`` line per record. A valid record
  is resolved to the elements of its own fragment its scope names, of the
  kinds its defaults apply to; a scope naming anything else says so and
  reaches it not. A default holding a word this version does not know is
  adopted and reaches its elements, but no entry is written out for the hashes
  it alone stood for: it would not say what the default says (those a default
  read whole covers are written out as ever). The record is then put on the merged
  document under
  ``<document>#Annotation-run-<16 hex of its statement's SHA-256>``, so
  two records of one document id that differ never meet as one element,
  equal ones do in any order, and a merged SBOM merges again.
- The set holds the elements themselves, not their ids, so it follows a
  rename (an element kept apart from a holder of its id, a survivor
  swapped for a better one). A fold whose survivor ends with the hashes
  both sides held joins the records of the folded element; one whose
  hashes neither side wrote alone leaves every set, and the hashes a
  default stood for get their entry written out
  (:mod:`~pitloom.assemble.spdx3._run_record_write_out`); a hash from a
  fragment with no record gets none.
- At the end, an element that records not equal (their scopes aside) reach
  leaves the scope of each, and the entry of its hashes is written out in
  the same way: an element lies in at most one scope. So does one that a
  merged SBOM among the fragments brought out of every scope, which its
  written-out entry tells: merging in two steps ends as merging in one
  (but for an element with no hash, whose hashes had an entry before, or
  whose hashes only defaults with a word not known stood for: no entry is
  written out, so nothing tells. Records of two such defaults and then the
  first again, merged in two steps, put the element back in the scope of
  the first; in one step it is in none).
  One ``fragment-conflict/run-record`` line says so, and one for those of
  them whose hashes get no entry.
- Then records equal scope aside fold into one (the merged
  document's own when it is among them, else the first by id) reaching
  each one's elements, and each scope is written from its set: its
  namespace when every element of its kinds under it is in the set, and
  the others by id; else every element by id.

See also: :mod:`pitloom.assemble.spdx3._run_record` (the record) and
:mod:`pitloom.assemble.spdx3.fragments` (the merge).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_later_words import LaterWords
from pitloom.assemble.spdx3._fragments_model_names import remove_annotations
from pitloom.assemble.spdx3._fragments_outcomes import drop_malformed_outcomes
from pitloom.assemble.spdx3._fragments_reason_class import warn_bad_reason_class
from pitloom.assemble.spdx3._provenance_fields_read import fields_annotation
from pitloom.assemble.spdx3._run_record import (
    SCOPE_KEY,
    default_kinds,
    run_record_statement,
    scope_of,
    under,
)
from pitloom.assemble.spdx3._run_record_check import (
    default_words,
    known_defaults,
    run_record_is_valid,
    unknown_settings,
)
from pitloom.assemble.spdx3._run_record_write_out import (
    fold_written_out,
    own_entries,
    write_out_hashes,
)
from pitloom.core.annotation_id import content_annotation_id
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import FIELDS_SCHEMA_V2, RUN_KIND
from pitloom.core.internal_error import reraise_internal
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.messages.fragment_merges import (
    say_defaults_unknown,
    say_run_records_differ,
    say_settings_unknown,
)
from pitloom.messages.fragments import (
    warn_run_record,
    warn_statement_key_unknown,
)

__all__ = ["RunReach", "Touched", "element_hashes", "fold_run_records"]

log = logging.getLogger(__name__)


@dataclass
class Touched:
    """An element a fold gave hashes its own run did not write (on either
    side): *before*, the hashes it held before the first such fold when a
    record of their run reached it (else none), and *covered*, those a
    folded element brought from a run whose record reached it: the hashes
    a default stood for."""

    element: spdx3.Element
    before: frozenset[tuple[str, str]]
    covered: set[tuple[str, str]] = field(default_factory=set)


def element_hashes(element: object) -> frozenset[tuple[str, str]]:
    """``(algorithm, value)`` of each hash in *element*'s ``verifiedUsing``,
    the algorithm as the last part of its IRI."""
    found = set()
    for digest in getattr(element, "verifiedUsing", None) or ():
        algorithm = str(getattr(digest, "algorithm", "")).rsplit("/", 1)[-1]
        value = getattr(digest, "hashValue", None)
        if algorithm and isinstance(value, str):
            found.add((algorithm, value))
    return frozenset(found)


def _records(
    objects: Iterable[spdx3.SHACLObject],
) -> list[tuple[spdx3.Annotation, dict[str, Any]]]:
    """Every run record of *objects*, with its statement, by id."""
    found = []
    for obj in objects:
        if isinstance(obj, spdx3.Annotation):
            statement = run_record_statement(obj)
            if statement is not None:
                found.append((obj, statement))
    return sorted(found, key=lambda r: str(r[0].spdxId))


def _leave_out_unknown(objects: list[spdx3.SHACLObject], file: str) -> None:
    """Leave unknown defaults out of *file*'s valid run records, and say it: a
    merge can keep a default true only for a field it knows."""
    left_out: dict[str, str] = {}  # field -> the first record with it
    for annotation, statement in _records(objects):
        if run_record_is_valid(statement):
            known, unknown = known_defaults(statement)
            for name in unknown:
                left_out.setdefault(name, str(annotation.spdxId))
            if unknown:
                annotation.statement = canonical_json(known)
    if left_out:
        names = tuple(sorted(left_out))
        say_defaults_unknown(log, file, min(left_out.values()), names)


def _scope_parts(statement: Mapping[str, Any]) -> tuple[str | None, set[str]]:
    scope = statement.get(SCOPE_KEY)
    if not isinstance(scope, dict):
        return None, set()
    namespace = scope.get("namespace")
    listed = scope.get("element")
    return (
        namespace if isinstance(namespace, str) else None,
        {i for i in listed if isinstance(i, str)}
        if isinstance(listed, list)
        else set(),
    )


def _reach(
    statement: Mapping[str, Any], objects: Iterable[spdx3.SHACLObject]
) -> tuple[list[spdx3.Element], int]:
    """The elements of *objects* of the record's kinds its scope names, and
    how many names fall outside *objects* (a listed id none of them has, a
    namespace none is under)."""
    kinds = default_kinds(statement)
    namespace, listed = _scope_parts(statement)
    elements = [o for o in objects if isinstance(o, spdx3.Element) and o.spdxId]
    ids = {str(e.spdxId) for e in elements}
    reached = [
        e
        for e in elements
        if type(e).__name__ in kinds
        and (
            str(e.spdxId) in listed
            or (namespace is not None and under(str(e.spdxId), namespace))
        )
    ]
    outside = len(listed - ids)
    if namespace is not None and not any(under(i, namespace) for i in ids):
        outside += 1
    return reached, outside


def _unscoped(statement: Mapping[str, Any]) -> str:
    """*statement* as canonical JSON, its scope aside (O-11)."""
    return canonical_json({k: v for k, v in statement.items() if k != SCOPE_KEY})


class RunReach:
    """The elements each run record of a merge reaches, as objects."""

    def __init__(
        self, objects: Iterable[spdx3.SHACLObject], root_id: str | None
    ) -> None:
        objects = list(objects)
        self.root_id = root_id
        #: The words of a closed list each fragment holds that are not known.
        self.words = LaterWords()
        #: Record id -> the elements it reaches, by object id.
        self.members: dict[str, dict[int, spdx3.Element]] = {}
        #: The elements whose values came from a run reaching them with a
        #: default read whole.
        self.covered: set[int] = set()
        #: The elements a fold mixed hashes into, by object id.
        self.touched: dict[int, Touched] = {}
        #: Of the fragment being merged: element -> the records reaching it.
        self.scoped: dict[int, set[str]] = {}
        #: Of the fragment being merged: those a default read whole reaches.
        self.readable: set[int] = set()
        #: Of the fragment being merged: the elements an earlier merge took
        #: out of every scope.
        self.left_before: set[int] = set()
        #: The elements of the document that hold such a one, by object id.
        self.out: dict[int, spdx3.Element] = {}
        for annotation, statement in _records(objects):
            reached, _ = _reach(statement, objects)
            self.members[str(annotation.spdxId)] = {id(e): e for e in reached}
            if not default_words(statement):
                self.covered |= {id(e) for e in reached}
        #: The records of the merged document itself, by id.
        self.own: frozenset[str] = frozenset(self.members)

    def open_fragment(self, fragment_set: spdx3.SHACLObjectSet, file: str) -> None:
        """Check, resolve and adopt the run records of the fragment *file*
        about to merge (see the module); warn when it has records and none of
        them reaches a hashed element of a kind their defaults hold for,
        unless each has an entry of its own or an earlier merge took one out
        of its scopes (a merged SBOM's own record reaches nothing, by
        design: its fragments' records do); drop a malformed list of source
        outcomes (:mod:`pitloom.assemble.spdx3._fragments_outcomes`); warn
        of a statement this schema cannot read, and of a bad reason class;
        note which words of a closed list are not known, for
        :meth:`~pitloom.assemble.spdx3._fragments_later_words.LaterWords.say`."""
        objects = list(fragment_set.objects)
        _leave_out_unknown(objects, file)
        self.scoped = {}
        self.readable = set()
        given = {id(a): str(a.spdxId) for a, _ in _records(objects)}
        stated, written = own_entries(objects)
        dropped = []
        adopted = False
        unreached: list[tuple[str, int]] = []
        reached_any = False
        for annotation, statement in _records(objects):
            if not run_record_is_valid(statement):
                warn_run_record(log, file, str(annotation.spdxId))
                dropped.append(annotation)
                continue
            adopted = True
            record_id = str(annotation.spdxId)
            hashed, reached = self._adopt(annotation, statement, objects, file, stated)
            reached_any = reached_any or bool(reached)
            if hashed and not reached:
                unreached.append((record_id, hashed))
        self.left_before = written - set(self.scoped) if adopted else set()
        if not reached_any and not self.left_before:
            for record_id, number in unreached:
                warn_run_record(log, file, record_id, unreached=number)
        for annotation in dropped:
            fragment_set.objects.discard(annotation)
        if dropped:
            fragment_set.create_index()
        drop_malformed_outcomes(objects, file)
        _warn_unreadable_statements(objects, file)
        warn_bad_reason_class(objects, file)
        self.words.open_fragment(fragment_set.objects, file, given)

    def _adopt(
        self,
        annotation: spdx3.Annotation,
        statement: dict[str, Any],
        objects: list[spdx3.SHACLObject],
        file: str,
        stated: set[int],
    ) -> tuple[int, int]:
        """Resolve a valid record to its fragment's elements, say what it
        names outside them and the settings it holds that this version does
        not know (kept as written), and put it on the merged document (see
        the module). Return how many hashed elements of its kinds the
        fragment has, those with an entry of their own (*stated*) aside, and
        how many it reaches, those included."""
        record_id = str(annotation.spdxId)
        unknown = unknown_settings(statement)
        if unknown:
            say_settings_unknown(log, file, record_id, unknown)
        reached, outside = _reach(statement, objects)
        if outside:
            warn_run_record(log, file, record_id, outside=outside)
        kinds = default_kinds(statement)
        hashed = {
            id(o)
            for o in objects
            if type(o).__name__ in kinds and getattr(o, "verifiedUsing", None)
        }
        if self.root_id is not None:
            annotation.spdxId = content_annotation_id(
                self.root_id, RUN_KIND, canonical_json(statement)
            )
            annotation.subject = self.root_id
        members = self.members.setdefault(str(annotation.spdxId), {})
        for element in reached:
            members[id(element)] = element
            self.scoped.setdefault(id(element), set()).add(str(annotation.spdxId))
        if not default_words(statement):
            self.readable |= {id(e) for e in reached}
        return len(hashed - stated), len(hashed & {id(e) for e in reached})

    def kept(self, obj: spdx3.SHACLObject) -> None:
        """*obj* joins the document: its values are its run's."""
        if id(obj) in self.readable:
            self.covered.add(id(obj))
        if id(obj) in self.left_before and isinstance(obj, spdx3.Element):
            self.out[id(obj)] = obj

    def fold(
        self,
        survivor: spdx3.Element,
        obj: spdx3.Element,
        before: frozenset[tuple[str, str]],
        incoming: frozenset[tuple[str, str]],
    ) -> None:
        """After *obj* folded into *survivor* (their hashes *before* and
        *incoming*): join *obj*'s records when the survivor holds what both
        held, else mark it touched (see the module)."""
        if id(obj) in self.left_before:
            self.out[id(survivor)] = survivor
        after = element_hashes(survivor)
        if after in (before, incoming) and before == incoming:
            for record in self.scoped.get(id(obj), ()):
                self.members[record][id(survivor)] = survivor
            if id(obj) in self.readable:
                self.covered.add(id(survivor))
                if id(survivor) in self.touched:
                    self.touched[id(survivor)].covered |= incoming
            return
        found = self.touched.setdefault(
            id(survivor),
            Touched(survivor, before if id(survivor) in self.covered else frozenset()),
        )
        if id(obj) in self.readable:
            found.covered |= incoming

    def finish(self, exporter: Spdx3JsonExporter) -> None:
        """Take the elements of differing records out of every scope, write
        out the hashes of those and of the touched elements, fold the
        records, and write each scope from its set (see the module)."""
        present = {id(o) for o in exporter.object_set.objects}
        root = str(self.root_id)
        records = [
            (annotation, statement, _unscoped(statement))
            for annotation, statement in _records(exporter.object_set.objects)
        ]
        apart = self._reached_by_differing(records, present)
        _say_differing(apart, self.covered, exporter.object_set.objects)
        left = {
            **{key: touched.element for key, touched in self.touched.items()},
            **{id(element): element for element in apart},
            **self.out,
        }
        write_out_hashes(
            exporter,
            root,
            [
                (t.element, set(t.covered) | t.before)
                for key, t in self.touched.items()
                if key in present
            ]
            + [(e, set(element_hashes(e))) for e in apart if id(e) in self.covered],
        )
        groups: dict[str, list[tuple[spdx3.Annotation, dict[str, Any]]]] = {}
        for annotation, statement, unscoped in sorted(
            records,
            key=lambda r: (
                str(r[0].spdxId) not in self.own,
                _scope_parts(r[1])[0] != root,
                str(r[0].spdxId),
            ),
        ):
            groups.setdefault(unscoped, []).append((annotation, statement))
        gone = fold_written_out(
            exporter, [e for key, e in left.items() if key in present]
        )
        for key, group in groups.items():
            ids: set[str] = set()
            for annotation, _statement in group:
                members = self.members.get(str(annotation.spdxId), {})
                ids |= {
                    str(e.spdxId)
                    for k, e in members.items()
                    if k in present and k not in left
                }
            self._write_scope(exporter, key, group, ids)
            gone.update(annotation for annotation, _ in group[1:])
        remove_annotations(exporter, gone)

    def _reached_by_differing(
        self,
        records: Iterable[tuple[spdx3.Annotation, dict[str, Any], str]],
        present: set[int],
    ) -> list[spdx3.Element]:
        """The elements that records not equal (their scopes aside) reach, and
        those a record reaches that an earlier merge took out of a scope, by
        id, less the touched ones."""
        reaching: dict[int, set[str]] = {}
        elements: dict[int, spdx3.Element] = {}
        for annotation, _statement, unscoped in records:
            for key, element in self.members.get(str(annotation.spdxId), {}).items():
                if key in present and key not in self.touched:
                    elements[key] = element
                    reaching.setdefault(key, set()).add(unscoped)
        return sorted(
            (
                elements[key]
                for key, found in reaching.items()
                if len(found) > 1 or key in self.out
            ),
            key=lambda e: str(e.spdxId),
        )

    def _write_scope(
        self,
        exporter: Spdx3JsonExporter,
        key: str,
        group: list[tuple[spdx3.Annotation, dict[str, Any]]],
        ids: set[str],
    ) -> None:
        """Write on the first record of *group* the scope of *ids*."""
        survivor, first = group[0]
        statement = json.loads(key)
        kinds = default_kinds(statement)
        of_kinds = {
            str(o.spdxId)
            for o in exporter.object_set.objects
            if isinstance(o, spdx3.Element) and o.spdxId and type(o).__name__ in kinds
        }
        namespace = _scope_parts(first)[0] or str(self.root_id)
        # Always written (O-18): an empty scope reaches nothing.
        statement[SCOPE_KEY] = scope_of(namespace, ids, of_kinds)
        survivor.statement = canonical_json(statement)


def _say_differing(
    apart: list[spdx3.Element],
    covered: set[int],
    objects: Iterable[spdx3.SHACLObject],
) -> None:
    """Say which of the elements *apart*, taken out of their scopes, have
    their hashes in an entry, and which get none: no default read whole
    covers them (*covered*) and they had no entry."""
    stated = own_entries(objects)[0] if apart else set()
    none = [e for e in apart if id(e) not in covered | stated and element_hashes(e)]
    entered = [e for e in apart if e not in none]
    for found, written in ((entered, True), (none, False)):
        if found:
            say_run_records_differ(log, str(found[0].spdxId), len(found), written)


def _warn_unreadable_statements(
    objects: Iterable[spdx3.SHACLObject], file: str
) -> None:
    """Warn of each ``fields/2`` statement this schema cannot read (a key it
    has not), by Annotation id, in id order."""
    for obj in sorted(
        (o for o in objects if isinstance(o, spdx3.Annotation)),
        key=lambda a: str(a.spdxId),
    ):
        try:
            statement = json.loads(obj.statement or "")
        except (ValueError, RecursionError) as exc:
            reraise_internal(exc)
            continue
        is_v2 = (
            isinstance(statement, dict) and statement.get("schema") == FIELDS_SCHEMA_V2
        )
        if is_v2 and fields_annotation(statement) is None:
            warn_statement_key_unknown(log, file, str(obj.spdxId))


def fold_run_records(exporter: Spdx3JsonExporter, reach: RunReach) -> None:
    """Finish the run records of a merged document (:meth:`RunReach.finish`)."""
    reach.finish(exporter)
