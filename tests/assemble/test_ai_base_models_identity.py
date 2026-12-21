# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a base model package is found by: the identity of the text that
made it (two spellings of a URL with no locator are one package), a
relation tag's identity computed once, the file each spelling is from,
and no credential in a name, an spdxId or a line.

See also: :mod:`tests.assemble.test_ai_base_models_several` (the lineage)
and :mod:`tests.core.test_base_model_key` (the identity rule).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import time

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_model_sbom
from pitloom.assemble.spdx3._ai_base_model import base_model_lineage_from
from pitloom.core import base_models
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_key import base_model_identity
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.model_name_cap import MAX_MODEL_NAME_CHARS
from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT, BASE_MODEL_STUB_COMMENT
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from tests._author_routes import CREATED
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

from ._base_lineage import context, edges, lineage, said, stub_packages
from .conftest import _make_ci

_HUB = "https://huggingface.co"
_SPELLING = "model-field-conflict/base-model-spelling"
_DOTTED = "model-field-invalid/base-dot-segment"
_WEAK = "https://e.org/get?model_key"


def _locators(package: spdx3.ai_AIPackage) -> list[str]:
    return [
        str(locator)
        for ref in package.externalRef
        if isinstance(ref, spdx3.ExternalRef)
        for locator in ref.locator
    ]


