# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every relationship a model gets from a stated word, across types: each
dataset role (:data:`~pitloom.assemble.spdx3.dataset_roles.DATASET_ROLE_EDGES`,
an unknown role, a blank one), each derivation word
(:data:`~pitloom.assemble.spdx3.model_derivations.DERIVATION_EDGES`, an
unknown word) and a weight match
(:data:`~pitloom.assemble.spdx3.model_matches.WEIGHT_MATCH_EDGES`). Every
inexact row has a proposed exact type, in lowerCamelCase; every comment
prefix is plain lowercase words and a colon. Each edge's ends have the
types its direction states; a comment appears only where SPDX 3.0.1 has
no exact type for the word, and starts with its table's prefix, the
words after it; the dataset edges are
the same on every route (CLI, library, Hatchling hook, a fragment merge,
the ``loom`` SDK); the document is the same bytes twice.

See also: :mod:`tests.assemble.test_model_derivations_surfaces` (the
derivation edges on every route) and :mod:`tests.core.test_loom_dataset_roles`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import json
import re
import shutil
import struct
import sys
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom import __main__, loom
from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.assemble.spdx3._document_model import build_model
from pitloom.assemble.spdx3.dataset_roles import (
    DATASET_ROLE_COMMENT_PREFIX,
    DATASET_ROLE_EDGES,
    NO_ROLE_COMMENT,
)
from pitloom.assemble.spdx3.model_derivations import (
    DERIVATION_COMMENT_PREFIX,
    DERIVATION_EDGES,
)
from pitloom.assemble.spdx3.model_matches import (
    SHARES_WEIGHTS_WITH,
    WEIGHT_MATCH_COMMENT_PREFIX,
    WEIGHT_MATCH_EDGES,
)
from pitloom.assemble.spdx3.relationship_edges import (
    PROPOSED,
    SPDX_3_0_1,
    EdgeSpec,
    EdgeTable,
    ordered_words,
    prefixed_comment,
    table_edges,
)
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from tests._author_routes import CREATED, isolate
from tests._model_fixtures import write_model_project
from tests._spdx3_validate import assert_spdx3_valid
from tests.extract.ai_model.gguf_builders import UINT32, gguf_file, kv, text_kv
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform  # files written, read and merged

_OWN = "acme/model"
_HUB = "https://huggingface.co"
_RT = spdx3.RelationshipType
_UNKNOWN_ROLE = "distilledOn"
_UNKNOWN_WORD = "distilled"
#: The model the weights match, named apart from every base model.
_MATCHED = "org/weights"

_ROLES = sorted({role for role, _ in DATASET_ROLE_EDGES})
_WORDS = sorted({word for word, _ in DERIVATION_EDGES})

_AI = (spdx3.ai_AIPackage,)
_DATASET = (spdx3.dataset_DatasetPackage,)
#: Relationship type -> the types of its ``from`` and ``to`` ends, as the
#: SPDX 3.0.1 type's description states the direction: a model is trained
#: or tested on a dataset, descends from and depends on its base, which
#: has the model as a variant; ``other`` is a dataset's unknown role or a
#: model the weights match.
_ENDS: dict[str, tuple[type[spdx3.Element], tuple[type[spdx3.Element], ...]]] = {
    _RT.trainedOn: (spdx3.ai_AIPackage, _DATASET),
    _RT.testedOn: (spdx3.ai_AIPackage, _DATASET),
    _RT.other: (spdx3.ai_AIPackage, _DATASET + _AI),
    _RT.descendantOf: (spdx3.ai_AIPackage, _AI),
    _RT.dependsOn: (spdx3.ai_AIPackage, _AI),
    _RT.hasVariant: (spdx3.ai_AIPackage, _AI),
}
#: Each table and its comment prefix, by the kind of word it maps.
_TABLES: dict[str, tuple[EdgeTable, str]] = {
    "role": (DATASET_ROLE_EDGES, DATASET_ROLE_COMMENT_PREFIX),
    "word": (DERIVATION_EDGES, DERIVATION_COMMENT_PREFIX),
    "match": (WEIGHT_MATCH_EDGES, WEIGHT_MATCH_COMMENT_PREFIX),
}
#: An SPDX relationship type's spelling: lowerCamelCase.
_CAMEL = re.compile(r"[a-z]+(?:[A-Z][a-z]*)*")

#: An edge read back: its type, from, relationship type, to, comment, scope.
Edge = tuple[str, str, str, tuple[str, ...], str | None, str | None]


