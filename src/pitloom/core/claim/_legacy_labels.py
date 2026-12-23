# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source labels and the segment keys of today, mapped to the new model.

A label becomes a source kind (source.md, "Kinds"); the fixed labels of
today are listed one by one, and the labels that are a form (a model
file name, a caller's script path) are rows with ``pattern`` set. A label
that names no source, or whose kind the label alone does not give, is
in :data:`UNMAPPED_LABELS` with the reason. The 15 segment keys land on
their new keys (renames-and-migration.md, "Keys").

Its rows are part of :data:`pitloom.core.claim._legacy.LEGACY_MAPPINGS`,
which :func:`pitloom.core.legacy_entry.legacy_claim_entry` searches for
``Method`` and ``Evidence`` rows only: nothing Pitloom runs uses a label or
key row yet.

See also: :mod:`pitloom.core.claim._legacy` (the whole mapping),
:mod:`pitloom.core.claim._legacy_methods` (the row types) and
``working-docs/design/provenance-taxonomy/source.md``.
"""

from __future__ import annotations

from typing import Final

from pitloom.core.claim._legacy_methods import LegacyMapping, LegacyUnmapped
from pitloom.core.claim._vocab import (
    KIND_ARTIFACT_CONTENT,
    KIND_ARTIFACT_NAME,
    KIND_BUILD_BACKEND,
    KIND_CALLER,
    KIND_CARD,
    KIND_CORE_METADATA,
    KIND_ENVIRONMENT,
    KIND_FRAGMENT,
    KIND_LOCK_FILE,
    KIND_MANIFEST,
    KIND_PACKAGE_FILE,
    KIND_PIN_FILE,
    KIND_REGISTRY,
    SourceKind,
)

__all__ = ["LEGACY_KEYS", "LEGACY_LABELS", "UNMAPPED_LABELS"]


def _label(
    area: str,
    legacy: str,
    kind: SourceKind,
    *,
    pattern: bool = False,
    note: str = "",
) -> LegacyMapping:
    """A source label (or a form of label) that is a source *kind*."""
    return LegacyMapping(
        family="label",
        area=area,
        legacy=legacy,
        lands_on="source-kind",
        pattern=pattern,
        source_kind=kind,
        note=note,
    )


def _unmapped(area: str, legacy: str, reason: str) -> LegacyUnmapped:
    return LegacyUnmapped(family="label", area=area, legacy=legacy, reason=reason)


_PM = "project-metadata"
_DP = "dependencies"
_HG = "hub-git-pypi"
_MR = "model-readers"
_LI = "licence"

#: The labels of today by kind; ``pattern`` rows are forms, not texts.
LEGACY_LABELS: Final[tuple[LegacyMapping, ...]] = (
    _label(_PM, "pyproject.toml", KIND_MANIFEST),
    _label(_PM, "setup.cfg", KIND_MANIFEST),
    _label(_PM, "setup.py", KIND_MANIFEST),
    _label(_PM, "Hatchling build backend", KIND_BUILD_BACKEND),
    _label(_PM, "wheel METADATA", KIND_CORE_METADATA, note="label METADATA"),
    _label(_PM, "sdist PKG-INFO", KIND_CORE_METADATA, note="label PKG-INFO"),
    _label(
        _PM,
        "<name>.egg-info | File: PKG-INFO",
        KIND_CORE_METADATA,
        pattern=True,
        note="label PKG-INFO, Container the directory",
    ),
    _label(_DP, "pylock.toml", KIND_LOCK_FILE),
    _label(_DP, "uv.lock", KIND_LOCK_FILE),
    _label(_DP, "poetry.lock", KIND_LOCK_FILE),
    _label(_DP, "pdm.lock", KIND_LOCK_FILE),
    _label(_DP, "Pipfile.lock", KIND_LOCK_FILE),
    _label(_DP, "requirements.txt", KIND_PIN_FILE),
    _label(_DP, "installed metadata", KIND_ENVIRONMENT, note="label METADATA"),
    _label(_DP, "deployed package metadata", KIND_ENVIRONMENT),
    _label(_DP, "pipdeptree", KIND_ENVIRONMENT),
    _label(_DP, "pipdeptree (deployed environment)", KIND_ENVIRONMENT),
    _label(_LI, "<licence file name>", KIND_PACKAGE_FILE, pattern=True),
    _label(_LI, "CITATION.cff", KIND_PACKAGE_FILE),
    _label(_LI, "codemeta.json", KIND_PACKAGE_FILE),
    _label(_MR, "README.md", KIND_CARD),
    _label(_MR, "MODEL_CARD.md", KIND_CARD),
    _label(_MR, "<model file name>", KIND_ARTIFACT_CONTENT, pattern=True),
    _label(_MR, "<dataset path>", KIND_ARTIFACT_CONTENT, pattern=True),
    _label(_HG, "downloaded file", KIND_ARTIFACT_CONTENT),
    _label(_HG, "wheel filename", KIND_ARTIFACT_NAME, note="Location: name"),
    _label(_HG, "PyPI JSON API", KIND_REGISTRY),
    _label(_HG, "PyPI", KIND_REGISTRY),
    _label(
        _HG,
        "Hugging Face Hub",
        KIND_REGISTRY,
        note="or the card or file name, Container the repository",
    ),
    _label("fragments", "<caller script path>", KIND_CALLER, pattern=True),
    _label("fragments", "<fragment file name>", KIND_FRAGMENT, pattern=True),
    LegacyMapping(
        family="label",
        area="cross-cutting",
        legacy="Pitloom generator",
        lands_on="no-source",
        note="a claim with no source: sbom-tool, synthesized (source.md, rule 8)",
    ),
)

#: The labels that land on no kind, each with the reason.
UNMAPPED_LABELS: Final[tuple[LegacyUnmapped, ...]] = (
    _unmapped(
        "cross-cutting",
        "unknown",
        "retired default label: the reader must name the real source "
        "(source.md, rule 5)",
    ),
    _unmapped(
        "cross-cutting",
        "Unknown source",
        "retired default label: the reader must name the real source",
    ),
    _unmapped(
        _DP,
        "lock file",
        "a default label that names no lock file: the reader records the file it read",
    ),
    _unmapped(
        _LI,
        "LICENSE",
        "the default label, written whatever file was read: the reader records "
        "the licence file's own name",
    ),
    _unmapped(
        _MR,
        "AI model metadata",
        "a default label that names no source: record the real source",
    ),
    _unmapped(
        _MR,
        "model file / Hugging Face Hub",
        "two sources in one label: one claim per source",
    ),
    _unmapped(
        _MR,
        "Dataset metadata",
        "a default label that names no source: record the real source",
    ),
    _unmapped(
        _PM,
        "setup.py, setup.cfg",
        "a comma-joined list of files: one claim per file, each a manifest",
    ),
    _unmapped(
        "cross-cutting",
        "SBOM author",
        "the kind depends on what carried the value (a session answer "
        "is session, a flag or config key is config); the label alone "
        "does not say",
    ),
    _unmapped(
        "cross-cutting",
        "AI agent",
        "the kind is that of the source the agent read; the agent goes in Tool",
    ),
    _unmapped(
        "cross-cutting",
        "<agent> (<vendor>)",
        "as 'AI agent': the kind is that of the source the agent read",
    ),
    _unmapped(
        "cross-cutting",
        "Version resolved: Project lock file",
        "free text with no key: a Rule or a Note of the claim, not a source",
    ),
    _unmapped(
        "cross-cutting",
        "Phantom dependency bundled in distribution artifact",
        "free text with no key: a Rule or a Note of the claim, not a source",
    ),
)


def _key(legacy: str, *new: str, note: str = "") -> LegacyMapping:
    return LegacyMapping(
        family="key",
        area="cross-cutting",
        legacy=legacy,
        lands_on="keys",
        keys=new,
        note=note,
    )


#: The 16 segment keys of today (the 12 of ``PROVENANCE_SEGMENT_KEYS``,
#: ``Source``, ``Evidence``, ``Reason`` and the numbered family) and the
#: new keys each becomes (renames-and-migration.md, "Keys").
LEGACY_KEYS: Final[tuple[LegacyMapping, ...]] = (
    _key("Source", "Source", "Kind"),
    _key("Field", "Location"),
    _key("File", "Container", note="or the label itself"),
    _key("Method", "Method", "Technique"),
    _key("Role", "Asserter", "Basis"),
    _key("Evidence", "Basis"),
    _key("Reason", "Reason", note="Note when free text (skills)"),
    _key("Normalized-From", "Written"),
    _key("Narrowed-From", "Rule", note="narrowed, of the conclusion's claim"),
    _key("Deprecated-License-Id", "Superseded"),
    _key("Package", "Package"),
    _key("Note", "Note"),
    _key("Rule", "Rule"),
    _key("Tool", "Tool"),
    _key("Value", "Value"),
    _key("Resolution-<n> / Expansion-<n>", "Resolution-<n>", "Expansion-<n>"),
)
