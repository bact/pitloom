# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""License element and relationship construction for dependency enrichment.

See also: :mod:`pitloom.assemble.spdx3.deps`, which calls into this module
to build declared/concluded license relationships for a dependency package.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import (
    LICENSE,
    LICENSE_RELATIONSHIP,
    StatementEscapes,
)
from pitloom.assemble.spdx3._license_elements import (
    LicenseElement,
    get_or_create_license_element,
)
from pitloom.assemble.spdx3.provenance import (
    ConflictCandidate,
    ProvenanceEncoder,
    build_conflict_annotation,
    emit_provenance,
    is_license_concluded,
    parse_provenance_value,
)
from pitloom.core import claim as cm
from pitloom.core.field_conflict import candidate_role, entry_role
from pitloom.core.internal_error import InternalError
from pitloom.core.models import build_relationship, generate_spdx_id
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract._license import classify_license

#: The ``conflict/1`` roles of a package's two licence slots, for a licence
#: whose provenance is no single claim: the originator's stated licence and
#: the licence Pitloom matched from text (:func:`candidate_role`).
_DECLARED_ROLE = candidate_role(cm.ORIGINATOR)
_CONCLUDED_ROLE = candidate_role(cm.SBOM_TOOL)


# Shared document context plus the element; see build_license_elements.
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _build_license_relationship(
    package_spdx_id: str,
    element: LicenseElement,
    relationship_type: str,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    escapes: StatementEscapes | None = None,
) -> spdx3.Relationship:
    """Build a declared/concluded license ``dependsOn``-family relationship.

    Unlike every other :func:`build_relationship` call site in this
    codebase (``ai.py``, ``_document_files.py``, ``deps.py``, ...), which
    treat a ``None`` result as expected -- their ``from_id`` often comes
    from a raw, genuinely-``Optional`` ``.spdxId`` field access -- and
    skip adding that relationship, this one raises. *package_spdx_id* is
    typed ``str`` (not ``Optional``) and every caller sources it from
    :func:`~pitloom.export.spdx3_json.require_spdx_id`, which itself
    raises immediately if the element has no ``spdxId``. So a ``None``
    here would mean that guarantee was silently violated somewhere else
    -- a real internal bug, not an expected missing-data case -- and
    fails fast instead of masking it as a silently-dropped license edge.

    When *element* was made for an earlier source and this source's value
    was normalised (or has a deprecated id), that note is recorded on the
    relationship (it is per source; the shared element keeps only the first
    source's). *escapes* is the collector of the model *package_spdx_id*
    is, if any.
    """
    rel = build_relationship(
        from_id=package_spdx_id,
        to_ids=[element.spdx_id],
        rel_type=relationship_type,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        creation_info=creation_info,
    )
    if not rel:
        raise InternalError("Failed to build relationship")
    if element.noted and not element.created:
        emit_provenance(
            subject=rel,
            provenance={"license": element.provenance},
            creation_info=creation_info,
            doc_name=doc_name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            provenance_config=provenance_config,
            encoder=encoder,
            escapes=escapes,
        )
    return rel


