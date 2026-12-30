# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One commit for an element that documents of a merge read from two: the
``swhid`` external identifiers of a merged element are held to its download
location, once every fragment is folded.

A merge joins the external identifiers of two elements and keeps one download
location, so two SBOMs of one package, made from two commits, would leave the
location of one commit beside the SWHIDs of both.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the caller),
:mod:`pitloom.assemble.spdx3._fragments_props` (the merge of one property) and
:mod:`pitloom.assemble.spdx3.provenance_git` (how a build writes both).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable
from typing import Any, Final
from urllib.parse import unquote

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.export.spdx3_json import require_spdx_id
from pitloom.messages.fragment_merges import warn_commits_kept, warn_property_conflict

__all__ = ["CommitIds"]

log = logging.getLogger(__name__)

_PROPERTY: Final = "externalIdentifier"
_LOCATION: Final = "software_downloadLocation"
_SWHID: Final = str(spdx3.ExternalIdentifierType.swhid)
#: A SWHID of a commit (``rev``), whatever qualifiers follow; one of a
#: directory, a file, a release or a snapshot names no commit.
_COMMIT: Final = re.compile(
    r"swh:1:rev:([0-9a-f]{40})(?:;.*)?", re.DOTALL | re.IGNORECASE
)

#: A full commit id in a location in lower case, not part of a longer one.
_FULL_ID: Final = re.compile(r"(?<![0-9a-f])[0-9a-f]{40}(?![0-9a-f])")


def _commit_of(identifier: Any) -> str | None:
    """The commit that *identifier*, an external identifier, names; ``None``
    for none, and for an entry that is a reference to nothing in its file,
    which the bindings hold as text."""
    if not isinstance(identifier, spdx3.ExternalIdentifier):
        return None
    if str(identifier.externalIdentifierType) != _SWHID:
        return None
    found = _COMMIT.fullmatch(str(identifier.identifier or ""))
    return None if found is None else found[1].lower()


def _commits(element: spdx3.SHACLObject) -> dict[str, str]:
    """Each commit the external identifiers of *element* name, with the first
    SWHID of it."""
    found: dict[str, str] = {}
    for one in getattr(element, _PROPERTY, None) or ():
        commit = _commit_of(one)
        if commit is not None:
            found.setdefault(commit, str(one.identifier))
    return found


class CommitIds:
    """The commits each document of a merge names of an element they share."""

    def __init__(self) -> None:
        #: By object id of the element kept: each set of commits a document
        #: names of it, those that name none left out.
        self._stated: dict[int, set[frozenset[str]]] = {}

    def fold(self, survivor: spdx3.SHACLObject, obj: spdx3.SHACLObject) -> None:
        """Note what *survivor* and *obj* name, before *obj* folds into it."""
        stated = self._stated.get(id(survivor))
        if stated is None:  # later, it holds what was folded into it too
            stated = self._stated[id(survivor)] = {frozenset(_commits(survivor))}
        stated.add(frozenset(_commits(obj)))
        stated.discard(frozenset())

    def finish(
        self,
        elements: Iterable[spdx3.SHACLObject],
        object_set: spdx3.SHACLObjectSet,
    ) -> None:
        """Settle each of *elements*, all that were folded into, of which two
        documents name different commits, and take the identifiers dropped out
        of *object_set*, the merged document's."""
        dropped: list[spdx3.ExternalIdentifier] = []
        for element in elements:
            stated = self._stated.get(id(element), ())
            if len(stated) > 1 and isinstance(element, spdx3.Element):
                dropped += _settle(element)
        if dropped:
            # One another element refers to is still written, with that element.
            object_set.objects.difference_update(dropped)
            object_set.create_index()


def _settle(element: spdx3.Element) -> list[spdx3.ExternalIdentifier]:
    """Keep the SWHIDs of the one commit the download location of *element*
    names, with a ``WARNING:`` for each SWHID of another; all of them, with
    one ``WARNING:``, when it names none of the commits, or several. Returns the
    identifiers dropped."""
    commits = _commits(element)
    # A commit id is found in any form of location: ``@<commit>``, or in the
    # path of a page or an archive.
    location = unquote(str(getattr(element, _LOCATION, None) or "")).lower()
    in_location = set(_FULL_ID.findall(location))
    named = [commit for commit in commits if commit in in_location]
    spdx_id = require_spdx_id(element)
    if len(named) != 1:
        warn_commits_kept(
            log,
            spdx_id=spdx_id,
            prop=_LOCATION,
            number=len(commits),
            kept=next(iter(commits.values())),
        )
        return []
    kept = named[0]
    stays, dropped = [], []
    said: set[str] = set()
    for one in getattr(element, _PROPERTY):
        if _commit_of(one) in (None, kept):
            stays.append(one)
            continue
        dropped.append(one)
        swhid = str(one.identifier)
        if swhid in said:  # listed twice, with two comments
            continue
        said.add(swhid)
        warn_property_conflict(
            log,
            spdx_id=spdx_id,
            prop=_PROPERTY,
            key="swhid",
            kept=commits[kept],
            dropped=swhid,
        )
    setattr(element, _PROPERTY, stays)
    return dropped
