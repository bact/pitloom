# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""License element and relationship construction for dependency enrichment.

See also: :mod:`pitloom.assemble.spdx3.deps`, which calls into this module
to build declared/concluded license relationships for a dependency package,
:mod:`pitloom.assemble.spdx3._license_conclusion` (the licences of one
package) and :mod:`pitloom.extract._dependency_licences` (which licences a
dependency's are).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import (
    LICENSE,
    LICENSE_RELATIONSHIP,
    StatementEscapes,
)
from pitloom.assemble.spdx3._document_conflicts import attach_field_conflicts
from pitloom.assemble.spdx3._license_conclusion import attach_package_licenses
from pitloom.assemble.spdx3._license_elements import (
    get_or_create_license_element,
)
from pitloom.assemble.spdx3._license_relationship import build_license_relationship
from pitloom.assemble.spdx3.provenance import (
    ProvenanceEncoder,
    is_license_concluded,
    parse_provenance_value,
)
from pitloom.core.licence_settings import DEFAULT_LICENSE_VARIANT, LicenseVariant
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.stated_licence import StatedLicence
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract._dependency_licences import (
    DependencyLicence,
    placeholder_of,
    read_dependency_licences,
)
from pitloom.extract._license_root import (
    CONCLUDED_KEY,
    DECLARED_KEY,
    RootLicence,
    RootLicences,
)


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
    concluded relationship from *package_spdx_id*
    (:func:`build_license_elements`), add the relationship to *exporter* and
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
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    escapes: StatementEscapes | None = None,
) -> tuple[spdx3.Relationship | None, spdx3.Relationship | None]:
    """Get or create the licence element of *license_id* and build its
    relationship, declared XOR concluded by its source
    (:func:`~pitloom.assemble.spdx3.provenance.is_license_concluded` on
    *license_provenance*): a source is the package's own statement, so
    declared; an entry with no source concluded. With no entry at all
    (``""``), the metadata states it and does not say where: declared.

    The licences of the main package and of a dependency are built by
    :mod:`pitloom.assemble.spdx3._license_conclusion`.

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
        build_license_relationship,
        package_spdx_id,
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=provenance_config,
        encoder=encoder,
        escapes=escapes,
    )
    element = element_of(license_id, license_provenance)
    if element is None:
        return None, None
    entry = parse_provenance_value(license_provenance)
    if license_provenance and is_license_concluded(entry):
        return None, relate(element, spdx3.RelationshipType.hasConcludedLicense)
    return relate(element, spdx3.RelationshipType.hasDeclaredLicense), None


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
    return build_license_relationship(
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
    :func:`apply_dependency_license` holds it here instead of emitting it,
    and the caller emits it (:func:`emit_weak_license`) only when no source
    gave a licence. ``NONE`` is a statement and is never held.
    """

    licence: RootLicence | None = None

    def hold(self, licence: RootLicence | None) -> None:
        """Keep the first one stated; a later one adds nothing."""
        if self.licence is None:
            self.licence = licence


# pylint: disable-next=too-many-arguments
def apply_dependency_license(
    metadata: DependencyLicence,
    files: Sequence[StatedLicence],
    dep_package: spdx3.software_Package,
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
    *,
    variant: LicenseVariant = DEFAULT_LICENSE_VARIANT,
    weak: WeakLicense | None = None,
    entries: dict[str, str] | None = None,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
) -> bool:
    """Declare for *dep_package* each licence its *metadata* record and its
    installed licence *files* state, and conclude one, by the rules of the
    main package (*variant*: the one concluded where none is stated)
    (:func:`~pitloom.extract._dependency_licences.read_dependency_licences`);
    a conflict of either is an Annotation. Whether a licence was written:
    ``False`` lets the caller ask the next source, an
    ``UNKNOWN``/``NOASSERTION`` held in *weak*. *entries*, the package's own
    provenance entries, takes that of the licence concluded. *doc* is the
    creation info, document name and uuid."""
    licences = read_dependency_licences(str(dep_package.name), metadata, files, variant)
    added = attach_package_licenses(
        licences,
        dep_package,
        doc,
        exporter,
        provenance_config=provenance_config,
        encoder=encoder,
    )
    if licences.metadata_conflict is not None:
        conflicts = {DECLARED_KEY: (licences.metadata_conflict,)}
        attach_field_conflicts(conflicts, dep_package, doc, exporter)
    if entries is not None and licences.concluded is not None:
        entries[CONCLUDED_KEY] = licences.concluded.entry
    if weak is not None and not added:
        weak.hold(placeholder_of(metadata, files))
    return added


def emit_weak_license(
    weak: WeakLicense,
    dep_package: spdx3.software_Package,
    doc: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
) -> None:
    """Declare the held ``NOASSERTION``, with the first stating source's
    provenance; nothing when no source stated one. Nothing is concluded."""
    if weak.licence is not None:
        attach_package_licenses(
            RootLicences((weak.licence,)),
            dep_package,
            doc,
            exporter,
            provenance_config=provenance_config,
            encoder=encoder,
        )
