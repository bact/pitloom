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
``XDG_CACHE_HOME``, else of ``~/.cache``; ``~`` and variables expanded in
this process, one under ``HF_HOME`` twice (``HF_HOME``, then the whole
path), as ``huggingface_hub`` does, and once more by the kit's own
``huggingface_hub`` from the value it is passed: a directory whose name
itself holds ``$`` or ``~`` may name another in the kit. The kit is
passed the cache so worked out
(:func:`kit_cache_variables`), so a variable set for Pitloom only names
the same directory in both. A relative one names a directory under the
kit's own empty working directory, where nothing is cached; so does, for
Pitloom, a Windows path rooted with no drive (``\\hf``), whose drive
would be another in each process (``huggingface_hub`` takes it as given).

A model is cached when ``models--<owner>--<name>/refs/main`` names a
commit whose snapshot holds ``config.json`` (the kit loads ``AutoConfig``
first) and one of the weights the kit loads of a Hub model
(:data:`WEIGHT_NAMES`) whole: the file, or an index every shard of which
is there. Only those few names and the shards an index lists are looked
at, never the whole cache. A ``refs/main`` that is there and cannot be
read, or is no commit, cannot tell; nor can an index that gives no list
of shards (unreadable, malformed, or over :data:`INDEX_CAP`, said once,
``over-cap``) when no weights before it are there whole: the compare
runs, offline, and fails there or not as the kit finds it.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller).
"""

from __future__ import annotations

import logging
import ntpath
import os
import posixpath
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Final

from pitloom.core.path_confine import open_regular_file
from pitloom.messages.files import Cap, warn_over_cap

from ._kit_folder import INDEX_MAX_BYTES, INDEX_SUFFIX, OverCap, Unread, index_shards

__all__ = [
    "INDEX_CAP",
    "WEIGHT_NAMES",
    "hub_cache_dir",
    "is_rooted",
    "kit_cache_variables",
    "not_cached",
]

#: The weight files the kit loads of a Hub model (kit 1.2.0,
#: ``services/model_loader.py``): one file, or the index of shards.
WEIGHT_NAMES: Final = (
    "model.safetensors",
    "model.safetensors.index.json",
    "pytorch_model.bin",
    "pytorch_model.bin.index.json",
)
#: The file a snapshot holds the kit loads first (``AutoConfig``).
_CONFIG_NAME: Final = "config.json"
#: Whether paths are Windows paths.
_WINDOWS: Final = os.name == "nt"
#: A commit as ``huggingface_hub`` writes one in ``refs/main``.
_COMMIT: Final = re.compile(r"[0-9a-f]{40}")
#: The most of ``refs/main`` read: a commit and a line end, with room.
_REF_MAX_BYTES: Final = 256
#: :data:`._kit_folder.INDEX_MAX_BYTES` as an ``over-cap`` line names it,
#: for an index of a cached base model.
INDEX_CAP: Final = Cap(INDEX_MAX_BYTES, "byte", "provenance-kit-index")

log = logging.getLogger(__name__)


def _home(given: Mapping[str, str]) -> str:
    """``HF_HOME`` of *given*, else its default, expanded."""
    home = given.get("HF_HOME")
    if home is None:
        xdg = given.get("XDG_CACHE_HOME", os.path.join("~", ".cache"))
        home = os.path.join(xdg, "huggingface")
    return os.path.expandvars(os.path.expanduser(home))


def hub_cache_dir(source: Mapping[str, str] | None = None) -> str:
    """The Hugging Face Hub cache directory the variables of *source*
    (default: this process's environment) name, as ``huggingface_hub``
    works it out; ``~`` and variables expanded from this process's
    environment."""
    given = os.environ if source is None else source
    cache = given.get(
        "HF_HUB_CACHE",
        given.get("HUGGINGFACE_HUB_CACHE", os.path.join(_home(given), "hub")),
    )
    return os.path.expandvars(os.path.expanduser(cache))


def is_rooted(path: str, *, windows: bool = _WINDOWS) -> bool:
    """Whether *path* names one directory whatever the working directory:
    absolute, and on Windows (*windows*) with a drive or share, not
    rooted with no drive (``\\hf``) nor drive-relative (``C:hf``). Decided
    by :mod:`posixpath` or :mod:`ntpath` rules by *windows*, whatever the
    host and its Python version."""
    if not windows:
        return posixpath.isabs(path)
    drive, rest = ntpath.splitdrive(path)
    return bool(drive) and rest[:1] in ("\\", "/")


def kit_cache_variables(
    source: Mapping[str, str] | None = None, *, windows: bool = _WINDOWS
) -> dict[str, str]:
    """The cache variables a kit run is passed: ``HF_HUB_CACHE`` as
    :func:`hub_cache_dir` works it out of *source* (default: this
    process's environment) and ``HF_HOME`` expanded, when set, so the kit
    reads the cache Pitloom looked at; none of the cache when it is not
    rooted (:func:`is_rooted`, of *windows*)."""
    given = os.environ if source is None else source
    found = {"HF_HOME": _home(given)} if "HF_HOME" in given else {}
    cache = hub_cache_dir(given)
    if is_rooted(cache, windows=windows):
        found["HF_HUB_CACHE"] = cache
    return found


def _ref_commit(ref: Path) -> str | None:
    """The commit *ref* names; ``""`` when it is not there; ``None`` when
    it cannot be told (unreadable, not a regular file, or no commit)."""
    try:
        with open_regular_file(ref) as handle:
            data = handle.read(_REF_MAX_BYTES)
    except (FileNotFoundError, NotADirectoryError):
        return ""
    except OSError:
        return None
    text = data.decode("ascii", "replace").strip()
    return text if _COMMIT.fullmatch(text) else None


def _whole(snapshot: Path, name: str) -> bool | None:
    """Whether the weights *name* (one of :data:`WEIGHT_NAMES`) of
    *snapshot* are there whole: the file, or an index and each shard it
    lists (:func:`._kit_folder.index_shards`, which reads a ``\\`` in a
    shard's name as ``/`` as the folder rule does; a Hub index has
    none). ``None`` when it cannot be told: an index that gives no list
    of shards (over :data:`INDEX_CAP` too, said once, ``over-cap``)."""
    path = snapshot / name
    if not os.path.isfile(path):
        return False
    if not name.endswith(INDEX_SUFFIX):
        return True
    shards = index_shards(str(path))
    if isinstance(shards, OverCap):
        warn_over_cap(
            log, INDEX_CAP, str(path), "not read, so the compare runs", once=True
        )
    if isinstance(shards, Unread):
        return None
    return all(os.path.isfile(snapshot / shard) for shard in sorted(shards))


def not_cached(
    hub_id: str, source: Mapping[str, str] | None = None, *, windows: bool = _WINDOWS
) -> bool:
    """Whether the Hub model *hub_id* (an id the strict grammar accepts:
    :func:`pitloom.core.hub_repo_id.is_hub_repo_id`) is known to be absent
    from the cache of *source* (:func:`hub_cache_dir`): no snapshot of
    ``main`` holding ``config.json`` and whole weights the kit loads, or a
    cache that is not rooted (:func:`is_rooted`, of *windows*). ``False``
    when it is there, or when that cannot be told (an unreadable
    ``refs/main``, or an index that gives no list of shards before any
    weights there whole, :func:`_whole`): then the compare runs and the
    kit decides."""
    cache = hub_cache_dir(source)
    if not is_rooted(cache, windows=windows):
        return True
    repo = Path(cache) / ("models--" + hub_id.replace("/", "--"))
    commit = _ref_commit(repo / "refs" / "main")
    if commit is None:
        return False
    if not commit:
        return True
    snapshot = repo / "snapshots" / commit
    if not os.path.isfile(snapshot / _CONFIG_NAME):
        return True
    for name in WEIGHT_NAMES:  # one there whole, or untold: the compare runs
        whole = _whole(snapshot, name)
        if whole is None or whole:
            return False
    return True
