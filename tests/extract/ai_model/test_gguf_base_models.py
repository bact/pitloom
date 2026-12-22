# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""GGUF base models: llama.cpp's numbered ``general.base_model.<id>.*``
entries, bounded by their count, each named by its ``repo_url``, else its
``name``, else its ``url``, one claim per base model at the key read.

See also: :mod:`tests.core.test_base_models` (each once, the entry) and
:mod:`tests.extract.ai_model.gguf_builders` (the builders).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
import struct
import time
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.claim.entry import entry_claims
from pitloom.extract.ai_model import _gguf_base_models
from pitloom.extract.ai_model._gguf_base_models import read_gguf_base_models
from pitloom.extract.ai_model.gguf import read_gguf
from pitloom.messages.files import Cap
from tests.extract.ai_model.entry_text import stated
from tests.extract.ai_model.gguf_builders import UINT32, gguf_file, kv
from tests.extract.ai_model.gguf_builders import text_kv as _text

pytestmark = pytest.mark.platform  # model files written and read

_COUNT = "general.base_model.count"
_HUB = "https://huggingface.co/org/base"


def _entry(index: int, **fields: str) -> dict[str, str]:
    return {f"general.base_model.{index}.{k}": v for k, v in fields.items()}


def _read(fields: dict[str, Any]) -> tuple[list[str] | None, list[object]]:
    """The base models of *fields* and where each claim was read."""
    provenance: dict[str, str] = {}
    read = read_gguf_base_models(fields, "m.gguf", "m.gguf", provenance)
    found = None if read is None else read[0]
    entry = provenance.get("base_model")
    if entry is None:
        return found, []
    assert isinstance(entry, cm.ClaimText)
    claims = entry_claims(entry) or ()
    for claim in claims:
        assert not cm.claim_problems(claim)
    return found, [c.source.location for c in claims if c.source is not None]


@pytest.mark.parametrize(
    ("fields", "found", "at"),
    [
        ({}, None, []),
        (_entry(0, name="x"), None, []),
        ({_COUNT: 0}, [], [_COUNT]),
        ({_COUNT: 0, **_entry(0, name="x")}, [], [_COUNT]),
        ({_COUNT: True, **_entry(0, name="x")}, None, []),
        ({_COUNT: -1, **_entry(0, name="x")}, None, []),
        ({_COUNT: "1", **_entry(0, name="x")}, None, []),
        ({_COUNT: 1, **_entry(0, organization="Org")}, None, []),
        ({_COUNT: 1, **_entry(1, name="beyond the count")}, None, []),
        (
            {_COUNT: 1, **_entry(0, name="Base", repo_url=_HUB, url="https://p")},
            [_HUB],
            ["general.base_model.0.repo_url"],
        ),
        (
            {_COUNT: 1, **_entry(0, name=" Plain ", url="https://p")},
            ["Plain"],
            [("general.base_model.0.name", "general.base_model.0.url")],
        ),
        (
            {_COUNT: 1, **_entry(0, name=" ", url="https://p")},
            ["https://p"],
            ["general.base_model.0.url"],
        ),
        (
            {
                _COUNT: 3,
                **_entry(0, repo_url=_HUB),
                **_entry(1, organization="names none"),
                **_entry(2, name="Other"),
            },
            [_HUB, "Other"],
            ["general.base_model.0.repo_url", "general.base_model.2.name"],
        ),
        (
            {_COUNT: 2, **_entry(0, name="org/base"), **_entry(1, name="org/base")},
            ["org/base"],
            ["general.base_model.0.name"],
        ),
        # Another spelling of one model keeps its claim: assembly folds it.
        (
            {_COUNT: 2, **_entry(0, name="org/base"), **_entry(1, name="Org/Base")},
            ["org/base", "Org/Base"],
            ["general.base_model.0.name", "general.base_model.1.name"],
        ),
        # Two releases or two makers of one name are two base models; the
        # version and the organization are no part of the name.
        (
            {
                _COUNT: 4,
                **_entry(0, name="Mistral", version="v0.1"),
                **_entry(1, name="Mistral", version=" v0.2 ", organization=" "),
                **_entry(2, name="Mistral", version="v0.1"),
                **_entry(3, name="Llama", organization="Other Org", url="u"),
            },
            ["Mistral", "Mistral", "Llama"],
            [
                ("general.base_model.0.name", "general.base_model.0.version"),
                ("general.base_model.1.name", "general.base_model.1.version"),
                (
                    "general.base_model.3.name",
                    "general.base_model.3.organization",
                    "general.base_model.3.url",
                ),
            ],
        ),
        (
            {_COUNT: 1, **_entry(0, repo_url=_HUB, version="v1", organization="O")},
            [_HUB],
            [
                (
                    "general.base_model.0.repo_url",
                    "general.base_model.0.version",
                    "general.base_model.0.organization",
                )
            ],
        ),
        (
            {_COUNT: 1, **_entry(0, name="M", version="v1", organization="O")},
            ["M"],
            [
                (
                    "general.base_model.0.name",
                    "general.base_model.0.version",
                    "general.base_model.0.organization",
                )
            ],
        ),
    ],
    ids=[
        "no-count",
        "entries-no-count",
        "count-0",
        "count-0-with-entry",
        "count-bool",
        "count-negative",
        "count-text",
        "names-none",
        "past-the-count",
        "repo-url-first",
        "name-before-url",
        "url-last",
        "several",
        "repeated",
        "other-case",
        "version-and-organization",
        "repo-url-is-one-release",
        "both-details",
    ],
)
def test_the_entries_below_the_count(
    fields: dict[str, Any], found: list[str] | None, at: list[object]
) -> None:
    assert _read(fields) == (found, at)


