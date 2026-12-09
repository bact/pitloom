# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The type of an ONNX model, written only when observed (wiring step 3,
claim O12; OP10 ruled B): a graph whose model operators are all of one
``ai.onnx.ml`` kind, with nothing else but preparation nodes, gives the
type, with a claim at the first model node; any other graph has no type
and no entry. The generated fixture ``linear-classifier-ml.onnx`` is held
to its generator's bytes.

See also: test_onnx_tensors.py (a graph with no such operator),
test_model_reader_claims_onnx.py (the reader's other claims) and
tests/fixtures/aimodels/onnx/generate_fixtures.py.
"""

from __future__ import annotations

import runpy
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest

from pitloom.core import claim as cm
from pitloom.extract.ai_model.onnx import read_onnx
from pitloom.extract.ai_model.onnx_type import (
    ONNX_ML_PROCESSING,
    ONNX_ML_TYPES,
    STRUCTURE_ONLY,
)
from tests.extract.ai_model.claim_spy import claim_of, spy_claims

onnx = pytest.importorskip("onnx")
helper = onnx.helper

pytestmark = pytest.mark.platform  # model files written and read

_ML = "ai.onnx.ml"
_FIXTURES = Path(__file__).parents[2] / "fixtures" / "aimodels" / "onnx"
_FIXTURE = _FIXTURES / "linear-classifier-ml.onnx"
_FIELD = "type_of_model"

#: Operator -> the type word: the table of the user page
#: (docs/ai-model-formats-fields.md, note 17), spelt out here.
_TABLE = {
    "LinearClassifier": "linear model",
    "LinearRegressor": "linear model",
    "SVMClassifier": "support vector machine",
    "SVMRegressor": "support vector machine",
    "TreeEnsemble": "tree ensemble",
    "TreeEnsembleClassifier": "tree ensemble",
    "TreeEnsembleRegressor": "tree ensemble",
}


def _save(path: Path, *nodes: tuple[str, str]) -> Path:
    """An ONNX file whose graph is a chain of *nodes*, each ``(operator,
    domain)``, in that order. Not a model a runtime could run: the reader
    looks at each node's domain and operator only."""
    tensor = helper.make_tensor_value_info
    made = [
        helper.make_node(op, [f"t{i}"], [f"t{i + 1}"], domain=domain)
        for i, (op, domain) in enumerate(nodes)
    ]
    graph = helper.make_graph(
        made,
        "net",
        [tensor("t0", onnx.TensorProto.FLOAT, [1])],
        [tensor(f"t{len(nodes)}", onnx.TensorProto.FLOAT, [1])],
    )
    onnx.save(helper.make_model(graph), str(path))
    return path


def _claim_string(label: str, index: int) -> str:
    """Claim O12 as written, each facet spelt out."""
    return " | ".join(
        [
            f"Source: {label}",
            "Kind: artifact-content",
            f"Location: /graph/node/{index}/op_type",
            "Asserter: sbom-tool",
            "Method: derived",
            "Technique: code-lookup",
            "Basis: measured",
        ]
    )


def test_the_claim_of_a_type_read_from_an_operator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Claim O12, facet by facet: the model file as read, the node's
    ``op_type`` as a real pointer, ``sbom-tool``, ``derived``,
    ``code-lookup``, ``measured``; no tool, note or change; and the claim
    passes the claim model's rules."""
    seen = spy_claims(monkeypatch)
    meta = read_onnx(_save(tmp_path / "m.onnx", ("LinearRegressor", _ML)))
    assert meta.type_of_model == "linear model"
    assert meta.provenance[_FIELD] == _claim_string("m.onnx", 0)
    claim = claim_of(seen, _FIELD)  # one claim, no claim problems
    assert claim.source == cm.SourceRef(
        label="m.onnx", kind="artifact-content", location="/graph/node/0/op_type"
    )
    assert claim.asserter == "sbom-tool"
    assert claim.method == "derived"
    assert claim.technique == "code-lookup"
    assert claim.basis == "measured"
    assert (claim.tool, claim.note, claim.change) == (None, None, None)


@pytest.mark.parametrize(("operator", "word"), sorted(_TABLE.items()))
def test_each_operator_of_the_table_gives_its_word(
    tmp_path: Path, operator: str, word: str
) -> None:
    """The whole table, as the user page shows it; the location is the
    node's index in ``graph.node``, here after one structure-only node."""
    path = _save(tmp_path / "m.onnx", ("Identity", ""), (operator, _ML))
    meta = read_onnx(path)
    assert meta.type_of_model == word
    assert meta.provenance[_FIELD] == _claim_string("m.onnx", 1)


@pytest.mark.parametrize(
    ("nodes", "word", "index"),
    [
        ((("LinearClassifier", _ML), ("ZipMap", _ML)), "linear model", 0),
        ((("Scaler", _ML), ("SVMClassifier", _ML)), "support vector machine", 1),
        # one word from two operators
        ((("LinearClassifier", _ML), ("LinearRegressor", _ML)), "linear model", 0),
        # structure-only nodes of the default domain, in both spellings
        (
            (
                ("Cast", ""),
                ("Concat", "ai.onnx"),
                ("TreeEnsembleClassifier", _ML),
                ("ArgMax", ""),
            ),
            "tree ensemble",
            2,
        ),
    ],
    ids=["model-then-zipmap", "scaler-then-model", "one-word", "structure"],
)
def test_one_kind_with_preparation_gives_the_type(
    tmp_path: Path, nodes: tuple[tuple[str, str], ...], word: str, index: int
) -> None:
    """Every model node of one word and every other node a preparation
    node: the type, with the claim at the first model node."""
    meta = read_onnx(_save(tmp_path / "m.onnx", *nodes))
    assert meta.type_of_model == word
    assert meta.provenance[_FIELD] == _claim_string("m.onnx", index)


@pytest.mark.parametrize(
    "nodes",
    [
        # no node at all
        (),
        # only preparation nodes: no model node
        (("Scaler", _ML),),
        (("Normalizer", _ML), ("ZipMap", _ML)),
        (("Identity", ""), ("Reshape", "")),
        # a model node beside a node of any other operator (ruled B)
        (("Relu", ""), ("LinearRegressor", _ML)),
        (("Relu", ""), ("Identity", _ML), ("Relu", ""), ("LinearRegressor", _ML)),
        (("LinearRegressor", _ML), ("MatMul", "")),
        # two kinds of model, in either order
        (("TreeEnsembleClassifier", _ML), ("LinearClassifier", _ML)),
        (("SVMClassifier", _ML), ("TreeEnsemble", _ML)),
        # a blank operator names nothing, and is other
        (("", _ML),),
        (("LinearClassifier", _ML), ("", _ML)),
        # an ML operator no release defines: other, no guess from its name
        (("NeuralNetworkClassifier", _ML),),
        (("LinearClassifier", _ML), ("NeuralNetworkClassifier", _ML)),
        # the table's operator name in another domain is another operator
        (("LinearClassifier", ""),),
        (("TreeEnsemble", "com.example"),),
        # a structure-only name in a custom domain (a local function) is other
        (("LinearClassifier", _ML), ("Identity", "com.example")),
        # the domain is compared whole and as written
        (("SVMClassifier", "ai.onnx.ml.extra"),),
        (("SVMClassifier", "AI.ONNX.ML"),),
        (("LinearClassifier", _ML), ("Identity", "AI.ONNX")),
        # the operator is compared whole and as written
        (("linearclassifier", _ML),),
        (("LinearClassifier", _ML), ("identity", "")),
    ],
    ids=[
        "no-node",
        "scaler",
        "two-preparation",
        "structure-only",
        "relu-then-model",
        "after-others",
        "model-then-matmul",
        "tree-then-linear",
        "svm-then-tree",
        "blank-operator",
        "model-and-blank",
        "undefined",
        "model-and-undefined",
        "default-domain",
        "other-domain",
        "custom-identity",
        "longer-domain",
        "domain-case",
        "default-domain-case",
        "operator-case",
        "structure-case",
    ],
)
def test_no_type_and_no_entry_unless_one_kind_alone(
    tmp_path: Path, nodes: tuple[tuple[str, str], ...]
) -> None:
    """Each half of the rule failing alone: no model node; a node that is
    neither a model nor a preparation node; two type words. None gives a
    type, a guess or an entry."""
    meta = read_onnx(_save(tmp_path / "m.onnx", *nodes))
    assert meta.type_of_model is None
    assert _FIELD not in meta.provenance


@pytest.mark.parametrize("operator", ["If", "Identity"])
def test_a_node_with_a_subgraph_is_other(tmp_path: Path, operator: str) -> None:
    """A node holding a graph attribute (an ``If`` branch; the same
    attribute on a structure-only operator) is other: subgraphs are not
    walked. Without the attribute, ``Identity`` is structure-only (see the
    table test above)."""
    tensor = helper.make_tensor_value_info
    body = helper.make_graph(
        [], "body", [], [tensor("t0", onnx.TensorProto.FLOAT, [1])]
    )
    graph = helper.make_graph(
        [
            helper.make_node(operator, ["t0"], ["t1"], then_branch=body),
            helper.make_node("LinearClassifier", ["t1"], ["t2"], domain=_ML),
        ],
        "net",
        [tensor("t0", onnx.TensorProto.FLOAT, [1])],
        [tensor("t2", onnx.TensorProto.FLOAT, [1])],
    )
    path = tmp_path / "m.onnx"
    onnx.save(helper.make_model(graph), str(path))
    meta = read_onnx(path)
    assert meta.type_of_model is None
    assert _FIELD not in meta.provenance


def test_the_structure_only_list_is_of_default_domain_operators() -> None:
    """Drift guard: each structure-only name is an operator the installed
    ``onnx`` defines in the default domain (a typing slip would make a
    graph that uses it lose its type)."""
    defined = {
        schema.name
        for schema in onnx.defs.get_all_schemas_with_history()
        if schema.domain == ""
    }
    assert STRUCTURE_ONLY <= defined


def test_every_operator_of_the_table_is_an_onnx_ml_operator() -> None:
    """Drift guard: each name in the table is an operator the installed
    ``onnx`` defines in ``ai.onnx.ml`` (a typing slip would never match)."""
    defined = {
        schema.name
        for schema in onnx.defs.get_all_schemas_with_history()
        if schema.domain == _ML
    }
    assert set(_TABLE) <= defined


def test_the_table_here_is_the_reader_s_table() -> None:
    """Drift guard, the other direction: a row added to (or dropped from)
    the reader's table alone fails here, so the user page's table, spelt
    out in :data:`_TABLE`, cannot fall behind the reader."""
    assert dict(ONNX_ML_TYPES) == _TABLE


def test_every_other_onnx_ml_operator_gives_no_type(tmp_path: Path) -> None:
    """Each operator the installed ``onnx`` defines in ``ai.onnx.ml`` and
    the table leaves out (``Binarizer``, ``OneHotEncoder``, ``ZipMap``,
    ...: pre- and post-processing) gives no type and no entry."""
    outside = sorted(
        {
            schema.name
            for schema in onnx.defs.get_all_schemas_with_history()
            if schema.domain == _ML
        }
        - set(_TABLE)
    )
    assert "OneHotEncoder" in outside  # the set read is not empty
    assert set(outside) == ONNX_ML_PROCESSING  # the reader's list, exactly
    for operator in outside:
        meta = read_onnx(_save(tmp_path / f"{operator}.onnx", (operator, _ML)))
        assert (operator, meta.type_of_model) == (operator, None)
        assert _FIELD not in meta.provenance, operator


def _build() -> Callable[[], bytes]:
    """The generator's ``build``, run from its source: an import would
    leave a ``__pycache__`` folder among the fixtures."""
    names = runpy.run_path(str(_FIXTURES / "generate_fixtures.py"))
    return cast("Callable[[], bytes]", names["build"])


def test_the_fixture_is_what_its_generator_writes() -> None:
    """Generation is deterministic: two builds are one sequence of bytes,
    and the committed file is that sequence."""
    if not _FIXTURE.is_file():
        pytest.skip("the model fixtures are not on disk (source distribution)")
    build = _build()
    first = build()
    assert build() == first
    assert _FIXTURE.read_bytes() == first


def test_the_fixture_has_the_type_and_its_claim() -> None:
    """The ``Scaler`` at node 0 names no kind of model; the
    ``LinearClassifier`` at node 1 does."""
    if not _FIXTURE.is_file():
        pytest.skip("the model fixtures are not on disk (source distribution)")
    meta = read_onnx(_FIXTURE)
    assert meta.name == "linear-classifier-example"
    assert meta.type_of_model == "linear model"
    assert meta.provenance[_FIELD] == _claim_string(_FIXTURE.name, 1)
