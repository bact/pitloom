# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.assemble.spdx3._ai_base_model: a model's base model
package and the ``descendantOf`` relationship to it.

See also: :mod:`tests.assemble.test_assemble_ai` (the package itself),
:mod:`tests.assemble.test_ai_base_model_pick` (one of several spellings).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from typing import cast

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3._ai_base_model import _add_base_model_lineage
from pitloom.assemble.spdx3._ai_package import _build_ai_package, _LineageContext
from pitloom.core.ai_metadata import (
    AiModelMetadata,
)
from pitloom.core.model_name_cap import (
    cap_model_name,
)
from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT, is_base_model_stub
from pitloom.core.models import generate_spdx_id
from pitloom.core.untrusted_text import escape_display_controls
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from tests._author_routes import CREATED
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci


def test_add_base_model_lineage_no_base_model_is_noop() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(name="standalone")
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    _add_base_model_lineage(pkg, model, ctx)
    assert len(exporter.object_set.objects) == 1


def test_add_base_model_lineage_creates_stub_package() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(name="finetuned-model", base_models=["org/base-model"])
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    _add_base_model_lineage(pkg, model, ctx)

    relationships = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert relationships[0].comment is None

    base_packages = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage) and obj.name == "org/base-model"
    ]
    assert len(base_packages) == 1
    base_ref = base_packages[0].externalRef[0]
    assert isinstance(base_ref, spdx3.ExternalRef)
    assert base_ref.locator == ["https://huggingface.co/org/base-model"]
    assert len(relationships) == 1
    assert relationships[0].relationshipType == spdx3.RelationshipType.descendantOf


def test_add_base_model_lineage_reuses_existing_package() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()

    existing_base = spdx3.ai_AIPackage(
        spdxId=generate_spdx_id(
            "AIPackage-base-model", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID
        ),
        name="org/base-model",
        creationInfo=ci,
    )
    exporter.add_package(existing_base)

    model = AiModelMetadata(name="finetuned-model", base_models=["org/base-model"])
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    _add_base_model_lineage(pkg, model, ctx)

    base_packages = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.ai_AIPackage) and obj.name == "org/base-model"
    ]
    assert len(base_packages) == 1
    relationships = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert relationships[0].to == [require_spdx_id(existing_base)]


def test_add_base_model_lineage_relation_comment() -> None:
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(
        name="quantized-model",
        base_models=["org/base-model"],
        base_model_relation="quantized",
    )
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    _add_base_model_lineage(pkg, model, ctx)

    relationships = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert relationships[0].comment == "base_model_relation:quantized"


