# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which weights a run of the Model Provenance Kit loaded of a model
folder, as the kit itself recorded it: read after the run, from the
run's own ``--cache-dir`` (a private directory Pitloom made for that run
alone), so a finding is recorded of a file only when the kit loaded that
file.

Kit 1.2.0 keeps, per model it extracts, a JSON file in that directory
(``services/cache.py``, ``CacheService``; the payload
``models/results.py``, ``CachedEntry``) whose ``model_id`` is the path it
was given (stripped) and whose ``ws_loader`` records how the weights were
read: ``strategy`` (``full`` or ``streaming``) and ``source``, the loader
that read them (``services/model_loader.py``, ``load_state_dict``). Its
report does not carry it. The file is the kit's private format, so it is
read only from a kit of a supported version, within a cap, every value
checked for its type, and whatever is unexpected cannot tell:

- no such file (the kit writes none on Windows when the folder and the
  cache are on different drives, or when its write fails), or one that
  cannot be read or is of another shape: cannot tell; only the entry
  named for the folder (:func:`entry_name`) is read, not the base
  model's; one over
  :data:`CACHE_ENTRY_MAX_BYTES` is said too (``over-cap``), so the user
  learns that a Pitloom cap left it unread;
- ``streaming``: the kit streams the weights from a map of the folder's
  files that it does not record: cannot tell;
- a ``source`` other than the one the folder's first name gives
  (:func:`~._kit_folder.expected_load`): the kit fell back to other
  weights, named by the source when it is a known one.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller) and
:mod:`pitloom.enrich.provenance_kit._kit_folder` (the file a run is of).
"""

from __future__ import annotations

import logging
import os
from typing import Final

from pitloom.enrich.provenance_kit._kit_folder import OverCap, Unread, json_within
from pitloom.messages.files import Cap, warn_over_cap

__all__ = [
    "CACHE_ENTRY_CAP",
    "CACHE_ENTRY_MAX_BYTES",
    "NO_RECORD",
    "OTHER",
    "STREAMED",
    "UNKNOWN",
    "UNSUPPORTED",
    "unattributed",
]

#: The most bytes of one cache entry read: its weight signals and the
#: model's vocabulary, some MiB for the largest vocabularies.
CACHE_ENTRY_MAX_BYTES: Final = 64 * 1024 * 1024
#: :data:`CACHE_ENTRY_MAX_BYTES` as an ``over-cap`` line names it.
CACHE_ENTRY_CAP: Final = Cap(
    CACHE_ENTRY_MAX_BYTES, "byte", "provenance-kit-record", "RUN"
)
#: What each loader ``source`` of kit 1.2.0 loaded, as a line names it.
_LOADED: Final = {
    "safetensors": "model.safetensors",
    "safetensors_sharded": "the shards of model.safetensors.index.json",
    "pytorch_bin_raw": "the PyTorch weights (pytorch_model.bin or its index)",
    "automodel_causal": "the weights transformers' AutoModel chose",
    "automodel_auto": "the weights transformers' AutoModel chose",
}
_STREAMING: Final = "streaming"
_FULL: Final = "full"

#: Why a run cannot be tied to the file it is of, in fixed words.
UNSUPPORTED: Final = (
    "its version is not one Pitloom was tested with, so its record of the "
    "weights it loaded is not read"
)
NO_RECORD: Final = "it left no readable record of the weights it loaded"
STREAMED: Final = "it streamed the weights, from files it does not record"
OTHER: Final = "it loaded {loaded}, not the first of them it tries"
UNKNOWN: Final = "it records a loader Pitloom does not know"


log = logging.getLogger(__name__)


def entry_name(folder: str) -> str:
    """The file name kit 1.2.0 keeps the entry of the model path *folder*
    under (``services/cache.py``): the path stripped, ``/`` and ``\\``
    each read as ``__``, plus ``.json``."""
    return folder.strip().replace("/", "__").replace("\\", "__") + ".json"


def _sources(cache: str, folder: str, shown: str) -> list[object]:
    """The ``ws_loader`` of the entry of *cache* the kit keeps for *folder*
    (:func:`entry_name`; no other entry is read) when its ``model_id`` is
    *folder*; none when there is no such entry. An entry over
    :data:`CACHE_ENTRY_CAP` is said (``over-cap``), of the run *shown*."""
    data = json_within(os.path.join(cache, entry_name(folder)), CACHE_ENTRY_CAP.limit)
    if isinstance(data, OverCap):
        warn_over_cap(log, CACHE_ENTRY_CAP, shown, "not read")
    if isinstance(data, Unread) or not isinstance(data, dict):
        return []
    model_id = data.get("model_id")
    if isinstance(model_id, str) and model_id.strip() == folder:
        return [data.get("ws_loader")]
    return []


def _loader(cache: str, folder: str, shown: str) -> tuple[str, str] | None:
    """The ``strategy`` and ``source`` of the one ``ws_loader`` of *folder*
    (of the run *shown*) in *cache*; ``None`` when there is not exactly
    one, or not of that shape."""
    found = _sources(cache, folder, shown)
    if len(found) != 1 or not isinstance(found[0], dict):
        return None
    strategy, source = found[0].get("strategy"), found[0].get("source")
    if not isinstance(strategy, str) or not isinstance(source, str):
        return None
    return strategy, source


def unattributed(
    cache: str, folder: str, expected: str, shown: str, *, supported: bool
) -> str | None:
    """Why the run whose cache directory is *cache*, of *folder*, cannot be
    tied to the file it is of (*shown*: the run, as a line names it), whose loader
    ``source`` is *expected*; in fixed words. ``None`` when the kit (of a
    *supported* version) records that it loaded those weights, in full."""
    if not supported:
        return UNSUPPORTED
    loader = _loader(cache, folder, shown)
    if loader is None:
        return NO_RECORD
    strategy, source = loader
    if strategy != _FULL:
        return STREAMED if strategy == _STREAMING else UNKNOWN
    if source == expected:
        return None
    loaded = _LOADED.get(source)
    return UNKNOWN if loaded is None else OTHER.format(loaded=loaded)
