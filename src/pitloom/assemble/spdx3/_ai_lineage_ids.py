# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The spdxId prefixes of a model's lineage: its base models' stubs and the
relationships to them.

A model's own document numbers them in stated order. An enrichment fragment
(:attr:`~pitloom.assemble.spdx3._ai_package._LineageContext.fragment`) names
each by what it states: the fragments of two runs share one namespace, and
under a number alone two statements of two base models would share an id,
which a merge reads as one element.

See also: :mod:`pitloom.assemble.spdx3._ai_base_model` (the caller).
"""

from __future__ import annotations

import hashlib
from typing import Final

from pitloom.assemble.spdx3._ai_package import _LineageContext
from pitloom.core.canonical_json import canonical_json
from pitloom.core.unkept_params import mask_value

__all__ = ["LINEAGE_ID", "LINEAGE_ID_WIDTH", "lineage_prefix", "stub_prefix"]

#: The spdxId prefix of a lineage relationship, and the digits of its
#: number: zero-padded, so a model's relationships, made in stated order,
#: sort in that order (a few hundred at most: each source's cap is 100).
LINEAGE_ID: Final = "Relationship-lineage"
LINEAGE_ID_WIDTH: Final = 3


def _stated(prefix: str, ctx: _LineageContext, *facts: str | None) -> str:
    """*prefix*, in a fragment with 16 hex digits of the SHA-256 of
    *facts*, less any value a name is stated without."""
    if not ctx.fragment:
        return prefix
    text = canonical_json([None if f is None else mask_value(f) for f in facts])
    return f"{prefix}-{hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]}"


def stub_prefix(name: str, ctx: _LineageContext, *facts: str | None) -> str:
    """The id prefix of the stub named *name*, which states *facts* (its
    key, its locator, its version and its organisation)."""
    return _stated(f"AIPackage-{name}", ctx, *facts)


def lineage_prefix(
    from_id: str, rel_type: str, scope: str | None, to_id: str, ctx: _LineageContext
) -> str:
    """The id prefix of the relationship of *rel_type* and *scope* from
    *from_id* to *to_id*."""
    return _stated(LINEAGE_ID, ctx, from_id, rel_type, scope, to_id)
