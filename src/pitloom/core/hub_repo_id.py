# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hugging Face Hub repository id: its shape, and when two spellings name
one repository.

The Hub compares ids without regard to letter case (it answers
``OpenAI-Community/GPT2`` with ``openai-community/gpt2``). Whatever compares
two ids, or keys something by one, does it through :func:`hub_repo_key`: a
model, a base-model stub, a dataset
(:func:`~pitloom.core.dataset_names.dataset_key`), an ID registry key. The
name shown stays as it was spelt, or as the Hub spells it.

:func:`hub_repo_key` folds a one-part id (``GPT2``) as well as
``owner/name``; an ID registry's model key
(:func:`~pitloom.id_registry.keys.model_name_key`) folds only the
``owner/name`` of a model
(:func:`~pitloom.core.hub_areas.is_hub_model_id`), since a one-part name is
as often a file's stem or a plain name, which two models may share in
different cases. Neither knows where a name came from: a name of that shape
is folded even when it is a path (``weights/Foo.bin``).

No Pitloom imports.
"""

from __future__ import annotations

import re

__all__ = ["hub_repo_key", "is_hub_repo_id"]

#: A Hub repository id: an optional owner and a name, each 1-96 of
#: ``[A-Za-z0-9_.-]`` starting and ending with a letter, digit or ``_``, as
#: ``huggingface_hub`` validates them (a legacy
#: dataset or model such as ``c4`` or ``gpt2`` has no owner).
_PART = r"[A-Za-z0-9_](?:[A-Za-z0-9_.-]{0,94}[A-Za-z0-9_])?"
_HUB_REPO_ID_RE = re.compile(rf"(?:{_PART}/)?{_PART}")


def is_hub_repo_id(name: str) -> bool:
    """Whether *name* is a Hub repository id (a dataset's or a model's), as
    ``huggingface_hub.utils.validate_repo_id`` accepts one; a model card's
    ``datasets:`` also holds plain names, which are not looked up (nor
    warned of)."""
    return (
        _HUB_REPO_ID_RE.fullmatch(name) is not None
        and "--" not in name
        and ".." not in name
        and not name.endswith(".git")
    )


def hub_repo_key(name: str) -> str:
    """What names one Hub repository: *name* in lower case when it is a
    repository id (:func:`is_hub_repo_id`; an id is ASCII, so the fold is
    the same everywhere), else *name* as given. A key to compare and to
    look up by, never a name to show."""
    return name.lower() if is_hub_repo_id(name) else name
