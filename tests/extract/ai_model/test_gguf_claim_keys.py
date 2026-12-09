# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One GGUF value read from several keys (``originators``, ``datasets``)
is one claim whose location is the keys in the order read: a JSON list
in the record, the keys joined by ``", "`` on the comment line, as for
project metadata.

See also: tests/extract/ai_model/test_gguf_datasets.py (the datasets),
tests/extract/scanner/test_scanner_source_name.py (a file in a wheel).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3._provenance_comment import build_provenance_comment
from pitloom.assemble.spdx3._provenance_encoders import PitloomV2Encoder
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.entry import ClaimEntry
from pitloom.extract.ai_model._content_claims import model_claim, reader_entry
from pitloom.extract.ai_model.gguf import read_gguf
from tests.extract.ai_model.gguf_builders import (
    STRING,
    UINT32,
    array,
    gguf_file,
    kv,
    string,
)

pytestmark = pytest.mark.platform  # model files written and read

_D0 = "general.dataset.0."


def _text(key: str, value: str) -> bytes:
    return kv(key.encode(), STRING, string(value))


def _number(key: str, value: int) -> bytes:
    return kv(key.encode(), UINT32, struct.pack("<I", value))


def _listed(*names: str) -> bytes:
    payload = b"".join(string(name) for name in names)
    return array(STRING, len(names), payload, key=b"general.datasets")


def _read(tmp_path: Path, *pairs: bytes) -> AiModelMetadata:
    pytest.importorskip("gguf")
    path = tmp_path / "m.gguf"
    path.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    return read_gguf(path)


def _record(provenance: dict[str, str], field: str) -> dict[str, Any]:
    statement = json.loads(PitloomV2Encoder().encode({field: provenance[field]}))
    record: dict[str, Any] = statement["field"][field]
    return record


@pytest.mark.parametrize(
    ("pairs", "location"),
    [
        ((_text("general.author", "Ann"),), "general.author"),
        (
            (_text("general.organization", "Org"), _text("general.author", "Ann")),
            ["general.author", "general.organization"],
        ),
    ],
    ids=["one-key", "two-keys-in-reading-order"],
)
def test_the_originators_claim_is_read_at_the_keys_present(
    tmp_path: Path, pairs: tuple[bytes, ...], location: str | list[str]
) -> None:
    """One key a string; two a list, author first whatever the file's
    order (the order read)."""
    provenance = _read(tmp_path, *pairs).provenance
    entry = provenance["originator"]
    assert isinstance(entry, ClaimEntry) == isinstance(location, list)
    assert _record(provenance, "originator")["location"] == location
    joined = location if isinstance(location, str) else ", ".join(location)
    line = str(build_provenance_comment({"originator": entry}))
    assert line.startswith("Metadata provenance/2: ")
    assert f"| Location: {joined} |" in line


def test_every_numbered_entry_is_read_in_order(tmp_path: Path) -> None:
    provenance = _read(
        tmp_path,
        _number("general.dataset.count", 2),
        _text("general.dataset.0.name", "a"),
        _text("general.dataset.1.name", "b"),
    ).provenance
    location = [f"{_D0}name", "general.dataset.1.name"]
    assert _record(provenance, "dataset")["location"] == location


_BOTH = [f"{_D0}name", f"{_D0}version", "general.datasets"]


@pytest.mark.parametrize(
    "listed",
    [("a/b",), ("A/B",), ("A/B", "c")],
    ids=["same", "case", "case-and-more"],
)
def test_both_spellings_give_each_dataset_once_numbered_first(
    tmp_path: Path, listed: tuple[str, ...]
) -> None:
    """The array repeats the entry (in any case): one dataset; another
    name of the array is another dataset; the array's key is read once."""
    meta = _read(
        tmp_path,
        _listed(*listed),
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "a/b"),
        _text("general.dataset.0.version", "2"),
    )
    assert [ref.metadata.name for ref in meta.datasets] == ["a/b", *listed[1:]]
    assert meta.datasets[0].metadata.version == "2"  # the numbered entry's
    assert _record(meta.provenance, "dataset")["location"] == _BOTH


def test_the_order_of_the_file_does_not_move_the_keys(tmp_path: Path) -> None:
    entries = (
        _number("general.dataset.count", 1),
        _text("general.dataset.0.version", "2"),
        _text("general.dataset.0.name", "d"),
    )
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    one = _read(tmp_path / "a", *entries).provenance["dataset"]
    other = _read(tmp_path / "b", *reversed(entries)).provenance["dataset"]
    assert one == other


def test_a_key_holding_the_join_text_stays_one_item_of_the_record() -> None:
    """The comment joins the keys by ``", "`` (the ruled form, read as one
    text); the record keeps each key whole."""
    claim = model_claim("originator", "m.gguf", ("a, b", "c"))
    entry = reader_entry(claim)
    assert isinstance(entry, ClaimEntry) and entry.claims == (claim,)
    assert _record({"originator": entry}, "originator")["location"] == ["a, b", "c"]
    assert "| Location: a, b, c |" in entry
    one = reader_entry(model_claim("originator", "m.gguf", "a, b"))
    assert not isinstance(one, ClaimEntry) and isinstance(one, cm.ClaimText)
