# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Fresh ids minted while merging SPDX 3 fragments.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (unification, which
renames a fragment element whose id another element holds) and
:mod:`pitloom.assemble.spdx3.fragments` (the merged document's extra
annotations and SBOM).
"""

from __future__ import annotations

import logging
from collections.abc import Container, Iterator
from itertools import count

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_hashes import digests_of, hash_conflict
from pitloom.core.annotation_id import annotation_id_prefix, statement_kind
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.id_registry import type_id_prefix
from pitloom.messages.fragment_merges import (
    say_relationship_both_kept,
    warn_id_conflict,
)

log = logging.getLogger(__name__)


def mint_extra_id(
    namespace: str,
    prefix: str,
    *taken: Container[str],
    numbers: Iterator[int] | None = None,
) -> str:
    """The first ``<namespace>#<prefix>-<n>`` id, counting from 1, that none
    of *taken* contains. *numbers*: the count, kept by a caller that mints
    many, to count once."""
    candidates = (f"{namespace}#{prefix}-{n}" for n in numbers or count(1))
    return next(one for one in candidates if not any(one in ids for ids in taken))


def rename_id_clash(
    obj: spdx3.Element,
    holder: spdx3.SHACLObject,
    namespace: str,
    *taken: Container[str],
    end: str = "to",
) -> str:
    """Give *obj* a fresh id in *namespace*, none of *taken*, because
    *holder* already holds its id (*holder* is of another type, or of the
    same type with a conflicting digest); log the one ``WARNING:`` and
    return the new id. A relationship held by another of other ends (*end*:
    the one that differs;
    :func:`~pitloom.assemble.spdx3._fragments_refs.same_lineage`,
    :mod:`pitloom.assemble.spdx3._fragments_sources`) is two
    statements, not a clash of elements: one ``INFO:``. Two Annotations are
    two statements a build numbered alike, both kept: a ``DEBUG`` line. A record
    of Pitloom's keeps its kind in the new id.

    Call before *obj* is indexed or its references are rewritten: a
    reference to it is a linked object and follows the new id."""
    old_id = require_spdx_id(obj)
    type_name = type(obj).__name__
    kind = statement_kind(obj.statement) if isinstance(obj, spdx3.Annotation) else None
    prefix = annotation_id_prefix(kind) if kind else type_id_prefix(type_name)
    new_id = mint_extra_id(namespace, prefix, *taken)
    algorithm = hash_conflict(obj, holder) if type(holder) is type(obj) else None
    if algorithm is None and type(holder) is type(obj) is spdx3.software_Package:
        # Another of their ids tells them apart: of what either states.
        stated = digests_of(obj) or digests_of(holder)
        algorithm = min((digest.algorithm for digest in stated), default=None)
    two_statements = algorithm is None and type(holder) is type(obj)
    if two_statements and isinstance(obj, spdx3.Annotation):
        obj.spdxId = new_id
        log.debug(
            "Merge: two statements hold the id %s; the later is now %s.", old_id, new_id
        )
        return new_id
    if two_statements and isinstance(obj, spdx3.Relationship):
        obj.spdxId = new_id
        say_relationship_both_kept(
            log, spdx_id=old_id, other_id=new_id, prop=end, merge=True
        )
        return new_id
    warn_id_conflict(
        log,
        spdx_id=old_id,
        element_type=type_name,
        holder_type=type(holder).__name__,
        new_id=new_id,
        hash_algorithm=algorithm,
    )
    obj.spdxId = new_id
    return new_id
