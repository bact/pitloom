# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Several base models of one model: one ``descendantOf`` per base model
package, in stated order, each with the model's relation; two spellings of
one model are one package and one relationship; a self-named base is no
link, said once; a fragment draws only the base models its run added.

See also: :mod:`tests.assemble.test_ai_base_model` (one base model) and
:mod:`tests.core.test_base_models` (what a source states).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3._ai_base_model import base_model_lineage_from
from pitloom.assemble.spdx3._ai_package import _LineageContext
from pitloom.assemble.spdx3._ai_weight_match import fragment_lineage
from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich.base import EnrichedField, EnrichmentResult
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._author_routes import CREATED
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

from ._base_lineage import edges, lineage, number, said, stubs
from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

_HUB = "https://huggingface.co"
_OWN_BASE = "model-field-invalid/own-base"
_SPELLING = "model-field-conflict/base-model-spelling"
_FRAGMENT = "field-not-recordable/fragment-base-model"


@pytest.mark.parametrize(
    ("bases", "relation", "want"),
    [
        (None, None, []),
        ([], "finetune", []),
        (["  ", ""], None, []),
        (["org/a"], "merge", [("org/a", "derivation: merge")]),
        (["org/b", "org/a"], None, [("org/b", None), ("org/a", None)]),
        (
            ["org/a", "Plain", f"{_HUB}/org/c"],
            "merge",
            [
                ("org/a", "derivation: merge"),
                ("Plain", "derivation: merge"),
                ("org/c", "derivation: merge"),
            ],
        ),
    ],
    ids=["absent", "stated-none", "blank", "one", "two-in-order", "three"],
)
def test_one_relationship_per_base_model_in_stated_order(
    bases: list[str] | None, relation: str | None, want: list[tuple[str, str | None]]
) -> None:
    model = AiModelMetadata(name="m", base_models=bases, base_model_relation=relation)
    found, exporter = lineage(model)
    assert found == want
    assert stubs(exporter) == sorted(name for name, _ in want)


