# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How the scanner names the file a reader read under another name (a copy
out of a wheel or a clone): :func:`pitloom.extract.scanner._restore_source_name`.

See also: tests/extract/scanner/test_scanner_wheel_dataset_provenance.py
(the datasets' entries), tests/extract/scanner/test_scanner_reader_logs.py.
"""

from __future__ import annotations

import contextlib
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.scanner import ModelCandidate, _restore_source_name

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
