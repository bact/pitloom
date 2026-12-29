# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for a loom dataset's byte size and the evidence of its digest
(:func:`pitloom._loom_dataset_keys.digest_evidence`): a single file states
its size, over the hash ceiling from ``stat()``, and says why its hash is
missing; a pointer and a directory state no size.

See also: tests/core/test_loom_dataset.py (datasets at large),
tests/core/test_dataset_hash.py (the digest and its size),
tests/core/test_evidence.py (the evidence segment).
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import pytest

from pitloom import loom
from pitloom._loom_caller import hash_claim
from pitloom._loom_dataset_keys import DigestEvidence, digest_evidence
from pitloom._loom_dataset_meta import DatasetSources
from pitloom.core import dataset_hash
from pitloom.core.claim import reason_class
from pitloom.core.dataset_hash import DatasetDigest
from pitloom.core.dataset_metadata import DatasetMetadata
from pitloom.core.file_hash import HexDigests
from pitloom.core.legacy_entry import claim_entry
from pitloom.logging_config import CODE_ATTR
from tests._claim_entries import file_entry
from tests._lfs import lfs_pointer_bytes
from tests._spdx3_validate import assert_spdx3_valid
from tests.hash_helpers import file_hashes_json
from tests.provenance_helpers import statement_entries

#: The hash ceiling of these runs, and the byte counts of the files.
_CAP = 1024
_BIG = 2000
_SMALL = b"one line\n"
_OVER = "over-dataset-hash-size"
_BYTE_COUNT = "Technique: byte-count | Basis: measured"
_STAT = "Technique: file-stat | Basis: measured"
_FROM = "Kind: artifact-content | Asserter: sbom-tool | Method: derived | "


def _record(technique: str, basis: str, reason: str | None = None) -> dict[str, str]:
    """The claim record of a fact Pitloom derived from a file's bytes or
    ``stat()``, without its ``source``."""
    found = {
        "kind": "artifact-content",
        "asserter": "sbom-tool",
        "method": "derived",
        "technique": technique,
        "basis": basis,
    }
    if reason is None:
        return found
    return {**found, "reason": reason, "reason_class": str(reason_class(reason))}


def _unread(technique: str, source: str, reason: str = _OVER) -> dict[str, str]:
    """A fact not measured, as the Annotation records it."""
    return {"source": source, **_record(technique, "not-measured", reason)}


def _unread_claim(technique: str, reason: str = _OVER) -> str:
    """The same as a claim string, without its ``Source``."""
    return (
        f"{_FROM}Technique: {technique} | Basis: not-measured | Reason: {reason}"
        f" | Reason-Class: {reason_class(reason)}"
    )


_MAX_SAFE = 2**53 - 1
_POSIX = os.name != "nt"

Graph = list[dict[str, Any]]


@pytest.fixture(name="project")
def _project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An entered project: ``big.bin`` over the ceiling, ``t.txt`` within
    it, a pointer ``p.bin`` and ``corpus/``; no calling script; a pinned
    clock."""
    root = tmp_path / "proj"
    (root / "corpus").mkdir(parents=True)
    (root / "big.bin").write_bytes(b"b" * _BIG)
    (root / "t.txt").write_bytes(_SMALL)
    (root / "p.bin").write_bytes(lfs_pointer_bytes(b"p" * 4096))
    (root / "corpus" / "a.txt").write_bytes(b"a")
    monkeypatch.chdir(root)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    monkeypatch.setattr(
        "pitloom._loom_active_run._get_caller_script_path", lambda: None
    )
    return root


def _run(output: Path, *names: str) -> Graph:
    with loom.run(output, max_dataset_hash_bytes=_CAP):
        for name in names:
            loom.add_dataset(name)
    graph: Graph = json.loads(output.read_text(encoding="utf-8"))["@graph"]
    return graph


def _package(graph: Graph, name: str) -> dict[str, Any]:
    (package,) = (
        e for e in graph if e["type"] == "dataset_DatasetPackage" and e["name"] == name
    )
    return package


def _fields(graph: Graph, name: str) -> dict[str, dict[str, str]]:
    """The provenance fields of *name*'s package Annotation."""
    subject = _package(graph, name)["spdxId"]
    (statement,) = (
        e["statement"]
        for e in graph
        if e["type"] == "Annotation" and e["subject"] == subject
    )
    fields: dict[str, dict[str, str]] = statement_entries(json.loads(statement))
    return fields


def _size_warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if r.levelno == logging.WARNING and "byte_size" in r.getMessage()
    ]


