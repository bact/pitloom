# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What one document of a merge states of a property, as a candidate of a
conflict record: the field's name, the value as text and the document's own
claim of it.

See also: :mod:`pitloom.assemble.spdx3._fragments_conflicts` (the records) and
:mod:`pitloom.assemble.spdx3._provenance_fields_read` (the statements read).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import datetime
from functools import cached_property
from pathlib import PurePath
from typing import Any, Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_flip import unescape_comment_part
from pitloom.assemble.spdx3._fragments_props import (
    _SKIP_MERGE_PROPS,
    _class_properties,
    _is_empty,
)
from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    read_provenance_comment_line,
)
from pitloom.assemble.spdx3.creation_info import to_spdx3_datetime
from pitloom.assemble.spdx3.provenance import annotation_fields_statement
from pitloom.assemble.spdx3.provenance_acquisition import DOWNLOAD_URL_FIELD
from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim.agrees import sound_agrees
from pitloom.core.claim.class_problems import blocking
from pitloom.core.claim.conflict import LIST_FIELDS, parse_conflict_statement
from pitloom.core.evidence import BYTE_SIZE_FIELD
from pitloom.core.internal_error import reraise_internal
from pitloom.core.model_keys import HYPERPARAMETER_PREFIX
from pitloom.core.path_below import nfc
from pitloom.core.provenance import provenance_json_text
from pitloom.core.value_strength import LICENCE_NOASSERTION, is_placeholder
from pitloom.export.spdx3_describe import property_names

__all__ = [
    "Stated",
    "candidate_of",
    "entries_of",
    "field_of",
    "is_claimed",
    "merge_made",
    "named_fragment",
    "property_of",
    "value_of",
]

#: A property whose field has a name of its own; any other property's is its
#: own name in snake_case, less its profile.
_FIELDS: Final[dict[str, str]] = {
    "software_packageVersion": "version",
    "software_downloadLocation": DOWNLOAD_URL_FIELD,
    "software_homePage": "home_page_url",
    "dataset_datasetSize": BYTE_SIZE_FIELD,
}
#: A property of ``key``/``value`` entries -> the stem of the field of one.
_KEYED_FIELDS: Final[dict[str, str]] = {
    "ai_hyperparameter": HYPERPARAMETER_PREFIX,
    "ai_metric": "metric",
}
#: The word of a vocabulary that says nothing (``completeness``).
_NO_ASSERTION: Final = "noAssertion"
_PROFILE: Final = re.compile(r"^[a-z]+_(?=[a-z])")
_CAPITAL: Final = re.compile(r"(?<=[a-z0-9])([A-Z])")
#: A member of a vocabulary of SPDX 3, which the bindings hold as its IRI and
#: a document writes as its last part.
_TERM: Final = re.compile(r"https://spdx\.org/rdf/[^/\s]+/terms/\w+/\w+/(\w+)")


@dataclass(frozen=True)
class Stated:
    """One document of a merge and an element of it: its *fragment*, the
    path as configured (``None``: the document merged into), the element's
    own *comment* and the *annotations* about it."""

    fragment: str | None
    comment: str | None
    annotations: tuple[spdx3.Annotation, ...]

    @cached_property
    def claims(self) -> dict[str, list[cm.ParsedClaim]]:
        """The claims of each field, read once: an element may have
        thousands of entries."""
        found: dict[str, list[cm.ParsedClaim]] = {}
        for name, claim in (*_comment_claims(self.comment), *self._entries()):
            found.setdefault(name, []).append(claim)
        return found

    @cached_property
    def recorded(self) -> dict[str, dict[str, cm.Candidate]]:
        """The candidates of the conflict records a merge made, by field and
        value, a ``selected`` one first. A document that has one holds claims
        of several files, and its record says whose the value is."""
        found: dict[str, dict[str, cm.Candidate]] = {}
        for annotation in self.annotations:
            record = merge_made(annotation)
            for one in () if record is None else record.candidates:
                held = found.setdefault(one.claim.field, {})
                if one.status == cm.SELECTED:
                    held[one.claim.value or ""] = one
                else:
                    held.setdefault(one.claim.value or "", one)
        return found

    def _entries(self) -> Iterator[tuple[str, cm.ParsedClaim]]:
        """The claims of the Annotations; the mark of a stand-in as a claim
        of its technique alone."""
        for annotation in self.annotations:
            statement = annotation_fields_statement(annotation)
            if statement is None:
                continue
            for name, entry in statement.entries(keep_unread=True).items():
                if isinstance(entry, cm.ParsedClaim):
                    yield name, entry
            marks = statement.statement.get(cm.STAND_IN_MAP)
            for name, technique in (marks if isinstance(marks, dict) else {}).items():
                claim = cm.Claim(field=name, technique=str(technique))
                yield name, cm.ParsedClaim(claim=claim)