@pytest.mark.parametrize(
    ("bases", "package", "kept", "others"),
    [
        (
            ["org/base", f"{_HUB}/Org/Base"],
            "Org/Base",
            f"{_HUB}/Org/Base",
            ["org/base"],
        ),
        (
            ["Org/Base", "org/base", "ORG/BASE"],
            "ORG/BASE",
            "ORG/BASE",
            ["Org/Base", "org/base"],
        ),
        (
            [f"{_HUB}/org/base/", "org/base"],
            "org/base",
            "org/base",
            [f"{_HUB}/org/base/"],
        ),
        (
            ["https://Example.org:443/m", "https://example.org/m/"],
            "https://example.org/m",
            "https://Example.org:443/m",
            ["https://example.org/m/"],
        ),
    ],
    ids=["id-then-url", "letter-case", "url-then-id", "url-host-and-port"],
)
def test_two_spellings_of_one_model_are_one_package_and_one_relationship(
    bases: list[str],
    package: str,
    kept: str,
    others: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One package, whatever the order: drawn from a stated URL over the
    id it names (its locator kept), of letter cases the least. Each other
    spelling is said once, as the one spelt as the package's name, else
    the one it is drawn from."""
    caplog.set_level(logging.INFO, logger="pitloom")
    found, exporter = lineage(AiModelMetadata(name="m", base_models=bases))
    assert found == [(package, None)] and stubs(exporter) == [package]
    assert said(caplog, _SPELLING) == [
        f"FORMAT=unknown FILE=m: base model {base} (from m) is {kept} (from "
        "m) spelt another way; one package and one descendantOf kept"
        for base in others
    ]


def test_two_models_that_differ_by_a_query_or_revision_are_two(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    bases = [
        "https://e.org/dl?x=https://v:q@h/a",
        "https://e.org/dl?x=https://v:q@h/b",
        f"{_HUB}/org/a/tree/v1",
        "org/a@v2",
        "org/a",
    ]
    found, _ = lineage(AiModelMetadata(name="m", base_models=bases))
    assert [name for name, _ in found] == [
        "https://e.org/dl?x=https://***:***@h/a",
        "https://e.org/dl?x=https://***:***@h/b",
        "org/a@v1",
        "org/a@v2",
        "org/a",
    ]
    assert not [r for r in caplog.records if r.levelno == logging.INFO]


def test_a_text_and_its_stripped_spelling_are_not_said(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A library caller's text is stripped before it is compared, as a
    card's is: white space around it is no other spelling."""
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(name="m", base_models=[" org/a ", "org/a"])
    assert lineage(model)[0] == [("org/a", None)]
    assert not said(caplog, _SPELLING)


def test_a_self_named_base_is_no_link_and_said_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    model = AiModelMetadata(name="m", base_models=["m", "org/a", "M", "org/b"])
    found, _ = lineage(model)
    assert found == [("org/a", None), ("org/b", None)]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes == ["model-field-invalid/own-base"]


@pytest.mark.parametrize(
    ("run_from", "want"),
    [
        (3, []),
        (2, [("org/c", None)]),
        (1, [("org/b", None), ("org/c", None)]),
        (0, [("org/a", None), ("org/b", None), ("org/c", None)]),
    ],
    ids=["none", "one", "two", "all"],
)
def test_a_fragment_draws_the_base_models_from_where_its_run_starts(
    run_from: int, want: list[tuple[str, str | None]]
) -> None:
    model = AiModelMetadata(name="m", base_models=["org/a", "org/b", "org/c"])
    assert lineage(model, run_from)[0] == want


@pytest.mark.parametrize(
    ("bases", "details", "run_from", "codes"),
    [
        (["org/a", "m", "ORG/A"], {}, 1, [_OWN_BASE, _SPELLING]),
        (["m", "org/a", "ORG/A"], {}, 1, [_SPELLING]),
        (["org/a", "m", "ORG/A"], {}, 3, []),
        (["Gpt2", "gpt2"], {0: BaseDetail(True)}, 1, [_SPELLING, _FRAGMENT]),
        (["gpt2", "Gpt2"], {1: BaseDetail(True)}, 1, [_SPELLING]),
        (
            ["Gpt2", "Gpt2", "gpt2"],
            {0: BaseDetail(True, "v1"), 1: BaseDetail(True, "v2")},
            3,
            [],
        ),
    ],
    ids=["own-in-run", "own-held", "none-in-run", "display-held", "id-held"]
    + ["shared-held"],
)
def test_a_fragment_says_what_its_run_states_once(
    caplog: pytest.LogCaptureFixture,
    bases: list[str],
    details: dict[int, BaseDetail],
    run_from: int,
    codes: list[str],
) -> None:
    """A fragment says the model's own name and another spelling of a base
    model as ``--enrich`` does, for the statements its run added only;
    a run's Hub id of a base model the model file names by a display name
    is said as one it cannot record."""
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(name="m", base_models=bases, base_model_details=details)
    lineage(model, run_from)
    assert [getattr(r, "pitloom_code", None) for r in caplog.records] == codes
    if _FRAGMENT in codes:
        (line,) = said(caplog, _FRAGMENT)
        assert "base model gpt2 names the one the model file states as Gpt2" in line


@pytest.mark.parametrize(
    ("fields", "held", "want"),
    [
        (
            [
                EnrichedField("base_models:1", None, "org/card", "declared", "x"),
                EnrichedField("base_model_match:org/x", None, "org/x", "detected", "x"),
                EnrichedField("base_models", None, [], "declared", "x"),
            ],
            1,
            [("org/card", None)],
        ),
        ([], None, []),
    ],
    ids=["added", "none-added"],
)
def test_a_fragment_draws_the_base_models_its_run_added(
    fields: list[EnrichedField], held: int | None, want: list[tuple[str, str | None]]
) -> None:
    """The file's own base model is the base document's edge; the card's
    is the fragment's. A run that added none to the list draws none."""
    model = AiModelMetadata(name="m", base_models=["org/header", "org/card"])
    ci, exporter = _make_ci(), Spdx3JsonExporter()
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    results = [EnrichmentResult("readme", fields, held_bases=held)]
    fragment_lineage(model, results, "urn:m", (ctx, lambda: ctx), StatementEscapes())
    assert edges(exporter, "urn:m") == want


def test_a_fragment_takes_the_run_start_any_result_reports() -> None:
    """The run start is the one result that reports it, wherever it stands
    in the list (an enricher ahead of the card's reports none)."""
    model = AiModelMetadata(name="m", base_models=["org/header", "org/card"])
    exporter = Spdx3JsonExporter()
    ctx = _LineageContext(
        creation_info=_make_ci(),
        doc_name=_DOC_NAME,
        doc_uuid=_DOC_UUID,
        exporter=exporter,
    )
    added = EnrichedField("base_models:1", None, "org/card", "declared", "x")
    results = [
        EnrichmentResult("other", []),
        EnrichmentResult("readme", [added], held_bases=1),
    ]
    fragment_lineage(model, results, "urn:m", (ctx, lambda: ctx), StatementEscapes())
    assert edges(exporter, "urn:m") == [("org/card", None)]


def test_a_hub_card_that_lists_several_base_models_links_each(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    card = {"base_model": ["org/a", 5, "Acme/Model", "org/b", "org/a"]}
    with _patch_hf_calls(card_data=card):
        sbom = generate_model_sbom("acme/model", creation_metadata=CREATED)
    graph = json.loads(sbom)["@graph"]
    names = {e.get("spdxId"): e.get("name") for e in graph}
    drawn = [e for e in graph if e.get("relationshipType") == "descendantOf"]
    drawn.sort(key=lambda e: number(e["spdxId"]))
    assert [names[e["to"][0]] for e in drawn] == ["org/a", "org/b"]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes.count("model-field-invalid/own-base") == 1


def test_a_possible_credential_s_value_tells_two_models_apart(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``?sort_key=`` is only possibly a credential: two values are two
    base models, each its own package (the name leaves the value out, the
    locator keeps it as written, of the least spelling); a third with the
    first value is the first, said once."""
    caplog.set_level(logging.INFO, logger="pitloom")
    llama, mistral = (f"https://e.org/get?sort_key={v}" for v in ("llama", "mistral"))
    model = AiModelMetadata(
        name="m", base_models=[llama, mistral, llama.replace("e.org", "E.ORG")]
    )
    found, exporter = lineage(model)
    assert found == [("https://e.org/get?sort_key", None)] * 2
    assert _base_locators(exporter) == [llama.replace("e.org", "E.ORG"), mistral]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert codes == ["model-field-conflict/base-model-spelling"]


@pytest.mark.parametrize("name", ["code", "model_key"])
def test_a_code_or_model_key_value_is_no_part_of_the_identity(
    name: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Owner ruling R-05 (J-M6): two values of ``code`` or ``model_key`` on
    one address are one base model, one package (its name leaves the value
    out, as the two packages of one name before did); the locator is the
    least spelling's, its value masked (2026-12-21), the other said once,
    its value masked."""
    caplog.set_level(logging.INFO, logger="pitloom")
    first, second = (f"https://e.org/get?{name}={v}" for v in ("aaa", "bbb"))
    found, exporter = lineage(AiModelMetadata(name="m", base_models=[first, second]))
    assert found == [(f"https://e.org/get?{name}", None)]
    assert _base_locators(exporter) == [f"https://e.org/get?{name}=***"]
    (line,) = said(caplog, "model-field-conflict/base-model-spelling")
    assert "bbb" not in line and "aaa" not in line


def _base_locators(exporter: Spdx3JsonExporter) -> list[str]:
    return sorted(
        str(locator)
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.ai_AIPackage) and o.name != "m"
        for ref in o.externalRef
        if isinstance(ref, spdx3.ExternalRef)
        for locator in ref.locator
    )


def test_only_a_stub_s_locator_tells_a_package_s_model() -> None:
    """A package of the name with another kind of link is not the base
    model a possible credential's value names: a stub of its own."""
    llama = "https://e.org/get?sort_key=llama"
    ci, exporter = _make_ci(), Spdx3JsonExporter()
    other = spdx3.ai_AIPackage(
        spdxId="urn:other",
        name="https://e.org/get?sort_key",
        creationInfo=ci,
        externalRef=[spdx3.ExternalRef(comment="docs", locator=[llama])],
    )
    exporter.add_package(other)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    model = AiModelMetadata(name="m", base_models=[llama])
    base_model_lineage_from("urn:m", "m", model, ctx)
    (edge,) = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Relationship)
    ]
    assert edge.to != ["urn:other"]