def _model() -> AiModelMetadata:
    """A model with a base per derivation word, a dataset per role and a
    model its weights match."""
    words = [*_WORDS, _UNKNOWN_WORD]
    roles = [*_ROLES, _UNKNOWN_ROLE, ""]
    return AiModelMetadata(
        name=_OWN,
        base_models=[f"org/{word}" for word in words],
        base_model_relations_at={i: (word,) for i, word in enumerate(words)},
        datasets=[
            DatasetReference(role, DatasetMetadata(name=f"ds-{role or 'blank'}"))
            for role in roles
        ],
        weight_matches=[_MATCHED],
    )


def _read(path: Path) -> spdx3.SHACLObjectSet:
    objects = spdx3.SHACLObjectSet()
    spdx3.JSONLDDeserializer().read(io.BytesIO(path.read_bytes()), objects)
    return objects


def _stated(element: spdx3.Element) -> str:
    """The word or role an edge's other end was built for."""
    name = str(element.name)
    return name.removeprefix("org/").removeprefix("ds-")


def _exact(table: EdgeTable, word: str) -> bool:
    """Whether every edge *word* maps to in SPDX 3.0.1 is exact."""
    specs = table.get((word, SPDX_3_0_1))
    return specs is not None and all(spec.comment is None for spec in specs)


def test_every_role_and_word_has_typed_ends_and_a_prefixed_comment(
    tmp_path: Path,
) -> None:
    out = tmp_path / "out.json"
    text = build_model(_model(), CREATED).to_json()
    assert build_model(_model(), CREATED).to_json() == text
    out.write_text(text, "utf-8")
    assert_spdx3_valid(out)
    seen: set[str] = set()
    for rel in _read(out).foreach_type(spdx3.Relationship):
        kind = str(rel.relationshipType)
        start, end = _ENDS[kind]
        (to,) = rel.to
        assert isinstance(rel.from_, start), kind
        assert isinstance(to, end), kind
        if kind == _RT.hasVariant:
            # The base has the model as a variant: the reverse direction.
            assert str(to.name) == _OWN
            assert rel.comment is None
            seen.add(f"variant:{_stated(rel.from_)}")
            continue
        assert str(rel.from_.name) == _OWN
        stated = _stated(to)
        if isinstance(to, spdx3.dataset_DatasetPackage):
            kind_of = "role"
        elif str(to.name) == _MATCHED:
            # Never descendantOf: the weights prove no lineage.
            assert kind == _RT.other
            kind_of, stated = "match", SHARES_WEIGHTS_WITH
        else:
            kind_of = "word"
        table, prefix = _TABLES[kind_of]
        seen.add(f"{kind_of}:{stated}")
        if kind == _RT.dependsOn:
            assert isinstance(rel, spdx3.LifecycleScopedRelationship)
            assert rel.scope == spdx3.LifecycleScopeType.runtime
            assert rel.comment is None
        elif stated == "blank":
            assert rel.comment == NO_ROLE_COMMENT
        elif _exact(table, stated):
            assert rel.comment is None, stated
        else:
            assert str(rel.comment).startswith(prefix), stated
            assert str(rel.comment).removeprefix(prefix) == stated
    assert seen == {
        *(f"role:{role}" for role in [*_ROLES, _UNKNOWN_ROLE, "blank"]),
        *(f"word:{word}" for word in [*_WORDS, _UNKNOWN_WORD]),
        f"match:{SHARES_WEIGHTS_WITH}",
        "variant:converted",
    }


@pytest.mark.parametrize("kind_of", sorted(_TABLES))
def test_every_inexact_row_has_a_proposed_exact_type(kind_of: str) -> None:
    """A word SPDX 3.0.1 writes with a comment has a proposed row of as
    many edges, none commented, its first type in lowerCamelCase; a word
    3.0.1 has the exact type for has none. The comment prefix is plain
    lowercase words, a colon and a space."""
    table, prefix = _TABLES[kind_of]
    assert re.fullmatch(r"[a-z]+(?: [a-z]+)*: ", prefix)
    for word in sorted({word for word, _ in table}):
        written = table[(word, SPDX_3_0_1)]
        if all(spec.comment is None for spec in written):
            assert (word, PROPOSED) not in table, word
            continue
        proposed = table[(word, PROPOSED)]
        assert len(proposed) == len(written), word
        assert all(spec.comment is None for spec in proposed), word
        assert _CAMEL.fullmatch(proposed[0].rel_type), word


