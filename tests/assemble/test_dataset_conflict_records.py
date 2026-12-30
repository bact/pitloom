# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""References of a model to one dataset that state a field differently: the
first value stands, as before, and one ``conflict/1`` record of the dataset
lists the others.

See also: tests/core/test_dataset_merge.py (which value stands),
tests/messages/test_dataset_conflict_sites.py (the ``WARNING:``),
tests/assemble/test_dataset_licence_records.py (the licence).
"""

from __future__ import annotations

import copy
import struct
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3 import _dataset_conflicts
from pitloom.core import claim as cm
from pitloom.core import passed_over_room
from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
from pitloom.core.claim_entry import claims_entry
from pitloom.core.dataset_metadata import (
    DatasetMetadata,
    DatasetReference,
    FurtherLicences,
    provenance_key,
)
from pitloom.core.dataset_passed_over import PassedOver, PassedOverValues
from pitloom.enrich._readme_datasets import add_card_datasets
from tests._author_routes import CREATED
from tests._dataset_records import (
    build,
    reference,
    sides,
    statements,
)
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.ai_model.gguf_builders import STRING, UINT32, gguf_file, kv, string

pytestmark = pytest.mark.platform


@pytest.mark.parametrize(
    ("field", "values", "texts", "value_type"),
    [
        ("version", ("1", "2", "3"), ("1", "2", "3"), None),
        ("creator", ("Ann", "Bob"), ("Ann", "Bob"), None),
        ("byte_size", (5, 6), ("5", "6"), "integer"),
        ("dataset_types", (["text"], ["audio"]), ('["text"]', '["audio"]'), "list"),
        ("known_bias", (["x", "y"], ["x"]), ('["x","y"]', '["x"]'), "list"),
    ],
    ids=["version", "creator", "size", "types", "bias"],
)
def test_each_value_not_kept_is_recorded(
    tmp_path: Path,
    field: str,
    values: tuple[Any, ...],
    texts: tuple[str, ...],
    value_type: str | None,
) -> None:
    sbom = build(*(reference(f"{n}.md", **{field: v}) for n, v in enumerate(values)))
    (record,), claims = statements(sbom)
    statuses = ["selected"] + ["passed-over"] * (len(texts) - 1)
    files = [f"{number}.md" for number in range(len(texts))]
    assert sides(record) == list(zip(texts, statuses, files, strict=True))
    assert {one.get("value_type") for one in record["candidate"]} == {value_type}
    key = provenance_key(field)
    assert (record["field"], record["rule"]) == (key, {key: "tie-break"})
    assert claims[key]["rule"] == "tie-break"
    path = tmp_path / "o.json"
    path.write_text(sbom, "utf-8")
    assert_spdx3_valid(path)


@pytest.mark.parametrize(
    ("field", "values"),
    [
        ("version", ("1", "1")),
        ("version", ("1", None)),
        ("version", ("1", "unknown")),
        ("license", ("mit", "MIT")),
        ("license", ("BSD License", "BSD-3-Clause")),
        ("keywords", (["a"], ["b"])),  # no element holds them
    ],
    ids=["same", "absent", "placeholder", "spelling", "family", "unwritten"],
)
def test_no_difference_no_record(field: str, values: tuple[Any, ...]) -> None:
    sbom = build(*(reference("r.md", **{field: v}) for v in values if v))
    assert statements(sbom)[0] == []


def test_the_values_past_the_cap_are_counted(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The cap is on the values of all fields of the dataset together."""
    cap = replace(passed_over_room.PASSED_OVER_CAP, limit=3)
    monkeypatch.setattr(passed_over_room, "PASSED_OVER_CAP", cap)
    versions = [reference("r.md", version=str(n)) for n in (*range(6), 1)]
    creators = [reference("r.md", creator=name) for name in "AB"]
    sbom = build(*creators, *versions)
    records = {one["field"]: one["candidate"] for one in statements(sbom)[0]}
    listed = {key: [o["value"] for o in found] for key, found in records.items()}
    assert listed == {"originated_by": ["A", "B"], "version": ["0", "1", "2"]}
    notes = [one.get("note") for key in listed for one in records[key]]
    assert notes == [None, None, "3 more value(s) of the field not listed", None, None]
    assert "3 other values kept in conflict records" in caplog.text