@pytest.mark.parametrize("name", ["big.bin", "setup.cfg"], ids=["file", "manifest"])
def test_over_the_cap_the_size_is_from_stat_and_the_hash_says_why(
    project: Path, name: str
) -> None:
    """No hash, the ``stat()`` size, and both entries in the Annotation and
    the comment, also for a file named like a manifest (a source ``minimal``
    detail drops unless it carries evidence); valid SPDX 3."""
    if name != "big.bin":
        (project / "big.bin").rename(project / name)
    graph = _run(project / "o.json", name)
    package = _package(graph, name)
    assert "verifiedUsing" not in package
    assert package["dataset_datasetSize"] == _BIG
    fields = _fields(graph, name)
    assert fields["verified_using"] == _unread("content-hash", name)
    assert fields["byte_size"] == {"source": name, **_record("file-stat", "measured")}
    comment = package["comment"]
    written = f"Source: {name} | {_unread_claim('content-hash')}"
    assert f"verified_using: {written}" in comment
    assert f"byte_size: Source: {name} | {_FROM}{_STAT}" in comment
    assert_spdx3_valid(project / "o.json")


@pytest.mark.parametrize(
    ("size", "recorded"), [(_MAX_SAFE + 1, None), (_MAX_SAFE, _MAX_SAFE)], ids=str
)
def test_a_size_past_canonical_json_is_not_measured_with_one_warning(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    size: int,
    recorded: int | None,
) -> None:
    """Past 2^53-1: no size, ``not_measured`` and one ``WARNING:`` however
    often it is declared; 2^53-1 itself is recorded, silently."""
    monkeypatch.setattr("pitloom.core.dataset_hash._file_size", lambda _: size)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _run(project / "o.json", "big.bin", "big.bin")
    assert _package(graph, "big.bin").get("dataset_datasetSize") == recorded
    expected = (
        {"source": "big.bin", **_record("file-stat", "measured")}
        if recorded is not None
        else _unread("file-stat", "big.bin", "over-size-number-limit")
    )
    assert _fields(graph, "big.bin")["byte_size"] == expected
    assert len(_size_warnings(caplog)) == int(recorded is None)


@pytest.mark.parametrize(
    ("name", "size"),
    [("t.txt", len(_SMALL)), ("p.bin", None), ("corpus", None)],
    ids=["read", "pointer", "directory"],
)
def test_within_the_cap_only_a_file_read_states_its_size(
    project: Path, name: str, size: int | None
) -> None:
    """A file read: its hash and the bytes read, each with a measured entry
    (a fragment has no run record to say it). A pointer (its own size is not
    the content's) and a directory: no size and no entry of one; the
    pointer's hash entry is declared, the directory's a ``merkle-root``."""
    graph = _run(project / "o.json", name)
    package = _package(graph, name)
    assert package.get("dataset_datasetSize") == size
    fields = _fields(graph, name)
    if name == "t.txt":
        assert package["verifiedUsing"] == file_hashes_json(_SMALL)
        assert set(fields) == {"package", "verified_using", "byte_size"}
        entry = fields["verified_using"]
        assert entry.pop("value").startswith("sha256:")
        assert entry.pop("tool") == "pitloom.loom"
        assert entry == {"source": name, **_record("content-hash", "measured")}
        assert fields["byte_size"] == {
            "source": name,
            **_record("byte-count", "measured"),
        }
        return
    assert "byte_size" not in fields
    if name == "p.bin":
        assert fields["verified_using"] == {
            "source": name,
            "kind": "pointer",
            "location": "oid",
            "asserter": "originator",
            "technique": "pointer-oid",
            "basis": "declared",
        }
    else:
        entry = fields["verified_using"]
        root = package["verifiedUsing"][0]["hashValue"]
        assert entry.pop("value") == f"sha256:{root}"
        assert entry.pop("tool") == "pitloom.loom"
        assert entry == {"source": name, **_record("merkle-root", "measured")}


def test_a_directory_over_the_cap_says_why_and_states_no_size(
    project: Path,
) -> None:
    """A directory over the ceiling: the hash ``not_measured``, no size."""
    (project / "corpus" / "b.bin").write_bytes(b"c" * _BIG)
    graph = _run(project / "o.json", "corpus")
    assert "dataset_datasetSize" not in _package(graph, "corpus")
    fields = _fields(graph, "corpus")
    assert fields["verified_using"] == _unread("content-hash", "corpus")
    assert "byte_size" not in fields