def test_the_shared_builder_orders_words_and_merges_edges() -> None:
    assert prefixed_comment("p: ", ["a", "b"]) == "p: a, b"
    words = ["zeta", "validatedOn", "", "finetunedOn", "alpha", "finetunedOn"]
    assert ordered_words(words, DATASET_ROLE_EDGES) == [
        "finetunedOn",
        "validatedOn",
        "alpha",
        "zeta",
    ]
    edges = table_edges(
        ["pretrainedOn", "trainedOn", "finetunedOn"],
        DATASET_ROLE_EDGES,
        SPDX_3_0_1,
        DATASET_ROLE_COMMENT_PREFIX,
        lambda word: EdgeSpec(_RT.other, comment=word),
    )
    assert edges == [
        EdgeSpec(_RT.trainedOn, comment="dataset role: finetunedOn, pretrainedOn")
    ]


def _gguf(folder: Path) -> Path:
    """A GGUF file naming one dataset by repository."""
    pairs = [
        text_kv("general.name", _OWN),
        text_kv("general.architecture", "llama"),
        kv(b"general.dataset.count", UINT32, struct.pack("<I", 1)),
        text_kv("general.dataset.0.repo_url", f"{_HUB}/datasets/org/d"),
    ]
    path = folder / "m.gguf"
    path.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    return path


def _dataset_edges(text: str) -> list[Edge]:
    graph: list[dict[str, Any]] = json.loads(text)["@graph"]
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    kinds = (_RT.trainedOn, _RT.testedOn, _RT.other)
    short = {str(kind).rsplit("/", 1)[-1] for kind in kinds}
    return sorted(
        (
            str(e["type"]),
            str(names.get(e["from"])),
            str(e["relationshipType"]),
            tuple(str(names.get(t)) for t in e["to"]),
            e.get("comment"),
            e.get("scope"),
        )
        for e in graph
        if e.get("relationshipType") in short
    )


def _hook(project: Path, out: Path) -> None:
    build_data: dict[str, Any] = {}
    hook = make_hook(str(project), {})
    hook.initialize("standard", build_data)
    staged = staged_sbom(build_data)
    assert staged is not None
    shutil.copyfile(staged, out)
    hook.finalize("standard", build_data, "")


def test_a_file_s_dataset_is_one_edge_on_every_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    isolate(tmp_path, monkeypatch)
    _gguf(tmp_path)
    monkeypatch.setattr(sys, "argv", ["loom", "model", "m.gguf", "-o", "cli.json"])
    assert __main__.main() == 0
    cli = _dataset_edges((tmp_path / "cli.json").read_text("utf-8"))
    (edge,) = cli
    assert edge[2:] == ("trainedOn", ("org/d",), None, None)
    library = generate_model_sbom(tmp_path / "m.gguf", creation_metadata=CREATED)
    assert _dataset_edges(library) == cli
    (tmp_path / "fr").mkdir()
    for argv in (
        ["model", "m.gguf", "-o", "fr/base.json"],
        ["enrich", "m.gguf", "-o", "fr/frag.json"],
        ["merge", "fr", "-o", "merged.json"],
    ):
        monkeypatch.setattr(sys, "argv", ["loom", *argv])
        assert __main__.main() == 0
    assert _dataset_edges((tmp_path / "merged.json").read_text("utf-8")) == cli
    project = write_model_project(tmp_path / "proj", [])
    _gguf(project / "demo")
    for surface, out in (("library", "lib.json"), ("hook", "hook.json")):
        if surface == "library":
            generate_project_sbom(project, output_path=tmp_path / out, offline=True)
        else:
            _hook(project, tmp_path / out)
        found = _dataset_edges((tmp_path / out).read_text("utf-8"))
        assert [e[2:] for e in found] == [e[2:] for e in cli], surface


def test_the_loom_sdk_and_a_dataset_reference_write_one_edge_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A training run's dataset that is also a validation dataset, and a
    model whose references state the same two roles."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.txt").write_bytes(b"a")
    with loom.run(tmp_path / "f.json"):
        loom.set_model("m")
        loom.add_dataset("a.txt")
        loom.add_validation_dataset("a.txt")
    sdk = _dataset_edges((tmp_path / "f.json").read_text("utf-8"))
    model = AiModelMetadata(
        name="m",
        datasets=[
            DatasetReference(role, DatasetMetadata(name="a.txt"))
            for role in ("validatedOn", "trainedOn")
        ],
    )
    library = _dataset_edges(build_model(model, CREATED).to_json())
    assert [e[1:] for e in sdk] == [e[1:] for e in library]
    assert [e[2] for e in sdk] == ["testedOn", "trainedOn"]
    assert {e[4] for e in sdk} == {None, DATASET_ROLE_COMMENT_PREFIX + "validatedOn"}
