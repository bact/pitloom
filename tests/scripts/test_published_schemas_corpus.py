# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The published schema of each marker accepts every statement Pitloom
writes for a corpus of the repository's own fixtures, and refuses one
seeded fault of each record kind (release gate RG-S2).

The schemas are read from ``docs/provenance/``, as a consumer gets them.
They are checked by the tests' own validator of the keywords the generator
writes (no JSON Schema library is a dependency of the tests).

See also: ``tests/scripts/test_claim_schemas_sbom.py`` and
``tests/scripts/test_published_claim_schemas.py``.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import copy
import json
import os
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core import claim as cm
from tests._author_routes import CREATED
from tests._docs_scan import REPO_ROOT
from tests.core.test_fragments_unification_record import _merge, _mit_fragment
from tests.scripts._json_schema_subset import valid

pytestmark = pytest.mark.platform  # it writes projects and reads files

_PUBLISHED = REPO_ROOT / "docs" / "provenance"
_FIXTURES = REPO_ROOT / "tests" / "fixtures"
_MODELS = _FIXTURES / "aimodels"
_PROJECTS = _FIXTURES / "projects"
_PROJECT_NAMES = (
    "sampleproject-hatchling",
    "sampleproject-setuptools",
    "setuptools-conflict",
    "setuptools-installed-conflict",
    "dependency-pin-conflict",
)
_MODEL_FILES = (
    "safetensors/phi-tiny-random.safetensors",
    "gguf/stories260K.gguf",
    "onnx/linear-classifier-ml.onnx",
    "pytorch_pt2/example-model.pt2",
    "numpy/example-model-bundle.npz",
    "hdf5/example-model.h5",
)

_CARD = """\
---
license: mit
base_model: [org/a, org/b]
datasets: [squad, "https://huggingface.co/datasets/org/d"]
---
"""

_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"
license = "MIT"
"""

Statement = dict[str, Any]


def _schema(marker: str) -> dict[str, Any]:
    path = _PUBLISHED / marker.removeprefix(cm.SCHEMA_BASE) / "schema.json"
    found: dict[str, Any] = json.loads(path.read_bytes())
    return found


def _accepts(statement: Statement) -> bool:
    schema = _schema(statement["schema"])
    return valid(schema, statement, schema)


def _statements(graph: list[dict[str, Any]]) -> list[Statement]:
    return [
        json.loads(element["statement"])
        for element in graph
        if element.get("type") == "Annotation"
        and element["statement"].startswith("{")
    ]


def _graph(sbom: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return found


@pytest.fixture(scope="module", name="corpus")
def _corpus(tmp_path_factory: pytest.TempPathFactory) -> list[Statement]:
    """Every JSON statement of the SBOMs of the corpus: fixture projects
    and models, a project with a model and a card, and a merge."""
    tmp = tmp_path_factory.mktemp("corpus")
    sboms: list[str] = []
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(tmp)  # no [tool.pitloom] borrowed
        patch.setenv("SOURCE_DATE_EPOCH", "1714521600")
        for name in _PROJECT_NAMES:
            project = tmp / name
            shutil.copytree(_PROJECTS / name, project)
            sboms.append(
                generate_project_sbom(
                    project, creation_metadata=CREATED, offline=True
                )
            )
        for name in _MODEL_FILES:
            sboms.append(
                generate_model_sbom(
                    _MODELS / name, creation_metadata=CREATED, offline=True
                )
            )
        carded = tmp / "carded"
        (carded / "demo").mkdir(parents=True)
        (carded / "demo" / "__init__.py").write_text("", encoding="utf-8")
        (carded / "pyproject.toml").write_text(_PYPROJECT, encoding="utf-8")
        (carded / "demo" / "README.md").write_text(_CARD, encoding="utf-8")
        shutil.copyfile(
            _MODELS / "safetensors/phi-tiny-random.safetensors",
            carded / "demo" / "model.safetensors",
        )
        sboms.append(
            generate_project_sbom(
                carded, creation_metadata=CREATED, offline=True, enrich=True
            )
        )
        graphs = [_graph(sbom) for sbom in sboms]
        merged = tmp / "merged"
        merged.mkdir()
        fragments = {f"{n}.spdx3.json": _mit_fragment(n) for n in ("a", "b")}
        graphs.append(_merge(merged, fragments))
    return [statement for graph in graphs for statement in _statements(graph)]


#: The kinds the corpus must hold, each with its marker; ``conflict/1`` has
#: no schema (see ``tests/scripts/test_published_claim_schemas.py``).
_KINDS = (
    "fields/2",
    "run/1",
    "conflict/2",
    "unification/2",
    "enrichment/2",
    "artifact-metadata/3",
)


def _of(corpus: list[Statement], short: str) -> list[Statement]:
    return [s for s in corpus if s["schema"] == cm.SCHEMA_BASE + short]


def test_the_corpus_holds_every_published_kind(corpus: list[Statement]) -> None:
    published = {
        os.fspath(path.parent.relative_to(_PUBLISHED)).replace(os.sep, "/")
        for path in _PUBLISHED.rglob("schema.json")
    }
    assert published == set(_KINDS)
    assert {kind for kind in _KINDS if _of(corpus, kind)} == set(_KINDS)


def test_every_statement_meets_its_published_schema(
    corpus: list[Statement],
) -> None:
    checked = [s for s in corpus if not s["schema"].endswith("/conflict/1")]
    assert len(checked) > 50
    assert [s for s in checked if not _accepts(s)] == []


def _first_claim(statement: Statement) -> dict[str, Any]:
    claim = next(iter(statement["field"].values()))
    found: dict[str, Any] = claim[0] if isinstance(claim, list) else claim
    return found


#: One fault of each kind, each a thing its writer must never do.
_FAULTS: dict[str, Callable[[Statement], None]] = {
    "fields/2": lambda s: _first_claim(s).update(asserter="Not A Word"),
    "run/1": lambda s: s.update(another=1),
    "conflict/2": lambda s: s.pop("field"),
    "unification/2": lambda s: s.update(fragment="a.spdx3.json"),
    "enrichment/2": lambda s: _first_claim(s).pop("value"),
    "artifact-metadata/3": lambda s: s.update(another=1),
}


@pytest.mark.parametrize("kind", _KINDS)
def test_a_seeded_fault_is_refused(corpus: list[Statement], kind: str) -> None:
    statement = copy.deepcopy(_of(corpus, kind)[0])
    assert _accepts(statement)
    _FAULTS[kind](statement)
    assert not _accepts(statement)
