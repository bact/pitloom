# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What an enrichment fragment says of the base models its run states
beside those the model file states: what it cannot record (a rename, a
link, both) only when it cannot, each spelling once, and no dot segment
the base document already warned; and the lines and edges a drawing
shared by several statements or models says once.

See also: :mod:`tests.assemble.test_ai_base_models_several` (the
drawing) and :mod:`tests.assemble.test_ai_base_models_order` (the fold in
any order).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model import base_model_lineage_from
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.model_stub import (
    BASE_MODEL_STUB_COMMENT,
    BASE_MODEL_UNLOCATED_COMMENT,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

from ._base_lineage import context, edges, lineage, said, stub_packages
from .conftest import _make_ci

_HUB = "https://huggingface.co"
_SPELLING = "model-field-conflict/base-model-spelling"
_FRAGMENT = "field-not-recordable/fragment-base-model"
_DOT = "model-field-invalid/base-dot-segment"
_KEPT = "names the one the model file states as"


def _codes(caplog: pytest.LogCaptureFixture) -> list[object]:
    return [getattr(r, "pitloom_code", None) for r in caplog.records]


@pytest.mark.parametrize(
    ("bases", "details", "said_of"),
    [
        (
            ["Gpt2", "gpt2"],
            {0: BaseDetail(True)},
            "gpt2 names the one the model file states as Gpt2; an enrichment "
            "fragment cannot rename that package nor add its link",
        ),
        (
            ["Gpt2", "gpt2"],
            {0: BaseDetail(True, url=f"{_HUB}/gpt2")},
            "gpt2 names the one the model file states as Gpt2; an enrichment "
            "fragment cannot rename that package;",
        ),
        (
            ["Plain", "Plain"],
            {0: BaseDetail(True)},
            "Plain names the one the model file states as Plain with no link; "
            "an enrichment fragment cannot add it;",
        ),
        (["org/a", "org/a"], {0: BaseDetail(True, url=f"{_HUB}/org/a")}, None),
        (["GPT2", "gpt2"], {}, None),
    ],
    ids=["name-and-link", "name", "link", "held-alike", "letter-case"],
)
def test_a_fragment_says_only_what_it_cannot_record(
    caplog: pytest.LogCaptureFixture,
    bases: list[str],
    details: dict[int, BaseDetail],
    said_of: str | None,
) -> None:
    """The run's statement of a held base model is said as not recordable
    only when the fragment cannot rename the package or add its link, and
    the line names which; a held statement as good (another letter case of
    one Hub id, a display name at the id's page) is said as none."""
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(name="m", base_models=bases, base_model_details=details)
    lineage(model, 1)
    lines = said(caplog, _FRAGMENT)
    if said_of is None:
        assert not lines
        return
    (line,) = lines
    assert f"base model {said_of}" in line and line.endswith(" records it")


def test_a_fragment_names_the_held_package_as_the_base_document_did(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Of a held display name and a held Hub URL, the base document named
    the package by the URL's id: the run's id is that name, so it is said
    as a spelling, as ``--enrich`` says it, never as one the fragment
    cannot record."""
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(
        name="m",
        base_models=["Gpt2", f"{_HUB}/gpt2", "gpt2"],
        base_model_details={0: BaseDetail(True), 1: BaseDetail(False, repo=True)},
    )
    lineage(model, 2)
    assert _codes(caplog) == [_SPELLING, _SPELLING]
    assert [line.split(": ", 1)[1] for line in said(caplog, _SPELLING)] == [
        f"base model {text} (from m) is gpt2 (from m) spelt another way; one "
        "package and one descendantOf kept"
        for text in ("Gpt2", f"{_HUB}/gpt2")
    ]


def test_a_fragment_does_not_re_warn_a_held_dot_segment(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(name="m", base_models=[f"{_HUB}/org/../x", "org/b"])
    lineage(model, 1)
    assert _DOT not in _codes(caplog)
    lineage(model)
    assert _DOT in _codes(caplog)


def test_each_spelling_is_said_once_whatever_its_detail(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A card's ``Gpt2`` and the GGUF display name ``Gpt2`` are one text:
    one spelling line, not one per statement."""
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(
        name="m",
        base_models=["GPT2", "Gpt2", "Gpt2", "gpt2", "gpt2"],
        base_model_details={1: BaseDetail(True)},
    )
    assert lineage(model)[0] == [("GPT2", None)]
    assert [line.split(": ", 1)[1] for line in said(caplog, _SPELLING)] == [
        f"base model {text} (from m) is GPT2 (from m) spelt another way; one "
        "package and one descendantOf kept"
        for text in ("Gpt2", "gpt2")
    ]


def test_a_shared_line_names_each_organisation(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(
        name="m",
        base_models=[f"{_HUB}/org/a", f"{_HUB}/org/a", "org/a"],
        base_model_details={
            0: BaseDetail(False, None, "A", repo=True),
            1: BaseDetail(False, None, "B", repo=True),
        },
    )
    lineage(model)
    (line,) = said(caplog, _SPELLING)
    assert "names each of org/a (organization A), org/a (organization B);" in line


def test_a_shared_text_stated_twice_is_said_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(
        name="m",
        base_models=["Mistral", "Mistral", "Mistral", "Mistral"],
        base_model_details={0: BaseDetail(True, "v0.1"), 1: BaseDetail(True, "v0.2")},
    )
    lineage(model)
    assert len(said(caplog, _SPELLING)) == 1


def test_two_releases_meeting_one_package_of_another_run_say_it_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    exporter = Spdx3JsonExporter()
    held = spdx3.ai_AIPackage(spdxId="urn:held", name="org/a", creationInfo=_make_ci())
    exporter.add_package(held)
    model = AiModelMetadata(
        name="m",
        base_models=["org/a", "ORG/A"],
        base_model_details={0: BaseDetail(False, "v1"), 1: BaseDetail(False, "v2")},
    )
    base_model_lineage_from("urn:m", "m", model, context(exporter))
    assert edges(exporter, "urn:m") == [("org/a", None)]
    assert len(said(caplog, _SPELLING)) == 1


def test_a_package_another_model_drew_takes_the_joined_version() -> None:
    exporter = Spdx3JsonExporter()
    ctx = context(exporter)
    first = AiModelMetadata(
        name="a", base_models=["Gpt2"], base_model_details={0: BaseDetail(True)}
    )
    base_model_lineage_from("urn:a", "a", first, ctx)
    second = AiModelMetadata(
        name="b", base_models=["gpt2"], base_model_details={0: BaseDetail(False, "v1")}
    )
    base_model_lineage_from("urn:b", "b", second, ctx)
    (stub,) = stub_packages(exporter)
    assert (str(stub.name), stub.software_packageVersion) == ("gpt2", "v1")


@pytest.mark.parametrize(
    ("base", "detail", "comment"),
    [
        (f"{_HUB}//data/m", BaseDetail(False, repo=True), BASE_MODEL_UNLOCATED_COMMENT),
        ("Local", BaseDetail(True, repo=True), BASE_MODEL_UNLOCATED_COMMENT),
        (f"{_HUB}/org/../x", None, BASE_MODEL_UNLOCATED_COMMENT),
        ("my model", None, BASE_MODEL_STUB_COMMENT),
        ("Local", BaseDetail(True), BASE_MODEL_STUB_COMMENT),
    ],
    ids=["repo-url-of-a-path", "display-beside-it", "dot-segment", "text", "display"],
)
def test_a_stub_says_whether_a_url_was_stated(
    base: str, detail: BaseDetail | None, comment: str
) -> None:
    """A stub whose stated URL cannot be a locator says so; one stated
    with no URL says no repository was stated."""
    details = {} if detail is None else {0: detail}
    model = AiModelMetadata(name="m", base_models=[base], base_model_details=details)
    (stub,) = stub_packages(lineage(model)[1])
    assert (stub.comment, list(stub.externalRef)) == (comment, [])


def test_edges_of_many_base_models_sort_in_stated_order() -> None:
    """Relationship ids sort as the base models are stated, past nine."""
    bases = [f"org/m{i}" for i in range(12)]
    found, exporter = lineage(AiModelMetadata(name="m", base_models=bases))
    assert [name for name, _ in found] == bases
    objects = exporter.object_set.objects
    named = {require_spdx_id(o): str(o.name) for o in stub_packages(exporter)}
    edges_by_id = {
        require_spdx_id(o): named[str(o.to[0])]
        for o in objects
        if isinstance(o, spdx3.Relationship)
    }
    assert [edges_by_id[i] for i in sorted(edges_by_id)] == bases
