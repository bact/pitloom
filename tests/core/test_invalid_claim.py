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

from pitloom.assemble.spdx3._conflict_written import with_note
from pitloom.assemble.spdx3._dep_hashes import locked_hash_entry
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import with_caller_bases
from pitloom.core.claim.entry import ClaimEntry, entry_claims
from pitloom.core.creation import CreationMetadata
from pitloom.core.dataset_roles import implied_dataset_role
from pitloom.core.document import DocumentModel
from pitloom.core.invalid_claim import caller_entry, given_claims
from pitloom.core.locked_hash import LockedHash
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


def _entry(claim: cm.Claim) -> ClaimEntry:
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


def test_a_broken_claim_that_gave_way_is_refused() -> None:
    """The rule is of the claim, whichever side wins: a range over which the
    lock's version stands."""
    project = ProjectMetadata(name="p", version="1", dependencies=["numpy<2"])
    project.locked_dependencies = ["numpy==2.0"]
    listing = _claim("dependencies", cm.KIND_MANIFEST, rule="nope")
    project.provenance["dependencies"] = _entry(listing)
    with pytest.raises(CodedValueError, match=r" dependencies: .*rule-unknown"):
        _sbom(project=project)


@pytest.mark.parametrize("stated", ["numpy>=1.0", "numpy==1.0"])
def test_a_broken_claim_of_one_requirement_is_refused(stated: str) -> None:
    """Of a list read from two files, whose own entry is sound."""
    first = _claim("dependencies", cm.KIND_MANIFEST)
    second = replace(first, source=cm.SourceRef(label="s.md", kind=cm.KIND_MANIFEST))
    project = ProjectMetadata(name="p", version="1", dependencies=[stated])
    project.provenance["dependencies"] = ClaimEntry.of((first, second))
    project.dependency_claims = {stated: (first,)}
    assert "numpy" in _sbom(project=project)
    project.dependency_claims = {stated: (replace(first, asserter=cm.AI_AGENT),)}
    with pytest.raises(CodedValueError, match=" dependencies: .*pair") as caught:
        _sbom(project=project)
    assert code_of(caught.value) == "claim-invalid/entry"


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
    model.license = "MIT"  # an entry of a model with no licence is dropped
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


_RANGE = (["numpy<2"], ["numpy==2.0"])
_PIN = (["numpy==1.0"], None)
_ONE_KEY = cm.SourceRef(label="r.md", kind=cm.KIND_LOCK_FILE, location=("a",))


@pytest.mark.parametrize(
    ("shape", "of", "facets"),
    [
        (_RANGE, "dependencies", {"asserter": cm.SBOM_AUTHOR}),
        (_PIN, "dependencies", {"method": "nope"}),
        (_PIN, "dependencies", {"technique": "nope"}),
        (_PIN, "dependencies", {"rule": "nope"}),
        (_RANGE, "locked_dependencies", {"rule": "nope"}),
        (_RANGE, "locked_dependencies", {"source": _ONE_KEY}),
    ],
    ids=[
        "range-author",
        "pin-method",
        "pin-technique",
        "pin-rule",
        "lock-rule",
        "lock-one-key",
    ],
)
def test_a_facet_pitloom_writes_over_refuses_nothing(
    shape: tuple[list[str], list[str] | None], of: str, facets: dict[str, Any]
) -> None:
    declared, locked = shape
    project = ProjectMetadata(name="p", version="1", dependencies=declared)
    listing = facets if of == "dependencies" else {}
    project.provenance["dependencies"] = _entry(
        _claim("dependencies", cm.KIND_MANIFEST, **listing)
    )
    if locked:
        project.locked_dependencies = locked
        lock = facets if of == "locked_dependencies" else {}
        project.provenance["locked_dependencies"] = _entry(
            _claim("locked_dependencies", cm.KIND_LOCK_FILE, **lock)
        )
    assert "numpy" in _sbom(project=project)


@pytest.mark.parametrize(
    "facets",
    [
        {"technique": "merkle-root", "method": cm.DERIVED, "basis": cm.MEASURED},
        {"method": cm.SYNTHESIZED, "basis": cm.INFERRED, "rule": "explicit-pin"},
    ],
    ids=["merkle", "concluded"],
)
def test_a_claim_that_needs_no_source_is_written(facets: dict[str, Any]) -> None:
    claim = _claim("x", cm.KIND_MANIFEST, source=None, asserter=cm.SBOM_TOOL)
    claim = replace(claim, **facets)
    assert caller_entry(claim).claims == (claim,)


def test_a_bad_entry_is_left_out_not_refused(
    caplog: pytest.LogCaptureFixture,
) -> None:
    claim = _claim("x", cm.KIND_MANIFEST, agrees=(_BAD_ENTRY,))
    assert caller_entry(claim, file="f.toml").claims == (replace(claim, agrees=()),)
    (line,) = _warnings(caplog)
    assert line.startswith("FILE=f.toml: x: ")


@pytest.mark.parametrize(("file", "named"), [(None, "r.md"), ("f.toml", "f.toml")])
def test_the_error_names_the_file(file: str | None, named: str) -> None:
    claim = _claim("x", cm.KIND_MANIFEST, asserter=cm.AI_AGENT)
    with pytest.raises(CodedValueError) as caught:
        caller_entry(claim, file=file)
    assert str(caught.value).startswith(f"FILE={named}: x: ")


def test_a_callers_entry_that_holds_no_claim_is_refused() -> None:
    """The error names its file where that much was read."""
    for entry, named in (
        ("said by me", "FILE=-: x: a provenance entry is not a claim"),
        (cm.ClaimText("Source: a | Source: b"), "FILE=a: x: "),
    ):
        with pytest.raises(CodedValueError) as caught:
            given_claims(entry, "x")
        assert str(caught.value).startswith(named)
    claim = _claim("x", cm.KIND_MANIFEST)
    assert given_claims(_entry(claim), "x") == (claim,)


def test_a_broken_lock_claim_gives_no_hash_or_note() -> None:
    source = cm.SourceRef(label="uv.lock", kind=cm.KIND_LOCK_FILE, listed="uv.lock")
    lock = _claim("locked_dependencies", cm.KIND_LOCK_FILE, source=source)
    with pytest.raises(CodedValueError, match="listed-same-as-source"):
        locked_hash_entry(_entry(lock), "numpy", LockedHash("0" * 64, "#/a"))
    broken = _claim("name", cm.KIND_MANIFEST, asserter=cm.AI_AGENT)
    with pytest.raises(CodedValueError, match="asserter-basis-pair"):
        with_note("", broken, "a note")


@pytest.mark.parametrize(
    ("bases", "value", "settled"),
    [
        (["org/a"], None, False),
        (["org/a"], "org/a", False),
        (["org/a"], "org/c", True),
        ([], None, False),
        ([], "org/c", True),
    ],
)
def test_only_a_value_of_another_base_model_settles_an_entry(
    bases: list[str], value: str | None, settled: bool
) -> None:
    model = read_model(*bases)
    claim = _claim("base_model", cm.KIND_ARTIFACT_CONTENT, value=value)
    model.provenance["base_model"] = _entry(claim)
    assert (with_caller_bases(model) is not model) is settled
