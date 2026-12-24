# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Classify each base -> head difference of one run (``--project``).

Every difference between the base's and the head's
:class:`~_cs_project_records.View` of one run gets exactly one class of
:data:`CLASSES`; what none explains is :data:`UNEXPLAINED`. The rulings
behind each class: ``working-docs/implementation/project-metadata-sweep.md``.
A comment line's entry missing on the head is told apart (the short form
of ruling R-2s, or a loss) by the claims of the head's ``annotation-full``
run of the same input: the *reference*.

See also: ``_cs_project_records.py`` (the reader), ``_cs_project_main.py``.
"""

from __future__ import annotations

import json
from typing import Any

from _cs_conflict_form import (
    locked_versions_record,
    names_the_rule,
    same_conflict,
    same_conflict_element,
    same_version_element,
)
from _cs_project_records import CLAIMS_MAP, CONFLICT_KIND, LEGACY_MAP, View
from _cs_project_rules import (
    ADDED,
    CLAIM_FORM,
    CLAIM_KEYS,
    CONFLICT_RECORD,
    CONFLICT_RULE,
    CONFLICT_SOURCE,
    CONTAINER,
    DROPPED,
    DROPPED_FIELDS,
    FILLED,
    LOCKED_VERSIONS,
    RENUMBERED,
    SHORT_FORM,
    STAND_IN,
    STAND_IN_MARKS,
    STAND_IN_TEXT,
    TECHNIQUE,
    UNEXPLAINED,
    VALUE_PROPS,
    VERSION_GONE,
    Finding,
    as_text,
    cause,
    claim_keys,
    claim_of_text,
    claims_of,
    container_only,
    field_of,
    is_dropped_key,
    source_only,
    transparent,
)

__all__ = ["classify_run"]


class _Run:
    """The compare of one run: *base*, *head*, the *reference* (or
    ``None``), whether its detail is ``minimal`` and whether its input is
    an sdist (whose route may fill a value from the archived manifest)."""

    def __init__(
        self, run: str, sides: tuple[View, View], reference: View | None
    ) -> None:
        self.run = run
        self.base, self.head = sides
        self.reference = reference
        self.minimal = run.endswith("-minimal")
        case = run.split("/", 1)[0]
        self.sdist = case.startswith("sdist-") or case.endswith((".tar.gz", ".zip"))
        self.archive = self.sdist or case.endswith(".whl")
        self.found: list[Finding] = []
        #: The claim keys a base entry was matched to (not "added").
        self.matched: set[tuple[str, str]] = set()

    def add(self, cls: str, fld: str, detail: str, base: Any, head: Any) -> None:
        self.found.append(
            Finding(cls, self.run, fld, detail, as_text(base), as_text(head))
        )

    def renamed(self, base: Any, head: Any) -> str:
        """The class of a changed entry: :data:`CONTAINER` for an archive's
        input whose only change is the container's name,
        :data:`CONFLICT_RULE` for one that also names its rule, else
        :data:`UNEXPLAINED`."""
        if names_the_rule(base, head):
            return CONFLICT_RULE
        return CONTAINER if self.archive and container_only(base, head) else UNEXPLAINED

    def holds(self, fld: str) -> bool:
        """Whether the head's main package holds a value of *fld*."""
        return any(p in self.head.props for p in VALUE_PROPS.get(fld, ()))

    # --- the fields statement ---------------------------------------------

    def statement(self) -> None:
        base, head = self.base.statement, self.head.statement
        for key in sorted(set(base) | set(head)):
            name, fld = key
            if key in base and key in head:
                if base[key] != head[key]:
                    self.add(
                        self.renamed(base[key], head[key]),
                        fld,
                        f"{name} entry changed",
                        base[key],
                        head[key],
                    )
            elif key in base:
                self._lost(name, fld, base[key])
        for key in sorted(set(head) - set(base)):
            self._added(key[0], key[1], head[key])

    def _lost(self, name: str, fld: str, entry: Any) -> None:
        """A base entry of the statement the head lacks."""
        if name == LEGACY_MAP and fld in DROPPED_FIELDS:
            if self._held_anywhere(fld):
                self.add(UNEXPLAINED, fld, "dropped field still written", entry, None)
            else:
                self.add(DROPPED, fld, "statement entry", entry, None)
            return
        if name == LEGACY_MAP and fld in CLAIM_KEYS:
            self._moved("statement", fld, entry, self.head.statement)
            return
        kept = "value kept" if self.holds(field_of(fld)) else "value gone"
        self.add(UNEXPLAINED, fld, f"{name} entry lost, {kept}", entry, None)

    def _moved(
        self, where: str, fld: str, entry: Any, statement: dict[tuple[str, str], Any]
    ) -> None:
        """A base entry of a project field the head lacks in today's form."""
        claims = claims_of(statement, CLAIM_KEYS[fld])
        if claims:
            self.matched.update(
                (where, key) for key in claim_keys(statement, CLAIM_KEYS[fld])
            )
            self.add(CLAIM_FORM, fld, where, entry, claims)
            self._check_labels(where, fld, statement)
        elif fld == "urls" and not self.holds(fld):
            self.add(DROPPED, "urls", f"{where}: no URL label used", entry, None)
        elif self._stand_in(fld):
            self.add(STAND_IN, fld, f"{where}: generator entry", entry, None)
        elif where == "comment" and self._short(fld):
            self.add(
                SHORT_FORM, CLAIM_KEYS[fld], "comment: transparent claim", entry, None
            )
        else:
            kept = "value kept" if self.holds(fld) else "value gone"
            self.add(UNEXPLAINED, fld, f"{where} entry lost, {kept}", entry, None)

    def _check_labels(
        self, where: str, fld: str, statement: dict[tuple[str, str], Any]
    ) -> None:
        """For ``urls``: a claim for each label the element uses."""
        if fld != "urls":
            return
        keys = {key for name, key in statement if name == CLAIMS_MAP}
        if self.reference is not None and where == "comment":
            keys |= {k for n, k in self.reference.statement if n == CLAIMS_MAP}
        need: list[tuple[str, ...]] = []
        if "software_homePage" in self.head.props:
            need.append(("project_url.Homepage",))
        if "software_downloadLocation" in self.head.props:
            need.append(("project_url.Source", "project_url.Homepage"))
        for options in need:
            if not keys.intersection(options):
                self.add(
                    UNEXPLAINED,
                    "urls",
                    f"{where}: no claim of {'/'.join(options)}",
                    None,
                    sorted(keys),
                )

    def _held_anywhere(self, fld: str) -> bool:
        """Whether the head still writes an entry of the dropped field
        *fld*, in the statement or the comment, in any spelling."""
        keys = {key for _, key in self.head.statement}
        keys |= {key for _, key in self.head.comment}
        return any(key.replace("-", "_") == fld for key in keys)

    def _stand_in(self, fld: str) -> bool:
        marks = {k for (n, k) in self.head.statement if n == "stand_in"}
        marks |= {
            k
            for (n, k), texts in self.head.comment.items()
            if n == "v2" and all(t.startswith(STAND_IN_TEXT) for t in texts)
        }
        return fld in marks

    def _short(self, fld: str) -> bool:
        """Whether the head's comment lacks *fld* by the short form: the
        reference's claims of it are all transparent."""
        if self.reference is None:
            return False
        claims = claims_of(self.reference.statement, CLAIM_KEYS[fld])
        return bool(claims) and all(transparent(c) for c in claims)

    def _added(self, name: str, fld: str, entry: Any) -> None:
        if name == "stand_in":
            known = entry in STAND_IN_MARKS.get(fld, ())
            self.add(
                STAND_IN if known else UNEXPLAINED, fld, f"mark {entry}", None, entry
            )
        elif name == CLAIMS_MAP and ("statement", fld) in self.matched:
            return
        elif name == CLAIMS_MAP and not is_dropped_key(fld):
            self.add(ADDED, fld, "statement claim", None, entry)
        elif name == LEGACY_MAP and self.minimal and fld not in DROPPED_FIELDS:
            self.add(ADDED, fld, "statement entry kept at minimal", None, entry)
        else:
            self.add(UNEXPLAINED, fld, f"{name} entry added", None, entry)