def _mapped_elements(
    element: object, exporter: Spdx3JsonExporter
) -> dict[str, spdx3.Element]:
    """The elements a ``LicenseExpression`` maps a ``LicenseRef-`` to by
    ``customIdToUri``: a text element holds the display text, so it is a
    licence element too."""
    entries = getattr(element, "simplelicensing_customIdToUri", None) or []
    mapped = (exporter.object_set.find_by_id(entry.value) for entry in entries)
    return {require_spdx_id(m): m for m in mapped if isinstance(m, spdx3.Element)}


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def add_license_relationships(
    license_id: str,
    package_spdx_id: str,
    license_provenance: str,
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
    config: ProvenanceConfig | None,
    encoder: ProvenanceEncoder | None,
    *,
    escapes: StatementEscapes | None = None,
) -> list[tuple[str, spdx3.Element]]:
    """Build the licence element for *license_id* and its declared or
    concluded relationship from *package_spdx_id* (single-candidate mode of
    :func:`build_license_elements`), add the relationship to *exporter* and
    return the licence elements, sorted by id, then the relationship, each
    labelled for the display-text warning
    (:data:`~pitloom.assemble.spdx3._display_text.LICENSE`,
    :data:`~pitloom.assemble.spdx3._display_text.LICENSE_RELATIONSHIP`).
    *doc* is the creation info, document name and uuid; *escapes* the
    collector of the model *package_spdx_id* is, or cites, if any."""
    creation_info, doc_name, doc_uuid = doc
    relationships = build_license_elements(
        license_id=license_id,
        package_spdx_id=package_spdx_id,
        license_provenance=license_provenance,
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=config,
        encoder=encoder,
        escapes=escapes,
    )
    licenses: dict[str, spdx3.Element] = {}
    for rel in relationships:
        if rel is None:
            continue
        exporter.add_relationship(rel)
        for target in rel.to:
            target_id = target if isinstance(target, str) else require_spdx_id(target)
            element = exporter.object_set.find_by_id(target_id)
            if isinstance(element, spdx3.Element):
                licenses[target_id] = element
            licenses.update(_mapped_elements(element, exporter))
    return [(LICENSE, licenses[key]) for key in sorted(licenses)] + [
        (LICENSE_RELATIONSHIP, rel) for rel in relationships if rel is not None
    ]


