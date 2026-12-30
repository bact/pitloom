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
import logging
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import enrich_model, generate_model_sbom
from pitloom.assemble.spdx3._fragments_model_licences import models_that_differ
from tests._code_records import coded
from tests._license_graph import license_targets
from tests._root_licence import MIT_TEXT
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


@pytest.mark.parametrize("kind", ["absent", "custom", "text"])
def test_a_licence_that_states_nothing_to_compare_never_differs(kind: str) -> None:
    """One in no document given, or of a class that Pitloom does not read."""
    model = spdx3.ai_AIPackage(spdxId="https://e.org/m")
    by_id: dict[str, spdx3.SHACLObject] = {"https://e.org/m": model}
    licence = "https://e.org/l"
    if kind == "custom":
        by_id[licence] = spdx3.expandedlicensing_CustomLicense(
            spdxId=licence, simplelicensing_licenseText="Acme"
        )
    elif kind == "text":
        by_id[licence] = spdx3.simplelicensing_SimpleLicensingText(
            spdxId=licence, simplelicensing_licenseText="Acme"
        )
    declares = spdx3.Relationship(
        spdxId="https://e.org/r",
        from_="https://e.org/m",
        relationshipType=spdx3.RelationshipType.hasDeclaredLicense,
        to=[licence],
    )
    found = models_that_differ([declares], by_id, {"https://e.org/m": ["MIT"]})
    assert found == ({"https://e.org/m"} if kind == "text" else set())
