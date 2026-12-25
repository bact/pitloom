# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The defaults of the claim model: asserter, basis, method and licence slot.

:func:`default_asserter` gives the asserter by source kind and method class
(asserter.md, "Default asserter by source kind and method class"), with the
registry and environment field table, the lock-file split and the library
argument table as data (:data:`FIELD_DEFAULTS`, :data:`LOCK_ARTEFACT_ENTRIES`,
:data:`CALLER_ARGUMENTS`). :func:`default_basis` gives the basis by asserter
and method class (basis.md, rule 5). :func:`effective_method` reads a missing
``Method`` (method.md, "Classes"); :func:`licence_slots` gives the licence
slots an asserter may fill (asserter-licence.md, "Licence
relationships"). A default says what Pitloom writes when nothing says
otherwise; ``None`` means "no default": the value has to be stated.

Pitloom reads :func:`effective_method`, and :func:`default_basis`
through :func:`pitloom.core.claim._check.claim_problems`, for each claim a
writer of a content fact builds (:mod:`pitloom.core.legacy_entry`);
nothing Pitloom runs reads the other defaults yet. No output is in the
claim form yet.

See also: :mod:`pitloom.core.claim._check` (the rules a claim is checked
against), :mod:`pitloom.core.claim._vocab`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pitloom.core.claim._vocab import (
    AI_AGENT,
    DECLARED,
    DERIVED,
    DETECTED,
    INFERRED,
    KIND_ARTIFACT_CONTENT,
    KIND_ARTIFACT_NAME,
    KIND_BUILD_BACKEND,
    KIND_CALLER,
    KIND_CARD,
    KIND_COMPANION_FILE,
    KIND_CONFIG,
    KIND_CORE_METADATA,
    KIND_ENVIRONMENT,
    KIND_FRAGMENT,
    KIND_LINKED_DOCUMENT,
    KIND_LOCK_FILE,
    KIND_MANIFEST,
    KIND_PACKAGE_FILE,
    KIND_PIN_FILE,
    KIND_POINTER,
    KIND_REGISTRY,
    KIND_REPOSITORY,
    KIND_SESSION,
    LICENSE_CONCLUDED_SLOT,
    LICENSE_DECLARED_SLOT,
    MATCHED,
    MEASURED,
    ORIGINATOR,
    OTHER_PARTY,
    PARSED,
    READ,
    SBOM_AUTHOR,
    SBOM_TOOL,
    SYNTHESIZED,
)

if TYPE_CHECKING:
    from pitloom.core.claim._vocab import Asserter, Basis, MethodClass, SourceKind

__all__ = [
    "CALLER_ARGUMENTS",
    "FIELD_DEFAULTS",
    "FIELD_DEFAULTS_BY_KEY",
    "FieldDefault",
    "LOCK_ARTEFACT_ENTRIES",
    "default_asserter",
    "default_basis",
    "effective_method",
    "licence_slots",
]


@dataclass(frozen=True, kw_only=True)
class FieldDefault:
    """One row of the registry and environment field table (asserter.md):
    *key*, this module's lookup name for the row; *kind*, the source kind;
    *source* and *fields*, the source and the field as the page names them;
    the *asserter* and *basis* of a value read from it; *fixed*, whether the
    field is fixed by the element's state (``None``: the page says it is not
    stated)."""

    key: str
    kind: SourceKind
    source: str
    fields: str
    asserter: Asserter
    basis: Basis
    fixed: bool | None


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _row(
    key: str,
    kind: SourceKind,
    source: str,
    fields: str,
    pair: tuple[Asserter, Basis],
    fixed: bool | None,
) -> FieldDefault:
    return FieldDefault(
        key=key,
        kind=kind,
        source=source,
        fields=fields,
        asserter=pair[0],
        basis=pair[1],
        fixed=fixed,
    )


_PYPI: Final = "PyPI JSON API"
_HUB: Final = "Hugging Face Hub API"
_INSTALLED: Final = "installed metadata, pipdeptree"

#: The registry and environment field table of asserter.md, one row per
#: field a reader uses, in the page's order; a row whose fifth column
#: splits (``upload_time`` yes, ``yanked`` and the release list no) is two
#: rows here. A field not listed is not read.
FIELD_DEFAULTS: Final[tuple[FieldDefault, ...]] = (
    _row("pypi-info", KIND_REGISTRY, _PYPI, "info.*", (ORIGINATOR, DECLARED), True),
    _row(
        "pypi-file-digests",
        KIND_REGISTRY,
        _PYPI,
        "file digests, size",
        (OTHER_PARTY, DETECTED),
        True,
    ),
    _row(
        "pypi-upload-time",
        KIND_REGISTRY,
        _PYPI,
        "upload_time",
        (OTHER_PARTY, DECLARED),
        True,
    ),
    _row(
        "pypi-release-state",
        KIND_REGISTRY,
        _PYPI,
        "yanked, the release list",
        (OTHER_PARTY, DECLARED),
        False,
    ),
    _row(
        "hub-card-data",
        KIND_REGISTRY,
        _HUB,
        "cardData.*, tags taken from the card",
        (ORIGINATOR, DECLARED),
        True,
    ),
    _row("hub-sha", KIND_REGISTRY, _HUB, "sha", (ORIGINATOR, DECLARED), True),
    _row(
        "hub-tags",
        KIND_REGISTRY,
        _HUB,
        "tags the Hub adds",
        (OTHER_PARTY, DETECTED),
        False,
    ),
    _row(
        "hub-totals",
        KIND_REGISTRY,
        _HUB,
        "safetensors.total, gguf.total",
        (OTHER_PARTY, DETECTED),
        None,
    ),
    _row(
        "hub-owner",
        KIND_REGISTRY,
        _HUB,
        "the repository owner",
        (OTHER_PARTY, DECLARED),
        False,
    ),
    _row(
        "hub-times",
        KIND_REGISTRY,
        _HUB,
        "last_modified, created_at",
        (OTHER_PARTY, DECLARED),
        False,
    ),
    _row(
        "installed-metadata",
        KIND_ENVIRONMENT,
        _INSTALLED,
        "Core Metadata fields",
        (ORIGINATOR, DECLARED),
        False,
    ),
    _row(
        "installed-versions",
        KIND_ENVIRONMENT,
        _INSTALLED,
        "which versions are installed, the dependency tree",
        (SBOM_TOOL, MEASURED),
        False,
    ),
)

#: :data:`FIELD_DEFAULTS` by key.
FIELD_DEFAULTS_BY_KEY: Final[Mapping[str, FieldDefault]] = MappingProxyType(
    {row.key: row for row in FIELD_DEFAULTS}
)

#: What a lock or pin file records about a dependency's artefact (a hash, a
#: size, a URL): not the dependency maker's statement, so ``other-party``
#: (asserter.md, under the default table). Any other entry is the depending
#: project's own statement, ``originator``.
LOCK_ARTEFACT_ENTRIES: Final[frozenset[str]] = frozenset({"hash", "size", "url"})

#: The library and SDK argument table of asserter.md: the asserter a
#: caller's argument gives when the caller gives no provenance. Any other
#: metadata argument gives ``originator``.
CALLER_ARGUMENTS: Final[Mapping[str, Asserter]] = MappingProxyType(
    {
        "license_concluded": SBOM_AUTHOR,
        "base_models": SBOM_AUTHOR,
        "model_format": SBOM_AUTHOR,
        "license_name": SBOM_AUTHOR,
        "license_declared": ORIGINATOR,
    }
)

# The `read`, `parsed` column for the kinds that need no field or argument.
_READ_COLUMN: Final[Mapping[str, Asserter]] = MappingProxyType(
    {
        KIND_MANIFEST: ORIGINATOR,
        KIND_BUILD_BACKEND: ORIGINATOR,
        KIND_CORE_METADATA: ORIGINATOR,
        KIND_LOCK_FILE: ORIGINATOR,
        KIND_PIN_FILE: ORIGINATOR,
        KIND_PACKAGE_FILE: ORIGINATOR,
        KIND_ARTIFACT_CONTENT: ORIGINATOR,
        KIND_ARTIFACT_NAME: ORIGINATOR,
        KIND_POINTER: ORIGINATOR,
        KIND_CARD: ORIGINATOR,
        KIND_REPOSITORY: ORIGINATOR,
        KIND_COMPANION_FILE: ORIGINATOR,
        KIND_LINKED_DOCUMENT: OTHER_PARTY,
        KIND_CONFIG: SBOM_AUTHOR,
        KIND_SESSION: SBOM_AUTHOR,
    }
)

# The default basis of an `sbom-tool` claim by method class (basis.md,
# rule 5); `read` and `parsed` have none.
_TOOL_BASIS: Final[Mapping[str, Basis]] = MappingProxyType(
    {DERIVED: MEASURED, MATCHED: DETECTED, SYNTHESIZED: INFERRED}
)

# The default basis of the other asserters (basis.md, rule 5).
_ASSERTER_BASIS: Final[Mapping[str, Basis]] = MappingProxyType(
    {
        ORIGINATOR: DECLARED,
        SBOM_AUTHOR: DECLARED,
        AI_AGENT: INFERRED,
        OTHER_PARTY: DECLARED,
    }
)

# The licence slot by asserter (asserter-licence.md, "Licence
# relationships"); `other-party` and `ai-agent` have none.
_LICENCE_SLOTS: Final[Mapping[str, str]] = MappingProxyType(
    {
        ORIGINATOR: LICENSE_DECLARED_SLOT,
        SBOM_TOOL: LICENSE_CONCLUDED_SLOT,
        SBOM_AUTHOR: LICENSE_CONCLUDED_SLOT,
    }
)


def effective_method(
    asserter: Asserter | None, method: MethodClass | None
) -> MethodClass | None:
    """The method class a claim has: *method* when written; for a missing
    one, ``read`` on a claim of a party Pitloom read (``originator``,
    ``other-party``, and ``sbom-tool``, whose ``read`` is not written
    either) and ``None`` for ``sbom-author`` and ``ai-agent``, whose claims
    have no method (method.md, "Classes")."""
    if method is not None:
        return method
    if asserter in (ORIGINATOR, OTHER_PARTY, SBOM_TOOL):
        return READ
    return None


def _read_column(kind: SourceKind, entry: str | None) -> Asserter | None:
    if kind in (KIND_REGISTRY, KIND_ENVIRONMENT):
        row = None if entry is None else FIELD_DEFAULTS_BY_KEY.get(entry)
        return row.asserter if row is not None and row.kind == kind else None
    if kind == KIND_CALLER:
        return CALLER_ARGUMENTS.get(entry or "", ORIGINATOR)
    if kind in (KIND_LOCK_FILE, KIND_PIN_FILE) and entry in LOCK_ARTEFACT_ENTRIES:
        return OTHER_PARTY
    return _READ_COLUMN.get(kind)


def default_asserter(
    kind: SourceKind | None,
    method: MethodClass | None,
    *,
    entry: str | None = None,
    own_licence_text: bool = False,
) -> Asserter | None:
    """The default asserter of a claim read from a source of *kind* by
    *method* (``None``: ``read``), or ``None`` when there is no default.

    *entry* names the row of a field table: a :data:`FIELD_DEFAULTS` key for
    a ``registry`` or ``environment`` source (a field not listed is not
    read: ``None``), the argument a ``caller`` filled
    (:data:`CALLER_ARGUMENTS`), or a lock or pin file's entry
    (:data:`LOCK_ARTEFACT_ENTRIES`). *own_licence_text* says that a
    ``matched`` value is a licence text of the element's own (its manifest's
    licence text, or a licence file of the element, its project tree or its
    hosting repository): it stays ``originator``, except from a
    ``linked-document``. A claim with no source (*kind* ``None``) is
    ``sbom-tool``. A ``fragment`` has no default: its claims keep the
    asserter they state, and one with none has none. ``ai-agent`` is never
    a default."""
    if kind is None:
        return SBOM_TOOL
    if kind == KIND_FRAGMENT:
        return None
    method_class = READ if method is None else method
    if method_class in (READ, PARSED):
        return _read_column(kind, entry)
    if method_class == MATCHED and own_licence_text and kind != KIND_LINKED_DOCUMENT:
        return ORIGINATOR
    return SBOM_TOOL


def default_basis(
    asserter: Asserter | None,
    method: MethodClass | None,
    *,
    entry: str | None = None,
) -> Basis | None:
    """The default basis of a claim by *asserter* got by *method*, or
    ``None`` when there is none (no asserter; an ``sbom-tool`` claim
    ``read`` or ``parsed`` outside the field table).

    ``originator`` and ``sbom-author`` give ``declared``, ``ai-agent``
    ``inferred``, ``other-party`` ``declared``; ``sbom-tool`` goes by the
    method class: ``derived`` ``measured``, ``matched`` ``detected``,
    ``synthesized`` ``inferred`` (a ``derived`` value that rests on what
    the source states is ``declared``, which its writer says:
    :mod:`pitloom.core.claim.derived_basis`). A :data:`FIELD_DEFAULTS` row
    named by *entry* whose asserter is *asserter* gives its own basis (a
    registry's file digest is ``detected``). The matched licence text of the element's
    own is ``originator``, so ``declared`` (basis.md, rule 5)."""
    row = None if entry is None else FIELD_DEFAULTS_BY_KEY.get(entry)
    if row is not None and row.asserter == asserter:
        return row.basis
    if asserter == SBOM_TOOL:
        return None if method is None else _TOOL_BASIS.get(method)
    return None if asserter is None else _ASSERTER_BASIS[asserter]


def licence_slots(
    asserter: Asserter | None, kind: SourceKind | None
) -> tuple[str, ...]:
    """The licence slots a claim by *asserter* from a source of
    *kind* may fill: ``originator`` the declared licence, ``sbom-tool`` and
    ``sbom-author`` the concluded licence, ``other-party`` and ``ai-agent``
    none. A library caller, an ``sbom-author`` of kind ``caller``, may state
    either (ruled 2026-12-24). An ``sbom-tool`` match on a ``linked-document`` fills no
    slot either (asserter-licence.md, the ``sbom-tool`` row)."""
    if asserter == SBOM_TOOL and kind == KIND_LINKED_DOCUMENT:
        return ()
    if asserter == SBOM_AUTHOR and kind == KIND_CALLER:
        return LICENSE_DECLARED_SLOT, LICENSE_CONCLUDED_SLOT
    slot = None if asserter is None else _LICENCE_SLOTS.get(asserter)
    return () if slot is None else (slot,)