# pylint: disable-next=too-many-arguments,too-many-positional-arguments,too-many-locals
def build_license_elements(
    license_id: str,
    package_spdx_id: str,
    license_provenance: str,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    concluded_license_id: str | None = None,
    concluded_license_provenance: str | None = None,
    other_declared_id: str | None = None,
    other_declared_provenance: str | None = None,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    escapes: StatementEscapes | None = None,
) -> tuple[spdx3.Relationship | None, spdx3.Relationship | None]:
    """Get or create licence element(s) and build declared/concluded
    license relationships.

    Single-candidate mode (*concluded_license_id* falsy, the default):
    one element, declared XOR concluded by its source
    (:func:`~pitloom.assemble.spdx3.provenance.is_license_concluded` on
    *license_provenance*): a source is the package's own statement, so
    declared; a value with no source concluded.

    Two-candidate mode (G2, *concluded_license_id* given -- only the main
    project package path supplies this, since it's the only one with a
    local directory to independently detect a second opinion from):
    *license_id* is always the declared value, *concluded_license_id* the
    independently detected one. Both relationships are built
    unconditionally, whether or not the two agree -- when they *do* agree,
    both point at the same deduped license element. When they disagree, an
    additional G2 conflict Annotation is emitted on *package_spdx_id*
    recording both candidates; see
    :func:`~pitloom.assemble.spdx3.provenance.build_conflict_annotation`.
    ``NOASSERTION`` (also ``UNKNOWN``) only says "not known", so it never
    conflicts: against a real licence both relationships stay, the real
    licence being the only one with content; ``NONE`` is a statement and
    conflicts with a real licence. A licence's SPDX List name against its id
    (``MIT License`` and ``MIT``, ``GNU Free Documentation License v1.3`` and
    ``GFDL-1.3``: LicenseID reads the name as the id) is the same licence,
    not a conflict.

    Two-declared mode (*other_declared_id* given: an installed dependency's
    licence file beside its stated licence text, both the originator's
    claims --
    :func:`~pitloom.assemble.spdx3._deps_license_files.with_dist_license_files`):
    as two-candidate mode, but the second licence is declared too; it wins
    over *concluded_license_id* when both are given.

    A conflict candidate's ``role`` is that of the one claim its given
    provenance keeps (:func:`~pitloom.core.field_conflict.entry_role`; a
    library caller's ``license_concluded`` is ``sbomAuthorSupplied``), else
    its slot's: ``declared``, or ``detected`` for the concluded licence.

    Dispatches on truthiness: a licence id is never meaningfully ``""``, so
    that must not route into two-candidate mode.

    *escapes* is the collector of the model *package_spdx_id* is, or
    cites, if any: each statement written is noted there.
    """
    element_of = partial(
        get_or_create_license_element,
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=provenance_config,
        encoder=encoder,
        escapes=escapes,
    )
    relate = partial(
        _build_license_relationship,
        package_spdx_id,
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=provenance_config,
        encoder=encoder,
        escapes=escapes,
    )
    declared = element_of(license_id, license_provenance)
    if not (concluded_license_id or other_declared_id):
        if declared is None:
            return None, None
        if is_license_concluded(parse_provenance_value(license_provenance)):
            return None, relate(declared, spdx3.RelationshipType.hasConcludedLicense)
        return relate(declared, spdx3.RelationshipType.hasDeclaredLicense), None

    # Each candidate goes through the same classification, so a casing or
    # spelling difference ("mit" vs "MIT", "MIT AND MIT" vs "MIT") is one
    # licence element and no conflict; the element's provenance records a
    # normalisation (see get_or_create_license_element).
    second_type, second_role = (
        (spdx3.RelationshipType.hasDeclaredLicense, _DECLARED_ROLE)
        if other_declared_id
        else (spdx3.RelationshipType.hasConcludedLicense, _CONCLUDED_ROLE)
    )
    concluded = element_of(
        other_declared_id or concluded_license_id or "",
        other_declared_provenance or concluded_license_provenance or license_provenance,
    )
    rel_declared = rel_concluded = None
    if declared is not None:
        rel_declared = relate(declared, spdx3.RelationshipType.hasDeclaredLicense)
    if concluded is not None:
        rel_concluded = relate(concluded, second_type)
    if (
        declared is not None
        and concluded is not None
        and not (declared.is_noassertion or concluded.is_noassertion)
        and declared.value != concluded.value
    ):
        candidates: list[ConflictCandidate] = [
            {
                "value": declared.value,
                "role": entry_role(license_provenance, _DECLARED_ROLE),
                "source": declared.provenance,
                "ref": declared.spdx_id,
            },
            {
                "value": concluded.value,
                "role": entry_role(
                    other_declared_provenance or concluded_license_provenance,
                    second_role,
                ),
                "source": concluded.provenance,
                "ref": concluded.spdx_id,
            },
        ]
        exporter.add_annotation(
            build_conflict_annotation(
                subject_spdx_id=package_spdx_id,
                field="license",
                candidates=candidates,
                creation_info=creation_info,
                annotation_spdx_id=generate_spdx_id(
                    "Annotation", doc_name=doc_name, doc_uuid=doc_uuid
                ),
                escapes=escapes,
            )
        )

    return rel_declared, rel_concluded


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def build_file_declared_license(
    license_id: str,
    file_spdx_id: str,
    license_provenance: str,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
) -> spdx3.Relationship | None:
    """Get-or-create the licence element for *license_id* and return a
    ``hasDeclaredLicense`` Relationship from *file_spdx_id* to it (``None``
    when *license_id* states no licence).

    A file's own ``SPDX-License-Identifier`` tag is always its own
    ``declared`` claim by construction -- there is exactly one candidate at
    file granularity, nothing to disambiguate against -- so this does not
    consult the source at all.

    Dedup is by ``(kind, value)`` via :func:`get_or_create_license_element`
    -- a file whose licence matches the project's or another file's reuses
    the same element.
    """
    element = get_or_create_license_element(
        license_id,
        license_provenance,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
        provenance_config=provenance_config,
        encoder=encoder,
    )
    if element is None:
        return None
    return _build_license_relationship(
        file_spdx_id,
        element,
        spdx3.RelationshipType.hasDeclaredLicense,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
        provenance_config=provenance_config,
        encoder=encoder,
    )


