# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The element ids and ``Annotation-n`` counters of a model's SBOM are the
ones ``main`` wrote before the model readers wrote claims: the output
change moves no id.

How the pinned ids were produced (and are redone): ``git archive
origin/main src`` of ``main`` 3fcefee9 (also a4b5c845, the same ids)
extracted to a scratch folder, then, with ``PYTHONPATH`` that folder's
``src``, ``generate_model_sbom(<fixture>, creation_metadata=
CreationMetadata(creation_datetime="2026-01-01T00:00:00Z"))`` for each
fixture below, and the ``spdxId`` (else ``@id``) of each graph item in
order.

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
    "#Annotation-1",
    "#Annotation-2",
    "#Annotation-run-1",
    "#SoftwareAgent-1",
    "#Tool-1",
)


@pytest.mark.parametrize(
    ("fixture", "namespace", "name"),
    [
        (
            "gguf/stories260K.gguf",
            "llama-b53e9a01-56ba-5c33-a348-a7e135d058b5",
            "llama",
        ),
        (
            "crfsuite/minimal.model",
            "minimal-e5205f5e-1fbe-5b8f-89a0-0e91391209d0",
            "minimal",
        ),
    ],
)
def test_the_ids_are_main_s(fixture: str, namespace: str, name: str) -> None:
    path = _MODELS / fixture
    if not path.is_file():
        pytest.skip(f"{fixture} is not on disk")
    graph = json.loads(generate_model_sbom(path, creation_metadata=_FIXED))["@graph"]
    base = f"https://spdx.org/spdxdocs/{namespace}"
    expected = ["_:CreationInfo0", *(base + i.format(name=name) for i in _IDS)]
    assert [e.get("spdxId", e.get("@id")) for e in graph] == expected
