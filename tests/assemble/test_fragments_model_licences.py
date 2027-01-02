# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment that declares a licence for a model Pitloom concluded one for:
none is concluded when the two differ, in any order of the documents.

See also: tests/assemble/test_fragments_concluded.py (a fragment that
concludes one), tests/assemble/test_model_card_licence.py (the fragment of
``loom enrich`` and its record).
"""

from __future__ import annotations

import itertools
import json
import logging
from dataclasses import replace
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import enrich_model, generate_model_sbom
from pitloom.assemble.spdx3._fragments_model_licences import (
    models_that_differ,
    refusals_of,
)
from pitloom.assemble.spdx3._provenance_comment import SOURCE_OUTCOME_COMMENT_PREFIX
from pitloom.core import claim as cm
from pitloom.core.provenance import ProvenanceConfig
from pitloom.extract._license_texts_held import FILE_CAP, PACKAGE_CAP
from pitloom.extract._model_licence_conflict import leaves_open
from pitloom.messages.files import Cap
from tests._code_records import coded
from tests._license_graph import license_targets
from tests._root_licence import MIT_TEXT, graph_of_sbom
from tests._symlink import CAN_SYMLINK
from tests._wheel_models import safetensors_bytes

from .fragment_licences_shared import concluding, merge_files

pytestmark = pytest.mark.platform  # files written, read and merged

_CODE = "license-conflict/fragment"


def _parts(folder: Path, card: str, own: str | None = None) -> tuple[Path, Path, str]:
    """The SBOM of a model folder that concludes MIT, by its LICENSE (*own*: or
    the model file), the enrichment fragment of its *card*, and the model's id."""
    pytest.importorskip("safetensors")
    model = folder / "m"
    model.mkdir()
    stated = {} if own is None else {"modelspec.license": own}
    weights = model / "m.safetensors"
    weights.write_bytes(safetensors_bytes(metadata={"k": "v", **stated}))
    (model / "LICENSE").write_bytes(MIT_TEXT)
    (model / "README.md").write_text(f"---\nlicense: {card}\n---\n", encoding="utf-8")
    sbom, fragment = folder / "base.json", folder / "fragment.json"
    generate_model_sbom(model, output_path=sbom)
    enrich_model(weights, output_path=fragment)
    graph = merge_files(folder, [sbom])
    assert license_targets(graph, ("hasConcludedLicense",)) == ["MIT"]
    (package,) = (e["spdxId"] for e in graph if e["type"] == "ai_AIPackage")
    return sbom, fragment, package


@pytest.mark.parametrize("own", [None, "MIT"], ids=["silent", "stating"])
@pytest.mark.parametrize(
    ("card", "differs"),
    [
        ("apache-2.0", True),
        ("[mit, isc]", True),
        ("Acme Terms", True),
        ("none", True),
        ("mit", False),
        ("'MIT OR Apache-2.0'", False),
        ("other", False),  # a placeholder states no licence
    ],
)
def test_a_card_that_differs_leaves_none_concluded(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    own: str | None,
    card: str,
    differs: bool,
) -> None:
    sbom, fragment, package = _parts(tmp_path, card, own)
    for files in itertools.permutations([sbom, fragment]):
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="pitloom"):
            graph = merge_files(tmp_path, files)
        assert "MIT" in license_targets(graph, ("hasDeclaredLicense",))
        left = license_targets(graph, ("hasConcludedLicense",))
        assert left == ([] if differs else ["MIT"])
        assert [m for c, m in coded(caplog) if c == _CODE] == [
            f"Merge: ELEMENT={package}: licence concluded by Pitloom dropped, as "
            "another document states one that differs; each is declared, none "
            "concluded; dropped 'MIT'"
        ] * differs
        # the claim of the conclusion goes with it
        rules = [e for e in graph if "sole-statement" in e.get("statement", "")]
        assert not (differs and rules)


