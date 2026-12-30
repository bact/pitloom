# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.dataset_merge`.

See also: tests/core/test_dataset_merge_licence.py (a family of licences beside
its member).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from typing import Any

import pytest

from pitloom.core.claim import SourceOutcome, SourceRef
from pitloom.core.dataset_merge import (
    MergedDataset,
    merge_dataset_into,
    merge_dataset_references,
)
from pitloom.core.dataset_metadata import (
    DatasetMetadata,
    DatasetReference,
    FurtherLicences,
)
from pitloom.messages.datasets import DatasetModel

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
    ("names", "datasets"),
    [
        (["o/d", "O/D"], 1),  # Hub ids are case-insensitive
        (["Squad", "squad"], 1),  # so is a legacy id without an owner
        (["a  b", "a b"], 1),  # whitespace runs collapse
        (["My Data", "my data"], 2),  # a plain name is compared as written
    ],
    ids=["hub-case", "legacy-case", "whitespace", "plain-case"],
)
def test_spellings_of_one_dataset_merge(names: list[str], datasets: int) -> None:
    merged = _merge([_ref("trainedOn", names[0]), _ref("testedOn", names[1])])
    assert len(merged) == datasets
    assert merged[0].metadata.name == names[0]
    if datasets == 1:
        assert merged[0].relationship_types == ["trainedOn", "testedOn"]
        assert merged[0].names == names


def test_roles_are_distinct_and_in_order() -> None:
    merged = _merge([_ref("testedOn"), _ref("trainedOn"), _ref("testedOn")])
    assert [m.relationship_types for m in merged] == [["testedOn", "trainedOn"]]


def test_order_of_first_appearance_is_kept() -> None:
    merged = _merge([_ref("trainedOn", n) for n in ("b", "a", "b")])
    assert [m.metadata.name for m in merged] == ["b", "a"]


def test_gaps_are_filled_with_provenance_and_nothing_is_overwritten() -> None:
    first = _ref("trainedOn", version="1", provenance={"version": "card"})
    second = _ref(
        "testedOn",
        version="2",
        creator="C",
        keywords=["k"],
        byte_size=0,
        provenance={"version": "other", "originated_by": "croissant"},
    )
    merged = _one([first, second])
    meta = merged.metadata
    assert (meta.version, meta.creator, meta.keywords) == ("1", "C", ["k"])
    assert meta.byte_size == 0  # a stated zero is a value, not a gap
    assert meta.provenance == {"version": "card", "originated_by": "croissant"}


def test_licence_is_copied_with_its_further_licences() -> None:
    further = FurtherLicences(("MIT",), "dataset card")
    merged = _one(
        [
            _ref("trainedOn"),
            _ref("testedOn", license="GPL-3.0", further_licenses=further),
        ]
    )
    assert merged.metadata.license == "GPL-3.0"
    assert merged.metadata.further_licenses == further


def test_a_set_licence_keeps_its_own_further_licences() -> None:
    merged = _one(
        [
            _ref("trainedOn", license="MIT"),
            _ref(
                "testedOn",
                license="GPL-3.0",
                further_licenses=FurtherLicences(("MIT",), "dataset card"),
            ),
        ]
    )
    assert (merged.metadata.license, merged.metadata.further_licenses) == ("MIT", None)


def test_conflict_warns_once_per_field_and_keeps_the_first(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)
    merged = _one([_ref("trainedOn", version="1"), _ref("testedOn", version="2")])
    assert merged.metadata.version == "1"
    assert [r.getMessage() for r in caplog.records] == [
        "FILE=m.gguf DATASET='o/d' FIELD=version: references differ; kept the first"
    ]
    assert [getattr(r, "pitloom_code", None) for r in caplog.records] == [
        "dataset-conflict"
    ]


