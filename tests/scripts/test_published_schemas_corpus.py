# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The published schema of each marker accepts every statement Pitloom
writes for the content sweep's corpus and a few more fixtures, and refuses
one seeded fault of each record kind (release gate RG-S2).

The schemas are read from ``docs/provenance/``, as a consumer gets them,
and checked by ``jsonschema``. The extra fixtures give the kinds the sweep
writes none of (``conflict/2``, ``unification/2``, ``enrichment/2``); their
SBOMs are also checked as SPDX 3.

See also: ``tests/test_validator_limits.py`` (what neither validator sees)
and ``tests/scripts/test_published_claim_schemas.py``.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import copy
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core import claim as cm
from tests._author_routes import CREATED
from tests._docs_scan import REPO_ROOT
from tests._spdx3_validate import assert_spdx3_valid
from tests.core.test_fragments_unification_record import _merge, _mit_fragment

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

_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"

Statement = dict[str, Any]


def _schema_files() -> list[Path]:
    return sorted(_PUBLISHED.rglob("schema.json"))


def _validators() -> dict[str, Draft202012Validator]:
    """The validator of each published marker: the draft named here, never
    the library's choice for a schema."""
    found = {}
    for path in _schema_files():
        short = path.parent.relative_to(_PUBLISHED).as_posix()
        schema = json.loads(path.read_bytes())
        found[cm.SCHEMA_BASE + short] = Draft202012Validator(schema)
    return found


_VALIDATORS = _validators()


def _accepts(statement: Statement) -> bool:
    return bool(_VALIDATORS[statement["schema"]].is_valid(statement))


def _statements(graph: list[dict[str, Any]]) -> list[Statement]:
    return [
        json.loads(element["statement"])
        for element in graph
        if element.get("type") == "Annotation" and element["statement"].startswith("{")
    ]


def _graph(sbom: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return found


@pytest.fixture(scope="module", name="graphs")
def _graphs(tmp_path_factory: pytest.TempPathFactory) -> list[list[dict[str, Any]]]:
    """The graphs of the SBOMs of the extra fixtures: fixture projects and
    models, a project with a model and a card, and a merge."""
    tmp = tmp_path_factory.mktemp("corpus")
    sboms: list[str] = []
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(tmp)  # no [tool.pitloom] borrowed
        patch.setenv("SOURCE_DATE_EPOCH", "1714521600")
        for name in _PROJECT_NAMES:
            project = tmp / name
            shutil.copytree(_PROJECTS / name, project)
            sboms.append(
                generate_project_sbom(project, creation_metadata=CREATED, offline=True)
            )
        for name in _MODEL_FILES:
            sboms.append(generate_model_sbom(_MODELS / name, creation_metadata=CREATED))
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
    return graphs


@pytest.fixture(name="corpus")
def _corpus(graphs: list[list[dict[str, Any]]]) -> list[Statement]:
    """Every JSON statement of :func:`_graphs`."""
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


@pytest.mark.parametrize(
    "path", _schema_files(), ids=lambda path: path.parent.parent.name
)
def test_a_published_schema_is_a_draft_2020_12_schema(path: Path) -> None:
    schema = json.loads(path.read_bytes())
    assert schema["$schema"] == Draft202012Validator.META_SCHEMA["$id"]
    Draft202012Validator.check_schema(schema)


def test_the_corpus_holds_every_published_kind(corpus: list[Statement]) -> None:
    assert set(_VALIDATORS) == {cm.SCHEMA_BASE + kind for kind in _KINDS}
    assert {kind for kind in _KINDS if _of(corpus, kind)} == set(_KINDS)


def test_every_statement_meets_its_published_schema(
    corpus: list[Statement],
) -> None:
    checked = [s for s in corpus if not s["schema"].endswith("/conflict/1")]
    assert len(checked) > 50
    assert [s for s in checked if not _accepts(s)] == []


def test_every_record_of_the_sweep_corpus_meets_its_published_schema(
    content_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    """The runs of ``scripts/content_sweep`` with annotation records, at
    both details, on this tree."""
    runs_of, corpus, k = (
        content_sweep[n] for n in ("_cs_run", "_cs_corpus", "_cs_constants")
    )
    configs = tuple(c for c in k.CONFIGS if c[0].startswith("both-"))
    stage = tmp_path / "stage"
    runs = runs_of.plan(corpus.build_corpus(REPO_ROOT, stage), ["*"], configs)
    setting = runs_of.Setting(tmp_path, stage, REPO_ROOT, jobs=2, configs=configs)
    tree = content_sweep["main"].Tree("head", REPO_ROOT)
    runs_of.preflight(tree, tmp_path)
    results = runs_of.run_tree(tree, runs, setting)
    none = sorted(key for key, result in results.items() if result.sbom is None)
    assert none == [
        "model-lfs-pointer-bert-tiny/both-full",
        "model-lfs-pointer-bert-tiny/both-minimal",
    ]
    statements = [
        statement
        for result in results.values()
        if result.sbom is not None
        for statement in _statements(_graph(result.sbom.decode("utf-8")))
    ]
    held = {s["schema"].removeprefix(cm.SCHEMA_BASE) for s in statements}
    assert held >= {"fields/2", "run/1", "artifact-metadata/3"}
    assert len(statements) > 200
    assert [s for s in statements if not _accepts(s)] == []


def test_the_extra_sboms_are_valid_spdx3(
    graphs: list[list[dict[str, Any]]], tmp_path: Path
) -> None:
    for number, graph in enumerate(graphs):
        written = tmp_path / f"sbom-{number}.spdx3.json"
        document = {"@context": _CONTEXT, "@graph": graph}
        written.write_text(json.dumps(document), encoding="utf-8")
        assert_spdx3_valid(written)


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


def test_each_kind_has_a_seeded_fault() -> None:
    assert set(_FAULTS) == set(_KINDS)


@pytest.mark.parametrize("kind", _KINDS)
def test_a_seeded_fault_is_refused(corpus: list[Statement], kind: str) -> None:
    statement = copy.deepcopy(_of(corpus, kind)[0])
    assert _accepts(statement)
    _FAULTS[kind](statement)
    assert not _accepts(statement)
