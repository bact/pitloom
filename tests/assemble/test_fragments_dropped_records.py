# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict record of a model's licence that a merge leaves with none
concluded.

See also: tests/assemble/test_fragments_dropped_records_kept.py (what is read
and what stays), tests/assemble/test_fragments_model_licences.py (the conclusion
that goes) and tests/assemble/test_fragments_licence_records.py (a record a
merge was given).
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import enrich_model, generate_model_sbom
from pitloom.core.provenance import ProvenanceConfig
from tests._license_graph import fragment_graph, license_targets
from tests._root_licence import MIT_TEXT
from tests._wheel_models import safetensors_bytes

from ._license_texts import ISC
from .fragment_licences_shared import merge_files
from .test_fragments_model_licences import _parts

pytestmark = pytest.mark.platform  # files written, read and merged

NS = "https://example.org/other"


def _records(graph: list[dict[str, Any]], subject: str) -> list[dict[str, Any]]:
    """The licence conflict records of *subject*, each candidate's ``ref``
    given as the licence it names."""
    licences = {
        e["spdxId"]: e.get("simplelicensing_licenseExpression")
        for e in graph
        if "spdxId" in e
    }
    found = []
    for one in graph:
        if one["type"] != "Annotation" or one["subject"] != subject:
            continue
        try:
            said = json.loads(one["statement"])
        except ValueError:
            continue
        if (
            not isinstance(said, dict)
            or said.get("kind") != "conflict"
            or said.get("field") != "license"
        ):
            continue
        for candidate in said["candidate"]:
            candidate["ref"] = licences.get(candidate["ref"], candidate["ref"])
        found.append(said)
    return found


def _one_run(folder: Path, package: str) -> list[dict[str, Any]]:
    out = folder / "one.json"
    generate_model_sbom(folder / "m", output_path=out, enrich=True)
    return _records(json.loads(out.read_text(encoding="utf-8"))["@graph"], package)


@pytest.mark.parametrize("card", ["apache-2.0", "Acme Terms", "none"])
def test_the_merge_records_what_one_run_records(tmp_path: Path, card: str) -> None:
    sbom, fragment, package = _parts(tmp_path, card)
    expected = _one_run(tmp_path, package)
    assert len(expected) == 1
    for files in itertools.permutations([sbom, fragment]):
        graph = merge_files(tmp_path, files)
        assert _records(graph, package) == expected
        # merged again with a part, the record is not written twice
        merged = tmp_path / "again.json"
        merged.write_bytes((tmp_path / "merged.spdx3.json").read_bytes())
        assert _records(merge_files(tmp_path, [merged, fragment]), package) == expected


def test_the_record_keeps_a_licence_as_written(tmp_path: Path) -> None:
    """``Apache 2.0`` of the model file, which the record it replaces has."""
    model = tmp_path / "m"
    model.mkdir()
    weights = model / "m.safetensors"
    stated = {"modelspec.license": "Apache 2.0"}
    weights.write_bytes(safetensors_bytes(metadata=stated))
    (model / "LICENSE").write_bytes(MIT_TEXT)
    (model / "README.md").write_text("---\nlicense: isc\n---\n", encoding="utf-8")
    sbom, fragment = tmp_path / "base.json", tmp_path / "fragment.json"
    generate_model_sbom(model, output_path=sbom)
    enrich_model(weights, output_path=fragment)
    graph = merge_files(tmp_path, [sbom, fragment])
    (package,) = (e["spdxId"] for e in graph if e["type"] == "ai_AIPackage")
    expected = _one_run(tmp_path, package)
    (written,) = (c for c in expected[0]["candidate"] if "written" in c)
    assert written["written"] == "Apache 2.0"
    assert _records(graph, package) == expected


def test_several_licences_of_a_card_are_recorded(tmp_path: Path) -> None:
    """As one run does, but that MIT is the licence file's claim first: that is what
    the SBOM of the model alone declares."""
    sbom, fragment, package = _parts(tmp_path, "[mit, isc]")
    sources = [["README.md"], ["LICENSE", "README.md"]]
    merged = [merge_files(tmp_path, [sbom, fragment])]
    merged.append(merge_files(tmp_path, [fragment, sbom]))
    for found in (_one_run(tmp_path, package), *(_records(g, package) for g in merged)):
        assert _values(found) == ["ISC", "MIT"]
        assert found[0]["no_conclusion"] == "differs"
        assert sources == [
            sorted(one["source"] for one in (said, *said.get("agrees", ())))
            for said in found[0]["candidate"]
        ]


