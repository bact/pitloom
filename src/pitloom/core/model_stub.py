# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The mark of a base-model stub: the ``ai_AIPackage`` a document holds in
place of a base model it does not describe, named as the real model is.

The assembler writes the mark on every stub, which states no digest
(:mod:`pitloom.assemble.spdx3._ai_base_model`); the ID registry reads it to
leave a stub out (:mod:`pitloom.id_registry._harvest`), so a stub in one
model's document never takes the name key of the model it stands for.

No Pitloom imports.
"""

from __future__ import annotations

from typing import Any, Final

__all__ = ["BASE_MODEL_REF_COMMENT", "is_base_model_stub"]

#: The ``comment`` of the external reference every base-model stub carries
#: (its locator the base model's repository, when one is stated).
BASE_MODEL_REF_COMMENT: Final = "Base model repository"

_AI_PACKAGE_TYPE: Final = "ai_AIPackage"


def is_base_model_stub(obj: Any) -> bool:
    """Whether *obj* (an SPDX 3 binding object) is a base-model stub: an
    ``ai_AIPackage`` with an external reference whose comment is
    :data:`BASE_MODEL_REF_COMMENT` and no digest (``verifiedUsing``). A
    stub's content was never read, so a package that states a digest is a
    model's own, whatever its references say (the mark alone must not take
    a described model out of the registry). What else it states (a licence
    a later enrichment added) does not make it the model's own package."""
    get_compact_type = getattr(obj, "get_compact_type", None)
    if get_compact_type is None or get_compact_type() != _AI_PACKAGE_TYPE:
        return False
    if getattr(obj, "verifiedUsing", None):
        return False
    return any(
        getattr(ref, "comment", None) == BASE_MODEL_REF_COMMENT
        for ref in getattr(obj, "externalRef", None) or ()
    )