def merge_made(annotation: spdx3.Annotation) -> cm.ConflictRecord | None:
    """The conflict record of *annotation* when a merge made it (a candidate
    names its fragment) and it breaks no rule, each value as
    :func:`value_of` writes it; else ``None``: it is left as it is. So is one
    of a field whose slots take several values, which no merge writes."""
    text = annotation.statement or ""
    if cm.CONFLICT_SCHEMA not in text:
        return None
    try:
        statement = json.loads(text)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    parsed = parse_conflict_statement(statement, keep_unread=True)
    record = parsed.record
    # One read past a word a later Pitloom added is left as it is: written
    # anew, it would lose the word. A bad entry of `agrees` does not cost the
    # record: it is left out where the merge writes one anew, and stays in one
    # passed through.
    if parsed.skipped or record is None or cm.conflict_problems(_sound(record)):
        return None
    if all(one.fragment is None for one in record.candidates):
        return None
    if record.field in (cm.LICENSE_FIELD, *LIST_FIELDS):
        return None
    return replace(
        record,
        candidates=tuple(
            replace(
                one,
                claim=replace(
                    one.claim, value=provenance_json_text(one.claim.value or "")
                ),
            )
            for one in record.candidates
        ),
    )


def _sound(record: cm.ConflictRecord) -> cm.ConflictRecord:
    """*record*, the claim of each candidate through
    :func:`~pitloom.core.claim.agrees.sound_agrees`."""
    return replace(
        record,
        candidates=tuple(
            replace(one, claim=sound_agrees(one.claim)[0]) for one in record.candidates
        ),
    )


def field_of(pyname: str, key: str | None) -> str:
    """The field of a conflict record of the property *pyname*, or of its
    entry *key*: the one a provenance entry of it has, but for the home page
    and the download location of a project, whose entries are of a label of
    its URL table (``project_url.<label>``)."""
    if key is not None:
        return f"{_KEYED_FIELDS[pyname]}.{key}"
    if pyname in _FIELDS:
        return _FIELDS[pyname]
    return _CAPITAL.sub(r"_\1", _PROFILE.sub("", pyname)).lower().rstrip("_")


def entries_of(element: spdx3.Element, pyname: str) -> dict[str, Any]:
    """The entries of the keyed property *pyname* of *element*, the first of
    each key."""
    found: dict[str, Any] = {}
    for one in getattr(element, pyname, None) or ():
        found.setdefault(str(one.key), one.value)
    return found


def property_of(element: spdx3.Element, name: str) -> tuple[str, str | None] | None:
    """The property of *element*, and the key of its entry, that the field
    *name* is of (:func:`field_of`); ``None`` for none, and for one that no
    fold merges."""
    for pyname in _class_properties(element):
        if pyname in _SKIP_MERGE_PROPS:
            continue
        stem = _KEYED_FIELDS.get(pyname)
        if stem is None:
            if field_of(pyname, None) == name:
                return pyname, None
        elif name.startswith(f"{stem}."):
            return pyname, name[len(stem) + 1 :]
    return None


def _plain(value: Any) -> Any:
    """*value* as JSON holds it: an element as its id, any other object as
    its stated properties, a vocabulary's member as its word."""
    if isinstance(value, spdx3.Element):
        return str(value.spdxId)
    if isinstance(value, spdx3.SHACLObject):
        found = {name: getattr(value, name) for name in property_names(value)}
        return {
            name: _plain(held)
            for name, held in found.items()
            if name != "_id" and not _is_empty(held)
        }
    if isinstance(value, (list, tuple, spdx3.ListProxy)):
        return [_plain(item) for item in value]
    if isinstance(value, datetime):
        return to_spdx3_datetime(value).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, bool):
        return value
    term = _TERM.fullmatch(value) if isinstance(value, str) else None
    return str(value) if term is None else term[1]


