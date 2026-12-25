# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.dataset_merge`."""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from itertools import permutations
from typing import Any

import pytest

from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.dataset_merge import MergedDataset, merge_dataset_references
from pitloom.core.dataset_metadata import (
    DatasetMetadata,
    DatasetReference,
    FurtherLicences,
)
from pitloom.logging_config import CODE_ATTR
from pitloom.messages.datasets import DatasetModel

_MODEL = DatasetModel(file="m.gguf")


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
        provenance={"version": "other", "creator": "croissant"},
    )
    merged = _one([first, second])
    meta = merged.metadata
    assert (meta.version, meta.creator, meta.keywords) == ("1", "C", ["k"])
    assert meta.byte_size == 0  # a stated zero is a value, not a gap
    assert meta.provenance == {"version": "card", "creator": "croissant"}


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
    entries = ["Source: a", "Source: b"]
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
    assert [(c.note, c.value) for c in entry.claims] == [
        (entries[kept], None),
        (entries[1 - kept], "BSD License"),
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


def test_a_family_with_no_entry_gives_way_too(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No entry is made up; a licence outside the family still warns."""
    caplog.set_level(logging.WARNING)
    refs = [_ref("trainedOn", license=v) for v in ("BSD License", "BSD-3-Clause")]
    metadata = _one(refs).metadata
    assert (metadata.license, metadata.provenance) == ("BSD-3-Clause", {})
    entry = {"license": "Source: a.json | Field: license"}
    refs[1] = _ref("trainedOn", license="BSD-3-Clause", provenance=entry)
    assert _one(refs).metadata.provenance == entry
    assert not caplog.records
    assert _one([refs[0], _ref("testedOn", license="MIT")]).metadata.license == (
        "BSD License"
    )
    assert len(caplog.records) == 1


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
