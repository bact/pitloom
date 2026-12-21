# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What counts as a base model in the local Hugging Face cache
(:mod:`pitloom.enrich.provenance_kit._kit_cache`): ``config.json`` and
whole weights the kit loads, and the cache the kit is passed is the one
Pitloom looked in.

See also: :mod:`tests.enrich.provenance_kit.test_runner_cache` (the
layout of the cache, and the runs it lets start).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import pytest

from pitloom import logging_config
from pitloom.enrich.provenance_kit._kit_cache import (
    INDEX_CAP,
    is_rooted,
    kit_cache_variables,
    not_cached,
)
from pitloom.enrich.provenance_kit._kit_env import kit_environment
from pitloom.enrich.provenance_kit._kit_folder import INDEX_MAX_BYTES
from pitloom.messages.files import over_cap_of
from tests._fifo import CAN_FIFO, call_beside_fifo

from .conftest import cache_base

pytestmark = pytest.mark.platform  # paths, an environment

_BASE = "distilbert/distilgpt2"
_ST_INDEX = "model.safetensors.index.json"
_RUNS = "not read, so the compare runs"


def _absent(cache: Path) -> bool:
    return not_cached(_BASE, {"HF_HUB_CACHE": str(cache)})


def test_weights_with_no_config_are_not_cached(tmp_path: Path) -> None:
    """The kit loads ``AutoConfig`` first, offline: no compare without it."""
    cache_base(tmp_path, _BASE, config=False)
    assert _absent(tmp_path)


@pytest.mark.parametrize(
    ("index", "absent"),
    [
        ({"weight_map": {"a": "s1", "b": "s2"}}, False),
        ({"weight_map": {"a": "s1", "b": "gone"}}, True),
        ({"weight_map": {"a": "../s1"}}, False),
        ({"weight_map": []}, False),
        (None, False),
    ],
    ids=["whole", "shard-missing", "outside", "no-map", "not-json"],
)
def test_an_index_is_cached_only_with_every_shard_it_lists(
    tmp_path: Path, index: object, absent: bool
) -> None:
    """An index that gives no list of shards (``../s1`` leaves the
    snapshot, though there; no map; not JSON) cannot tell: the compare
    runs and the kit decides, rather than a cached model said absent."""
    snapshot = cache_base(tmp_path, _BASE, "s1")
    (snapshot / "s2").write_bytes(b"w")
    (snapshot.parent / "s1").write_bytes(b"w")
    text = b"{" if index is None else json.dumps(index).encode("ascii")
    (snapshot / _ST_INDEX).write_bytes(text)
    assert _absent(tmp_path) == absent


def test_whole_weights_after_an_incomplete_index_are_cached(tmp_path: Path) -> None:
    """The kit goes on to the next weights when an index fails."""
    snapshot = cache_base(tmp_path, _BASE, "pytorch_model.bin")
    index = {"weight_map": {"a": "gone"}}
    (snapshot / _ST_INDEX).write_bytes(json.dumps(index).encode("ascii"))
    assert not _absent(tmp_path)


@pytest.mark.parametrize("first", [False, True], ids=["alone", "after-whole"])
def test_an_index_over_the_cap_is_said_once_and_cannot_tell(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    first: bool,
) -> None:
    """Over the cap, said once per index through the shared over-cap line,
    and the compare runs; not read at all when weights before it are
    whole."""
    monkeypatch.setattr(logging_config, "_WARNED_ONCE", set())
    snapshot = cache_base(tmp_path, _BASE, "model.safetensors" if first else "x")
    index = snapshot / _ST_INDEX
    index.write_bytes(b" " * INDEX_CAP.limit + b"{}")
    assert INDEX_CAP.limit == INDEX_MAX_BYTES
    with caplog.at_level(logging.WARNING):
        assert not _absent(tmp_path)
        assert not _absent(tmp_path)
    said = [(over_cap_of(r), r.levelno) for r in caplog.records]
    assert said == ([] if first else [((INDEX_CAP, _RUNS), logging.WARNING)])
    if not first:
        assert caplog.records[0].getMessage() == (
            f"FILE={index}: larger than the {INDEX_MAX_BYTES}-byte "
            "provenance-kit-index cap; not read, so the compare runs"
        )
    index.write_bytes(b" " * (INDEX_CAP.limit - 2) + b"{}")  # at the cap: read
    caplog.clear()
    monkeypatch.setattr(logging_config, "_WARNED_ONCE", set())
    with caplog.at_level(logging.WARNING):
        assert not _absent(tmp_path)  # no weight_map: cannot tell
    assert not caplog.records