def value_of(value: Any) -> str:
    """*value* of a property as the text of a candidate, as a record is read
    back: a text as it is, an object as its canonical JSON."""
    plain = _plain(value)
    return provenance_json_text(
        plain if isinstance(plain, str) else canonical_json(plain)
    )


def is_claimed(element: spdx3.Element, text: str) -> bool:
    """Whether *text*, a value of *element* (:func:`value_of`), claims
    anything: not a placeholder (``UNKNOWN``, ``NOASSERTION``,
    ``noAssertion``; of a dataset also ``unknown`` and ``N/A`` in any case, as
    its readers take them), which is never a candidate."""
    dataset = isinstance(element, spdx3.dataset_DatasetPackage)
    return text.strip() not in (LICENCE_NOASSERTION, _NO_ASSERTION) and (
        not is_placeholder("dataset" if dataset else "name", text)
    )


def _comment_claims(comment: str | None) -> Iterator[tuple[str, cm.ParsedClaim]]:
    """The claims on the provenance lines of *comment*, each with its field."""
    for line in (comment or "").split("\n"):
        found = read_provenance_comment_line(line)
        if found is None or found.prefix != CLAIM_COMMENT_PREFIX:
            continue
        for part in found.parts:
            written, _, text = part.partition(": ")
            name = unescape_comment_part(written)
            yield name, cm.parse_claim_string(unescape_comment_part(text), field=name)


def _claims(stated: Stated, field: str) -> list[cm.Claim]:
    """The claims *stated* has of *field*, read whole, each once."""
    held = stated.claims.get(field, ())
    return list(dict.fromkeys(one.claim for one in held if not blocking(one.problems)))


def _unclaimed(fragment: str | None, field: str, text: str) -> cm.Claim:
    """The claim of a value nobody is known to state: *text*, read from
    *fragment*; no asserter is assumed (asserter.md, rule 7)."""
    source = None
    if fragment is not None:
        label = nfc(PurePath(fragment).name)
        source = cm.SourceRef(label=label, kind=cm.KIND_FRAGMENT)
    return cm.Claim(field=field, source=source, value=text)


def candidate_of(stated: Stated, field: str, text: str) -> cm.Candidate | None:
    """The candidate of *text*, the value *stated* gives of *field*: the one
    its own conflict record has, else one of its claim; ``None`` for a value
    that stands in for one (no claim)."""
    recorded = stated.recorded.get(field)
    if recorded is not None and text in recorded:
        held = replace(recorded[text], status=cm.PASSED_OVER, slot=None)
        return named_fragment(held, stated.fragment)
    if recorded is None:
        claim = _candidate_claim(stated, field, text)
    else:
        claim = _unclaimed(stated.fragment, field, text)
    if claim is None:
        return None
    return cm.Candidate(claim=claim, status=cm.PASSED_OVER, fragment=stated.fragment)


def _candidate_claim(stated: Stated, field: str, text: str) -> cm.Claim | None:
    """The claim that *stated* makes of *field*, whose value it gives as
    *text*: its own, when it has one that is whole and of that value, else
    one that names the fragment alone (:func:`_unclaimed`); ``None`` for a
    value that stands in for one."""
    claims = _claims(stated, field)
    if any(claim.technique in cm.STAND_IN_TECHNIQUES for claim in claims):
        return None
    if len(claims) == 1 and claims[0].value in (None, text):
        claim = replace(claims[0], element=None, value=text)
        # A bad entry of `agrees` is left out where the record is written.
        if not cm.claim_problems(sound_agrees(claim)[0]):
            return claim
    return _unclaimed(stated.fragment, field, text)


def named_fragment(candidate: cm.Candidate, fragment: str | None) -> cm.Candidate:
    """*candidate* of a record that *fragment* brought, naming it when it
    names none: the document merged into then is one of the fragments now."""
    if fragment is None or candidate.fragment is not None:
        return candidate
    claim = candidate.claim
    if claim.source is None and claim.asserter is None and claim.value is not None:
        claim = replace(
            _unclaimed(fragment, claim.field, claim.value), agrees=claim.agrees
        )
    return replace(candidate, claim=claim, fragment=fragment)
