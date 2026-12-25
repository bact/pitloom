# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What two relationships of the type ``other`` must share to be one.

The type says nothing about what the relationship is, so two of the same
ends are one statement only when they say what they are, and say the same:

- neither has a text (``comment``, ``name``, ``description``, ``summary``),
  a list (``extension``, ``externalIdentifier``, ``externalRef``,
  ``verifiedUsing``) or an ``Annotation`` of its own: two;
- one of these differs, or one side alone has it: two;
- else: one.

An ``Annotation`` that only records where a fact comes from (a Pitloom
provenance statement) says nothing of the relationship, and does not count.

See also: :mod:`pitloom.assemble.spdx3._fragments_relationships`, the rule
of every type and the fold.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_equal import json_key
from pitloom.assemble.spdx3._fragments_flip import one_comment_form
from pitloom.assemble.spdx3._fragments_props import _normalize_value
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.export._spdx3_credentials import CHECKED_SCHEMA_PREFIXES
from pitloom.messages.fragment_merges import RELATIONSHIP_NOTES, RELATIONSHIP_UNSAID

#: The properties that say what an ``other`` relationship is: its texts, then
#: its lists.
OTHER_TEXTS: Final = frozenset({"comment", "description", "name", "summary"})
OTHER_LISTS: Final = frozenset(
    {"extension", "externalIdentifier", "externalRef", "verifiedUsing"}
)


def said_value(prop: str, value: Any) -> str | frozenset[Any]:
    """*value* of one of :data:`OTHER_TEXTS` or :data:`OTHER_LISTS`,
    absent as empty: a list in no order, a comment in the form a fold would
    leave it
    (:func:`~pitloom.assemble.spdx3._fragments_flip.one_comment_form`)."""
    if prop in OTHER_LISTS:
        return frozenset(_normalize_value(item) for item in value or ())
    text = str(value or "")
    return one_comment_form(text) if prop == "comment" else text


def says_nothing(rel: spdx3.Element) -> bool:
    """Whether *rel*, an ``other`` relationship or an annotation, has none
    of the texts and lists."""
    return not any(
        said_value(prop, getattr(rel, prop, None)) for prop in OTHER_TEXTS | OTHER_LISTS
    )


def _is_provenance(key: tuple[type, Any] | None) -> bool:
    """Whether a statement of the :func:`json_key` *key* is one of Pitloom's
    records of where a fact comes from, an earlier release's too, by its
    ``schema``."""
    if key is None or key[0] is not dict:
        return False
    schema = next((held for name, (_, held) in key[1] if name == "schema"), None)
    return isinstance(schema, str) and schema.startswith(CHECKED_SCHEMA_PREFIXES)


def _note(annotation: spdx3.Annotation) -> tuple[Any, ...] | None:
    """What *annotation* says of its subject, equal for two that say the
    same: its statement, but for a provenance record, its texts and lists and
    its kinds; ``None`` for one that says nothing."""
    statement = str(annotation.statement or "")
    key = json_key(statement)
    if _is_provenance(key):
        key, statement = None, ""
    if not statement and says_nothing(annotation):
        return None
    said = [
        said_value(prop, getattr(annotation, prop, None))
        for prop in sorted(OTHER_TEXTS | OTHER_LISTS)
    ]
    kinds = str(annotation.annotationType or ""), str(annotation.contentType or "")
    return (key or statement, *kinds, *said)


class Notes:
    """What the ``Annotation``\\ s of a document say of each element."""

    def __init__(self, objects: Iterable[spdx3.SHACLObject]) -> None:
        self._said: dict[str, set[Any]] = {}
        for obj in objects:
            if isinstance(obj, spdx3.Annotation):
                said = _note(obj)
                if said is not None:
                    subject = _endpoint_id(obj.subject) or ""
                    self._said.setdefault(subject, set()).add(said)

    def of(self, rel: spdx3.Relationship) -> set[Any]:
        """What those on *rel* say."""
        return self._said.get(str(rel.spdxId), set())

    def said_by(self, rel: spdx3.Relationship) -> tuple[Any, ...]:
        """What says what *rel* is, equal for two of the type ``other`` that
        say the same; empty for another type, whose type says it."""
        if rel.relationshipType != spdx3.RelationshipType.other:
            return ()
        said = [
            said_value(prop, getattr(rel, prop, None))
            for prop in sorted(OTHER_TEXTS | OTHER_LISTS)
        ]
        return (*said, frozenset(self.of(rel)))

    def unsaid(self, rel: spdx3.Relationship) -> bool:
        """Whether nothing says what *rel*, of the type ``other``, is."""
        is_other = rel.relationshipType == spdx3.RelationshipType.other
        return is_other and says_nothing(rel) and not self.of(rel)


def other_differs(
    kept: spdx3.Relationship, other: spdx3.Relationship, notes: Notes
) -> str | None:
    """What besides a value makes *kept* and *other*, two ``other``
    relationships of one identity whose texts and lists are equal, two
    statements, as the merge line names it; ``None``: nothing."""
    if notes.of(kept) != notes.of(other):
        return RELATIONSHIP_NOTES
    return RELATIONSHIP_UNSAID if notes.unsaid(kept) else None
