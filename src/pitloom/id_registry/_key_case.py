# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model entry held under a Hub id in another letter case
(``Org-A/Llama`` for the key ``org-a/llama``): which held keys are one.

See also: :mod:`pitloom.id_registry._session` (a lookup that reuses the one
recording the model's SHA-256), :mod:`pitloom._loom_caller` (a loom miss
that names them).
"""

from __future__ import annotations

import os

from pitloom.id_registry._registry import IdRegistry
from pitloom.id_registry._types import AI_PACKAGE_TYPE, model_name_key

__all__ = ["model_key_case_variants"]


def model_key_case_variants(
    registry: IdRegistry, key: str, *, sha256: str | None = None
) -> list[str]:
    """The keys *registry* holds a model under that
    :func:`~pitloom.id_registry.model_name_key` folds to *key* in another
    letter case (``Org-A/Llama`` for ``org-a/llama``), sorted; with
    *sha256*, only those recording it (any case). Never a key naming a path
    below the registry's root (a model file's key, never looked up by a
    name), whether or not its entry records a SHA-256: a model whose file
    is outside the root is keyed by its name with its hash. None when that
    root cannot be read."""
    wanted = None if sha256 is None else sha256.lower()
    found = sorted(
        name
        for (type_name, name), entry in registry.elements.items()
        if type_name == AI_PACKAGE_TYPE
        and name != key
        and wanted in (None, entry.sha256)
        and model_name_key(name) == key
    )
    if not found:
        return found
    try:
        root = registry.root_dir()
    except OSError:
        return []
    return [name for name in found if not os.path.lexists(root / name)]
