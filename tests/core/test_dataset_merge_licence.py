# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.dataset_merge`: a dataset for which one source
names a family of licences and another its member.

See also: tests/core/test_dataset_merge.py (every other field).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
import threading
from itertools import permutations
from typing import Any

import pytest

from pitloom.core.claim import KIND_CALLER
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.dataset_merge import MergedDataset, merge_dataset_references
from pitloom.core.dataset_metadata import (
    DatasetMetadata,
    DatasetReference,
    FurtherLicences,
)
from pitloom.logging_config import CODE_ATTR
from pitloom.messages.datasets import DatasetModel
from tests._claim_entries import file_entry, words_entry

_MODEL = DatasetModel(file="m.gguf")
_FAMILY = ("family", "member")


def _merge(references: list[DatasetReference]) -> list[MergedDataset]:
    """*references* merged as one model's, the model named ``m.gguf``."""
    return merge_dataset_references(references, model=_MODEL)


def _ref(role: str, name: str = "o/d", **fields: Any) -> DatasetReference:
    return DatasetReference(role, DatasetMetadata(name=name, **fields))


def _one(references: list[DatasetReference]) -> MergedDataset:
    """The one dataset *references* merge into."""
    merged = _merge(references)
    assert len(merged) == 1
    return merged[0]


@pytest.mark.parametrize(
    ("first", "second", "kept"),
    [
        ("noAssertion", "no", "no"),  # not a claim: a later statement replaces it
        ("no", "noAssertion", "no"),  # and never replaces a statement
        ("noAssertion", None, "noAssertion"),
    ],
)
def test_no_assertion_is_not_a_claim(
    first: str, second: str | None, kept: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    merged = _one(
        [
            _ref("trainedOn", has_sensitive_personal_information=first),
            _ref("testedOn", has_sensitive_personal_information=second),
        ]
    )
    assert merged.metadata.has_sensitive_personal_information == kept
    assert not caplog.records


def test_a_filled_field_does_not_keep_the_provenance_of_what_it_replaced() -> None:
    merged = _one(
        [
            _ref(
                "trainedOn",
                has_sensitive_personal_information="noAssertion",
                provenance={"has_sensitive_personal_information": "Source: A"},
            ),
            _ref("testedOn", has_sensitive_personal_information="yes"),
        ]
    )
    assert merged.metadata.has_sensitive_personal_information == "yes"
    assert merged.metadata.provenance == {}


def test_a_conflict_warns_once_however_many_references_repeat_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)
    _merge([_ref("trainedOn", version=v) for v in ("1", "2", "2", "3")])
    assert len(caplog.records) == 1


def test_a_name_cannot_forge_a_log_line(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING)
    name = "o/d\nINFO: forged"
    _merge([_ref("trainedOn", name, version="1"), _ref("testedOn", name, version="2")])
    assert "\n" not in caplog.records[0].getMessage()


