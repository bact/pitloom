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

import re
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime
from pathlib import PurePath
from typing import Any, Final, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_flip import unescape_comment_part
from pitloom.assemble.spdx3._fragments_props import _is_empty
from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    read_provenance_comment_line,
)
from pitloom.assemble.spdx3.creation_info import to_spdx3_datetime
from pitloom.assemble.spdx3.provenance import annotation_fields_statement
from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json
from pitloom.core.evidence import BYTE_SIZE_FIELD
from pitloom.core.model_keys import HYPERPARAMETER_PREFIX
from pitloom.core.path_below import nfc
from pitloom.core.provenance import escape_provenance_comment_part, provenance_json_text
from pitloom.core.value_strength import LICENCE_NOASSERTION, is_placeholder
from pitloom.export.spdx3_describe import property_names

__all__ = [
    "Stated",
    "candidate_claim",
    "field_of",
    "is_claimed",
    "named_fragment",
    "value_of",
]

#: A property whose field has a name of its own; any other property's is its
#: own name in snake_case, less its profile.
_FIELDS: Final[dict[str, str]] = {
    "software_packageVersion": "version",
    "dataset_datasetSize": BYTE_SIZE_FIELD,
}
#: The same of a dataset alone.
_DATASET_FIELDS: Final[dict[str, str]] = {"software_downloadLocation": "download_url"}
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


class Stated(NamedTuple):
    """One document of a merge and an element of it: its *fragment*, the
    path as configured (``None``: the document merged into), the element's
    own *comment* and the *annotations* about it."""

    fragment: str | None
    comment: str | None
    annotations: tuple[spdx3.Annotation, ...]


def field_of(element: spdx3.Element, pyname: str, key: str | None) -> str:
    """The field of a conflict record of the property *pyname* of *element*,
    or of its entry *key*: the one a provenance entry of it has."""
    if key is not None:
        return f"{_KEYED_FIELDS[pyname]}.{key}"
    if isinstance(element, spdx3.dataset_DatasetPackage) and pyname in _DATASET_FIELDS:
        return _DATASET_FIELDS[pyname]
    if pyname in _FIELDS:
        return _FIELDS[pyname]
    return _CAPITAL.sub(r"_\1", _PROFILE.sub("", pyname)).lower()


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
    term = _TERM.fullmatch(value) if isinstance(value, str) else None
    return str(value) if term is None else term[1]


def value_of(value: Any) -> str:
    """*value* of a property as the text of a candidate, as a record is read
    back: a text as it is, an object as its canonical JSON."""
    plain = _plain(value)
    return provenance_json_text(
        plain if isinstance(plain, str) else canonical_json(plain)
    )


def is_claimed(text: str) -> bool:
    """Whether *text*, a value (:func:`value_of`), claims anything: not a
    placeholder (``UNKNOWN``, ``NOASSERTION``, ``noAssertion``), which is
    never a candidate."""
    return text.strip() not in (LICENCE_NOASSERTION, _NO_ASSERTION) and (
        not is_placeholder("name", text)
    )


def _comment_claims(comment: str | None, field: str) -> Iterator[cm.ParsedClaim]:
    """The claims of *field* on the provenance lines of *comment*."""
    entry = escape_provenance_comment_part(field, field=True) + ": "
    for line in (comment or "").split("\n"):
        found = read_provenance_comment_line(line)
        if found is None or found.prefix != CLAIM_COMMENT_PREFIX:
            continue
        for part in found.parts:
            if part.startswith(entry):
                text = unescape_comment_part(part[len(entry) :])
                yield cm.parse_claim_string(text, field=field)


def _claims(stated: Stated, field: str) -> list[cm.Claim]:
    """The claims *stated* has of *field*, read whole, each once; the mark of
    a stand-in as a claim of its technique."""
    found: list[cm.Claim] = []
    parsed = list(_comment_claims(stated.comment, field))
    for annotation in stated.annotations:
        statement = annotation_fields_statement(annotation)
        if statement is None:
            continue
        entry = statement.entries().get(field)
        if isinstance(entry, cm.ParsedClaim):
            parsed.append(entry)
        marks = statement.statement.get(cm.STAND_IN_MAP)
        if isinstance(marks, dict) and field in marks:
            found.append(cm.Claim(field=field, technique=str(marks[field])))
    for one in parsed:
        if not one.problems and one.claim not in found:
            found.append(one.claim)
    return found


def _unclaimed(fragment: str | None, field: str, text: str) -> cm.Claim:
    """The claim of a value nobody is known to state: *text*, read from
    *fragment*; no asserter is assumed (asserter.md, rule 7)."""
    source = None
    if fragment is not None:
        label = nfc(PurePath(fragment).name) or fragment
        source = cm.SourceRef(label=label, kind=cm.KIND_FRAGMENT)
    return cm.Claim(field=field, source=source, value=text)


def candidate_claim(stated: Stated, field: str, text: str) -> cm.Claim | None:
    """The claim that *stated* makes of *field*, whose value it gives as
    *text*: its own, when it has one that is whole and of that value, else
    one that names the fragment alone (:func:`_unclaimed`); ``None`` for a
    value that stands in for one (no claim)."""
    claims = _claims(stated, field)
    if any(claim.technique in cm.STAND_IN_TECHNIQUES for claim in claims):
        return None
    if len(claims) == 1 and claims[0].value in (None, text):
        claim = replace(claims[0], element=None, value=text)
        if not cm.claim_problems(claim):
            return claim
    return _unclaimed(stated.fragment, field, text)


def named_fragment(candidate: cm.Candidate, fragment: str | None) -> cm.Candidate:
    """*candidate* of a record that *fragment* brought, naming it when it
    names none: the document merged into then is one of the fragments now."""
    if fragment is None or candidate.fragment is not None:
        return candidate
    claim = candidate.claim
    if claim.source is None and claim.asserter is None and claim.value is not None:
        claim = _unclaimed(fragment, claim.field, claim.value)
    return replace(candidate, claim=claim, fragment=fragment)