def test_a_base_with_a_dot_segment_is_named_as_stated_and_said(
    caplog: pytest.LogCaptureFixture,
) -> None:
    dotted = f"{_HUB}/org/m/../../evil/x"
    model = AiModelMetadata(name="m", base_models=[dotted, "org/m@../evil"])
    found, exporter = lineage(model)
    assert found == [(dotted, None), ("org/m@../evil", None)]
    made = [
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.ai_AIPackage) and o.name != "m"
    ]
    refs = [r for o in made for r in o.externalRef if isinstance(r, spdx3.ExternalRef)]
    assert not refs  # no locator: no reference
    assert said(caplog, "model-field-invalid/base-dot-segment") == [
        f"FORMAT=unknown FILE=m: base model {base} has a . or .. {part} part; "
        "named as stated, not as a Hugging Face model, no locator"
        for base, part in ((dotted, "path"), ("org/m@../evil", "revision"))
    ]


@pytest.mark.parametrize(
    ("relations", "want"),
    [
        (
            {"org/a": "merge", "https://huggingface.co/Org/B": "merge"},
            [("org/a", "merge"), ("org/b", "merge"), ("org/c", None)],
        ),
        (
            {"org/a": "finetune", "ORG/A": "quantized", "org/b": "adapter"},
            [("org/a", "finetune"), ("org/b", "adapter"), ("org/c", None)],
        ),
        ({}, [("org/a", None), ("org/b", None), ("org/c", None)]),
    ],
    ids=["two-merge-tags", "first-tag-of-a-base", "no-id"],
)
def test_each_tag_s_relation_is_on_the_edge_of_its_base(
    relations: dict[str, str], want: list[tuple[str, str | None]]
) -> None:
    model = AiModelMetadata(
        name="m",
        base_models=["org/a", "org/b", "org/c"],
        base_model_relation="quantized",
        base_model_relations=relations,
    )
    # An adapter's base is also its dependsOn, beside its descendantOf.
    expected = [
        (name, None if rel is None else f"derivation: {rel}") for name, rel in want
    ]
    expected += [(n, None) for n, c in expected if c == "derivation: adapter"]
    assert sorted(lineage(model)[0], key=str) == sorted(expected, key=str)