@pytest.mark.parametrize("own", [None, "MIT"], ids=["silent", "stating"])
def test_one_run_records_what_a_merge_does(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, own: str | None
) -> None:
    """A card that lists two licences, one of them that of the licence file."""
    sbom, fragment, _ = _parts(tmp_path, "[mit, isc]", own)
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        whole = graph_of_sbom(generate_model_sbom(tmp_path / "m", enrich=True))
    if own is None:  # else the fragment has said it
        assert "license-conflict/license-file" in [c for c, _ in coded(caplog)]
    found = []
    for graph in (whole, merge_files(tmp_path, [sbom, fragment])):
        assert sorted(license_targets(graph, ("hasDeclaredLicense",))) == ["ISC", "MIT"]
        assert not license_targets(graph, ("hasConcludedLicense",))
        (record,) = (
            said
            for e in graph
            if (said := json.loads(e.get("statement") or "{}")).get("kind")
            == "conflict"
        )
        values = [(c["value"], c["status"]) for c in record["candidate"]]
        found.append((values, record["grade"], record["no_conclusion"]))
    assert found[0] == found[1]


def test_the_authors_conclusion_stands_beside_a_card_that_differs(
    tmp_path: Path,
) -> None:
    sbom, fragment, package = _parts(tmp_path, "apache-2.0")
    author = concluding(tmp_path, package, "ISC")
    text = author.read_text(encoding="utf-8").replace(
        "software_Package", "ai_AIPackage"
    )
    author.write_text(text.replace('"demo"', '"m"'), encoding="utf-8")
    for files in itertools.permutations([sbom, fragment, author]):
        graph = merge_files(tmp_path, files)
        assert license_targets(graph, ("hasConcludedLicense",)) == ["ISC"]


@pytest.mark.parametrize(
    "text",
    [MIT_TEXT.replace(b"free of charge", b"for a fee"), b"Acme terms. " * 30],
    ids=["changed", "own"],
)
def test_a_conclusion_that_one_document_refused_does_not_come_back(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, text: bytes
) -> None:
    """One SBOM of a model with its licence files, one of its file alone."""
    _, _, package = _parts(tmp_path, "mit", "MIT")
    (tmp_path / "m" / "LICENSE").write_bytes(text)
    parts = tmp_path / "folder.json", tmp_path / "file.json"
    for part, source in zip(parts, ("m", "m/m.safetensors"), strict=True):
        generate_model_sbom(tmp_path / source, output_path=part)
    alone = merge_files(tmp_path, [parts[1]])
    assert license_targets(alone, ("hasConcludedLicense",)) == ["MIT"]
    author = concluding(tmp_path, package, "ISC")
    said = author.read_text(encoding="utf-8").replace(
        "software_Package", "ai_AIPackage"
    )
    author.write_text(said.replace('"demo"', '"m"'), encoding="utf-8")
    for files in itertools.permutations(parts):
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="pitloom"):
            graph = merge_files(tmp_path, files)
        assert license_targets(graph, ("hasDeclaredLicense",)) == ["MIT"]
        assert not license_targets(graph, ("hasConcludedLicense",))
        assert [m for c, m in coded(caplog) if c == _CODE] == [
            f"Merge: ELEMENT={package}: licence concluded by Pitloom dropped, as "
            "another document concludes none and says why; dropped 'MIT'"
        ]
        graph = merge_files(tmp_path, [*files, author])
        assert license_targets(graph, ("hasConcludedLicense",)) == ["ISC"]


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
def test_a_licence_file_outside_refuses_no_conclusion(tmp_path: Path) -> None:
    """The model's SBOM states none, the card's fragment does."""
    _parts(tmp_path, "mit", None)
    (tmp_path / "LICENSE").write_bytes(MIT_TEXT)
    licence = tmp_path / "m" / "LICENSE"
    licence.unlink(missing_ok=True)
    licence.symlink_to(Path("../LICENSE"))
    parts = tmp_path / "plain.json", tmp_path / "card.json"
    generate_model_sbom(tmp_path / "m", output_path=parts[0])
    generate_model_sbom(tmp_path / "m", output_path=parts[1], enrich=True)
    for files in itertools.permutations(parts):
        graph = merge_files(tmp_path, files)
        assert license_targets(graph, ("hasConcludedLicense",)) == ["MIT"]