def test_add_base_model_lineage_no_relationship_when_build_relationship_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If build_relationship() ever returns None (e.g. from_id somehow
    unset), _add_base_model_lineage() must not add a Relationship element
    -- covers the "skip, no relationship built" exit branch."""
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    model = AiModelMetadata(name="finetuned-model", base_models=["org/base-model"])
    pkg = _build_ai_package(model, ci, _DOC_NAME, _DOC_UUID)
    exporter.add_package(pkg)
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    monkeypatch.setattr(
        "pitloom.assemble.spdx3._ai_base_model.build_relationship",
        lambda *args, **kwargs: None,
    )
    _add_base_model_lineage(pkg, model, ctx)

    relationships = [
        obj
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    ]
    assert relationships == []


_HUB = "https://huggingface.co"
_A, _B = "org-a/llama", "org-b/llama"
_LONG = "o/" + "x" * 3000  # over the name cap
_CUT = cap_model_name(_LONG)
_RAW = "o/a\x1bb"  # as a card states it; a finished package has it escaped
_SHOWN = escape_display_controls(_RAW)
#: No Hub repository id: no revision, scheme or owner; 3 parts, an area, a page.
_TEXTS = ["o/m@", "hf.co/o/m", "Llama 2 (tuned)", "a/b/c", "datasets/o", "Docs/x"]
_SECRET_URL = "https://user:TOKEN@example.org/m/?token=TOKEN&v=2#sig=TOKEN"
_NESTED_URL = "https://example.org/m/?next=https://u:TOKEN@h/n#x"
_NESTED_NAME = "https://example.org/m?next=https://***:***@h/n#x"
_SECRET_NAME = "https://example.org/m?token&v=2#sig"
#: URLs that differ by a parameter that is no credential, or a fragment.
_QUERY_URLS = [
    "https://example.org/m?a=1",
    "https://example.org/m?a=2",
    "https://drive.example.org/uc?id=abc/",
    "https://drive.example.org/uc?id=abd",
    "https://example.org/m#q4",
    "https://example.org/m?next=https://example.org/n",
    "https://example.org/m",
]
_PAGES = [
    f"{_HUB}/{path}"
    for path in ("collections/o/c-123", "Docs/hub", "blog/post", "papers/2301.1")
    + ("tasks/x", "spaces/o/n", "api", "new")
]


@pytest.mark.parametrize(
    ("models", "bases", "stubs"),
    [
        # Two owners' base models share a last segment, and a third model's name.
        (
            [("llama", None), ("tune-a", _A), ("tune-b", _B)],
            {"tune-a": _A, "tune-b": _B},
            {_A: f"{_HUB}/{_A}", _B: f"{_HUB}/{_B}"},
        ),
        (
            [("tune-b", _B), ("tune-a", _A), ("llama", None)],
            {"tune-a": _A, "tune-b": _B},
            {_A: f"{_HUB}/{_A}", _B: f"{_HUB}/{_B}"},
        ),
        ([("llama", _A)], {"llama": _A}, {_A: f"{_HUB}/{_A}"}),
        # Its own base is no link and no twin stub; a later model finds it.
        ([(_A, _A), ("a", f" {_HUB}/{_A} ")], {"a": _A}, {}),
        ([(_A, f"HTTPS://hf.co/{_A}/")], {}, {}),
        ([("gpt2", f"{_HUB}/gpt2")], {}, {}),
        ([(_A, None), ("tune", _A)], {"tune": _A}, {}),  # the model in the document
        (
            [("a", f"{_HUB}/{_A}"), ("b", f"{_HUB}/{_B}")],
            {"a": _A, "b": _B},
            {_A: f"{_HUB}/{_A}", _B: f"{_HUB}/{_B}"},
        ),
        # A URL and the id of one model meet in one stub, whichever is first.
        ([("a", f"{_HUB}/{_B}"), ("b", _B)], {"a": _B, "b": _B}, {_B: f"{_HUB}/{_B}"}),
        (
            [("a", _A), ("b", f"http://hf.co/{_A}/")],
            {"a": _A, "b": _A},
            {_A: f"{_HUB}/{_A}"},
        ),
        # The locator is the canonical URL, whichever spelling comes first.
        ([("a", f"{_HUB}/{_A}/tree/main")], {"a": _A}, {_A: f"{_HUB}/{_A}"}),
        (
            [("a", f"http://www.hf.co/{_B}/"), ("b", _B)],
            {"a": _B, "b": _B},
            {_B: f"{_HUB}/{_B}"},
        ),
        (
            [("a", f"{_HUB}/gpt2"), ("b", "gpt2"), ("c", "http://HF.co/gpt2/?x#y")],
            {"a": "gpt2", "b": "gpt2", "c": "gpt2"},
            {"gpt2": f"{_HUB}/gpt2"},
        ),
        # A Space or dataset area, or a site page, is no one-part model id.
        (
            [
                ("a", f"{_HUB}/spaces"),
                ("b", f"{_HUB}/datasets/"),
                ("c", f"{_HUB}/Docs"),
            ],
            {"a": f"{_HUB}/spaces", "b": f"{_HUB}/datasets", "c": f"{_HUB}/Docs"},
            {f"{_HUB}/{p}": f"{_HUB}/{p}" for p in ("spaces", "datasets", "Docs")},
        ),
        # A site page of two parts or more is no model id either.
        (
            [(str(n), f"{page}/") for n, page in enumerate(_PAGES)],
            {str(n): page for n, page in enumerate(_PAGES)},
            {page: page for page in _PAGES},
        ),
        # No Hub id (".git"): the URL names itself.
        (
            [("a", f"{_HUB}/gpt2.git")],
            {"a": f"{_HUB}/gpt2.git"},
            {f"{_HUB}/gpt2.git": f"{_HUB}/gpt2.git"},
        ),
        ([("a", "  "), ("b", "\n")], {}, {}),  # blank: no base model stated
        # Neither a repository id nor a URL: named as written, no locator.
        (
            [(str(n), text) for n, text in enumerate(_TEXTS)],
            {str(n): text for n, text in enumerate(_TEXTS)},
            dict.fromkeys(_TEXTS),
        ),
        (
            [("a", "o/m@v1"), ("b", " O/M@v1 "), ("c", f"{_HUB}/o/m/tree/v1")],
            {"a": "o/m@v1", "b": "o/m@v1", "c": "o/m@v1"},
            {"o/m@v1": f"{_HUB}/o/m/tree/v1"},
        ),
        # A name over the cap is found by its cut spelling.
        ([(_LONG, _LONG)], {}, {}),
        ([(_LONG, None), ("t", _LONG)], {"t": _CUT}, {}),
        ([(_SHOWN, None), ("t", _RAW)], {"t": _SHOWN}, {}),
        (
            [("a", f" HTTPS://huggingface.co/{_A}\n"), ("b", f"\t{_A} ")],
            {"a": _A, "b": _A},
            {_A: f"{_HUB}/{_A}"},
        ),
        (
            [
                ("a", "https://example.org/m/llama/"),
                ("b", "https://example.org/n/llama"),
            ],
            {"a": "https://example.org/m/llama", "b": "https://example.org/n/llama"},
            {
                "https://example.org/m/llama": "https://example.org/m/llama",
                "https://example.org/n/llama": "https://example.org/n/llama",
            },
        ),
        # Another URL is named without its user information and with its
        # credential parameters' values dropped; its locator is the URL as written.
        (
            [("a", _SECRET_URL), ("b", "https://example.org/m?token=T2&v=2#sig=S")],
            {"a": _SECRET_NAME, "b": _SECRET_NAME},
            {_SECRET_NAME: _SECRET_URL},
        ),
        (
            [("a", "https://u:TOKEN@example.org/m/"), ("b", "https://example.org/m")],
            {"a": "https://example.org/m", "b": "https://example.org/m"},
            {"https://example.org/m": "https://u:TOKEN@example.org/m"},
        ),
        # A credential left in the query: named with it masked.
        (
            [("a", _NESTED_URL)],
            {"a": _NESTED_NAME},
            {_NESTED_NAME: _NESTED_URL},
        ),
        # A parameter that is no credential tells two models apart.
        (
            [(str(n), url) for n, url in enumerate(_QUERY_URLS)],
            {str(n): url for n, url in enumerate(_QUERY_URLS)},
            {url: url for url in _QUERY_URLS},
        ),
        # A Hub URL with user information names its model id all the same.
        (
            [("a", f"https://u:p@huggingface.co/{_A}"), ("b", _A)],
            {"a": _A, "b": _A},
            {_A: f"{_HUB}/{_A}"},
        ),
        ([(_A, f"https://u:p@huggingface.co/{_A}")], {}, {}),
        ([("gpt2", "https://u:p@hf.co/gpt2/")], {}, {}),
        # A URL with no host is a plain text: no locator.
        (
            [("a", "https://"), ("b", "HTTP://?x"), ("c", "https:///m/")],
            {"a": "https://", "b": "HTTP://?x", "c": "https:///m/"},
            {"https://": None, "HTTP://?x": None, "https:///m/": None},
        ),
        # A Hub id is one model in any letter case: never its own base, found
        # in the document, and one stub (the first spelling) for two cards'.
        ([(_A.title(), _A), ("GPT2", f"{_HUB}/gpt2")], {}, {}),
        ([(_A, None), ("tune", _A.upper())], {"tune": _A}, {}),
        (
            [("a", _A.title()), ("b", f"{_HUB}/{_A}"), ("c", _A.upper())],
            dict.fromkeys("abc", _A.title()),
            {_A.title(): f"{_HUB}/{_A.title()}"},
        ),
        # A text that is no Hub id is compared as written.
        (
            [("a", "Llama 2"), ("b", "llama 2")],
            {"a": "Llama 2", "b": "llama 2"},
            {"Llama 2": None, "llama 2": None},
        ),
    ],
    ids=[
        "owners",
        "owners-reversed",
        "own-name",
        "own-id",
        "own-url",
        "own-one-part-url",
        "in-document",
        "url-owners",
        "url-then-id",
        "id-then-url",
        "url-page",
        "url-first-spelling",
        "url-one-part",
        "url-hub-area",
        "url-hub-page",
        "url-no-hub-id",
        "blank",
        "text-no-locator",
        "revision-in-name",
        "own-long-name",
        "in-document-long-name",
        "in-document-escaped",
        "url-case-and-space",
        "url-other",
        "url-credential",
        "url-userinfo",
        "url-nested-userinfo",
        "url-benign-query",
        "url-hub-userinfo",
        "own-url-userinfo",
        "own-one-part-url-userinfo",
        "url-no-host",
        "own-other-case",
        "in-document-other-case",
        "one-stub-other-case",
        "text-case-kept",
    ],
)
def test_base_model_is_found_by_its_whole_id(
    models: list[tuple[str, str | None]],
    bases: dict[str, str],
    stubs: dict[str, str | None],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A base model is the package of its whole repository id (a Hub URL
    names that id; another URL names itself), or a stub of that name with
    its canonical URL for its locator (none for a text that is neither an
    id nor a URL); never the model itself. Every stub carries the mark."""
    ci = _make_ci()
    exporter = Spdx3JsonExporter()
    ctx = _LineageContext(
        creation_info=ci, doc_name=_DOC_NAME, doc_uuid=_DOC_UUID, exporter=exporter
    )
    built = {}
    caplog.set_level(logging.INFO, logger="pitloom")
    for name, base in models:
        model = AiModelMetadata(name=name, base_models=None if base is None else [base])
        built[cap_model_name(name)] = pkg = _build_ai_package(
            model, ci, _DOC_NAME, _DOC_UUID
        )
        exporter.add_package(pkg)
        _add_base_model_lineage(pkg, model, ctx)
    objects = list(exporter.object_set.objects)
    by_id = {
        require_spdx_id(obj): obj
        for obj in objects
        if isinstance(obj, spdx3.ai_AIPackage)
    }
    links = {
        str(by_id[str(obj.from_)].name): [by_id[str(to)] for to in obj.to]
        for obj in objects
        if isinstance(obj, spdx3.Relationship)
    }
    assert all(built[name] not in to for name, to in links.items())
    assert {name: to[0].name for name, to in links.items()} == bases
    made = [pkg for pkg in by_id.values() if pkg not in built.values()]
    refs = {str(pkg.name): cast(spdx3.ExternalRef, pkg.externalRef[0]) for pkg in made}
    assert all(ref.comment == BASE_MODEL_REF_COMMENT for ref in refs.values())
    assert all(is_base_model_stub(pkg) for pkg in made)
    assert not any(is_base_model_stub(pkg) for pkg in built.values())
    assert {name: (*ref.locator, None)[0] for name, ref in refs.items()} == stubs
    assert len(by_id) == len(models) + len(stubs)  # no shared name or spdxId
    assert [r.getMessage() for r in caplog.records] == [
        f"FORMAT=unknown FILE={cap_model_name(name)}: base model is the model itself; "
        "no descendantOf relationship"
        for name, base in models
        if base and base.strip() and name not in links
    ]
    assert all(
        (r.levelname, getattr(r, "pitloom_code", None))
        == ("WARNING", "model-field-invalid/own-base")
        for r in caplog.records
    )


