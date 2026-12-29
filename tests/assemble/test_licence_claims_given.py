# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims a library caller gives for the licences of a model or a dataset:
each goes to the licence of its value, and one that cannot be read, or is of
none of the licences, stops the run with a coded error.

See also: tests/assemble/test_licence_claims_models.py (the claims of
Pitloom's readers, and a caller's plain words).
"""

from __future__ import annotations

import threading
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.dataset_merge import merge_dataset_references
from pitloom.core.dataset_metadata import (
    DatasetMetadata,
    DatasetReference,
    FurtherLicences,
)
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.provenance import ProvenanceConfig
from pitloom.messages import CodedValueError
from pitloom.messages.datasets import DatasetModel
from tests._assembling import build_model
from tests._claim_entries import words_entry
from tests._root_licence import graph_of_sbom
from tests.provenance_helpers import licence_claims

_AT = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
_KINDS = pytest.mark.parametrize("kind", ["ai_AIPackage", "dataset_DatasetPackage"])
#: A caller's claim string that breaks a rule.
_BROKEN = cm.ClaimText("Source: notes.txt | Basis: guessed")
_CALLER = "tests/assemble/test_licence_claims_given.py"


def _claim(value: str | None, label: str) -> cm.Claim:
    return cm.Claim(
        field=cm.LICENSE_FIELD,
        source=cm.SourceRef(label=label, kind=cm.KIND_MANIFEST),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        value=value,
    )


_TWO = claims_entry(_claim("MIT", "a"), _claim("GPL-3.0-only", "a"))


def _found(
    kind: str, licence: str | None, entry: str, *further: str
) -> list[dict[str, Any]]:
    """The licence claims of a model or a dataset of *licence* and the
    *further* licences, whose caller gave *entry*."""
    more = FurtherLicences(further, "notes.txt") if further else None
    given = {"license": entry}
    if kind == "ai_AIPackage":
        model = AiModelMetadata(
            name="m", license=licence, further_licenses=more, provenance=given
        )
    else:
        data = DatasetMetadata(
            "d", license=licence, further_licenses=more, provenance=given
        )
        model = AiModelMetadata(
            name="m", datasets=[DatasetReference("trainedOn", data)]
        )
    full = ProvenanceConfig(detail="full")
    graph = graph_of_sbom(build_model(model, _AT, provenance=full).to_json())
    (element,) = [e for e in graph if e["type"] == kind]
    return licence_claims(graph, element["spdxId"])


@_KINDS
@pytest.mark.parametrize(
    ("claims", "expected"),
    [
        ([("mit", "a")], [("MIT", "a", []), ("ISC", _CALLER, [])]),
        ([("ISC", "a"), ("MIT", "b")], [("MIT", "b", []), ("ISC", "a", [])]),
        ([(None, "a")], [("MIT", "a", []), ("ISC", "a", [])]),
        ([(None, "a"), ("MIT", "b")], [("MIT", "a", ["b"]), ("ISC", "a", [])]),
    ],
    ids=["one-licence", "one-for-each", "no-value", "no-value-and-one"],
)
def test_a_claim_goes_to_the_licence_of_its_value(
    kind: str,
    claims: list[tuple[str | None, str]],
    expected: list[tuple[str, str, list[str]]],
) -> None:
    """A licence with no claim left is the caller's own word."""
    entry = claims_entry(*(_claim(value, label) for value, label in claims))
    found = _found(kind, "MIT", entry, "ISC", " ")
    assert [
        (c["value"], c["source"], [a["source"] for a in c.get("agrees", [])])
        for c in found
    ] == expected


@_KINDS
def test_a_licence_no_script_gave_has_no_claim(
    kind: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "pitloom.core.invocation.find_caller_file", lambda *_: threading.__file__
    )
    (claim,) = _found(kind, "MIT", claims_entry(_claim("MIT", "a")), "ISC")
    assert claim["value"] == "MIT"


@_KINDS
def test_the_claims_pitloom_writes_are_taken_back(kind: str) -> None:
    """A text of several lines too, which its claim names by its reference."""
    text = "Acme terms\n\nDo as we say."
    claims = _found(kind, "MIT", words_entry("license", "I asked"), text)
    values = [claim["value"] for claim in claims]
    assert values[1].startswith("LicenseRef-loom-text-")
    entry = claims_entry(*(_claim(value, "a") for value in values))
    again = _found(kind, "MIT", entry, text)
    assert [(c["value"], c["source"]) for c in again] == [(v, "a") for v in values]


@_KINDS
@pytest.mark.parametrize(
    ("licence", "entry", "further"),
    [
        ("MIT", _BROKEN, ()),
        ("MIT", _BROKEN, ("ISC",)),
        (None, _BROKEN, ()),
        ("MIT", claims_entry(_claim("GPL-3.0-only", "a")), ()),
        ("MIT", _TWO, ("ISC",)),
    ],
    ids=["broken", "broken-of-several", "broken-of-none", "another", "none-of-several"],
)
def test_a_claim_that_cannot_stand_stops_the_run(
    kind: str, licence: str | None, entry: str, further: tuple[str, ...]
) -> None:
    with pytest.raises(CodedValueError) as raised:
        _found(kind, licence, entry, *further)
    assert raised.value.pitloom_code == "claim-invalid/entry"


@_KINDS
@pytest.mark.parametrize("licence", [None, "  "], ids=["none", "blank"])
def test_a_claim_of_no_licence_is_dropped(kind: str, licence: str | None) -> None:
    """As a package's: at ``full`` too."""
    assert _found(kind, licence, claims_entry(_claim("MIT", "a"))) == []


@_KINDS
def test_a_blank_licence_before_others_drops_no_claim(kind: str) -> None:
    (claim,) = _found(kind, " ", claims_entry(_claim("ISC", "a")), "ISC")
    assert (claim["value"], claim["source"]) == ("ISC", "a")


@pytest.mark.parametrize("family_first", [True, False])
def test_a_broken_claim_stops_the_merge_of_a_dataset(family_first: bool) -> None:
    values = ["BSD License", "BSD-3-Clause"]
    references = [
        DatasetReference(
            "trainedOn", DatasetMetadata("d", license=v, provenance={"license": e})
        )
        for v, e in zip(values, (_BROKEN, "I asked"), strict=True)
    ]
    ordered = references if family_first else references[::-1]
    with pytest.raises(CodedValueError) as raised:
        merge_dataset_references(ordered, model=DatasetModel(name="m"))
    assert raised.value.pitloom_code == "claim-invalid/entry"


def test_a_credential_in_a_models_licence_can_be_refused(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The value of the claim is checked as any value of a statement is."""
    model = AiModelMetadata(name="m", license="https://user:hunter2@x.org/l")
    exporter = build_model(model, _AT)
    assert "hunter2" in exporter.to_json()
    with pytest.raises(CodedValueError) as raised:
        exporter.to_json(credentials=CredentialPolicy(refuse=True))
    assert raised.value.pitloom_code == "credentials-unsafe/refused"
    assert "hunter2" not in capsys.readouterr().err