def test_the_hub_part_s_relation_is_of_every_base_with_no_tags() -> None:
    """A model built with the Hub parts alone (a library caller's)."""
    model = AiModelMetadata(
        name="m",
        extra_data={"hf.base_model": "org/a", "hf.base_model_relation": "adapter"},
    )
    assert lineage(model)[0] == [("org/a", "derivation: adapter"), ("org/a", None)]


def test_the_spelling_line_names_each_spelling_s_file(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Of a header's Hub URL and a card's id: the line names the URL as the
    card's id, the package's name, each with the file stating it."""
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(
        name="m",
        base_models=[f"{_HUB}/meta/llama", "meta/llama"],
        provenance={
            "base_model": claims_entry(
                *(
                    cm.Claim(
                        field="base_model",
                        source=cm.SourceRef(
                            label=label, kind=cm.KIND_CARD, location=at
                        ),
                        asserter=cm.ORIGINATOR,
                        basis=cm.DECLARED,
                    )
                    for label, at in (("m.gguf", "k"), ("README.md", "#/base_model"))
                )
            )
        },
    )
    assert lineage(model)[0] == [("meta/llama", None)]
    assert said(caplog, _SPELLING) == [
        f"FORMAT=unknown FILE=m: base model {_HUB}/meta/llama (from m.gguf) is "
        "meta/llama (from README.md) spelt another way; one package and "
        "one descendantOf kept"
    ]


def test_a_fragment_s_own_name_is_compared_as_a_package_name() -> None:
    """``Plain Name`` and ``plain name`` are two names (no Hub id): the
    card's is a base model of the model, not the model itself."""
    model = AiModelMetadata(name="Plain Name", base_models=["plain name"])
    ci, exporter = _make_ci(), Spdx3JsonExporter()
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    field = EnrichedField("base_models:0", None, "plain name", "declared", "x")
    results = [EnrichmentResult("readme", [field], held_bases=0)]
    fragment_lineage(model, results, "urn:m", (ctx, lambda: ctx), StatementEscapes())
    assert edges(exporter, "urn:m") == [("plain name", None)]


def test_a_tie_and_a_path_apart_are_said_once_per_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Owner rulings R-07 and R-03: a text that ties (here a display name
    and a card's text alike, of no page) and a local path no GGUF entry
    joins are each said once, however often stated."""
    caplog.set_level(logging.INFO, logger="pitloom")
    pages = [f"{_HUB}/{owner}/llama" for owner in ("a", "b")]
    shown = [("my llama", BaseDetail(True, url=page)) for page in pages]
    stated = [*shown, ("my llama", BaseDetail(True)), ("my llama", None)]
    stated += [("./m", None), ("./m", None), ("Other", BaseDetail(True))]
    model = AiModelMetadata(
        name="acme/model",
        base_models=[text for text, _ in stated],
        base_model_details={i: d for i, (_, d) in enumerate(stated) if d},
    )
    lineage(model)
    assert len(said(caplog, "model-field-conflict/base-model-tie")) == 1
    assert len(said(caplog, "model-field-conflict/base-model-path")) == 1