def test_a_conflict_names_the_kept_spelling_not_the_later_one(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Two spellings of one dataset: the first is kept, so the line names it."""
    caplog.set_level(logging.WARNING)
    merged = _one(
        [
            _ref("trainedOn", "Org/Data", version="1"),
            _ref("testedOn", "org/data", version="2"),
        ]
    )
    assert merged.metadata.name == "Org/Data"
    conflicts = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "dataset-conflict"
    ]
    assert len(conflicts) == 1
    assert "'Org/Data'" in conflicts[0]
    assert "'org/data'" not in conflicts[0]


def test_equal_values_do_not_warn(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING)
    _merge([_ref("trainedOn", version="1"), _ref("testedOn", version="1")])
    assert not caplog.records


def test_inputs_are_not_changed() -> None:
    first, second = _ref("trainedOn"), _ref("testedOn", creator="C", keywords=["k"])
    _merge([first, second])
    assert first.metadata.creator is None and not first.metadata.keywords
    merged = _merge([first, second])[0]
    merged.metadata.keywords.append("x")
    assert second.metadata.keywords == ["k"]


def test_free_text_is_compared_as_written(caplog: pytest.LogCaptureFixture) -> None:
    """Guard: only the licence is read as an expression."""
    caplog.set_level(logging.WARNING)
    _merge([_ref("trainedOn", creator="mit"), _ref("testedOn", creator="MIT")])
    assert [getattr(r, "pitloom_code", None) for r in caplog.records] == [
        "dataset-conflict"
    ]


@pytest.mark.parametrize("placeholder", ["NOASSERTION", "unknown", " N/A ", ""])
def test_any_placeholder_spelling_is_unset(placeholder: str) -> None:
    merged = _one(
        [_ref("trainedOn", license=placeholder), _ref("testedOn", license="MIT")]
    )
    assert merged.metadata.license == "MIT"


def test_an_empty_list_is_a_gap_as_the_metadata_cannot_tell_it_from_absent() -> None:
    merged = _one(
        [_ref("trainedOn", known_bias=[]), _ref("testedOn", known_bias=["b"])]
    )
    assert merged.metadata.known_bias == ["b"]


def _said_ref(
    role: str, said: frozenset[str], name: str = "o/d", **fields: Any
) -> DatasetReference:
    return DatasetReference(role, DatasetMetadata(name=name, **fields), said)


@pytest.mark.parametrize(
    ("references", "warned"),
    [
        # said on the first reference: not said again
        (
            [
                _said_ref("trainedOn", frozenset({"version"}), version="1"),
                _ref("testedOn", version="2"),
            ],
            [],
        ),
        # said on a later reference, in another spelling: not said either
        (
            [
                _ref("trainedOn", version="1"),
                _said_ref("testedOn", frozenset({"version"}), "O/D", version="2"),
            ],
            [],
        ),
        # another field said: this one is still said
        (
            [
                _said_ref("trainedOn", frozenset({"license"}), version="1"),
                _ref("testedOn", version="2"),
            ],
            ["version"],
        ),
        # said for another dataset: this one is still said
        (
            [
                _said_ref("trainedOn", frozenset({"version"}), "o/e"),
                _ref("trainedOn", version="1"),
                _ref("testedOn", version="2"),
            ],
            ["version"],
        ),
    ],
    ids=["first", "later-spelling", "other-field", "other-dataset"],
)
def test_a_field_a_route_already_said_is_not_said_again(
    caplog: pytest.LogCaptureFixture,
    references: list[DatasetReference],
    warned: list[str],
) -> None:
    caplog.set_level(logging.WARNING)
    said = [ref.said_conflicts for ref in references]
    _merge(references)
    assert [
        r.getMessage().split("FIELD=")[1].split(":")[0]
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "dataset-conflict"
    ] == warned
    assert [ref.said_conflicts for ref in references] == said  # not changed


@pytest.mark.parametrize("first", [{}, {"dataset_types": ["text"]}], ids=str)
def test_the_types_are_filled_with_their_provenance(first: dict[str, Any]) -> None:
    """Its key is ``dataset_type``, not the name of the list."""
    second = _ref(
        "testedOn", dataset_types=["image"], provenance={"dataset_type": "Source: b"}
    )
    metadata = _one([_ref("trainedOn", **first), second]).metadata
    assert metadata.dataset_types == first.get("dataset_types", ["image"])
    assert metadata.provenance == ({} if first else {"dataset_type": "Source: b"})


def test_the_outcomes_of_the_sources_of_both_references_are_kept() -> None:
    """What happened at a source is no value of a field: joined, each once, and
    no conflict."""
    first, both, second = (
        SourceOutcome(source=SourceRef(label=name, kind="card"), outcome="failed")
        for name in "abc"
    )
    target = DatasetMetadata("d", source_outcome=[first, both])
    warned: set[str] = set()
    merge_dataset_into(
        target,
        DatasetMetadata("d", source_outcome=[both, second]),
        warned,
        DatasetModel(name="m"),
    )
    assert target.source_outcome == [first, both, second]
    assert not warned