def test_a_small_file_over_the_cap_says_why_it_has_no_size(project: Path) -> None:
    """Under 1,024 bytes it may be a Git LFS pointer, whose size is not the
    content's: no size, and ``byte_size`` is ``not_measured`` like the hash."""
    (project / "s.bin").write_bytes(b"s" * 300)
    with loom.run(project / "o.json", max_dataset_hash_bytes=100):
        loom.add_dataset("s.bin")
    graph: Graph = json.loads((project / "o.json").read_text("utf-8"))["@graph"]
    assert "dataset_datasetSize" not in _package(graph, "s.bin")
    fields = _fields(graph, "s.bin")
    assert fields["verified_using"] == _unread("content-hash", "s.bin")
    assert fields["byte_size"] == _unread("file-stat", "s.bin")
    assert_spdx3_valid(project / "o.json")


def test_a_repeat_declaration_keeps_the_first_size(project: Path) -> None:
    """The file grows between two declarations (still over the ceiling, so
    one package): the size the first one measured."""
    with loom.run(project / "o.json", max_dataset_hash_bytes=_CAP):
        loom.add_dataset("big.bin")
        (project / "big.bin").write_bytes(b"b" * (_BIG + 1))
        loom.add_input_dataset("big.bin")
    graph: Graph = json.loads((project / "o.json").read_text("utf-8"))["@graph"]
    assert _package(graph, "big.bin")["dataset_datasetSize"] == _BIG


#: The record of a size its card states.
_CARD = {
    "source": "card.md",
    "kind": "card",
    "asserter": "originator",
    "basis": "declared",
}


@pytest.mark.parametrize(
    ("name", "size", "entry"),
    [
        ("big.bin", _BIG, {"source": "big.bin", **_record("file-stat", "measured")}),
        (
            "t.txt",
            len(_SMALL),
            {"source": "t.txt", **_record("byte-count", "measured")},
        ),
        ("p.bin", 5, _CARD),
        ("huge", 5, _CARD),
    ],
    ids=["stat", "read", "pointer", "unwritable"],
)
def test_a_stated_size_loses_to_a_measured_one(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    size: int,
    entry: dict[str, str],
) -> None:
    """A source stating 5 bytes (none in loom does yet): the measured size
    and its provenance replace it (a read one has an entry too); with none
    measured (a pointer, a size past 2^53-1) it stands, with its own."""

    def merged(_: DatasetSources, named: str) -> DatasetMetadata:
        return DatasetMetadata(
            name=named, byte_size=5, provenance={"byte_size": file_entry("card.md")}
        )

    monkeypatch.setattr(DatasetSources, "merged", merged)
    if name == "huge":
        (project / "big.bin").rename(project / name)
        monkeypatch.setattr("pitloom.core.dataset_hash._file_size", lambda _: 2**53)
    graph = _run(project / "o.json", name)
    assert _package(graph, name)["dataset_datasetSize"] == size
    assert _fields(graph, name).get("byte_size") == entry


def _stable(output: Path, names: tuple[str, ...]) -> dict[str, Any]:
    """Per package: its properties but the run's random ids, and its
    Annotation's statement."""
    graph = _run(output, *names)
    return {
        name: (
            {k: v for k, v in _package(graph, name).items() if k != "spdxId"},
            _fields(graph, name),
        )
        for name in names
    }


def test_two_runs_and_two_orders_record_the_same(project: Path) -> None:
    """The same properties and statements across runs and declaration
    orders."""
    names = ("big.bin", "t.txt")
    first = _stable(project / "a.json", names)
    assert first["big.bin"][0]["dataset_datasetSize"] == _BIG
    assert first == _stable(project / "b.json", names)
    assert first == _stable(project / "c.json", names[::-1])


def test_an_injected_label_cannot_forge_a_segment() -> None:
    """``|`` in the label cannot add a segment; ``;`` and a line break stay
    text (the comment encoder escapes them)."""
    found = DatasetDigest("file", size=_BIG, omitted=_OVER)
    evidence = digest_evidence(found, "a|Basis: measured;b\nc")
    source = "Source: a\\u007cBasis: measured;b\\u000ac | "
    assert evidence.hash_provenance == source + _unread_claim("content-hash")
    assert evidence.size_provenance == f"{source}{_FROM}{_STAT}"