@pytest.mark.parametrize(
    ("card", "own", "count"),
    [("mit", None, 0), ("apache-2.0", "MIT", 1)],
    ids=["agreeing", "the-fragment-has-one"],
)
def test_no_record_is_added_beside_agreement_or_one_there(
    tmp_path: Path, card: str, own: str | None, count: int
) -> None:
    sbom, fragment, package = _parts(tmp_path, card, own)
    for files in itertools.permutations([sbom, fragment]):
        assert len(_records(merge_files(tmp_path, files), package)) == count


def test_no_record_where_a_declared_licence_has_no_claim(tmp_path: Path) -> None:
    """As a fragment another tool writes: a record names each source."""
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    data = json.loads(fragment.read_text(encoding="utf-8"))
    data["@graph"] = [e for e in data["@graph"] if e["type"] != "Annotation"]
    fragment.write_text(json.dumps(data), encoding="utf-8")
    graph = merge_files(tmp_path, [sbom, fragment])
    assert not license_targets(graph, ("hasConcludedLicense",))
    assert not _records(graph, package)


def _values(found: list[dict[str, Any]]) -> list[str]:
    assert len(found) == 1
    return sorted(c["value"] for c in found[0]["candidate"])


def _another(folder: Path, card: str | None, licence: bytes) -> Path:
    """The SBOM or enrichment fragment of the same weights beside another
    licence file or card."""
    model = folder / "m"
    out = folder / f"{card or 'sbom2'}.json"
    if card is None:
        (model / "LICENSE").write_bytes(licence)
        generate_model_sbom(model, output_path=out)
    else:
        (model / "README.md").write_text(
            f"---\nlicense: {card}\n---\n", encoding="utf-8"
        )
        enrich_model(model / "m.safetensors", output_path=out)
    return out


@pytest.mark.parametrize(
    "card", ["isc", None], ids=["another-card", "another-licence-file"]
)
def test_a_later_licence_joins_the_record(tmp_path: Path, card: str | None) -> None:
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    merge_files(tmp_path, [sbom, fragment])
    merged = tmp_path / "first.json"
    merged.write_bytes((tmp_path / "merged.spdx3.json").read_bytes())
    later = _another(tmp_path, card, ISC)
    for files in itertools.permutations([merged, later]):
        graph = merge_files(tmp_path, files)
        assert _values(_records(graph, package)) == ["Apache-2.0", "ISC", "MIT"]


def test_two_merged_sboms_give_one_record(tmp_path: Path) -> None:
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    merged = []
    for number, second in enumerate([fragment, _another(tmp_path, "isc", b"")]):
        merge_files(tmp_path, [sbom, second])
        merged.append(tmp_path / f"merged{number}.json")
        merged[-1].write_bytes((tmp_path / "merged.spdx3.json").read_bytes())
    graph = merge_files(tmp_path, merged)
    assert _values(_records(graph, package)) == ["Apache-2.0", "ISC", "MIT"]


def test_an_invisible_character_does_not_lose_the_record(tmp_path: Path) -> None:
    sbom, fragment, package = _parts(tmp_path, '"ACME\\u200b"')
    expected = _one_run(tmp_path, package)
    assert len(expected) == 1
    assert _records(merge_files(tmp_path, [sbom, fragment]), package) == expected


@pytest.mark.parametrize("stated", [None, "unknown"], ids=["NOASSERTION", "word"])
def test_a_declared_non_licence_needs_no_claim(
    tmp_path: Path, stated: str | None
) -> None:
    """As a fragment of another tool, with no provenance, declares it."""
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    elements: list[dict[str, Any]] = [
        {"type": "ai_AIPackage", "spdxId": package, "name": "m"}
    ]
    target = "https://spdx.org/rdf/3.0.1/terms/ExpandedLicensing/NoAssertionLicense"
    if stated:
        target = f"{NS}#L"
        elements.append(
            {
                "type": "simplelicensing_LicenseExpression",
                "spdxId": target,
                "simplelicensing_licenseExpression": stated,
            }
        )
    elements.append(
        {
            "type": "Relationship",
            "spdxId": f"{NS}#R",
            "from": package,
            "to": [target],
            "relationshipType": "hasDeclaredLicense",
        }
    )
    other = tmp_path / "other.json"
    other.write_text(json.dumps(fragment_graph(elements, NS)), encoding="utf-8")
    graph = merge_files(tmp_path, [sbom, fragment, other])
    assert _values(_records(graph, package)) == ["Apache-2.0", "MIT"]