@pytest.mark.parametrize(
    ("bases", "names"),
    [
        (
            [f"{_HUB}/org/../x?code=A", "HTTPS://huggingface.co/org/../x?code=A"],
            [f"{_HUB}/org/../x?code"],
        ),
        (
            [f"{_HUB}/org/../x?code=A", f"{_HUB}/org/../x?code=B"],
            [f"{_HUB}/org/../x?code"] * 2,
        ),
    ],
    ids=["one-model-two-spellings", "two-models"],
)
def test_a_stub_with_no_locator_is_found_by_its_text_s_identity(
    bases: list[str], names: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    """A dotted URL has no locator to tell its model by: the identity of
    the text that made its stub does, so two spellings of one fold (said
    once) and two values of a possible credential stay two."""
    caplog.set_level(logging.INFO, logger="pitloom")
    found, exporter = lineage(AiModelMetadata(name="m", base_models=bases))
    assert [name for name, _ in found] == names
    assert all(not _locators(p) for p in stub_packages(exporter))
    assert len(said(caplog, _SPELLING)) == 2 - len(names)
    assert len(said(caplog, _DOTTED)) == 2


def test_a_relation_tag_is_keyed_by_the_identity_of_its_text() -> None:
    """Two bases that differ by a possible credential's value share a name:
    the tag's relation is on the edge of the one its text names."""
    first, second = (f"https://x.org/m?model_key={v}" for v in ("a", "b"))
    model = AiModelMetadata(
        name="m",
        base_models=[first, second],
        base_model_relations={first: "finetune"},
    )
    assert [comment for _, comment in lineage(model)[0]] == [
        "derivation: finetune",
        None,
    ]


def test_each_relation_tag_s_identity_is_computed_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With many bases and many tags, each tag's identity is read once, not
    once per base (a hostile Hub answer stays linear)."""
    calls: list[str] = []
    real = base_model_identity

    def spy(text: str) -> frozenset[str]:
        calls.append(text)
        return real(text)

    monkeypatch.setattr(base_models, "base_model_identity", spy)
    tags = {f"org/t{i}-{'x' * 900}": "finetune" for i in range(100)}
    bases = [f"org/b{i}" for i in range(100)]
    model = AiModelMetadata(name="m", base_models=bases, base_model_relations=tags)
    started = time.monotonic()
    found, _ = lineage(model)
    assert time.monotonic() - started < 30  # a hang guard, not a measure
    assert len(found) == 100 and all(comment is None for _, comment in found)
    assert sum(text in tags for text in calls) == len(tags)


def test_a_claim_with_no_source_label_names_the_model_s_file(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="pitloom")
    claims = [
        cm.Claim(
            field="base_model",
            source=cm.SourceRef(label="m.gguf", kind=cm.KIND_CARD, location="k"),
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
        ),
        cm.Claim(
            field="base_model",
            source=cm.SourceRef(label="", kind=cm.KIND_CARD, location="j"),
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
        ),
    ]
    model = AiModelMetadata(
        name="m",
        base_models=[f"{_HUB}/org/a", "org/a"],
        provenance={"base_model": claims_entry(*claims)},
    )
    lineage(model)
    assert said(caplog, _SPELLING) == [
        f"FORMAT=unknown FILE=m: base model {_HUB}/org/a (from m.gguf) is org/a "
        "(from m) spelt another way; one package and one descendantOf kept"
    ]


@pytest.mark.parametrize(
    ("bases", "secret", "code"),
    [
        (["https://u:SPACE PW@huggingface.co/org/a", "org/a"], "SPACE PW", _SPELLING),
        (["org/a", "https://u:SPACE PW@huggingface.co/org/a"], "SPACE PW", _SPELLING),
        (["https://u:DOT PW@huggingface.co/org/../x"], "DOT PW", _DOTTED),
        (["https://e.org/m?ToKeN=MIXSEC"], "MIX", None),
    ],
    ids=["space-password-first", "space-password-later", "dotted", "mixed-case-name"],
)
def test_no_credential_reaches_a_name_an_spdxid_or_a_line(
    bases: list[str], secret: str, code: str | None, caplog: pytest.LogCaptureFixture
) -> None:
    """A password with white space, and a secret parameter named in mixed
    letter case, are masked in each line and left out of each name."""
    caplog.set_level(logging.INFO, logger="pitloom")
    _, exporter = lineage(AiModelMetadata(name="m", base_models=bases))
    for package in stub_packages(exporter):
        assert secret not in str(package.name)
        assert secret not in require_spdx_id(package)
    assert secret not in caplog.text
    assert code is None or said(caplog, code)


def test_a_hub_part_with_a_spaced_password_is_warned_of(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``hf.base_model`` states the first base as written, which the
    credential check names and masks."""
    caplog.set_level(logging.INFO, logger="pitloom")
    card = {"base_model": ["https://u:SPACE PW@huggingface.co/org/a", "org/b"]}
    with _patch_hf_calls(card_data=card):
        sbom = generate_model_sbom("acme/model", creation_metadata=CREATED)
    graph = json.loads(sbom)["@graph"]
    assert any("SPACE PW" in json.dumps(e) for e in graph)  # as written
    written = said(caplog, "credentials-unsafe/written")
    assert any("/statement/metadata/hf.base_model" in line for line in written)
    assert "SPACE PW" not in caplog.text


def test_two_spellings_masked_alike_differ_only_in_a_masked_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Two passwords of one URL: the line never reads "X is X"."""
    caplog.set_level(logging.INFO, logger="pitloom")
    bases = ["https://u:PWONE@e.org/m", "https://u:PWTWO@e.org/m"]
    found, _ = lineage(AiModelMetadata(name="m", base_models=bases))
    assert len(found) == 1
    assert said(caplog, _SPELLING) == [
        "FORMAT=unknown FILE=m: base model https://***:***@e.org/m (from m) and "
        "the one from m differ only in a masked value; one package and one "
        "descendantOf kept"
    ]


@pytest.mark.parametrize(
    ("name", "locator", "stated", "found"),
    [
        ("org/a", None, "org/a", True),
        ("org/a", None, "Org/A", True),
        (_WEAK, f"{_WEAK}=llama", f"{_WEAK}=llama", True),
        (_WEAK, f"{_WEAK}=llama", f"{_WEAK}=mistral", False),
    ],
    ids=["plain-id", "plain-id-cased", "same", "other"],
)
def test_a_package_of_another_run_is_found(
    name: str, locator: str | None, stated: str, found: bool
) -> None:
    """A package this document did not draw (an earlier run's) is the
    base model by its name, a Hub id in any letter case; when the
    statement holds more than the name (a weak value), only by a locator
    that names the same model."""
    exporter = Spdx3JsonExporter()
    held = spdx3.ai_AIPackage(spdxId="urn:held", name=name, creationInfo=_make_ci())
    if locator is not None:
        ref = spdx3.ExternalRef(comment=BASE_MODEL_REF_COMMENT)
        ref.externalRefType = spdx3.ExternalRefType.altWebPage
        ref.locator = [locator]
        held.externalRef.append(ref)
    exporter.add_package(held)
    model = AiModelMetadata(name="m", base_models=[stated])
    base_model_lineage_from("urn:m", "m", model, context(exporter))
    assert (len(stub_packages(exporter)) == 1) is found


def test_a_long_organization_is_cut_and_said(
    caplog: pytest.LogCaptureFixture,
) -> None:
    organization = "O" * (MAX_MODEL_NAME_CHARS + 1)
    model = AiModelMetadata(
        name="m",
        base_models=["Base"],
        base_model_details={0: BaseDetail(True, organization=organization)},
    )
    _, exporter = lineage(model)
    (agent,) = [o for o in exporter.object_set.objects if isinstance(o, spdx3.Agent)]
    assert len(str(agent.name)) <= MAX_MODEL_NAME_CHARS
    (line,) = said(caplog, "over-cap")
    assert "base model originator name cut" in line


def test_a_base_that_is_no_id_and_no_url_gives_a_stub_with_no_locator() -> None:
    """Never a Hub URL made of a text that is no repository id."""
    with _patch_hf_calls(card_data={"base_model": "o/m@"}):
        sbom = generate_model_sbom("acme/model", creation_metadata=CREATED)
    graph = json.loads(sbom)["@graph"]
    (stub,) = [e for e in graph if e.get("name") == "o/m@"]
    assert "externalRef" not in stub  # no empty reference
    assert stub["comment"] == BASE_MODEL_STUB_COMMENT
    assert "huggingface.co/o/m" not in sbom
    assert [e["to"] for e in graph if e.get("relationshipType") == "descendantOf"] == [
        [stub["spdxId"]]
    ]


def test_a_hub_id_of_another_model_renames_a_display_name_s_stub() -> None:
    """Models of one document: one file's display name drew the stub, the
    next one's card id of it names it, with its Hub link; a third's other
    spelling of the id finds it named, and renames it no more."""
    exporter = Spdx3JsonExporter()
    ctx = context(exporter)
    shown = AiModelMetadata(
        name="a", base_models=["Gpt2"], base_model_details={0: BaseDetail(True)}
    )
    base_model_lineage_from("urn:a", "a", shown, ctx)
    for name, base in [("b", "gpt2"), ("c", "GPT2")]:
        model = AiModelMetadata(name=name, base_models=[base])
        base_model_lineage_from(f"urn:{name}", name, model, ctx)
    (stub,) = stub_packages(exporter)
    assert (str(stub.name), _locators(stub)) == ("gpt2", [f"{_HUB}/gpt2"])
    assert stub.comment is None


def test_two_releases_meet_one_package_of_another_run_once() -> None:
    """A package of another run names no release: two that differ by their
    version both find it, one edge."""
    exporter = Spdx3JsonExporter()
    held = spdx3.ai_AIPackage(spdxId="urn:held", name="org/a", creationInfo=_make_ci())
    exporter.add_package(held)
    model = AiModelMetadata(
        name="m",
        base_models=["org/a", "org/a"],
        base_model_details={0: BaseDetail(False, "v1"), 1: BaseDetail(False, "v2")},
    )
    base_model_lineage_from("urn:m", "m", model, context(exporter))
    assert len(stub_packages(exporter)) == 1
    assert edges(exporter, "urn:m") == [("org/a", None)]