def test_a_hostile_count_reads_no_more_than_the_keys() -> None:
    """The count is bounded by the keys the file has, never trusted: a
    billion entries asked of two keys read two (the time bound only a
    hang guard)."""
    asked: set[str] = set()

    class Counted(dict[str, Any]):
        """GGUF fields that note each entry asked of them."""

        def get(self, key: str, default: Any = None) -> Any:
            if key.startswith("general.base_model."):
                asked.add(key.split(".")[2])  # the entry's index
            return super().get(key, default)

    start = time.monotonic()
    fields = Counted({_COUNT: 10**9, **_entry(0, name="x")})
    assert _read(fields) == (["x"], ["general.base_model.0.name"])
    assert asked == {"0", "1"}  # the count capped at the two keys
    assert time.monotonic() - start < 60


@pytest.mark.parametrize(
    "count", ["2", 2.0, True, -1], ids=["text", "float", "bool", "negative"]
)
def test_a_count_that_is_no_count_reads_none_and_is_said(
    count: object, caplog: pytest.LogCaptureFixture
) -> None:
    fields = {_COUNT: count, **_entry(0, name="org/a"), **_entry(1, name="org/b")}
    assert _read(fields) == (None, [])
    (record,) = [r for r in caplog.records if r.levelno >= logging.INFO]
    assert getattr(record, "pitloom_code", None) == "model-field-unreadable"
    assert record.getMessage() == (
        f"GGUF key {_COUNT} is not a count of 0 or more"
        " | Field(s) affected (skipped): base_model"
    )


@pytest.mark.parametrize(
    "fields",
    [{}, _entry(0, name="org/a"), {_COUNT: 0}, {_COUNT: 1, **_entry(0, name="o/a")}],
    ids=["nothing", "entries-no-count", "count-0", "count-1"],
)
def test_a_count_absent_or_whole_is_not_said(
    fields: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    _read(fields)
    assert not [r for r in caplog.records if r.levelno >= logging.INFO]


def test_more_than_the_cap_are_cut_and_said_once(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(
        _gguf_base_models, "GGUF_BASE_MODELS_CAP", Cap(2, "entry", "GGUF-base-models")
    )
    fields = {
        _COUNT: 3,
        **{k: v for i in range(3) for k, v in _entry(i, name=f"m{i}").items()},
    }
    provenance: dict[str, str] = {}
    read = read_gguf_base_models(fields, "dir/m.gguf", "m.gguf", provenance)
    assert read is not None and read[0] == ["m0", "m1"]
    assert provenance["base_model"].splitlines()[1].endswith("Change: cut")
    (record,) = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert "dir/m.gguf" in record.getMessage()
    assert "2-entry GGUF-base-models cap; the first 2 kept" in record.getMessage()


def _file(tmp_path: Path, *pairs: bytes) -> AiModelMetadata:
    pytest.importorskip("gguf")
    path = tmp_path / "m.gguf"
    path.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    return read_gguf(path)


def test_the_reader_states_the_base_models_of_a_file(tmp_path: Path) -> None:
    meta = _file(
        tmp_path,
        kv(_COUNT.encode(), UINT32, struct.pack("<I", 2)),
        _text("general.base_model.0.repo_url", _HUB),
        _text("general.base_model.1.name", "Second"),
    )
    assert meta.base_models == [_HUB, "Second"]
    assert meta.base_model_details == {
        0: BaseDetail(display=False, repo=True),
        1: BaseDetail(display=True),
    }
    assert meta.provenance["base_model"].splitlines() == [
        stated("m.gguf", "general.base_model.0.repo_url"),
        stated("m.gguf", "general.base_model.1.name"),
    ]
    # Every key stays a property.
    assert meta.properties["general.base_model.1.name"] == "Second"


def test_a_file_with_no_count_states_none(tmp_path: Path) -> None:
    meta = _file(tmp_path, _text("general.base_model.0.name", "x"))
    assert meta.base_models is None and "base_model" not in meta.provenance


@pytest.mark.parametrize(
    ("entry", "detail"),
    [
        (
            _entry(0, name="M", version=" v1 ", organization="O", url="https://p"),
            BaseDetail(True, "v1", "O", "https://p"),
        ),
        (_entry(0, name="M", url=" "), BaseDetail(True)),
        (
            _entry(0, repo_url=_HUB, name="N", organization="O", url="https://p"),
            BaseDetail(False, None, "O", repo=True),
        ),
        (
            _entry(0, repo_url="https://huggingface.co//data/m", name="Local"),
            BaseDetail(True, repo=True, repo_url="https://huggingface.co//data/m"),
        ),
        (
            _entry(0, repo_url="https://huggingface.co//data/m"),
            BaseDetail(False, repo=True),
        ),
        (_entry(0, url="https://p", version="2"), BaseDetail(False, "2")),
        # A version written as a number reads as its text.
        (
            {**_entry(0, name="M"), "general.base_model.0.version": 2},
            BaseDetail(True, "2"),
        ),
    ],
    ids=[
        "display-name",
        "blank-url",
        "repo-url",
        "repo-url-of-a-path",
        "repo-url-of-a-path-alone",
        "url",
        "numeric-version",
    ],
)
def test_each_entry_states_its_detail_beside_its_text(
    entry: dict[str, object], detail: BaseDetail
) -> None:
    """A ``name`` is a display name, its ``url`` its locator; a
    ``repo_url`` or ``url`` names the model itself, a ``url`` beside it no
    locator of it. A ``repo_url`` that cannot be a locator (``gguf-py``'s
    of a card's local path) yields to the ``name`` beside it."""
    read = read_gguf_base_models({_COUNT: 1, **entry}, "m.gguf", "m.gguf", {})
    assert read is not None and read[1] == {0: detail}
