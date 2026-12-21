# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fake kit of these tests runs on Windows too
(:func:`tests._fake_kit.install_fake_launch`), in a system temporary
directory of the test's own (``kit_dir``).

Every base model a compare names is taken to be in the local Hugging Face
cache, unless a test asks for the real check (``hub_cache``: a cache of
its own, empty until :func:`cache_base` fills it).

See also: :mod:`tests._fake_kit`.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from pitloom.enrich.provenance_kit import _kit_cache, _runner
from tests._fake_kit import install_fake_launch

#: A commit as ``refs/main`` names one.
COMMIT = "0123456789abcdef0123456789abcdef01234567"
#: The end of the name of an index of shards.
INDEX_SUFFIX = ".index.json"


@pytest.fixture(autouse=True)
def _fake_kit_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    install_fake_launch(monkeypatch)


@pytest.fixture(autouse=True)
def _every_base_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_runner, "not_cached", lambda _hub_id: False)


@pytest.fixture(name="hub_cache")
def _hub_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The real cache check, on a Hugging Face cache of the test's own."""
    monkeypatch.setattr(_runner, "not_cached", _kit_cache.not_cached)
    for name in ("HF_HOME", "HUGGINGFACE_HUB_CACHE", "XDG_CACHE_HOME"):
        monkeypatch.delenv(name, raising=False)
    cache = tmp_path / "hf-cache"
    monkeypatch.setenv("HF_HUB_CACHE", str(cache))
    return cache


def cache_base(
    cache: Path,
    hub_id: str,
    weights: str = "model.safetensors",
    ref: str = COMMIT,
    *,
    config: bool = True,
) -> Path:
    """Put *hub_id* in *cache* as ``huggingface_hub`` lays it out: its
    ``refs/main`` naming *ref*, and in the snapshot of :data:`COMMIT`
    ``config.json`` (when *config*) and *weights*: an index listing one
    shard, there too, for an index name; the snapshot."""
    repo = cache / ("models--" + hub_id.replace("/", "--"))
    (repo / "refs").mkdir(parents=True)
    (repo / "refs" / "main").write_bytes(ref.encode("ascii"))
    snapshot = repo / "snapshots" / COMMIT
    snapshot.mkdir(parents=True)
    if config:
        (snapshot / "config.json").write_bytes(b"{}")
    if weights.endswith(INDEX_SUFFIX):
        shard = "shard-1-" + weights[: -len(INDEX_SUFFIX)]
        index = {"weight_map": {"w": shard}}
        (snapshot / weights).write_bytes(json.dumps(index).encode("ascii"))
        (snapshot / shard).write_bytes(b"w")
    else:
        (snapshot / weights).write_bytes(b"w")
    return snapshot


@pytest.fixture(name="kit_dir")
def _kit_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The fake kit's directory; the system temporary directory a test's
    own (``sys-tmp`` of its directory), so no run directory is left
    unseen (:func:`left_behind`)."""
    sys_tmp = tmp_path / "sys-tmp"
    sys_tmp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(sys_tmp))
    return tmp_path / "kit"


def left_behind(tmp_path: Path) -> list[str]:
    """What is left in the test's system temporary directory."""
    return sorted(p.name for p in (tmp_path / "sys-tmp").iterdir())