@pytest.mark.parametrize(
    "base", ["acme/model", f"{_HUB}/acme/model/tree/main", "Acme/Model"]
)
def test_a_hub_model_whose_card_names_itself_as_base_has_no_lineage(
    base: str, caplog: pytest.LogCaptureFixture
) -> None:
    with _patch_hf_calls(card_data={"base_model": base}):
        sbom = generate_model_sbom("acme/model", creation_metadata=CREATED)
    graph = json.loads(sbom)["@graph"]
    assert [e["name"] for e in graph if e["type"] == "ai_AIPackage"] == ["acme/model"]
    assert not [e for e in graph if e.get("relationshipType") == "descendantOf"]
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert [(r.getMessage(), getattr(r, "pitloom_code", None)) for r in warnings] == [
        (
            f"FORMAT=huggingface FILE={_HUB}/acme/model: base model is the model "
            "itself; no descendantOf relationship",
            "model-field-invalid/own-base",
        )
    ]


def test_a_base_that_is_no_id_and_no_url_gives_a_stub_with_no_locator() -> None:
    """Never a Hub URL made of a text that is no repository id."""
    with _patch_hf_calls(card_data={"base_model": "o/m@"}):
        sbom = generate_model_sbom("acme/model", creation_metadata=CREATED)
    graph = json.loads(sbom)["@graph"]
    (stub,) = [e for e in graph if e.get("name") == "o/m@"]
    assert stub["externalRef"] == [
        {"type": "ExternalRef", "comment": BASE_MODEL_REF_COMMENT}
    ]
    assert "huggingface.co/o/m" not in sbom
    assert [e["to"] for e in graph if e.get("relationshipType") == "descendantOf"] == [
        [stub["spdxId"]]
    ]


def test_a_url_base_keeps_its_credential_out_of_the_stub_name_and_id(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A name and an spdxId are never masked: only the locator, the field
    the credential policy reads, holds the URL as the card wrote it."""
    with _patch_hf_calls(card_data={"base_model": _SECRET_URL}):
        sbom = generate_model_sbom("acme/model", creation_metadata=CREATED)
    graph = json.loads(sbom)["@graph"]
    (stub,) = [e for e in graph if e.get("name") == _SECRET_NAME]
    assert "TOKEN" not in stub["spdxId"] and "user" not in stub["spdxId"]
    assert [ref.get("locator") for ref in stub["externalRef"]] == [[_SECRET_URL]]
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert "credentials-unsafe/written" in codes  # the locator's, said once
    assert codes.count("credentials-unsafe/written") == 1