@pytest.mark.parametrize(
    ("first", "second", "warns"),
    [
        (
            "https://huggingface.co/datasets/O/D",
            "https://huggingface.co/datasets/o/d",
            False,
        ),
        ("https://huggingface.co/datasets/o/d", "https://hf.co/datasets/o/d", False),
        ("https://HF.co/datasets/o/d", "http://www.huggingface.co/datasets/o/d", False),
        ("https://huggingface.co/datasets/o/d", "https://hf.co/datasets/o/e", True),
        *(
            (
                "https://huggingface.co/datasets/o/d",
                f"https://{host}/datasets/o/d",
                True,
            )
            for host in ("hugg\u0131ngface.co", "HUGG\u0130NGFACE.CO")
        ),
        ("https://a.example/d", "https://b.example/d", True),
    ],
    ids=[
        *("hub-id-case", "hf-co", "www-case", "hf-co-other-id"),
        *("dotless-i-host", "dotted-capital-i-host", "other-url"),
    ],
)
def test_download_url_conflict(
    first: str, second: str, warns: bool, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    _merge(
        [_ref("trainedOn", download_url=first), _ref("testedOn", download_url=second)]
    )
    assert bool(caplog.records) is warns


@pytest.mark.parametrize(
    ("first", "second", "warns"),
    [
        ("MIT", "mit", False),  # an SPDX id is case-insensitive
        ("cc-by-4.0", "CC-BY-4.0", False),
        ("GPL-2.0+", "GPL-2.0-or-later", False),  # the project rule's equivalence
        ("mit OR apache-2.0", "Apache-2.0 OR MIT", False),
        ("MIT", "Apache-2.0", True),
        ("https://x.example/l", "https://x.example/L", True),  # text as written
    ],
    ids=["id-case", "cc-case", "plus", "expression-order", "other-id", "url-text"],
)
def test_a_licence_is_compared_as_an_expression(
    first: str, second: str, warns: bool, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    merged = _one([_ref("trainedOn", license=first), _ref("testedOn", license=second)])
    assert merged.metadata.license == first
    assert bool(caplog.records) is warns


@pytest.mark.parametrize(
    ("first", "second", "kept"),
    [
        ("BSD License", "BSD-3-Clause", 1),
        ("BSD-3-Clause", "BSD License", 0),
    ],
    ids=["family-first", "member-first"],
)
def test_a_family_gives_way_to_its_licence(
    first: str, second: str, kept: int, caplog: pytest.LogCaptureFixture
) -> None:
    """The licence of the family stands, by its own source, with what goes
    with it; one ``INFO:``, no conflict."""
    caplog.set_level(logging.INFO)
    entries = [file_entry("a"), file_entry("b")]
    refs = [
        _ref(role, license=value, provenance={"license": entry})
        for role, value, entry in zip(
            ("trainedOn", "testedOn"), (first, second), entries, strict=True
        )
    ]
    metadata = _one([*refs, refs[0]]).metadata
    assert metadata.license == "BSD-3-Clause"
    entry = metadata.provenance["license"]
    assert isinstance(entry, ClaimEntry)
    assert [(c.source and c.source.label, c.value) for c in entry.claims] == [
        ("ab"[kept], None),
        ("ab"[1 - kept], "BSD License"),
    ]
    assert [getattr(r, CODE_ATTR) for r in caplog.records] == [
        "license-ambiguous/family"
    ]


@pytest.mark.parametrize(
    ("first", "second"),
    [("BSD License", "BSD-3-Clause"), ("BSD-3-Clause", "BSD License")],
)
@pytest.mark.parametrize("listing", [0, 1])
def test_a_family_among_several_licences_is_not_settled(
    first: str, second: str, listing: int, caplog: pytest.LogCaptureFixture
) -> None:
    """No licence a source lists is lost, and none is said to be narrowed."""
    caplog.set_level(logging.INFO)
    refs = [_ref("trainedOn", license=first), _ref("testedOn", license=second)]
    further = FurtherLicences(("MIT",), "the card")
    refs[listing].metadata.further_licenses = further
    metadata = _one(refs).metadata
    assert metadata.license == first
    assert metadata.further_licenses == (None if listing else further)
    assert [getattr(r, CODE_ATTR) for r in caplog.records] == ["dataset-conflict"]


def test_two_spellings_of_a_family_leave_the_member(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)
    values = ("BSD License", "License :: OSI Approved :: BSD License", "BSD-3-Clause")
    for order in permutations(values):
        metadata = _one([_ref("trainedOn", license=v) for v in order]).metadata
        assert metadata.license == "BSD-3-Clause"
    assert not caplog.records


@pytest.mark.parametrize("dropped", [True, False])
def test_dropped_further_licences_are_said(
    dropped: bool, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    one = _ref("trainedOn", license="BSD License")
    several = _ref(
        "testedOn",
        license="License :: OSI Approved :: BSD License",
        further_licenses=FurtherLicences(("MIT",), "dataset card"),
    )
    _one([one, several] if dropped else [several, one])
    assert len(caplog.records) == int(dropped)


def test_a_licence_said_to_conflict_is_kept(caplog: pytest.LogCaptureFixture) -> None:
    """After "kept the first", a third reference changes nothing."""
    caplog.set_level(logging.INFO)
    values = ("BSD License", "MIT", "BSD-3-Clause")
    metadata = _one([_ref("trainedOn", license=v) for v in values]).metadata
    assert metadata.license == "BSD License"
    assert [getattr(r, CODE_ATTR) for r in caplog.records] == ["dataset-conflict"]


@pytest.mark.parametrize(
    ("model", "shown"),
    [(_MODEL, "FILE=m.gguf"), (DatasetModel(name="o/m"), "MODEL='o/m'")],
    ids=["file", "name"],
)
def test_the_family_line_names_the_model(
    model: DatasetModel, shown: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Said once for each model that references the dataset."""
    caplog.set_level(logging.INFO)
    refs = [_ref("trainedOn", license=v) for v in ("BSD License", "BSD-3-Clause")]
    for one in (DatasetModel(name="another"), model, model):
        merge_dataset_references(refs, model=one)
    assert len(caplog.records) == 2
    assert shown in caplog.records[1].getMessage()


def test_a_licence_outside_the_family_still_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)
    refs = [_ref("trainedOn", license=v) for v in ("BSD License", "MIT")]
    assert _one(refs).metadata.license == "BSD License"
    assert len(caplog.records) == 1


@pytest.mark.parametrize("family_first", [True, False])
@pytest.mark.parametrize("absent", [None, "", " "])
@pytest.mark.parametrize("silent", ["family", "member", "both"])
def test_a_licence_with_no_entry_is_the_callers_beside_the_other(
    silent: str, absent: str | None, family_first: bool
) -> None:
    """Neither the family's name nor its member's claim is lost."""
    refs = [
        _ref(
            "trainedOn",
            license=value,
            provenance={"license": words_entry("license", name)},
        )
        for name, value in zip(_FAMILY, ("BSD License", "BSD-3-Clause"), strict=True)
    ]
    for index, name in enumerate(_FAMILY):
        if silent in (name, "both"):
            given = {} if absent is None else {"license": absent}
            refs[index].metadata.provenance = given
    entry = _one(refs if family_first else refs[::-1]).metadata.provenance["license"]
    assert isinstance(entry, ClaimEntry)
    notes = [None if silent in (n, "both") else n for n in _FAMILY]
    assert [(c.note, c.value) for c in entry.claims] == [
        (notes[1], None),
        (notes[0], "BSD License"),
    ]
    assert {c.source.kind for c in entry.claims if c.source} == {KIND_CALLER}


@pytest.mark.parametrize("family_first", [True, False])
@pytest.mark.parametrize(
    ("family", "member", "left"),
    [
        ({"license": " "}, {}, {}),
        ({"license": " "}, {"license": "Source: a"}, {"license": "Source: a"}),
        ({"license": "Source: f"}, {}, {}),
    ],
    ids=["none", "of-the-member", "of-the-family"],
)
def test_no_claim_is_made_up_in_a_merge(
    family: dict[str, str],
    member: dict[str, str],
    left: dict[str, str],
    family_first: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Where no script can be told: the entry of the member stays as it was,
    and one of the family alone is not taken for the member's."""
    monkeypatch.setattr(
        "pitloom.core.invocation.find_caller_file", lambda *_: threading.__file__
    )
    refs = [
        _ref("trainedOn", license="BSD License", provenance=dict(family)),
        _ref("trainedOn", license="BSD-3-Clause", provenance=dict(member)),
    ]
    metadata = _one(refs if family_first else refs[::-1]).metadata
    assert metadata.license == "BSD-3-Clause"
    assert metadata.provenance == left