def test_what_two_holders_count_is_added(monkeypatch: pytest.MonkeyPatch) -> None:
    held, other = PassedOverValues(), PassedOverValues()
    cap = replace(passed_over_room.PASSED_OVER_CAP, limit=0)
    monkeypatch.setattr(passed_over_room, "PASSED_OVER_CAP", cap)
    for holder, texts in ((held, "ab"), (other, "bcdd")):
        for text in texts:
            holder.add(PassedOver("version", text))
    held.add_all(other)
    assert held.more == {"version": 4}  # each value once


def test_the_length_of_the_values_is_capped(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The licences listed after one count too; what a holder was over is
    said of the one that takes its values."""
    cap = replace(passed_over_room.PASSED_OVER_CHARS_CAP, limit=9)
    monkeypatch.setattr(passed_over_room, "PASSED_OVER_CHARS_CAP", cap)
    held, other = PassedOverValues(), PassedOverValues()
    for texts in (("0123456789", "MIT", "0BSD"), ("long", "longer")):
        further = FurtherLicences(texts[1:], "l")
        other.add(PassedOver("license", texts[0], further=further))
    for version in ("12", "123", "123"):
        other.add(PassedOver("version", version))
    held.add_all(other)
    assert [one.texts for one in held.held] == [("MIT", "0BSD"), ("12",)]
    assert held.more == {"license": 3, "version": 1}
    assert held.room.reached == cap
    build(*(reference("r.md", version=text * 5) for text in "abc"))
    assert "DATASET=d: larger than the 9-character conflict-record cap" in caplog.text


def _loom_wheel(tmp: Path, model: Path) -> str:
    wheel = write_model_wheel(tmp / "w", {"demo/m.gguf": model.read_bytes()})
    out = tmp / "o.json"
    with pytest.MonkeyPatch.context() as patch:
        argv = ["loom", "wheel", str(wheel), "--trust-model-files"]
        patch.setattr(sys, "argv", [*argv, "--offline", "-o", str(out)])
        assert __main__.main() == 0
    return out.read_text("utf-8")


@pytest.mark.parametrize("wheel", [False, True], ids=["file", "wheel"])
def test_each_value_names_the_file_as_its_claim_does(
    tmp_path: Path, wheel: bool
) -> None:
    """In a wheel too, where the reader reads a copy; and a byte that is no
    UTF-8 is written as text."""
    pytest.importorskip("gguf")
    model = tmp_path / "m.gguf"
    url = "https://x.org"
    data = _gguf(("1", f"{url}/a"), ("1", f"{url}/b"), ("2~", f"{url}/c"))
    model.write_bytes(data.replace(b"2~", b"2\xff"))
    if wheel:
        sbom = _loom_wheel(tmp_path, model)
    else:
        sbom = generate_model_sbom(model, creation_metadata=CREATED)
    records, claims = statements(sbom)
    assert sorted(one["field"] for one in records) == ["download_url", "version"]
    for record in records:
        named = {(one["source"], one.get("container")) for one in record["candidate"]}
        claim = claims[record["field"]]
        assert named == {(claim["source"], claim.get("container"))}
        assert claim["source"] == ("demo/m.gguf" if wheel else "m.gguf")
    values = [o["value"] for one in records for o in one["candidate"]]
    assert {"2\\udcff", f"{url}/b"} <= set(values)


def test_two_values_equal_once_escaped() -> None:
    values = ("1\ud800", "1\\ud800", "2\ud800")
    sbom = build(*(reference("r.md", version=text) for text in values))
    (record,), _ = statements(sbom)
    assert [one["value"] for one in record["candidate"]] == ["1\\ud800", "2\\ud800"]


def _gguf(*values: tuple[str, str]) -> bytes:
    """A GGUF naming the dataset ``d`` once per version and URL of *values*."""

    def text(key: str, value: str) -> bytes:
        return kv(key.encode(), STRING, string(value))

    pairs = [kv(b"general.dataset.count", UINT32, struct.pack("<I", len(values)))]
    for index, (version, url) in enumerate(values):
        entry = f"general.dataset.{index}"
        pairs += [text(f"{entry}.name", "d"), text(f"{entry}.version", version)]
        pairs.append(text(f"{entry}.repo_url", url))
    return gguf_file(0, len(pairs), b"".join(pairs))


def test_a_file_that_lists_a_dataset_thrice(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two of them the reader folds, being of one version; the third the
    assembler does. A credential is masked."""
    pytest.importorskip("gguf")
    model = tmp_path / "m.gguf"
    base = "https://x.org"
    secret = "https://bob:FAKEpw12345@x.org/b"
    model.write_bytes(_gguf(("1", f"{base}/a"), ("1", secret), ("2", f"{base}/c")))
    sbom = generate_model_sbom(model, creation_metadata=CREATED)
    records = {one["field"]: one for one in statements(sbom)[0]}
    assert [o["value"] for o in records["version"]["candidate"]] == ["1", "2"]
    urls = [o["value"] for o in records["download_url"]["candidate"]]
    assert (urls[0], sorted(urls[1:])) == (
        f"{base}/a",
        ["https://***:***@x.org/b", f"{base}/c"],
    )
    assert "FAKEpw" not in sbom + capsys.readouterr().err


def test_a_value_whose_source_is_not_given_is_the_callers() -> None:
    """A library caller's reference with no provenance."""
    versions = [DatasetMetadata("d", version=text) for text in "12"]
    sbom = build(*(DatasetReference("trainedOn", one) for one in versions))
    (record,), _ = statements(sbom)
    assert {one["kind"] for one in record["candidate"]} == {"caller"}
    assert [one["value"] for one in record["candidate"]] == ["1", "2"]


def test_what_the_reader_passed_over_of_a_later_release(tmp_path: Path) -> None:
    """The reader folds the entries of each version: the second holds ``a``,
    which stands in the first, so is not passed over in the record."""
    pytest.importorskip("gguf")
    model = tmp_path / "m.gguf"
    first, second, third = (f"https://x.org/{name}" for name in "abc")
    model.write_bytes(_gguf(("1", first), ("2", second), ("2", first), ("2", third)))
    sbom = generate_model_sbom(model, creation_metadata=CREATED)
    records = {one["field"]: one for one in statements(sbom)[0]}
    urls = [(o["value"], o["status"]) for o in records["download_url"]["candidate"]]
    assert urls == [
        (first, "selected"),
        (second, "passed-over"),
        (third, "passed-over"),
    ]


@pytest.mark.parametrize("given", [0, 1], ids=["kept", "passed-over"])
def test_no_claim_is_made_up_where_no_caller_can_be_told(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, given: int
) -> None:
    """One of the two values has no provenance: no record, and none is said to
    break a rule."""
    monkeypatch.setattr(_dataset_conflicts, "called_by_script", lambda: False)
    references = [
        reference("a.md", version="1"),
        reference("b.md", version="2"),
    ]
    references[given].metadata.provenance.clear()
    assert statements(build(*references))[0] == []
    assert "claim-invalid" not in caplog.text


def test_a_field_not_written_has_no_record_and_takes_no_room(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cap = replace(passed_over_room.PASSED_OVER_CAP, limit=1)
    monkeypatch.setattr(passed_over_room, "PASSED_OVER_CAP", cap)
    given = [
        DatasetMetadata("d", keywords=[word], byte_size=-number, version=version)
        for number, (word, version) in enumerate((("a", "1"), ("b", "2")), 5)
    ]
    given[1].byte_size = None
    sbom = build(*(DatasetReference("trainedOn", one) for one in given))
    assert [one["field"] for one in statements(sbom)[0]] == ["version"]
    assert "conflict-record cap" not in capsys.readouterr().err


@pytest.mark.parametrize(
    ("sizes", "listed"),
    [
        ((-5, -6), None),
        ((10**30, 6), None),
        ((6, 10**30), None),
        ((6, -5), None),
        ((6, -5, 7), ["6", "7"]),
    ],
    ids=["negative", "over", "over-later", "negative-later", "one"],
)
def test_a_size_that_is_not_written_is_no_candidate(
    sizes: tuple[int, ...], listed: list[str] | None, caplog: pytest.LogCaptureFixture
) -> None:
    given = [DatasetMetadata("d", byte_size=size) for size in sizes]
    sbom = build(*(DatasetReference("trainedOn", one) for one in given))
    records = statements(sbom)[0]
    found = [[o["value"] for o in one["candidate"]] for one in records]
    assert found == ([listed] if listed else [])
    assert "claim-invalid" not in caplog.text


def test_another_spelling_of_the_url_kept_is_no_candidate() -> None:
    """A holder of another spelling was compared with another value."""
    first, second = (reference("r.md", download_url=f"https://x.org/{n}") for n in "ab")
    second.metadata.passed_over.add(PassedOver("download_url", "https://X.org/A"))
    (record,), _ = statements(build(first, second))
    texts = [one["value"] for one in record["candidate"]]
    assert texts == ["https://x.org/a", "https://x.org/b"]


def test_a_card_read_for_one_model_changes_no_other(tmp_path: Path) -> None:
    """Two models of a library caller's that hold one reference."""
    shared = reference("r.md", download_url="https://x.org/a")
    shared.metadata.name = "acme/d"
    info = AiModelFormatInfo(model_format=AiModelFormat.GGUF)
    one, two = (
        AiModelMetadata(name=name, format_info=info, datasets=[shared]) for name in "ab"
    )
    before = copy.deepcopy(two.datasets)
    page = "https://huggingface.co/datasets/acme/d"
    add_card_datasets(one, [page], tmp_path / "README.md")
    assert one.datasets[0].metadata.passed_over.held
    assert two.datasets == before


def test_a_record_that_breaks_a_rule_is_said(caplog: pytest.LogCaptureFixture) -> None:
    """A library caller's claim that a value it gives was not measured."""
    first, second = (reference("r.md", version=text) for text in "12")
    claim = cm.Claim(
        field="version",
        source=cm.SourceRef(label="r.md", kind=cm.KIND_CARD),
        asserter=cm.SBOM_TOOL,
        basis=cm.NOT_MEASURED,
        reason="tool-missing",
    )
    second.metadata.provenance["version"] = claims_entry(claim)
    found, written = statements(build(first, second))
    assert (found, "rule" in written["version"]) == ([], False)
    assert "conflict record breaks its rules" in caplog.text


def test_the_count_is_after_the_note_of_the_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cap = replace(passed_over_room.PASSED_OVER_CAP, limit=1)
    monkeypatch.setattr(passed_over_room, "PASSED_OVER_CAP", cap)
    first, *rest = (reference("r.md", version=text) for text in "123")
    source = cm.SourceRef(label="r.md", kind=cm.KIND_CARD)
    claim = cm.Claim(
        field="version", source=source, asserter=cm.ORIGINATOR, basis=cm.DECLARED
    )
    first.metadata.provenance["version"] = claims_entry(replace(claim, note="own"))
    (record,), _ = statements(build(first, *rest))
    assert (
        record["candidate"][0]["note"] == "own; 1 more value(s) of the field not listed"
    )
