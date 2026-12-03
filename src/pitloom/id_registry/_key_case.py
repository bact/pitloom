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


def model_key_case_variants(registry: IdRegistry, key: str) -> dict[str, str | None]:
    """The keys *registry* holds a model under only in another letter case
    than *key*, its :func:`~pitloom.id_registry.model_name_key`
    (``Org-A/Llama`` for ``org-a/llama``), each with the SHA-256 its entry
    records (``None``: none), in sorted order. None when *key* itself is
    held: that entry is the model's. Never an entry recording a SHA-256
    whose key names a path below the registry's root: a model file's own
    key, never looked up by a name (one recording none is a pin, which no
    indexing of a file writes; a model whose file is outside the root is
    keyed by its name with its hash). None when that root cannot be
    read."""
    if registry.get(AI_PACKAGE_TYPE, key) is not None:
        return {}
    found = {
        name: entry.sha256
        for (type_name, name), entry in sorted(registry.elements.items())
        if type_name == AI_PACKAGE_TYPE and model_name_key(name) == key
    }
    if not found:
        return found
    try:
        root = registry.root_dir()
    except OSError:
        return {}
    return {
        name: sha256
        for name, sha256 in found.items()
        if sha256 is None or not os.path.lexists(root / name)
    }
