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
  adopted and reaches its elements, but no entry is written out for the values
  of its field that it alone stood for: it would not say what the default says
  (those a default read whole covers are written out as ever). The record is
  then put on the merged document under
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
  fragment with no record gets none. A composed identifier (a Package URL, a
  Hub model's page) is the same: a fold that gives the survivor one that
  *obj*'s record does not cover takes it out of every scope
  (:mod:`~pitloom.assemble.spdx3._run_record_values`). Each default covers
  only the elements of its own ``applies_to``.
- At the end, an element that records not equal (their scopes aside) reach
  leaves the scope of each, and the entry of each value a default stood for
  (its hashes, its composed identifiers) is written out in
  the same way: an element that holds such a value, and any file or model,
  lies in at most one scope (one that holds none, a dataset with no Package
  URL, stays in each: no default says anything of it). So does one that a
  merged SBOM among the fragments brought out of every scope, which its
  written-out entry tells: merging in two steps ends as merging in one
  (but for an element with no hash, whose hashes had an entry before, or
  whose hashes only defaults with a word not known stood for: no entry is
  written out, so nothing tells. Records of two such defaults and then the
  first again, merged in two steps, put the element back in the scope of
  the first; in one step it is in none). It stays out only where the folds
  would have put it in both scopes: folded into an element of another Package
  URL it is in that element's scope, and the entries it brought go
  (:func:`~pitloom.assemble.spdx3._run_record_write_out.drop_written_out`).
  One ``fragment-conflict/run-record`` line says so, and one for those of
  them whose values get no entry.
- Where one run gave an element a Package URL and the other none, the order of
  the fragments decides: first, the run that did keeps it in its scope; second,
  both records reach it, so it leaves both, with its entries. Either says the
  same of each value.
- A Hub model's page is told by the model's name. Where a fold keeps another
  name, the page gets its entry also in a record's scope.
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
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_later_words import LaterWords
from pitloom.assemble.spdx3._fragments_model_names import remove_annotations
from pitloom.assemble.spdx3._fragments_outcomes import (
    drop_malformed_outcomes,
    warn_unreadable_statements,
)
from pitloom.assemble.spdx3._fragments_reason_class import warn_bad_reason_class
from pitloom.assemble.spdx3._run_record import (
    DEFAULTS,
    HASH_DEFAULT_KINDS,
    SCOPE_KEY,
    default_kinds,
    scope_of,
)
from pitloom.assemble.spdx3._run_record_check import (
    run_record_is_valid,
    unknown_settings,
)
from pitloom.assemble.spdx3._run_record_open import (
    leave_out_unknown,
    reached_by,
    run_records,
    scope_parts,
    unscoped_text,
)
from pitloom.assemble.spdx3._run_record_values import (
    Fragment,
    Touched,
    Value,
    composed_values,
    covered_fields,
    fold_effect,
    held_values,
    present_values,
    readable_fields,
    worth_leaving,
)
from pitloom.assemble.spdx3._run_record_write_out import (
    drop_written_out,
    fold_written_out,
    own_entries,
    write_out_values,
)
from pitloom.core.annotation_id import content_annotation_id
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import RUN_KIND
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.messages.fragment_merges import (
    say_run_records_differ,
    say_settings_unknown,
)
from pitloom.messages.fragments import warn_run_record

__all__ = ["RunReach", "fold_run_records"]

log = logging.getLogger(__name__)


class RunReach:
    """The elements each run record of a merge reaches, as objects."""

    def __init__(
        self, objects: Iterable[spdx3.SHACLObject], root_id: str | None
    ) -> None:
        objects = list(objects)
        self.root_id = root_id
        #: Where the fragments are named from.
        self.project_dir = Path()
        #: The words of a closed list each fragment holds that are not known.
        self.words = LaterWords()
        #: Record id -> the elements it reaches, by object id.
        self.members: dict[str, dict[int, spdx3.Element]] = {}
        #: ``(object id, field)`` of the values that came from a run reaching
        #: them with that field's default read whole.
        self.covered: set[tuple[int, str]] = set()
        #: As :attr:`covered`, of every default, read whole or not.
        self.defaulted: set[tuple[int, str]] = set()
        #: The elements a fold mixed values into, by object id.
        self.touched: dict[int, Touched] = {}
        #: Of the fragment being merged.
        self.part = Fragment()
        #: The composed identifiers of the elements of the document, by object
        #: id: a Hub model's page is told by its name, which a fold can lose.
        self.composed: dict[int, frozenset[Value]] = {}
        #: The elements that a fold gave an entry an earlier merge wrote out.
        self.restated: dict[int, spdx3.Element] = {}
        #: The elements of the document that hold such a one, by object id.
        self.out: dict[int, spdx3.Element] = {}
        for annotation, statement in run_records(objects):
            reached, _ = reached_by(statement, objects)
            self.members[str(annotation.spdxId)] = {id(e): e for e in reached}
            for e in reached:
                self.defaulted |= {(id(e), f) for f in covered_fields(statement, e)}
                self.covered |= {(id(e), f) for f in readable_fields(statement, e)}
        #: The records of the merged document itself, by id.
        self.own: frozenset[str] = frozenset(self.members)

    def open_fragment(self, fragment_set: spdx3.SHACLObjectSet, file: str) -> None:
        """Check, resolve and adopt the run records of the fragment *file*
        about to merge (see the module); warn when it has records and none of
        them reaches a hashed element of a kind their defaults hold for (a
        file or model, where the default of hashes can be the one left out),
        unless each has an entry of its own or an earlier merge took one out
        of its scopes (a merged SBOM's own record reaches nothing, by
        design: its fragments' records do); drop a malformed list of source
        outcomes (:mod:`pitloom.assemble.spdx3._fragments_outcomes`); warn
        of a statement this schema cannot read, and of a bad reason class;
        note which words of a closed list are not known, for
        :meth:`~pitloom.assemble.spdx3._fragments_later_words.LaterWords.say`."""
        objects = list(fragment_set.objects)
        self.part = Fragment(hashless=leave_out_unknown(objects, file))
        given = {id(a): str(a.spdxId) for a, _ in run_records(objects)}
        stated, self.part.written = own_entries(objects)
        dropped = []
        adopted = False
        unreached: list[tuple[str, int]] = []
        reached_any = False
        for annotation, statement in run_records(objects):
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
        if adopted:
            self.part.left_before = set(self.part.written) - set(self.part.scoped)
        self.part.note_written(objects)
        if not reached_any and not self.part.left_before:
            for record_id, number in unreached:
                warn_run_record(log, file, record_id, unreached=number)
        for annotation in dropped:
            fragment_set.objects.discard(annotation)
        if dropped:
            fragment_set.create_index()
        drop_malformed_outcomes(objects, file)
        warn_unreadable_statements(objects, file)
        warn_bad_reason_class(objects, file, self.project_dir)
        self.words.open_fragment(fragment_set.objects, file, given)

    def _adopt(
        self,
        annotation: spdx3.Annotation,
        statement: dict[str, Any],
        objects: list[spdx3.SHACLObject],
        file: str,
        stated: set[tuple[int, str]],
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
        reached, outside = reached_by(statement, objects)
        if outside:
            warn_run_record(log, file, record_id, outside=outside)
        # The kinds a default of hashes is for, when the record lost its own.
        lost = id(annotation) in self.part.hashless
        kinds = (
            HASH_DEFAULT_KINDS
            if lost
            else default_kinds(statement, VERIFIED_USING_FIELD)
        )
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
            key = id(element)
            self.part.scoped.setdefault(key, set()).add(str(annotation.spdxId))
            self.defaulted |= {(key, f) for f in covered_fields(statement, element)}
            self.part.readable |= {
                (key, f) for f in readable_fields(statement, element)
            }
        own = {key for key, name in stated if name == VERIFIED_USING_FIELD}
        # A lost default of hashes reaches none, whatever the others reach.
        return len(hashed - own), len(hashed & {id(e) for e in reached if not lost})

    def kept(self, obj: spdx3.SHACLObject) -> None:
        """*obj* joins the document: its values are its run's."""
        self.covered |= {
            (id(obj), f) for f in DEFAULTS if (id(obj), f) in self.part.readable
        }
        if id(obj) in self.part.composed:
            self.composed[id(obj)] = self.part.composed[id(obj)]
        if id(obj) in self.part.left_before and isinstance(obj, spdx3.Element):
            self.out[id(obj)] = obj

    def fold(
        self,
        survivor: spdx3.Element,
        obj: spdx3.Element,
        before: frozenset[Value],
        incoming: frozenset[Value],
    ) -> None:
        """After *obj* folded into *survivor* (their values *before* and
        *incoming*): join *obj*'s records when the survivor's values are
        those both runs wrote, or mark it touched (see the module)."""
        if id(obj) in self.part.written:
            self.restated[id(survivor)] = survivor
        before |= self.composed.get(id(survivor), frozenset())
        incoming |= self.part.composed.get(id(obj), frozenset())
        self.composed[id(survivor)] = composed_values(survivor, before | incoming)
        theirs = {f for f in DEFAULTS if (id(obj), f) in self.part.readable}
        mixed, join = fold_effect(survivor, before, incoming, theirs)
        # A value only the folded element's run covers, which its records may
        # not reach: written out, so it is not lost.
        unheld = not join and any(
            name in theirs and (id(survivor), name) not in self.covered
            for name, _ in incoming
        )
        if not (mixed or unheld):
            if join:
                if id(obj) in self.part.left_before:
                    self.out[id(survivor)] = survivor
                for record in self.part.scoped.get(id(obj), ()):
                    self.members[record][id(survivor)] = survivor
                self.covered |= {(id(survivor), f) for f in theirs}
                if id(survivor) in self.touched:
                    self.touched[id(survivor)].covered |= {
                        v for v in incoming if v[0] in theirs
                    }
            return
        found = self.touched.get(id(survivor))
        if found is None:
            stood = {v for v in before if (id(survivor), v[0]) in self.covered}
            found = self.touched[id(survivor)] = Touched(survivor, frozenset(stood))
        found.covered |= {v for v in incoming if v[0] in theirs}

    def finish(self, exporter: Spdx3JsonExporter) -> None:
        """Take the elements of differing records out of every scope, write
        out the values of those and of the touched elements, fold the
        records, and write each scope from its set (see the module)."""
        present = {id(o) for o in exporter.object_set.objects}
        root = str(self.root_id)
        records = [
            (annotation, statement, unscoped_text(statement))
            for annotation, statement in run_records(exporter.object_set.objects)
        ]
        apart = [
            element
            for element in self._reached_by_differing(records, present)
            if id(element) in self.out or worth_leaving(element)
        ]
        left = {
            **{key: touched.element for key, touched in self.touched.items()},
            **{id(element): element for element in apart},
            **self.out,
        }
        self._drop_restated(exporter, set(left), present)
        self._say_differing(apart, exporter.object_set.objects)
        write_out_values(
            exporter,
            root,
            self._stood(apart, present) + self._untold(set(left), present),
        )
        groups: dict[str, list[tuple[spdx3.Annotation, dict[str, Any]]]] = {}
        for annotation, statement, unscoped in sorted(
            records,
            key=lambda r: (
                str(r[0].spdxId) not in self.own,
                scope_parts(r[1])[0] != root,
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

    def _drop_restated(
        self, exporter: Spdx3JsonExporter, left: set[int], present: set[int]
    ) -> None:
        """Take out the entries of an earlier merge that a fold brought to an
        element that they are not of, or whose record says the same."""
        scoped = {key for members in self.members.values() for key in members} - left
        gone = drop_written_out(
            exporter,
            [
                (e, {f for f in DEFAULTS if key in scoped and (key, f) in self.covered})
                for key, e in self.restated.items()
                if key in present
            ],
        )
        remove_annotations(exporter, gone)

    def _values(self, element: spdx3.Element) -> frozenset[Value]:
        """The values of *element* a default may stand for, one that its name
        no longer tells among them."""
        composed = self.composed.get(id(element), ())
        return held_values(element) | composed_values(element, composed)

    def _untold(
        self, left: set[int], present: set[int]
    ) -> list[tuple[spdx3.Element, set[Value]]]:
        """Of the elements that stay in a scope, the values that only an entry
        can still tell: a Hub model's page, when a fold kept another name."""
        reached = {k: e for m in self.members.values() for k, e in m.items()}
        untold = []
        for key in reached.keys() & (present - left):
            element = reached[key]
            lost = self._values(element) - held_values(element)
            composed = {v for v in lost if (key, v[0]) in self.covered}
            if composed:
                untold.append((element, composed))
        return untold

    def _stood(
        self, apart: list[spdx3.Element], present: set[int]
    ) -> list[tuple[spdx3.Element, set[Value]]]:
        """Of the touched elements and of those *apart*, the values a default
        stood for."""
        touched = [
            (t.element, present_values(t.element, t.covered | t.before))
            for key, t in self.touched.items()
            if key in present
        ]
        return touched + [
            (e, {v for v in self._values(e) if (id(e), v[0]) in self.covered})
            for e in apart
        ]

    def _say_differing(
        self,
        apart: list[spdx3.Element],
        objects: Iterable[spdx3.SHACLObject],
    ) -> None:
        """Say which of the elements *apart*, taken out of their scopes, have
        what a default stood for in an entry, and which do not: a default of
        a value they hold was not read whole and they had no entry."""
        stated = own_entries(objects)[0] if apart else set()
        lost = self.defaulted - self.covered - stated
        none = [e for e in apart if any((id(e), v[0]) in lost for v in self._values(e))]
        for found, written in (
            ([e for e in apart if e not in none], True),
            (none, False),
        ):
            if found:
                say_run_records_differ(log, str(found[0].spdxId), len(found), written)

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
        namespace = scope_parts(first)[0] or str(self.root_id)
        # Always written (O-18): an empty scope reaches nothing.
        statement[SCOPE_KEY] = scope_of(namespace, ids, of_kinds)
        survivor.statement = canonical_json(statement)


def fold_run_records(exporter: Spdx3JsonExporter, reach: RunReach) -> None:
    """Finish the run records of a merged document (:meth:`RunReach.finish`)."""
    reach.finish(exporter)
