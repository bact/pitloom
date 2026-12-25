# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The exact provenance strings a loom dataset package records of its hash
and size (:func:`pitloom._loom_dataset_keys.digest_evidence`,
:func:`pitloom._loom_caller.hash_provenance`), for a file name as a
reader gets it: each shape, each reason, each kind of hostile text.

See also: tests/core/test_loom_dataset_size.py (the evidence levels),
tests/core/test_legacy_entry.py (the claims these strings are built from).
"""

from __future__ import annotations

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom._loom_caller import hash_provenance
from pitloom._loom_dataset_keys import DigestEvidence, digest_evidence, record_size
from pitloom.core.claim import reason_class
from pitloom.core.dataset_hash import DatasetDigest
from pitloom.core.evidence import DECLARED, MEASURED_READ, Fact
from pitloom.core.file_hash import HexDigests
from pitloom.core.internal_error import InternalError
from pitloom.core.lfs_pointer import LfsPointer

pytestmark = pytest.mark.platform  # separators and bidi text in names

_HEX = "ab" * 32
_BIG = 2**53  # past the largest integer canonical JSON writes

#: A label as a reader gets it, and as an entry writes it.
_LABELS = [
    ("m.bin", "m.bin"),
    ("a|b", "a\\u007cb"),
    ("a\nb", "a\\u000ab"),
    ("a\\b", "a\\\\b"),
    ("a" + chr(0x202E) + "b", "a\\u202eb"),
]
_LABEL_IDS = ["plain", "pipe", "newline", "backslash", "bidi"]
_OVER = "over-dataset-hash-size"
_FROM = "Kind: artifact-content | Asserter: sbom-tool | Method: derived | "
_STAT = _FROM + "Technique: file-stat | Basis: measured"
_COUNT = _FROM + "Technique: byte-count | Basis: measured"
_BY_LOOM = f"Tool: pitloom.loom | Basis: measured | Value: sha256:{_HEX}"
_HASH = f"{_FROM}Technique: content-hash | {_BY_LOOM}"
_ROOT = f"{_FROM}Technique: merkle-root | {_BY_LOOM}"
_POINTER = (
    "Kind: pointer | Location: oid | Asserter: originator | "
    "Technique: pointer-oid | Basis: declared"
)


def _hash_nm(reason: str) -> str:
    """The tail of a hash not measured."""
    return (
        f"{_FROM}Technique: content-hash | Basis: not-measured | Reason: {reason}"
        f" | Reason-Class: {reason_class(reason)}"
    )


def _size_nm(reason: str) -> str:
    """The tail of a size not measured."""
    return (
        f"{_FROM}Technique: file-stat | Basis: not-measured | Reason: {reason}"
        f" | Reason-Class: {reason_class(reason)}"
    )


@pytest.mark.parametrize(("label", "written"), _LABELS, ids=_LABEL_IDS)
def test_a_pointers_hash_entry(label: str, written: str) -> None:
    """A hash copied from a pointer: the label and the pointer's ``oid``
    declared, from the helper and from the evidence of a dataset file."""
    expected = f"Source: {written} | {_POINTER}"
    pointer = LfsPointer("c" * 64, 9)
    assert hash_provenance(label, HexDigests(_HEX), pointer) == expected
    assert (
        hash_provenance(label, HexDigests(_HEX), None) == f"Source: {written} | {_HASH}"
    )
    found = DatasetDigest("file", _HEX, 1, lfs_pointers=((label, pointer),))
    evidence = digest_evidence(found, label)
    assert evidence.hash_provenance == expected
    assert evidence.size_provenance is None


@pytest.mark.parametrize(("label", "written"), _LABELS, ids=_LABEL_IDS)
@pytest.mark.parametrize(
    ("found", "hash_tail", "size_tail"),
    [
        (
            DatasetDigest("file", size=5, omitted=_OVER),
            _hash_nm(_OVER),
            _STAT,
        ),
        (
            DatasetDigest("file", omitted="file-unreadable"),
            _hash_nm("file-unreadable"),
            _size_nm("file-unreadable"),
        ),
        (DatasetDigest("file", omitted=_OVER), _hash_nm(_OVER), _size_nm(_OVER)),
        (
            DatasetDigest("file", size=_BIG, omitted="file-unreadable"),
            _hash_nm("file-unreadable"),
            _size_nm("over-size-number-limit"),
        ),
        (
            DatasetDigest("file", _HEX, 1, size=_BIG),
            _HASH,
            _size_nm("over-size-number-limit"),
        ),
        (DatasetDigest("file", _HEX, 1, size=3), _HASH, _COUNT),
        (DatasetDigest("file", _HEX, 1), _HASH, None),
        (DatasetDigest("dir", _HEX, 2), _ROOT, None),
        (
            DatasetDigest(
                "dir", _HEX, 2, lfs_pointers=(("p.bin", LfsPointer("c" * 64, 9)),)
            ),
            _ROOT.replace("measured", "declared"),
            None,
        ),
        (
            DatasetDigest("file", _HEX, 1, hex_sha512="cd" * 64),
            f"{_HASH}, sha512:{'cd' * 64}",
            None,
        ),
        (
            DatasetDigest("dir", omitted="dir-unlistable"),
            _hash_nm("dir-unlistable"),
            None,
        ),
        (
            DatasetDigest("dir", omitted="file-unreadable"),
            _hash_nm("file-unreadable"),
            None,
        ),
        (
            DatasetDigest(None, omitted="file-unreadable"),
            _hash_nm("file-unreadable"),
            None,
        ),
    ],
    ids=[
        "stat",
        "no-size",
        "no-size-over-hash-size",
        "stat-too-big",
        "read-too-big",
        "read",
        "read-no-size",
        "dir-read",
        "dir-with-pointer",
        "both-hashes",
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
    """Every entry of a hash and a size: ``not-measured`` with its reason,
    a ``stat()`` size, a size read (``byte-count``), a hash read (of a
    directory, a ``merkle-root``)."""
    evidence = digest_evidence(found, label)
    want_hash = None if hash_tail is None else f"Source: {written} | {hash_tail}"
    want_size = None if size_tail is None else f"Source: {written} | {size_tail}"
    assert evidence.hash_provenance == want_hash
    if hash_tail is not None and found.hex_digest is not None:
        level = MEASURED_READ if "Basis: measured" in hash_tail else DECLARED
        assert evidence.hash is not None
        assert evidence.hash.level == level
    assert evidence.size_provenance == want_size


def test_nothing_recorded_gives_no_entry() -> None:
    assert digest_evidence(DatasetDigest(None), "x") == DigestEvidence()
    assert DigestEvidence().hash_provenance is None
    assert DigestEvidence().size_provenance is None


_READ = Fact.measured_read(_HEX)
_DECLARED = Fact.declared(_HEX, "p.bin")
_STAT_FACT = Fact.measured_stat(5, "d.csv")


@pytest.mark.parametrize(
    "changes",
    [
        {"hash": _DECLARED},
        {"hash": Fact.not_measured("d.csv", _OVER)},
        {"size": _STAT_FACT},
        {"hash": _READ},
        {"size": Fact.measured_read(5)},
        {"hash_provenance": "Source: x"},
        {"hash": _DECLARED, "hash_provenance": "Source: p.bin", "size": _STAT_FACT},
    ],
    ids=[
        "declared-no-entry",
        "unread-no-entry",
        "stat-no-entry",
        "read-hash-no-entry",
        "read-size-no-entry",
        "entry-no-hash",
        "size-missing",
    ],
)
def test_evidence_built_by_hand_must_carry_its_entries(
    changes: dict[str, object],
) -> None:
    """An entry is given exactly for a fact, so no hand-built
    evidence falls back to the fact's own form in ``record_fact``."""
    with pytest.raises(InternalError, match="entries disagree"):
        DigestEvidence(**changes)  # type: ignore[arg-type]


@pytest.mark.parametrize(("label", "written"), _LABELS, ids=_LABEL_IDS)
@pytest.mark.parametrize(
    ("found", "size", "tail"),
    [
        (DatasetDigest("file", size=5, omitted=_OVER), 5, _STAT),
        (DatasetDigest("file", omitted=_OVER), None, _size_nm(_OVER)),
        (DatasetDigest("file", _HEX, 1, size=3), 3, _COUNT),
        (
            DatasetDigest("file", _HEX, 1, size=_BIG),
            None,
            _size_nm("over-size-number-limit"),
        ),
    ],
    ids=["stat", "not-measured", "read", "read-too-big"],
)
def test_record_size_writes_the_entry_of_the_size(
    label: str, written: str, found: DatasetDigest, size: int | None, tail: str | None
) -> None:
    """The size and its entry as recorded on a package."""
    package = spdx3.dataset_DatasetPackage()
    provenance: dict[str, str] = {}
    record_size(package, provenance, digest_evidence(found, label))
    assert package.dataset_datasetSize == size
    want = {} if tail is None else {"byte_size": f"Source: {written} | {tail}"}
    assert provenance == want