def _count_of(spdx_id: str) -> str:
    """The count a numbered id is of: ``Annotation-fields`` for
    ``<document>#Annotation-fields-2``."""
    return spdx_id.rpartition("#")[2].rpartition("-")[0]


class _Compare(_Run):
    """:class:`_Run` with the comment, the properties, the conflicts and
    the rest of the graph."""

    def comment(self) -> None:
        base, head = self.base.comment, self.head.comment
        v2 = {(n, k): v for (n, k), v in head.items() if n == "v2"}
        claims = {
            (CLAIMS_MAP, k): [json.dumps(t) for t in v] for (n, k), v in v2.items()
        }
        for key in sorted(set(base) | set(head)):
            line, fld = key
            if key in base and key in head and base[key] != head[key]:
                self.add(
                    self.renamed(base[key], head[key]),
                    fld,
                    f"comment {line} entry changed",
                    base[key],
                    head[key],
                )
            elif key in base and key not in head:
                self._comment_lost(line, fld, base[key], claims)
        for (line, fld), texts in sorted(v2.items()):
            if all(transparent(claim_of_text(text)) for text in texts):
                self.add(UNEXPLAINED, fld, f"comment {line}: transparent", None, texts)
        for key in sorted(set(head) - set(base)):
            self._comment_added(key[0], key[1], head[key])

    def _comment_lost(
        self, line: str, fld: str, entry: Any, claims: dict[tuple[str, str], Any]
    ) -> None:
        """A base entry of a comment line the head lacks."""
        if line == "v1" and fld in DROPPED_FIELDS:
            dropped = not self._held_anywhere(fld)
            self.add(
                DROPPED if dropped else UNEXPLAINED,
                fld,
                "comment entry" if dropped else "dropped field still written",
                entry,
                None,
            )
        elif line == "v1" and fld in CLAIM_KEYS:
            self._moved("comment", fld, entry, claims)
        else:
            self.add(UNEXPLAINED, fld, f"comment {line} entry lost", entry, None)

    def _comment_added(self, line: str, fld: str, texts: list[str]) -> None:
        """A head entry of a comment line the base lacks."""
        if line == "v2" and all(t.startswith(STAND_IN_TEXT) for t in texts):
            marks = STAND_IN_MARKS.get(fld, ())
            known = all(t[len(TECHNIQUE) :] in marks for t in texts)
            self.add(
                STAND_IN if known else UNEXPLAINED, fld, "comment mark", None, texts
            )
        elif line == "v2" and ("comment", fld) in self.matched:
            return
        elif line == "v2" and not is_dropped_key(fld):
            self.add(ADDED, fld, "comment claim", None, texts)
        elif line == "v1" and self.minimal and fld not in DROPPED_FIELDS:
            self.add(ADDED, fld, "comment entry kept at minimal", None, texts)
        else:
            self.add(UNEXPLAINED, fld, f"comment {line} entry added", None, texts)

    def props(self) -> None:
        base, head = self.base.props, self.head.props
        for key in sorted(set(base) | set(head)):
            left, right = base.get(key), head.get(key)
            if left == right:
                continue
            if (
                key == "software_packageVersion"
                and left == '"unknown"'
                and right is None
            ):
                self.add(VERSION_GONE, key, "property", left, right)
            elif left is None and self.sdist:
                self.add(FILLED, key, "property", left, right)
            else:
                self.add(UNEXPLAINED, key, "property changed", left, right)

    def conflicts(self) -> None:
        base, head = self.base.conflicts, self.head.conflicts
        for fld in sorted(set(base) | set(head)):
            left, right = base.get(fld), head.get(fld)
            if left == right:
                continue
            if right is None and fld in DROPPED_FIELDS:
                self.add(DROPPED, fld, "conflict record", left, None)
            elif source_only(left, right):
                self.add(CONFLICT_SOURCE, fld, "conflict candidates", left, right)
            elif locked_versions_record(left, right, field=fld):
                self.add(LOCKED_VERSIONS, fld, "conflict record", left, right)
            elif same_conflict(left, right, field=fld):
                self.add(CONFLICT_RECORD, fld, "conflict record", left, right)
            else:
                self.add(UNEXPLAINED, fld, "conflict record changed", left, right)

    def graph(self) -> None:
        base, head = self.base, self.head
        for ident in sorted(base.ids ^ head.ids):
            side = "base" if ident in base.ids else "head"
            self.add(
                UNEXPLAINED,
                "spdxId",
                f"id on {side} only",
                ident if side == "base" else None,
                ident if side == "head" else None,
            )
        for key in sorted(set(base.elements) | set(head.elements)):
            left, right = base.elements.get(key), head.elements.get(key)
            if left == right:
                continue
            if same_conflict_element(left, right):
                cls = CONFLICT_RECORD
            elif self._disputed(key) and same_version_element(left, right):
                cls = CONFLICT_RULE
            else:
                cls = self.renamed(left, right)
            self.add(cls, "element", key, left, right)
        self._renumbered()

    def _disputed(self, key: str) -> bool:
        """Whether the package the element *key* is, or is the ``fields``
        Annotation of, has a conflict record of its version."""
        package = key.removeprefix("Annotation[").partition("|")[0]
        record = f"Annotation[{package}|other|{CONFLICT_KIND}|dependency_version]"
        return record in self.head.elements

    def _renumbered(self) -> None:
        base, head = self.base.annotations, self.head.annotations
        moved = sorted(key for key in set(base) & set(head) if base[key] != head[key])
        changed = sorted(set(base) ^ set(head))
        prefix = f"Annotation[{self.head.root or self.base.root}|"
        causes = [cause(key) for key in changed if key.startswith(prefix)]
        # A record that got an id of its kind's own count moves those after it.
        own = any(_count_of(base[key]) != _count_of(head[key]) for key in moved)
        explained = (own or bool(changed)) and len(changed) == len(
            [c for c in causes if c]
        )
        said = "; ".join(f"{key} ({cause(key) or '?'})" for key in changed)
        for key in moved:
            self.add(
                RENUMBERED if explained else UNEXPLAINED,
                "Annotation",
                f"{key}; added/dropped: {said or 'none'}",
                base[key],
                head[key],
            )


def classify_run(
    run: str, sides: tuple[View, View], reference: View | None
) -> list[Finding]:
    """Every classified difference of *run* between the views *sides*
    (base, head); *reference*: the head's ``annotation-full`` view of the
    same input (``None``: none)."""
    compare = _Compare(run, sides, reference)
    compare.statement()
    compare.comment()
    compare.props()
    compare.conflicts()
    compare.graph()
    return compare.found
