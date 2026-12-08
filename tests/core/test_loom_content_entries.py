# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The exact provenance strings a loom dataset package records of its hash
and size (:func:`pitloom._loom_dataset_keys.digest_evidence`,
:func:`pitloom._loom_caller.pointer_provenance`), for a file name as a
reader gets it: each shape, each reason, each kind of hostile text.

See also: tests/core/test_loom_dataset_size.py (the evidence levels),
tests/core/test_legacy_entry.py (the claims these strings are built from).
"""

from __future__ import annotations

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom._loom_caller import pointer_provenance
from pitloom._loom_dataset_keys import DigestEvidence, digest_evidence, record_size
from pitloom.core.dataset_hash import DatasetDigest
from pitloom.core.evidence import Fact
from pitloom.core.internal_error import InternalError
from pitloom.core.lfs_pointer import LfsPointer

pytestmark = pytest.mark.platform  # separators and bidi text in names

_HEX = "ab" * 32
_BIG = 2**53  # past the largest integer canonical JSON writes

#: A label as a reader gets it, and as an entry writes it.
_LABELS = [
    ("m.bin", "m.bin"),
    ("a|b", "a/b"),
    ("a\nb", "a\nb"),
    ("a\\b", "a\\b"),
    ("a" + chr(0x202E) + "b", "a\\u202eb"),
]
_LABEL_IDS = ["plain", "pipe", "newline", "backslash", "bidi"]
_NM = "Evidence: not_measured | Reason: "


@pytest.mark.parametrize(("label", "written"), _LABELS, ids=_LABEL_IDS)
def test_a_pointers_hash_entry(label: str, written: str) -> None:
    """A hash copied from a pointer: the label and ``Method: lfs_pointer``,
    from the helper and from the evidence of a dataset file."""
    expected = f"Source: {written} | Method: lfs_pointer"
    assert pointer_provenance(label) == expected
    found = DatasetDigest(
        "file", _HEX, 1, lfs_pointers=((label, LfsPointer("c" * 64, 9)),)
    )
    evidence = digest_evidence(found, label)
    assert evidence.hash_provenance == expected
    assert evidence.size_provenance is None


@pytest.mark.parametrize(("label", "written"), _LABELS, ids=_LABEL_IDS)
@pytest.mark.parametrize(
    ("found", "hash_tail", "size_tail"),
    [
        (
            DatasetDigest("file", size=5, omitted="over-cap"),
            _NM + "over-cap",
            "Evidence: measured_stat",
        ),
        (
            DatasetDigest("file", omitted="file-unreadable"),
            _NM + "file-unreadable",
            _NM + "file-unreadable",
        ),
        (DatasetDigest("file", omitted="over-cap"), _NM + "over-cap", _NM + "over-cap"),
        (
            DatasetDigest("file", size=_BIG, omitted="file-unreadable"),
            _NM + "file-unreadable",
            _NM + "over-cap",
        ),
        (DatasetDigest("file", _HEX, 1, size=_BIG), None, _NM + "over-cap"),
        (DatasetDigest("file", _HEX, 1, size=3), None, None),
        (DatasetDigest("dir", omitted="dir-unlistable"), _NM + "dir-unlistable", None),
        (
            DatasetDigest("dir", omitted="file-unreadable"),
            _NM + "file-unreadable",
            None,
        ),
        (DatasetDigest(None, omitted="file-unreadable"), _NM + "file-unreadable", None),
    ],
    ids=[
        "stat",
        "no-size",
        "no-size-over-cap",
        "stat-too-big",
        "read-too-big",
        "read",
        "dir-unlistable",
        "dir-member",
        "gone",
    ],
)
def test_an_unread_files_entries(
    label: str,
    written: str,
    found: DatasetDigest,
    hash_tail: str | None,
    size_tail: str | None,
) -> None:
    """Every ``not_measured`` or ``measured_stat`` entry of a hash and a
    size; a hash or a size read writes none."""
    evidence = digest_evidence(found, label)
    want_hash = None if hash_tail is None else f"Source: {written} | {hash_tail}"
    want_size = None if size_tail is None else f"Source: {written} | {size_tail}"
    assert evidence.hash_provenance == want_hash
    assert evidence.size_provenance == want_size


def test_nothing_recorded_gives_no_entry() -> None:
    assert digest_evidence(DatasetDigest(None), "x") == DigestEvidence()
    assert DigestEvidence().hash_provenance is None
    assert DigestEvidence().size_provenance is None


_READ = Fact.measured_read(_HEX)
_DECLARED = Fact.declared(_HEX, "p.bin")
_STAT = Fact.measured_stat(5, "d.csv")


@pytest.mark.parametrize(
    "changes",
    [
        {"hash": _DECLARED},
        {"hash": Fact.not_measured("d.csv", "over-cap")},
        {"size": _STAT},
        {"hash": _READ, "hash_provenance": "Source: x"},
        {"size": Fact.measured_read(5), "size_provenance": "Source: x"},
        {"hash_provenance": "Source: x"},
        {"hash": _DECLARED, "hash_provenance": "Source: p.bin", "size": _STAT},
    ],
    ids=[
        "declared-no-entry",
        "unread-no-entry",
        "stat-no-entry",
        "read-hash-entry",
        "read-size-entry",
        "entry-no-hash",
        "size-missing",
    ],
)
def test_evidence_built_by_hand_must_carry_its_entries(
    changes: dict[str, object],
) -> None:
    """An entry is given exactly for a fact that writes one, so no hand-built
    evidence falls back to the fact's own form in ``record_fact``."""
    with pytest.raises(InternalError, match="entries disagree"):
        DigestEvidence(**changes)  # type: ignore[arg-type]


@pytest.mark.parametrize(("label", "written"), _LABELS, ids=_LABEL_IDS)
@pytest.mark.parametrize(
    ("found", "size", "tail"),
    [
        (
            DatasetDigest("file", size=5, omitted="over-cap"),
            5,
            "Evidence: measured_stat",
        ),
        (DatasetDigest("file", omitted="over-cap"), None, _NM + "over-cap"),
        (DatasetDigest("file", _HEX, 1, size=3), 3, None),
        (DatasetDigest("file", _HEX, 1, size=_BIG), None, _NM + "over-cap"),
    ],
    ids=["stat", "not-measured", "read", "read-too-big"],
)
def test_record_size_writes_the_entry_of_the_size(
    label: str, written: str, found: DatasetDigest, size: int | None, tail: str | None
) -> None:
    """The size and its entry as recorded on a package (a size read writes
    no entry)."""
    package = spdx3.dataset_DatasetPackage()
    provenance: dict[str, str] = {}
    record_size(package, provenance, digest_evidence(found, label))
    assert package.dataset_datasetSize == size
    want = {} if tail is None else {"byte_size": f"Source: {written} | {tail}"}
    assert provenance == want
