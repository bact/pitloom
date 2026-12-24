# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the ``minimal`` detail filter on an entry in the claim form
(:class:`~pitloom.core.claim.ClaimText`): it drops an entry only when it is
a plain statement of a transparent manifest (the owner's ruling of
2026-12-08), and its parity with today's rule over the legacy mapping and
the golden file of the model readers.

See also: :func:`pitloom.assemble.spdx3._provenance_minimal.filter_high_signal`,
``tests/assemble/test_annotation_provenance_core.py`` (today's form).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._provenance_minimal import (
    TRANSPARENT_KINDS,
    comment_provenance,
    filter_high_signal,
)
from pitloom.assemble.spdx3.provenance import emit_provenance
from pitloom.core.claim import (
    DECLARED,
    LEGACY_MAPPINGS,
    ORIGINATOR,
    READ,
    ChangeSteps,
    Claim,
    ClaimText,
    SourceKind,
    SourceRef,
    claim_string,
    legacy_lookup,
)
from pitloom.core.claim._legacy_methods import LegacyMapping
from pitloom.core.provenance import ProvenanceConfig, parse_provenance_value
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
#: The labels of today's transparent sources, as the writers spell them, and
#: two that are not.
_TRANSPARENT_LABELS = (
    "pyproject.toml",
    "Hatchling build backend",
    "setup.cfg",
    "setup.py",
    "wheel METADATA",
    "sdist PKG-INFO",
    "Hugging Face Hub",
)
_LANDS = ("claim", "rule")
_OTHER_LABELS = ("README.md", "model.gguf")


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


def test_the_form_is_the_type_never_the_keys() -> None:
    """The same text unmarked is today's form: ``Asserter`` and ``Basis``
    are notes to today's parser, so it drops what the claim form keeps."""
    text = claim_string(dataclasses.replace(_PLAIN, asserter="other-party"))
    assert _kept(ClaimText(text))
    assert not _kept(text)


# The parity of the two rules: an old-form string and the claim the legacy
# mapping gives of it.


def _claim_of_row(row: LegacyMapping, label: str) -> Claim:
    return Claim(
        field="f",
        source=SourceRef(label=label, kind=row.source_kind),
        asserter=row.asserter,
        basis=row.basis,
        method=None if row.method_class == READ else row.method_class,
        technique=row.technique,
        rule=row.rule,
    )


#: Every legacy row that maps to a claim: a ``Method`` read as a claim, and
#: one that is a selection ``rule`` (``latest-release``,
#: ``running-environment``). The ``stand-in`` and ``change`` rows are no
#: claim of their own.
_CLAIM_ROWS = [
    row for row in LEGACY_MAPPINGS if row.family == "method" and row.lands_on in _LANDS
]
#: The rows where today's rule and the ruling's disagree on a transparent
#: label, sorted: ``(legacy, variant, outcome)``. Reported to the owner, not
#: resolved here. ``lfs_pointer`` and the header budget's ``array_length``
#: agree: their technique (``pointer-oid``, ``stated-count``) keeps them.
#: ``hub_dataset_id`` (``location``) and ``yaml_frontmatter`` are of the
#: source kind ``card``, transparent whatever the label: they differ on every
#: label (see :func:`_expected_on_other_label`); the rest differ because the
#: ruling drops a plain claim of a transparent label that today's rule keeps
#: for its ``Method``.
_DIVERGING_ROWS: list[tuple[str, str | None, str]] = [
    ("flit_dynamic_metadata", None, "old-kept-new-dropped"),
    ("hub_dataset_id", "GGUF location", "old-kept-new-dropped"),
    ("hub_dataset_id", "location", "old-kept-new-dropped"),
    (
        "inspect_caller",
        "a value the caller gave (a hyperparameter)",
        "old-kept-new-dropped",
    ),
    ("pdm_dynamic_version", None, "old-kept-new-dropped"),
    ("pinned_requirements", None, "old-kept-new-dropped"),
    ("resolved_lockfile", None, "old-kept-new-dropped"),
    ("yaml_frontmatter", None, "old-kept-new-dropped"),
]


DROPPED = "old-kept-new-dropped"


def _outcome(row: LegacyMapping, label: str) -> str | None:
    old = _kept(f"Source: {label} | Method: {row.legacy}")
    new = _kept(_marked(_claim_of_row(row, label)))
    if old == new:
        return None
    return "old-kept-new-dropped" if old else "old-dropped-new-kept"


def _plain_manifest_row(row: LegacyMapping) -> bool:
    """Whether the claim of *row* is a plain statement of a transparent
    manifest by its kind alone: ``originator``, ``declared``, read, no
    technique."""
    return (
        row.source_kind in TRANSPARENT_KINDS
        and row.asserter == ORIGINATOR
        and row.basis == DECLARED
        and row.method_class == READ
        and row.technique is None
    )


def test_the_two_rules_agree_on_every_claim_row_but_the_listed() -> None:
    assert len(_CLAIM_ROWS) >= 33
    # both branches reached: a plain manifest row, and one saying how
    manifest = [r for r in _CLAIM_ROWS if r.source_kind in TRANSPARENT_KINDS]
    assert {_plain_manifest_row(r) for r in manifest} == {True, False}
    diverging: set[tuple[str, str | None, str]] = set()
    for row in _CLAIM_ROWS:
        # a plain statement of a kind of transparent manifest is dropped,
        # whatever the label; a row saying how (licenseid_detection's
        # manifest variant: matched, license-text) is kept by both rules
        same = DROPPED if _plain_manifest_row(row) else None
        for label in _OTHER_LABELS:
            assert _outcome(row, label) == same, row
        for label in _TRANSPARENT_LABELS:
            if (outcome := _outcome(row, label)) is not None:
                diverging.add((row.legacy, row.variant, outcome))
    assert sorted(diverging, key=str) == _DIVERGING_ROWS


#: The variant of a ``Method`` value read in two ways, by the ``Evidence``
#: beside it (the GGUF header budget) and by the source (a model file).
_VARIANTS: dict[tuple[str, str | None], str] = {
    ("array_length", None): "each element met",
    ("array_length", "declared"): "stated by the head",
    ("tensor_element_sum", None): "file route",
}


def _claim_of_golden(text: str) -> Claim:
    """The claim the legacy mapping gives of *text*, a model reader's
    string: its ``Method`` row (the variant by :data:`_VARIANTS`), else an
    ``originator`` statement (basis.md, rule 6)."""
    parsed = parse_provenance_value(text)
    assert set(parsed) <= {"source", "location", "method", "evidence"}, text
    source = SourceRef(label=parsed["source"], location=parsed.get("location"))
    method = parsed.get("method")
    if method is None:
        return Claim(field="f", source=source, asserter="originator", basis="declared")
    variant = _VARIANTS.get((method, parsed.get("evidence")))
    (row,) = [
        row
        for row in legacy_lookup("method", method)
        if row.lands_on == "claim" and (variant is None or row.variant == variant)
    ]
    return _claim_of_row(row, parsed["source"])


def test_the_two_rules_agree_on_every_golden_string() -> None:
    golden: dict[str, dict[str, str]] = json.loads(_GOLDEN.read_bytes())
    every = [text for entries in golden.values() for text in entries.values()]
    # A claim string (it has a ``Kind``) has no legacy string to map: the
    # strings left are the entries a model reader keeps in today's form (a
    # licence: PT2's, TensorFlow Lite's and two Core ML files').
    strings = [text for text in every if " | Kind: " not in text]
    assert len(strings) == 4 and len(strings) < len(every)
    for text in strings:
        assert _kept(text) == _kept(_marked(_claim_of_golden(text))), text