@pytest.mark.skipif(not _POSIX, reason="'|' and a line break in a file name")
def test_an_injected_file_name_is_escaped_in_the_comment(project: Path) -> None:
    """In the comment ``;`` and the line break are escaped, ``|`` too."""
    name = "a|b;c\nd"
    (project / "big.bin").rename(project / name)
    package = _package(_run(project / "o.json", name), name)
    source = "Source: a\\u007cb\\u003bc\\u000ad"
    assert f"{source} | {_unread_claim('content-hash')}" in package["comment"]


def test_nothing_is_recorded_for_a_digest_with_no_hash_or_reason() -> None:
    """Missing, or gone since it was found: no hash and no reason, so
    nothing (absent is quiet)."""
    assert digest_evidence(DatasetDigest("file", size=_BIG), "x") == DigestEvidence()


@pytest.mark.parametrize(
    ("found", "size"),
    [
        (DatasetDigest("file", size=_BIG, omitted="file-unreadable"), "stat"),
        (DatasetDigest("file", omitted="file-unreadable"), "not_measured"),
        (DatasetDigest(None, omitted="file-unreadable"), None),
        (DatasetDigest("dir", omitted="file-unreadable"), None),
        (DatasetDigest("dir", omitted="dir-unlistable"), None),
    ],
    ids=["file-stat", "file-no-size", "stat-failed", "dir-member", "dir-unlistable"],
)
def test_a_refused_read_is_not_measured_with_its_own_reason(
    found: DatasetDigest, size: str | None
) -> None:
    """Any reason a digest gives, not only the cap's: the hash is
    ``not_measured`` with it, and a file's size is its ``stat()`` size, or
    ``not_measured`` with the same reason when none is known."""
    assert found.omitted is not None
    evidence = digest_evidence(found, "x")
    written = "Source: x | " + _unread_claim("content-hash", found.omitted)
    assert evidence.hash_provenance == written
    expected = {
        "stat": f"Source: x | {_FROM}{_STAT}",
        "not_measured": "Source: x | " + _unread_claim("file-stat", found.omitted),
        None: None,
    }[size]
    assert evidence.size_provenance == expected


def test_an_unreadable_dataset_file_says_why_in_the_sbom(
    project: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The loom SDK: one ``file-unreadable`` warning, naming the file as
    given, the system's description and no directory of this machine; no
    hash and no size (below a pointer's largest, it may be one), each
    ``not_measured`` with the warning's code as its reason."""

    def denied(path: str, **_kwargs: Any) -> Any:
        raise PermissionError(13, "Permission denied", os.path.abspath(path))

    monkeypatch.setattr(dataset_hash, "file_digests", denied)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _run(project / "o.json", "t.txt")
    (record,) = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert getattr(record, CODE_ATTR) == "file-unreadable"
    assert record.getMessage() == (
        "FILE=t.txt: could not read for dataset hashing; Permission denied"
    )
    package = _package(graph, "t.txt")
    assert "verifiedUsing" not in package and "dataset_datasetSize" not in package
    fields = _fields(graph, "t.txt")
    assert (fields["verified_using"], fields["byte_size"]) == (
        _unread("content-hash", "t.txt", "file-unreadable"),
        _unread("file-stat", "t.txt", "file-unreadable"),
    )
    assert_spdx3_valid(project / "o.json")


def test_a_size_read_past_canonical_json_is_not_measured() -> None:
    """The bytes read go through the same bound as a ``stat()`` size."""
    found = DatasetDigest("file", "ab" * 32, 1, size=_MAX_SAFE + 1)
    evidence = digest_evidence(found, "x")
    assert evidence.size_provenance == "Source: x | " + _unread_claim(
        "file-stat", "over-size-number-limit"
    )
    read = hash_claim("x", HexDigests("ab" * 32))
    assert evidence.hash_provenance == claim_entry(read)


@pytest.mark.parametrize("name", ["big.bin", "p.bin"], ids=["over-size", "pointer"])
def test_a_stated_entry_never_replaces_the_hash_evidence(
    project: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """A source stating ``verified_using`` (none does) cannot replace the
    entry loom wrote of the hash it did or did not read."""

    def merged(_: DatasetSources, named: str) -> DatasetMetadata:
        return DatasetMetadata(
            name=named,
            version="9",
            provenance={"version": file_entry("c"), "verified_using": file_entry("c")},
        )

    monkeypatch.setattr(DatasetSources, "merged", merged)
    fields = _fields(_run(project / "o.json", name), name)
    assert fields["version"]["source"] == "c"
    assert fields["verified_using"]["source"] == name
    assert fields["verified_using"]["basis"] in {"not-measured", "declared"}
