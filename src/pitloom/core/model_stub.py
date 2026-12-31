# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The mark of a base-model stub: the ``ai_AIPackage`` a document holds in
place of a base model it does not describe, named as the real model is.

The assembler writes the mark on every stub, which states no digest
(:mod:`pitloom.assemble.spdx3._ai_base_model`): the comment of the
external reference that points at its repository, or, for a stub that
states no repository (no empty reference), its own comment. The ID
registry reads either to
leave a stub out (:mod:`pitloom.id_registry._harvest`), so a stub in one
model's document never takes the name key of the model it stands for.

No Pitloom imports.
"""

from __future__ import annotations

from typing import Any, Final

from pitloom.core.spdx_type import compact_type

__all__ = [
    "BASE_MODEL_LONG_URL_COMMENT",
    "BASE_MODEL_REF_COMMENT",
    "BASE_MODEL_STUB_COMMENT",
    "BASE_MODEL_UNLOCATED_COMMENT",
    "STUB_COMMENTS",
    "is_base_model_stub",
]

#: The ``comment`` of the external reference every base-model stub carries
#: (its locator the base model's repository, when one is stated).
BASE_MODEL_REF_COMMENT: Final = "Base model repository"
#: The ``comment`` of a base-model stub that states no repository (and so
#: carries no external reference).
BASE_MODEL_STUB_COMMENT: Final = "Base model stub: no repository stated"
#: The ``comment`` of a base-model stub whose stated URL cannot be a
#: locator (a Hub URL that names no model, one with a ``.`` or ``..`` part).
BASE_MODEL_UNLOCATED_COMMENT: Final = (
    "Base model stub: the stated URL is not a repository locator"
)
#: The ``comment`` of a base-model stub whose stated URL is longer than one
#: recorded.
BASE_MODEL_LONG_URL_COMMENT: Final = (
    "Base model stub: the stated URL is too long to record"
)
#: Every comment a stub with no external reference carries.
STUB_COMMENTS: Final = frozenset(
    {
        BASE_MODEL_STUB_COMMENT,
        BASE_MODEL_UNLOCATED_COMMENT,
        BASE_MODEL_LONG_URL_COMMENT,
    }
)

_AI_PACKAGE_TYPE: Final = "ai_AIPackage"


def is_base_model_stub(obj: Any) -> bool:
    """Whether *obj* (an SPDX 3 binding object) is a base-model stub: an
    ``ai_AIPackage`` with an external reference whose comment is
    :data:`BASE_MODEL_REF_COMMENT`, or whose own comment is one of
    :data:`STUB_COMMENTS`, and no digest (``verifiedUsing``). A
    stub's content was never read, so a package that states a digest is a
    model's own, whatever its references say (the mark alone must not take
    a described model out of the registry). What else it states (a licence
    a later enrichment added) does not make it the model's own package."""
    if compact_type(obj) != _AI_PACKAGE_TYPE:
        return False
    if getattr(obj, "verifiedUsing", None):
        return False
    if getattr(obj, "comment", None) in STUB_COMMENTS:
        return True
    return any(
        getattr(ref, "comment", None) == BASE_MODEL_REF_COMMENT
        for ref in getattr(obj, "externalRef", None) or ()
    )