@pytest.mark.parametrize(
    ("path", "windows", "rooted"),
    [
        ("/hf", False, True),
        ("hf", False, False),
        ("C:\\hf", True, True),
        ("C:/hf", True, True),
        ("\\\\srv\\share\\hf", True, True),
        ("\\hf", True, False),
        ("C:hf", True, False),
        ("hf", True, False),
        ("C:\\hf", False, False),
        ("\\hf", False, False),
        ("/hf", True, False),
    ],
    ids=["posix", "posix-rel", "drive", "drive-slash", "unc", "no-drive",
         "drive-rel", "win-rel", "posix-rule-drive", "posix-rule-backslash",
         "win-rule-slash"],
)  # fmt: skip
def test_a_cache_is_rooted_by_the_rules_of_its_platform_on_any_host(
    path: str, windows: bool, rooted: bool
) -> None:
    """A Windows path rooted with no drive would name a directory on the
    drive of each process's working directory: not one cache."""
    assert is_rooted(path, windows=windows) == rooted


def test_a_cache_rooted_with_no_drive_is_none_on_windows(tmp_path: Path) -> None:
    """A cached base under a path with its drive taken off (on POSIX the
    path itself): rooted with no drive on Windows, so no cache there; on
    POSIX the same path is the cache. ``\\hf`` is none on either."""
    cache_base(tmp_path, _BASE)
    rooted = os.path.splitdrive(str(tmp_path))[1]
    assert not_cached(_BASE, {"HF_HUB_CACHE": rooted}, windows=True)
    assert not_cached(_BASE, {"HF_HUB_CACHE": "\\hf"}, windows=True)
    assert not kit_cache_variables({"HF_HUB_CACHE": rooted}, windows=True)
    if os.name != "nt":
        assert not not_cached(_BASE, {"HF_HUB_CACHE": rooted}, windows=False)
        assert kit_cache_variables({"HF_HUB_CACHE": rooted}, windows=False) == {
            "HF_HUB_CACHE": rooted
        }


def test_a_variable_set_for_pitloom_only_names_one_cache_in_both(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``HF_HOME=$X/hf``, ``X`` set in Pitloom's environment and not
    passed to the kit: the kit is passed the directory Pitloom looked in."""
    for name in ("HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE", "XDG_CACHE_HOME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PITLOOM_TEST_X", str(tmp_path))
    monkeypatch.setenv("HF_HOME", os.path.join("$PITLOOM_TEST_X", "hf"))
    cache = tmp_path / "hf" / "hub"
    cache_base(cache, _BASE)
    env = kit_environment("t", offline=True)
    assert "PITLOOM_TEST_X" not in env
    assert env["HF_HOME"] == str(tmp_path / "hf")
    assert env["HF_HUB_CACHE"] == str(cache)
    assert not not_cached(_BASE) and not not_cached(_BASE, env)


def test_a_cache_not_rooted_is_passed_as_set() -> None:
    assert not kit_cache_variables({"HF_HUB_CACHE": "rel"})
    env = kit_environment("t", offline=True, source={"HF_HUB_CACHE": "rel"})
    assert env["HF_HUB_CACHE"] == "rel"


@pytest.mark.skipif(not CAN_FIFO, reason="no FIFO on this platform")
def test_a_fifo_for_refs_main_cannot_tell_and_is_not_waited_on(tmp_path: Path) -> None:
    """A special file in the ref's place is not opened (it would wait for a
    writer, before any time limit): the compare runs, as for an unreadable
    ref."""
    ref = cache_base(tmp_path, _BASE) / ".." / ".." / "refs" / "main"
    ref = ref.resolve()
    ref.unlink()
    waited, found = call_beside_fifo(ref, lambda: _absent(tmp_path))
    assert not waited and found == [False]