_CHANGED = MIT_TEXT.replace(b"free of charge", b"for a fee")


@pytest.mark.parametrize("form", ["annotation", "comment", "both"])
@pytest.mark.parametrize(
    ("own", "text", "refused"),
    [
        ("MIT", _CHANGED, True),
        ("MIT", b"Acme terms. " * 30, True),
        (None, _CHANGED, True),  # which declares none
        (None, b"Copyright 2024 Acme\n", False),
        (None, b"MIT terms " * 120_000, True),  # over the cap, not read
    ],
    ids=["changed", "own", "silent-changed", "silent-notice", "silent-over-cap"],
)
def test_a_refusal_is_read_from_each_form_of_provenance(
    tmp_path: Path, form: str, own: str | None, text: bytes, refused: bool
) -> None:
    _, fragment, _ = _parts(tmp_path, "mit", own)
    (tmp_path / "m" / "LICENSE").write_bytes(text)
    kept = ProvenanceConfig(format=form)
    refusing, alone = tmp_path / "folder.json", tmp_path / "file.json"
    generate_model_sbom(tmp_path / "m", output_path=refusing, provenance=kept)
    (tmp_path / "m" / "LICENSE").write_bytes(MIT_TEXT)
    generate_model_sbom(tmp_path / "m", output_path=alone, provenance=kept)
    for files in itertools.permutations([refusing, alone, fragment]):
        graph = merge_files(tmp_path, files)
        left = license_targets(graph, ("hasConcludedLicense",))
        assert left == ([] if refused else ["MIT"])


@pytest.mark.parametrize(
    ("outcome", "refused"),
    [
        ("Source: LICENSE | Kind: package-file | Outcome: inconclusive", False),
        ("no outcome", False),
        (
            "Source: LICENSE | Kind: package-file | Outcome: inconclusive | "
            "Reason: near-miss",
            True,
        ),
    ],
    ids=["other-reason", "not-readable", "changed-text"],
)
def test_only_an_outcome_that_can_be_read_refuses(outcome: str, refused: bool) -> None:
    model = spdx3.ai_AIPackage()
    model.spdxId = "https://example.org/m"
    model.comment = SOURCE_OUTCOME_COMMENT_PREFIX + outcome
    assert refusals_of([model]) == ([model] if refused else [])


@pytest.mark.parametrize(
    ("said", "refused"),
    [
        ("LICENSE | Kind: package-file | Outcome: refused | Reason: x", True),
        ("LICENSE | Kind: pointer | Outcome: refused | Reason: lfs-pointer", True),
        ("LICENSE | Kind: package-file | Outcome: failed | Reason: x", True),
        # with no LicenseID database, no file tells its licence
        (
            "LICENSE | Kind: package-file | Outcome: failed | Reason: tool-missing",
            False,
        ),
        (
            "LICENSE | Kind: package-file | Outcome: refused | Reason: outside-project",
            False,
        ),
        ("README.md | Kind: card | Outcome: refused | Reason: outside-project", True),
        ("README.md | Kind: card | Outcome: failed | Reason: source-malformed", True),
        ("README.md | Kind: card | Outcome: refused | Reason: x", True),
        # a value that names no licence
        ("README.md | Kind: card | Outcome: inconclusive | Reason: x", False),
        ("config.json | Kind: repository | Outcome: failed | Reason: x", False),
    ],
)
def test_a_file_or_card_that_was_not_read_refuses(said: str, refused: bool) -> None:
    model = spdx3.ai_AIPackage()
    model.spdxId = "https://example.org/m"
    model.comment = f"{SOURCE_OUTCOME_COMMENT_PREFIX}Source: {said}"
    assert refusals_of([model]) == ([model] if refused else [])


