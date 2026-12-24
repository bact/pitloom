# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A library caller's claim that breaks a rule is refused with a coded error
where another claim is written from it, and a bad entry of ``agrees`` never
reaches the SBOM.

See also: :mod:`pitloom.core.invalid_claim` and
tests/core/test_agrees_left_out.py.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.entry import ClaimEntry, entry_claims
from pitloom.core.creation import CreationMetadata
from pitloom.core.dataset_roles import implied_dataset_role
from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectMetadata
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import CodedValueError, code_of
from tests._assembling import build
from tests._base_model_steps import met, read_model

pytestmark = pytest.mark.handed_in_bad_data

_BAD_ENTRY = cm.Agreeing(source="zz", asserter=cm.AI_AGENT, basis=cm.MEASURED)


def _claim(field: str, kind: cm.SourceKind, **facets: Any) -> cm.Claim:
    claim = cm.Claim(
        field=field,
        source=cm.SourceRef(label="r.md", kind=kind),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
    return replace(claim, **facets)


def _entry(claim: cm.Claim) -> str:
    return ClaimEntry.of((claim,))


def _sbom(*models: AiModelMetadata, project: ProjectMetadata | None = None) -> str:
    creation = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
    document = DocumentModel(
        project=project or ProjectMetadata(name="p", version="1"),
        ai_models=list(models),
        creation_metadata=creation,
    )
    return build(document, offline=True).to_json()


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "claim-invalid/agreeing-source"
    ]


_BROKEN: dict[str, tuple[dict[str, Any], str]] = {
    "pair": ({"asserter": cm.AI_AGENT}, "asserter-basis-pair"),
    "sourceless": ({"source": None}, "source-missing"),
}


@pytest.mark.parametrize("broken", _BROKEN)
@pytest.mark.parametrize(
    ("declared", "locked", "of"),
    [
        (["numpy==1.0"], None, "dependencies"),
        (["numpy>=1.0"], ["numpy==2.0"], "locked_dependencies"),
        ([], ["numpy==2.0"], "locked_dependencies"),
        (None, None, "project_url.Homepage"),
    ],
    ids=["declared", "lock-over-range", "lock-only", "url"],
)
def test_a_project_s_broken_claim_is_refused(
    declared: list[str] | None, locked: list[str] | None, of: str, broken: str
) -> None:
    facets, rule = _BROKEN[broken]
    project = ProjectMetadata(name="p", version="1", dependencies=declared or [])
    if declared:
        sound = _claim("dependencies", cm.KIND_MANIFEST)
        project.provenance["dependencies"] = _entry(sound)
    if locked:
        project.locked_dependencies = locked
        lock = _claim("locked_dependencies", cm.KIND_LOCK_FILE, **facets)
        project.provenance["locked_dependencies"] = _entry(lock)
    elif declared:
        listing = _claim("dependencies", cm.KIND_MANIFEST, **facets)
        project.provenance["dependencies"] = _entry(listing)
    else:
        project.urls = {"Homepage": "https://example.org"}
        url = _claim(of, cm.KIND_MANIFEST, **facets)
        project.provenance["urls"] = _entry(url)
    with pytest.raises(CodedValueError, match=rule) as caught:
        _sbom(project=project)
    assert code_of(caught.value) == "claim-invalid/entry"
    assert f" {of}: " in str(caught.value)


def test_a_url_table_of_plain_text_is_refused() -> None:
    project = ProjectMetadata(
        name="p", version="1", urls={"Homepage": "https://example.org"}
    )
    project.provenance["urls"] = "said by me"
    with pytest.raises(CodedValueError, match=r"urls: .*no-claim"):
        _sbom(project=project)


@pytest.mark.parametrize("asserter", [cm.SBOM_AUTHOR, cm.AI_AGENT])
def test_one_who_parses_nothing_may_declare_a_dependency(asserter: cm.Asserter) -> None:
    """Its version is no ``parsed`` claim, which would break a rule."""
    basis = cm.INFERRED
    listing = _claim("dependencies", cm.KIND_MANIFEST, asserter=asserter, basis=basis)
    project = ProjectMetadata(name="p", version="1", dependencies=["numpy==1.0"])
    project.provenance["dependencies"] = _entry(listing)
    assert "numpy" in _sbom(project=project)


@pytest.mark.parametrize("broken", _BROKEN)
def test_a_broken_claim_of_a_base_model_written_anew_is_refused(broken: str) -> None:
    """A placeholder left out writes the entry anew."""
    facets, rule = _BROKEN[broken]
    claim = _claim("base_model", cm.KIND_ARTIFACT_CONTENT, **facets)
    model = AiModelMetadata(name="org/me", base_models=["org/a", "unknown"])
    model.provenance["base_model"] = ClaimEntry.of((claim, claim))
    with pytest.raises(CodedValueError, match=rule):
        _sbom(model)


def test_a_relation_with_no_source_implies_no_dataset_role() -> None:
    model = AiModelMetadata(
        name="org/me", base_models=["org/a"], base_model_relation="finetune"
    )
    claim = _claim("base_model_relation", cm.KIND_CARD, source=None)
    model.provenance["base_model_relation"] = _entry(claim)
    with pytest.raises(CodedValueError, match="source-missing"):
        implied_dataset_role(model)


@pytest.mark.parametrize(
    "field", ["base_model", "name", "license", "base_model_relation"]
)
@pytest.mark.parametrize("detail", ["full", "bases-unchanged"])
def test_a_bad_entry_never_reaches_the_sbom(
    field: str, detail: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Also where the base models are the ones read, so none is settled."""
    model = read_model("org/a")
    if detail == "full":
        model = AiModelMetadata(name="org/me", base_models=["org/a"])
    claim = _claim(field, cm.KIND_ARTIFACT_CONTENT, agrees=(_BAD_ENTRY,))
    model.provenance[field] = _entry(claim)
    assert '"zz"' not in (sbom := _sbom(model)) and "Agrees: zz" not in sbom
    assert '\\"zz\\"' not in sbom
    assert len(_warnings(caplog)) == 1


@pytest.mark.parametrize(
    ("agreeing", "kept", "warned"),
    [(_BAD_ENTRY, False, 1), (cm.Agreeing(source="zz"), True, 0)],
    ids=["bad", "sound"],
)
def test_a_claim_of_another_value_is_noted_less_its_bad_entry(
    agreeing: cm.Agreeing,
    kept: bool,
    warned: int,
    tmp_path: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    model = read_model("org/a")
    model.base_models = ["org/b"]
    claim = _claim(
        "base_model", cm.KIND_ARTIFACT_CONTENT, value="org/c", agrees=(agreeing,)
    )
    model.provenance["base_model"] = _entry(claim)
    with caplog.at_level(logging.WARNING):
        entry = met(tmp_path, model).provenance["base_model"]
    assert isinstance(entry, cm.ClaimText)
    (noted,) = entry_claims(entry) or ()
    assert ("Agrees: zz" in (noted.note or "")) is kept
    assert len(_warnings(caplog)) == warned
