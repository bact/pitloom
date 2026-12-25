# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The element ids of a model's SBOM, as literals: an id is an output, and a
change of what a reader writes moves none.

The namespaces take in the file's SHA-256 (0.26.0); the ids of the Annotations
say their kind.

See also: working-docs/design/provenance-taxonomy/wiring-step-3/output-change.md
(the sweep, which compares every fixture's ids).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core.creation import CreationMetadata

pytestmark = pytest.mark.platform  # model files read

_MODELS = Path(__file__).parents[2] / "fixtures" / "aimodels"
_FIXED = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
_IDS = (
    "",
    "#Sbom-1",
    "#AIPackage-{name}-1",
    "#Annotation-artifact-metadata-1",
    "#Annotation-fields-1",
    "#Annotation-run-1",
    "#SoftwareAgent-1",
    "#Tool-1",
)


@pytest.mark.parametrize(
    ("fixture", "namespace", "name"),
    [
        (
            "gguf/stories260K.gguf",
            "llama-bd7306e5-bc70-53d4-ad54-12aee82e24f2",
            "llama",
        ),
        (
            "crfsuite/minimal.model",
            "minimal-d7dbabd1-28c6-5c46-8c81-788778f9fe1e",
            "minimal",
        ),
    ],
)
def test_the_ids_are_these(fixture: str, namespace: str, name: str) -> None:
    path = _MODELS / fixture
    if not path.is_file():
        pytest.skip(f"{fixture} is not on disk")
    graph = json.loads(generate_model_sbom(path, creation_metadata=_FIXED))["@graph"]
    base = f"https://spdx.org/spdxdocs/{namespace}"
    expected = ["_:CreationInfo0", *(base + i.format(name=name) for i in _IDS)]
    assert [e.get("spdxId", e.get("@id")) for e in graph] == expected