@pytest.mark.parametrize("cap", [FILE_CAP, PACKAGE_CAP], ids=["file", "package"])
def test_a_comparison_that_stops_at_a_cap_refuses_a_declared_licence(cap: Cap) -> None:
    source = cm.SourceRef(label="LICENSE", kind=cm.KIND_PACKAGE_FILE)
    stopped = cm.SourceOutcome(source=source, outcome=cm.OUTCOME_REFUSED, note=cap.note)
    assert leaves_open(stopped, declares=True)
    assert not leaves_open(stopped, declares=False)
    # a file that was not read is a reason in either case
    assert leaves_open(replace(stopped, note=None), declares=False)


_MODEL, _LICENCE, _MIT, _ACME = (f"https://e.org/{n}" for n in ("m", "l", "t", "a"))


def _wrapper(*values: str | None) -> spdx3.simplelicensing_LicenseExpression:
    """An expression whose reference is mapped once for each of *values*."""
    return spdx3.simplelicensing_LicenseExpression(
        spdxId=_LICENCE,
        simplelicensing_licenseExpression="LicenseRef-x",
        simplelicensing_customIdToUri=[
            spdx3.DictionaryEntry(key="LicenseRef-x", value=value)
            if value
            else spdx3.DictionaryEntry(key="LicenseRef-x")
            for value in values
        ],
    )


@pytest.mark.parametrize(
    ("licence", "differs"),
    [
        (_wrapper(_MIT), False),
        (_wrapper(_MIT, _MIT), False),
        (_wrapper(_MIT, None), False),
        (_wrapper(_MIT, _ACME), True),
        (_wrapper(_ACME, _MIT), True),
        # one that cannot be read
        (_wrapper(None), True),
        (_wrapper("https://e.org/gone"), True),
        (None, True),
        (spdx3.expandedlicensing_CustomLicense(spdxId=_LICENCE), True),
        # one that states nothing
        (spdx3.simplelicensing_SimpleLicensingText(spdxId=_LICENCE), False),
    ],
    ids="one twice and-none two swapped none gone absent class empty".split(),
)
def test_a_licence_as_another_tool_writes_it(
    licence: spdx3.SHACLObject | None, differs: bool
) -> None:
    by_id: dict[str, spdx3.SHACLObject] = {_MODEL: spdx3.ai_AIPackage(spdxId=_MODEL)}
    for spdx_id, text in ((_MIT, MIT_TEXT.decode()), (_ACME, "Acme terms")):
        by_id[spdx_id] = spdx3.simplelicensing_SimpleLicensingText(
            spdxId=spdx_id, simplelicensing_licenseText=text
        )
    if licence is not None:
        by_id[_LICENCE] = licence
    declares = spdx3.Relationship(
        spdxId="https://e.org/r",
        from_=_MODEL,
        relationshipType=spdx3.RelationshipType.hasDeclaredLicense,
        to=[_LICENCE],
    )
    found = models_that_differ([declares], by_id, {_MODEL: ["MIT"]})
    assert found == ({_MODEL} if differs else set())


@pytest.mark.parametrize("values", ["same", "two", "none", "gone"])
def test_a_fragment_that_maps_a_reference_oddly_is_merged(
    tmp_path: Path, values: str
) -> None:
    sbom, fragment, _ = _parts(tmp_path, "Acme Terms")
    data = json.loads(fragment.read_text(encoding="utf-8"))
    (entries,) = (
        e["simplelicensing_customIdToUri"]
        for e in data["@graph"]
        if e.get("simplelicensing_customIdToUri")
    )
    other = {**entries[0], "value": "https://e.org/gone"}
    if values == "same":
        entries.append(dict(entries[0]))
    elif values == "two":
        entries.append(other)
    elif values == "gone":
        entries[:] = [other]
    else:
        del entries[0]["value"]
    fragment.write_text(json.dumps(data), encoding="utf-8")
    for files in itertools.permutations([sbom, fragment]):
        graph = merge_files(tmp_path, files)
        assert not license_targets(graph, ("hasConcludedLicense",))
