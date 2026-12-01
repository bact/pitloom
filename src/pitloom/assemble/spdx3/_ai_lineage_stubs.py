# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The identity of a lineage stub package: the key a base model is named
by (:func:`reference_key`), the one reference a stub is built from when
several name one base model (:func:`stub_survivors`) and where a stub
points (:func:`base_locator`).

See also: :mod:`pitloom.assemble.spdx3._ai_lineage` (the stubs and edges).
"""

from __future__ import annotations

from collections.abc import Iterable

from pitloom.core.base_model import (
    BaseModelReference,
    base_model_key,
    same_base_model,
)
from pitloom.core.dataset_names import is_hub_repo_id

__all__ = ["LineageKey", "base_locator", "reference_key", "stub_survivors"]

#: What names one model package for lineage: the base-model key of its id
#: and the version stated (``None``: none).
LineageKey = tuple[str, "str | None"]


def reference_key(reference: BaseModelReference) -> LineageKey:
    """The key of the base model *reference* names."""
    return base_model_key(reference.model_id), reference.version


#: The fields of a reference a stub is built from, in the order its
#: richness is compared (:func:`_richness`).
_STUB_FIELDS = ("version", "repo_url", "url", "organization", "name")


def _richness(reference: BaseModelReference) -> tuple[object, ...]:
    """How much *reference* states for a stub: a version first, then the
    count of its fields set, then their text (a stable, order-independent
    tie-break)."""
    stated = [getattr(reference, name) for name in _STUB_FIELDS]
    return (
        reference.version is not None,
        sum(value is not None for value in stated),
        reference.model_id,
        tuple(value or "" for value in stated),
    )


def stub_survivors(
    references: Iterable[BaseModelReference], held: frozenset[LineageKey]
) -> dict[LineageKey, BaseModelReference]:
    """Each base model key of *references* -> the reference its one stub is
    built from, by the rule :func:`~pitloom.core.base_model.same_base_model`
    names one base model with: a reference that states no version shares
    the stub of the one version stated beside it (two versions stay two
    stubs, and a reference with none between them keeps its own). The
    survivor is the richest reference (:func:`_richness`), whatever their
    order. A key of the document's own models (*held*) is not a stub's."""
    groups: dict[str, list[BaseModelReference]] = {}
    for reference in references:
        if reference_key(reference) not in held:
            key = base_model_key(reference.model_id)
            groups.setdefault(key, []).append(reference)
    found: dict[LineageKey, BaseModelReference] = {}
    for group in groups.values():
        for reference in group:
            agreeing = [r for r in group if same_base_model(reference, r)]
            if len({r.version for r in agreeing} - {None}) > 1:
                agreeing = [r for r in agreeing if r.version is None]
            found[reference_key(reference)] = max(agreeing, key=_richness)
    return found


def _is_link(text: str | None) -> bool:
    return text is not None and text.lower().startswith(("http://", "https://"))


def base_locator(
    reference: BaseModelReference, hub_page: bool
) -> tuple[str, str] | None:
    """Where a stub base package points: an identifier that is a link, the
    Hub page of a Hub id (of a one-part name only when *hub_page*: a Model
    Provenance Kit name, ``gpt2``, is a name of its database, no Hub id),
    the stated repository, else the stated page."""
    model_id = reference.model_id.strip()
    if _is_link(model_id):
        return model_id, "Base model repository"
    if is_hub_repo_id(model_id) and (hub_page or "/" in model_id):
        return f"https://huggingface.co/{model_id}", "Base model repository"
    if _is_link(reference.repo_url):
        return str(reference.repo_url), "Base model repository"
    if _is_link(reference.url):
        return str(reference.url), "Base model page"
    return None
