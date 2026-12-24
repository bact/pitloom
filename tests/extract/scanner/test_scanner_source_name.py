# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How the scanner names the file a reader read under another name (a copy
out of a wheel or a clone):
:func:`pitloom.extract._model_file_read._restore_source_name`.

See also: tests/extract/scanner/test_scanner_wheel_dataset_provenance.py
(the datasets' entries), tests/extract/scanner/test_scanner_reader_logs.py.
"""

from __future__ import annotations

import contextlib
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.legacy_entry import claims_entry
from pitloom.extract._model_file_read import _restore_source_name
from pitloom.extract.scan_candidates import ModelCandidate

pytestmark = pytest.mark.platform  # path names
_TAIL = " | Asserter: originator | Basis: declared"


def _read_claim(label: str) -> cm.ClaimText:
    """A claim string of a value read from the file *label*."""
    source = cm.SourceRef(label=label, kind=cm.KIND_ARTIFACT_CONTENT, location="k")
    claim = cm.Claim(
        field="f", source=source, asserter=cm.ORIGINATOR, basis=cm.DECLARED
    )
    return cm.claim_text(claim)


def _candidate(label: str | None, container: str | None) -> ModelCandidate:
    return ModelCandidate(
        distribution_path="demo/real.pt",
        physical_path="demo/real.pt",
        sniff=lambda: b"",
        materialize=lambda: contextlib.nullcontext(Path("0.pt")),
        source_label=label,
        container=container,
    )


@pytest.mark.parametrize(
    ("label", "container", "claim"),
    [
        (None, None, "Source: real.pt | Kind: artifact-content | Location: k"),
        (
            "demo/real.pt",
            "w-1-py3-none-any.whl",
            "Source: demo/real.pt | Kind: artifact-content | Location: k"
            " | Container: w-1-py3-none-any.whl",
        ),
        (
            "demo/real.pt",
            None,
            "Source: demo/real.pt | Kind: artifact-content | Location: k",
        ),
    ],
    ids=["file", "in-a-wheel", "no-container"],
)
def test_source_name_is_restored_by_exact_prefix_only(
    label: str | None, container: str | None, claim: str
) -> None:
    """An entry of today's form takes the file's own name; a claim, the
    name its source outcome would give (its path in what holds it, that
    as ``Container``); an entry of another source is left as it is."""
    meta = AiModelMetadata(
        provenance={
            "a": "Source: 0.pt",
            "b": "Source: 0.pt | more",
            "c": "Source: 0.pt2",
            "d": "unrelated",
            "e": _read_claim("0.pt"),
            "f": _read_claim("0.pt2"),
        }
    )
    _restore_source_name(meta, Path("0.pt"), _candidate(label, container))
    assert meta.provenance == {
        "a": "Source: real.pt",
        "b": "Source: real.pt | more",
        "c": "Source: 0.pt2",
        "d": "unrelated",
        "e": claim + _TAIL,
        "f": _read_claim("0.pt2"),
    }
    assert isinstance(meta.provenance["e"], cm.ClaimText)


def _keys_claim(label: str, container: str | None = None) -> cm.Claim:
    """A claim read at two keys of the file *label*."""
    source = cm.SourceRef(
        label=label,
        kind=cm.KIND_ARTIFACT_CONTENT,
        location=("a", "b"),
        container=container,
    )
    return cm.Claim(field="f", source=source, asserter=cm.ORIGINATOR, basis=cm.DECLARED)


_WHEEL = "w-1-py3-none-any.whl"


@pytest.mark.parametrize(
    ("label", "container", "expected"),
    [
        (None, None, ("real.pt", None)),
        ("demo/real.pt", _WHEEL, ("demo/real.pt", _WHEEL)),
        ("demo/real.pt", None, ("demo/real.pt", None)),
    ],
    ids=["file", "in-a-wheel", "no-container"],
)
def test_an_entry_that_keeps_its_claims_keeps_them_renamed(
    label: str | None, container: str | None, expected: tuple[str, str | None]
) -> None:
    """A claim read at several keys keeps its list of keys: only its source
    is named so; a claim of another file in the same entry is left."""
    entry = claims_entry(_keys_claim("0.pt"), _keys_claim("0.pt2", "old.whl"))
    meta = AiModelMetadata(provenance={"f": entry})
    _restore_source_name(meta, Path("0.pt"), _candidate(label, container))
    moved = meta.provenance["f"]
    assert isinstance(moved, ClaimEntry)
    assert moved.claims == (_keys_claim(*expected), _keys_claim("0.pt2", "old.whl"))
