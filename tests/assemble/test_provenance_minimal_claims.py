# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the ``minimal`` detail filter on an entry in the claim form
(:class:`~pitloom.core.claim.ClaimText`): it drops an entry only when it is
a plain statement of a transparent manifest (the owner's ruling of
2026-12-08); and the golden file of the model readers.

See also: :func:`pitloom.assemble.spdx3._provenance_minimal.filter_high_signal`,
``tests/assemble/test_annotation_provenance_core.py``.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_minimal import (
    comment_provenance,
    filter_high_signal,
)
from pitloom.assemble.spdx3.provenance import emit_provenance
from pitloom.core.claim import (
    ChangeSteps,
    Claim,
    ClaimText,
    SourceKind,
    SourceRef,
    claim_string,
)
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

pytestmark = pytest.mark.platform  # reads the golden file

_GOLDEN = Path(__file__).parents[1] / "fixtures" / "aimodels" / "provenance-golden.json"
#: A plain statement of a transparent manifest: the one entry dropped.
_PLAIN = Claim(
    field="name",
    source=SourceRef(label="pyproject.toml", kind="manifest", location="project.name"),
    asserter="originator",
    basis="declared",
)


def _kept(entry: str) -> bool:
    return bool(filter_high_signal({"f": entry}))


def _marked(claim: Claim) -> ClaimText:
    return ClaimText(claim_string(claim))


def test_a_plain_statement_of_a_transparent_manifest_is_dropped() -> None:
    assert not _kept(_marked(_PLAIN))


@pytest.mark.parametrize(
    "label",
    ["setup.py, setup.cfg", "PYPROJECT.TOML", "pyproject.toml (dynamic)"],
    ids=["two-manifests", "case", "qualifier"],
)
def test_a_transparent_label_is_read_as_today(label: str) -> None:
    source = dataclasses.replace(_PLAIN.source or SourceRef(label=""), label=label)
    assert not _kept(_marked(dataclasses.replace(_PLAIN, source=source)))


#: Each condition of the ruling, the only one that fails: the entry is kept.
_ONE_FAILS: dict[str, dict[str, object]] = {
    "asserter": {"asserter": "other-party"},
    "basis": {"basis": "detected"},
    "method": {"method": "parsed"},
    "technique": {"technique": "list-split"},
    "change": {"change": ChangeSteps(written="MIT License", kinds=("respelled",))},
    "superseded": {"superseded": "GPL-2.0"},
    "source-other": {"source": SourceRef(label="README.md", location="project.name")},
    "source-one-other": {"source": SourceRef(label="setup.py, README.md")},
    "source-empty": {"source": SourceRef(label=" ")},
    "no-source": {"source": None},
    "classifier": {
        "source": SourceRef(label="pyproject.toml", location="project.Classifiers")
    },
}


#: A claim of a source KIND, whatever its label: ``card`` and ``repository``
#: are transparent when plain; ``registry`` is not.
_KIND_CASES: dict[str, tuple[SourceKind, str, dict[str, object], bool]] = {
    "card": ("card", "#/license", {}, False),
    "repository": ("repository", "#/model_type", {}, False),
    "card-technique": (
        "card",
        "#/description",
        {"method": "parsed", "technique": "first-paragraph"},
        True,
    ),
    "repository-technique": (
        "repository",
        "#/description",
        {"method": "parsed", "technique": "first-paragraph"},
        True,
    ),
    "registry": ("registry", "#/author", {}, True),
    "card-classifier": ("card", "#/classifiers/0", {}, True),
}


@pytest.mark.parametrize("name", sorted(_KIND_CASES))
def test_a_transparent_kind_is_dropped_whatever_the_label(name: str) -> None:
    kind, location, extra, kept = _KIND_CASES[name]
    source = SourceRef(label="Any label", kind=kind, location=location)
    # A facet by name, of its own type.
    claim = dataclasses.replace(
        _PLAIN,
        source=source,
        **extra,  # type: ignore[arg-type]
    )
    assert _kept(_marked(claim)) is kept


@pytest.mark.parametrize(
    ("kind", "container", "kept"),
    [
        ("card", None, True),
        ("card", "https://huggingface.co/datasets/o/d", False),
        ("companion-file", None, False),
    ],
    ids=["local-card", "hub-card", "other-kind"],
)
def test_a_dataset_keeps_what_a_local_card_states(
    kind: SourceKind, container: str | None, kept: bool
) -> None:
    """At ``minimal`` and on the comment line, and on a dataset only."""
    source = SourceRef(label="c.json", kind=kind, location="#/k", container=container)
    provenance: dict[str, str] = {
        "f": _marked(dataclasses.replace(_PLAIN, source=source))
    }
    for keep in (filter_high_signal, comment_provenance):
        assert bool(keep(provenance, of_dataset=True)) is kept
        assert not keep(provenance)


@pytest.mark.parametrize("detail", ["minimal", "full"])
@pytest.mark.parametrize(
    ("subject", "kept"),
    [(spdx3.dataset_DatasetPackage, True), (spdx3.ai_AIPackage, False)],
    ids=["dataset", "model"],
)
def test_only_a_dataset_s_element_is_written_with_a_local_card_s_claim(
    subject: type[spdx3.software_Package], kept: bool, detail: str
) -> None:
    """In the comment at every detail, in the Annotation at ``minimal``."""
    card = SourceRef(label="README.md", kind="card", location="#/base_model")
    counted = dataclasses.replace(
        _PLAIN, asserter="sbom-tool", method="derived", technique="byte-count"
    )
    exporter, ci = Spdx3JsonExporter(), _make_ci()
    element = subject(
        spdxId="https://example.org/doc#Subject", creationInfo=ci, name="s"
    )
    exporter.add_package(element)
    annotation = emit_provenance(
        element,
        {
            "base_model": _marked(dataclasses.replace(_PLAIN, source=card)),
            "size": _marked(counted),
        },
        ci,
        _DOC_NAME,
        _DOC_UUID,
        exporter,
        provenance_config=ProvenanceConfig(format="both", detail=detail),
    )
    assert annotation is not None
    for text, held in (
        (annotation.statement, kept or detail == "full"),
        (element.comment, kept),
    ):
        assert text is not None and "size" in text
        assert ("base_model" in text) is held


@pytest.mark.parametrize("name", sorted(_ONE_FAILS))
def test_an_entry_failing_one_condition_is_kept(name: str) -> None:
    changed = dataclasses.replace(_PLAIN, **_ONE_FAILS[name])  # type: ignore[arg-type]
    assert changed != _PLAIN
    assert _kept(_marked(changed))


@pytest.mark.parametrize(
    "text",
    [claim_string(_PLAIN) + " | Zzz: x", claim_string(_PLAIN) + " | Basis: x", ""],
    ids=["unknown-key", "repeated-key", "empty"],
)
def test_a_claim_string_that_cannot_be_read_is_kept(text: str) -> None:
    assert _kept(ClaimText(text))


def test_every_golden_string_is_a_claim() -> None:
    """A model reader makes no entry of another form."""
    golden: dict[str, dict[str, str]] = json.loads(_GOLDEN.read_bytes())
    every = [text for entries in golden.values() for text in entries.values()]
    assert every and all(" | Kind: " in text for text in every)