@dataclass
class WeakLicense:
    """The first ``UNKNOWN``/``NOASSERTION`` a dependency's sources stated.

    ``NOASSERTION`` is weak in a cascade: a later source may know better, so
    :func:`_apply_license` holds it here instead of emitting it, and the
    caller emits it (:func:`emit_weak_license`) only when no source gave a
    licence.
    ``NONE`` is a statement and is never held.
    """

    raw: str | None = None
    provenance: str = ""

    def hold(self, raw: str, provenance: str) -> None:
        """Keep the first one stated; a later one adds nothing."""
        if self.raw is None:
            self.raw, self.provenance = raw, provenance


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _apply_license(
    license_id: str | None,
    license_provenance: str,
    dep_package: spdx3.software_Package,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    weak: WeakLicense | None = None,
    other_declared_id: str | None = None,
    other_declared_provenance: str | None = None,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
) -> bool:
    """Build and add whichever declared/concluded license relationship(s)
    *license_id* resolves to (see :func:`build_license_elements`; with
    *other_declared_id*, its two-declared mode). Returns
    whether a relationship was added: ``False`` for a value that states no
    licence, so the caller falls back to the next source or leaves the
    package without one.

    With *weak* given, an ``UNKNOWN``/``NOASSERTION`` is held there, not
    emitted, and ``False`` is returned: a later source may still state a
    licence (see :class:`WeakLicense`).
    """
    classified = classify_license(license_id)
    if classified is None:
        return False
    if weak is not None and classified.kind == "noassertion":
        weak.hold(str(license_id), license_provenance)
        return False
    rel_declared, rel_concluded = build_license_elements(
        license_id=str(license_id),
        package_spdx_id=require_spdx_id(dep_package),
        license_provenance=license_provenance,
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        other_declared_id=other_declared_id,
        other_declared_provenance=other_declared_provenance,
        provenance_config=provenance_config,
        encoder=encoder,
    )
    added = False
    for rel in (rel_declared, rel_concluded):
        if rel:
            exporter.add_relationship(rel)
            added = True
    return added


# pylint: disable-next=too-many-arguments
def emit_weak_license(
    weak: WeakLicense,
    dep_package: spdx3.software_Package,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
) -> None:
    """Emit the held ``NOASSERTION``, with the first stating source's
    provenance; nothing when no source stated one."""
    if weak.raw is not None:
        _apply_license(
            weak.raw,
            weak.provenance,
            dep_package,
            creation_info,
            doc_name,
            doc_uuid,
            exporter,
            provenance_config=provenance_config,
            encoder=encoder,
        )


# pylint: disable-next=too-many-arguments
def attach_main_package_license(
    metadata: ProjectMetadata,
    main_package: spdx3.software_Package,
    spdx_ci: spdx3.CreationInfo,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
) -> None:
    """Attach declared and/or concluded licence elements and relationships for
    the main Python project package.

    ``metadata.license_name`` truthy does not guarantee two-candidate mode:
    when ``metadata.license_concluded`` is falsy, :func:`build_license_elements`
    still runs single-candidate on ``license_name``'s own provenance (an
    in-package source, so declared, when the manifest states nothing). A
    ``license_concluded`` with no ``license_name`` is always concluded. No
    licence at all (absent or blank) adds no relationship: Pitloom asserts
    nothing.
    """
    # A blank value states no licence: it is absent.
    license_name = (
        metadata.license_name if classify_license(metadata.license_name) else None
    )
    license_concluded = (
        metadata.license_concluded
        if classify_license(metadata.license_concluded)
        else None
    )
    if license_name:
        relationships = build_license_elements(
            license_id=license_name,
            package_spdx_id=require_spdx_id(main_package),
            license_provenance=metadata.provenance.get(
                "license", "Source: pyproject.toml | Field: project.license"
            ),
            creation_info=spdx_ci,
            doc_name=metadata.name,
            doc_uuid=doc_uuid,
            exporter=exporter,
            concluded_license_id=license_concluded,
            concluded_license_provenance=metadata.provenance.get("license_concluded"),
            provenance_config=provenance_config,
            encoder=encoder,
        )
    elif license_concluded:
        # The concluded slot is honoured as such, whatever its source.
        element = get_or_create_license_element(
            license_concluded,
            metadata.provenance.get(
                "license_concluded", "Source: LICENSE | Method: licenseid_detection"
            ),
            spdx_ci,
            metadata.name,
            doc_uuid,
            exporter,
            provenance_config=provenance_config,
            encoder=encoder,
        )
        relationships = (
            None,
            _build_license_relationship(
                require_spdx_id(main_package),
                element,
                spdx3.RelationshipType.hasConcludedLicense,
                spdx_ci,
                metadata.name,
                doc_uuid,
                exporter,
                provenance_config=provenance_config,
                encoder=encoder,
            )
            if element
            else None,
        )
    else:
        return
    for rel in relationships:
        if rel:
            exporter.add_relationship(rel)