def test_claims_are_read_from_the_comment_too(tmp_path: Path) -> None:
    _, fragment, package = _parts(tmp_path, "apache-2.0")
    sbom = tmp_path / "comment.json"
    generate_model_sbom(
        tmp_path / "m",
        output_path=sbom,
        provenance=ProvenanceConfig(format="comment"),
    )
    found = _records(merge_files(tmp_path, [sbom, fragment]), package)
    assert len(found) == 1
    said = found[0]
    (own,) = (c for c in said["candidate"] if c["value"] == "MIT")
    assert own["source"] == "LICENSE"


def _edit(path: Path, change: Callable[[list[dict[str, Any]]], None]) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data["@graph"])
    path.write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize(
    "statement", ["Checked.", "[1]", '{"schema": "x"}'], ids=["text", "list", "other"]
)
def test_other_statements_of_the_model_are_passed_over(
    tmp_path: Path, statement: str
) -> None:
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")

    def change(graph: list[dict[str, Any]]) -> None:
        note = next(e for e in graph if e["type"] == "Annotation")
        graph.append(note | {"spdxId": f"{NS}#N", "statement": statement})

    _edit(fragment, change)
    graph = merge_files(tmp_path, [sbom, fragment])
    assert _values(_records(graph, package)) == ["Apache-2.0", "MIT"]


def test_a_claim_that_breaks_a_rule_gives_no_record_and_says_so(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")

    def change(graph: list[dict[str, Any]]) -> None:
        for note in (e for e in graph if e["type"] == "Annotation"):
            said = json.loads(note["statement"])
            claims = said.get("field", {}).get("license")
            for claim in claims if isinstance(claims, list) else [claims]:
                if claim:
                    del claim["source"]
            note["statement"] = json.dumps(said)

    _edit(fragment, change)
    graph = merge_files(tmp_path, [sbom, fragment])
    assert not _records(graph, package)
    assert "license-record-invalid" in [
        getattr(r, "pitloom_code", None) for r in caplog.records
    ]


def test_a_record_naming_a_licence_no_longer_declared_is_kept(tmp_path: Path) -> None:
    """The one that would take its place would lose that licence."""
    sbom, fragment, package = _parts(tmp_path, "apache-2.0", "MIT")

    def change(graph: list[dict[str, Any]]) -> None:
        for one in graph:
            if one["type"] == "Annotation" and '"conflict"' in one["statement"]:
                one["statement"] = one["statement"].replace("Apache-2.0", "ISC")

    _edit(fragment, change)
    graph = merge_files(tmp_path, [sbom, fragment])
    assert _values(_records(graph, package)) == ["ISC", "MIT"]


def test_a_merge_that_drops_no_conclusion_adds_no_record(tmp_path: Path) -> None:
    """Two cards that differ, and no licence file to conclude from."""
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    (tmp_path / "m" / "LICENSE").unlink()
    generate_model_sbom(tmp_path / "m", output_path=sbom)
    second = _another(tmp_path, "isc", b"")
    graph = merge_files(tmp_path, [sbom, fragment, second])
    assert len(license_targets(graph, ("hasDeclaredLicense",))) > 1
    assert not _records(graph, package)


def _kept(folder: Path, files: list[Path], name: str) -> Path:
    merge_files(folder, files)
    out = folder / name
    out.write_bytes((folder / "merged.spdx3.json").read_bytes())
    return out


def test_a_note_on_a_replaced_record_follows_it(tmp_path: Path) -> None:
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    merged = _kept(tmp_path, [sbom, fragment], "first.json")

    def change(graph: list[dict[str, Any]]) -> None:
        record = next(
            e
            for e in graph
            if e["type"] == "Annotation"
            and '"kind":"conflict"' in e["statement"]
            and e["subject"] == package
        )
        note = record | {"spdxId": f"{NS}#N", "statement": "Checked."}
        graph.append(note | {"subject": record["spdxId"]})

    _edit(merged, change)
    graph = merge_files(tmp_path, [merged, _another(tmp_path, "isc", b"")])
    assert _values(_records(graph, package)) == ["Apache-2.0", "ISC", "MIT"]
    (note,) = (e for e in graph if e.get("statement") == "Checked.")
    (record,) = (e for e in graph if e.get("spdxId") == note["subject"])
    assert record["type"] == "Annotation"
    assert '"ISC"' in record["statement"]


def test_a_part_merged_again_brings_no_partial_record_back(tmp_path: Path) -> None:
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    part = _kept(tmp_path, [sbom, fragment], "part.json")
    later = _another(tmp_path, "isc", b"")
    full = _kept(tmp_path, [part, later], "full.json")
    for files in itertools.permutations([full, part]):
        found = _records(merge_files(tmp_path, files), package)
        assert _values(found) == ["Apache-2.0", "ISC", "MIT"]
