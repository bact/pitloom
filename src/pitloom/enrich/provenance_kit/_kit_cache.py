# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a base model a ``compare`` of the Model Provenance Kit is run
with is in the local Hugging Face cache: a compare runs from the cache only
(the kit is run with the Hub offline), so one whose base model is not
there is not started.

The cache is the one the kit's ``huggingface_hub`` reads, worked out as
``huggingface_hub.constants`` does from the variables the kit is passed
(:mod:`._kit_env`): ``HF_HUB_CACHE``, else ``HUGGINGFACE_HUB_CACHE``, else
``hub`` under ``HF_HOME``, else under ``huggingface`` of
``XDG_CACHE_HOME``, else of ``~/.cache``; ``~`` and variables expanded.
A relative one names a directory under the kit's own empty working
directory, where nothing is cached.

A model is cached when ``models--<owner>--<name>/refs/main`` names a
commit whose snapshot holds one of the weight files the kit loads of a
Hub model (:data:`WEIGHT_NAMES`). Only those few names are looked at,
never the whole cache. A file that is there and cannot be read, or a ref
that is no commit, cannot tell: the compare runs, offline, and fails
there or not as the kit finds it.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller).
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Final

__all__ = ["WEIGHT_NAMES", "hub_cache_dir", "not_cached"]

#: The weight files the kit loads of a Hub model (kit 1.2.0,
#: ``services/model_loader.py``): one file, or the index of shards.
WEIGHT_NAMES: Final = (
    "model.safetensors",
    "model.safetensors.index.json",
    "pytorch_model.bin",
    "pytorch_model.bin.index.json",
)
#: A commit as ``huggingface_hub`` writes one in ``refs/main``.
_COMMIT: Final = re.compile(r"[0-9a-f]{40}")
#: The most of ``refs/main`` read: a commit and a line end, with room.
_REF_MAX_BYTES: Final = 256


def hub_cache_dir(source: Mapping[str, str] | None = None) -> str:
    """The Hugging Face Hub cache directory the variables of *source*
    (default: this process's environment) name, as ``huggingface_hub``
    works it out."""
    given = os.environ if source is None else source
    home = given.get("HF_HOME")
    if home is None:
        xdg = given.get("XDG_CACHE_HOME", os.path.join("~", ".cache"))
        home = os.path.join(xdg, "huggingface")
    home = os.path.expandvars(os.path.expanduser(home))
    cache = given.get(
        "HF_HUB_CACHE",
        given.get("HUGGINGFACE_HUB_CACHE", os.path.join(home, "hub")),
    )
    return os.path.expandvars(os.path.expanduser(cache))


def _ref_commit(ref: Path) -> str | None:
    """The commit *ref* names; ``""`` when it is not there; ``None`` when
    it cannot be told (unreadable, or no commit)."""
    try:
        with ref.open("rb") as handle:
            data = handle.read(_REF_MAX_BYTES)
    except (FileNotFoundError, NotADirectoryError):
        return ""
    except OSError:
        return None
    text = data.decode("ascii", "replace").strip()
    return text if _COMMIT.fullmatch(text) else None


def not_cached(hub_id: str, source: Mapping[str, str] | None = None) -> bool:
    """Whether the Hub model *hub_id* (an id the strict grammar accepts:
    :func:`pitloom.core.hub_repo_id.is_hub_repo_id`) is known to be absent
    from the cache of *source* (:func:`hub_cache_dir`): no snapshot of
    ``main`` holding a weight file the kit loads. ``False`` when it is
    there, or when that cannot be told."""
    cache = hub_cache_dir(source)
    if not os.path.isabs(cache):
        return True
    repo = Path(cache) / ("models--" + hub_id.replace("/", "--"))
    commit = _ref_commit(repo / "refs" / "main")
    if commit is None:
        return False
    if not commit:
        return True
    snapshot = repo / "snapshots" / commit
    return not any(os.path.isfile(snapshot / name) for name in WEIGHT_NAMES)
