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

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._dep_open_licences import note_open_licence
from pitloom.assemble.spdx3._display_text import LICENSE, LICENSE_RELATIONSHIP
from pitloom.assemble.spdx3._license_conclusion import attach_package_licenses
from pitloom.assemble.spdx3._license_elements import LicenceDoc, license_element
from pitloom.assemble.spdx3._license_package_claims import with_licence_claims
from pitloom.assemble.spdx3._license_relationship import build_license_relationship
from pitloom.core import claim as cm
from pitloom.core.claim import SourceOutcome
from pitloom.core.licence_settings import DEFAULT_LICENSE_VARIANT, LicenseVariant
from pitloom.core.stated_licence import (
    LicenceFilesTried,
    StatedLicence,
    joined_licences,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract._dependency_licences import (
    DependencyLicence,
    placeholder_of,
    read_dependency_licences,
)
from pitloom.extract._license_root import (
    RootLicence,
    RootLicences,
)
from pitloom.extract._license_words import value_states_a_licence


def _mapped_elements(
    element: object, exporter: Spdx3JsonExporter
) -> dict[str, spdx3.Element]:
    """The elements a ``LicenseExpression`` maps a ``LicenseRef-`` to by
    ``customIdToUri``: a text element holds the display text, so it is a
    licence element too."""
    entries = getattr(element, "simplelicensing_customIdToUri", None) or []
    mapped = (exporter.object_set.find_by_id(entry.value) for entry in entries)
    return {require_spdx_id(m): m for m in mapped if isinstance(m, spdx3.Element)}


def add_stated_license(
    license_id: str,
    package_spdx_id: str,
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
    kind: str = spdx3.RelationshipType.hasDeclaredLicense,
) -> list[tuple[str, spdx3.Element]]:
    """Build the element of the licence *license_id* of a model or a dataset
    and its relationship of *kind* from *package_spdx_id*, add the
    relationship to *exporter* and return the licence elements, sorted by id,
    then the relationship, each labelled for the display-text warning
    (:data:`~pitloom.assemble.spdx3._display_text.LICENSE`,
    :data:`~pitloom.assemble.spdx3._display_text.LICENSE_RELATIONSHIP`);
    none when it states no licence. Neither holds provenance: the claim of
    the licence is on the model or the dataset
    (:func:`~pitloom.assemble.spdx3._license_package_claims.\
with_stated_licences`).

    Whoever states it, it is stated: by the element's own metadata, or by a
    library caller. The licences of the main package and of a dependency, of
    which one may be concluded, are built by
    :mod:`pitloom.assemble.spdx3._license_conclusion`."""
    found = license_element(license_id, doc, exporter)
    if found is None:
        return []
    rel = build_license_relationship(package_spdx_id, found, kind, doc)
    exporter.add_relationship(rel)
    element = exporter.object_set.find_by_id(found.spdx_id)
    licenses = _mapped_elements(element, exporter)
    if isinstance(element, spdx3.Element):
        licenses[found.spdx_id] = element
    labelled = [(LICENSE, licenses[key]) for key in sorted(licenses)]
    return [*labelled, (LICENSE_RELATIONSHIP, rel)]


def build_file_declared_license(
    license_id: str,
    file_spdx_id: str,
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
) -> spdx3.Relationship | None:
    """The ``hasDeclaredLicense`` relationship from *file_spdx_id* to the
    element of *license_id*, which is got or made (a file whose licence is
    the project's or another file's shares its element); ``None`` when that
    states no licence.

    A file's own ``SPDX-License-Identifier`` tag is always its own
    ``declared`` claim by construction -- there is exactly one candidate at
    file granularity, nothing to disambiguate against. The claim is on the
    file.
    """
    element = license_element(license_id, doc, exporter)
    if element is None:
        return None
    kind = spdx3.RelationshipType.hasDeclaredLicense
    return build_license_relationship(file_spdx_id, element, kind, doc)


@dataclass
class WeakLicense:
    """What a dependency's sources stated that a later source may know better:
    the first ``UNKNOWN``/``NOASSERTION``, and the licence files whose own
    words are the licence when nothing names one.

    :func:`apply_dependency_license` holds them here instead of emitting them,
    and the caller emits them (:func:`emit_weak_license`) only when no source
    gave a licence. ``NONE`` is a statement and is never held.
    """

    licence: RootLicence | None = None
    #: The files of a licence in their own words, read again beside what each
    #: later source states.
    own_text: tuple[StatedLicence, ...] = ()
    #: What the sources asked so far stated beside them, naming no licence
    #: (``Dual``).
    beside: DependencyLicence = DependencyLicence(None, "")
    #: The source outcome of each source of the licence that gave no claim,
    #: in the order asked, each once (:meth:`note`).
    outcomes: dict[SourceOutcome, None] = field(default_factory=dict)
    #: Whether an installed licence file that was not read leaves the licence open,
    #: whatever a later source states.
    is_open: bool = False

    def note(self, outcomes: Iterable[SourceOutcome]) -> None:
        """Keep each of *outcomes* not kept yet."""
        self.outcomes.update(dict.fromkeys(outcomes))

    def drop_unclear_files(self, declared: Iterable[RootLicence]) -> None:
        """Forget the files that were read and told no licence when one of
        those *declared* by a later source is one: they are not why there is
        none."""
        unclear = [
            one
            for one in self.outcomes
            if one.source.kind == cm.KIND_PACKAGE_FILE
            and one.outcome == cm.OUTCOME_INCONCLUSIVE
        ]
        if unclear and any(value_states_a_licence(one.value) for one in declared):
            for one in unclear:
                del self.outcomes[one]

    def recorded(self) -> tuple[SourceOutcome, ...]:
        """The outcomes as the SBOM lists them: the stated values, the
        installed record's before PyPI's, which is asked after it, then the
        licence files in the order read."""
        files = (cm.KIND_PACKAGE_FILE, cm.KIND_POINTER)
        kinds = [(one.source.kind, one) for one in self.outcomes]
        kinds.sort(key=lambda k: (k[0] in files, k[0] == cm.KIND_REGISTRY))
        return tuple(one for _, one in kinds)

    def hold(self, licence: RootLicence | None) -> None:
        """Keep the first one stated; a later one adds nothing."""
        if self.licence is None:
            self.licence = licence

    def with_earlier(self, metadata: DependencyLicence) -> DependencyLicence:
        """*metadata*, a later source's, with what the ones before stated
        beside the files held: a value of theirs that names no licence is
        then passed over for the one a later source names, and said. One of
        theirs stands before a later placeholder."""
        first = metadata
        if metadata.value is None or placeholder_of(metadata, ()) is not None:
            first = self.beside if self.beside.value else metadata
        stated = joined_licences(metadata.stated, self.beside.stated)
        return first._replace(stated=stated)


# pylint: disable-next=too-many-arguments
def apply_dependency_license(
    metadata: DependencyLicence,
    files: Sequence[StatedLicence],
    dep_package: spdx3.software_Package,
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
    *,
    variant: LicenseVariant = DEFAULT_LICENSE_VARIANT,
    weak: WeakLicense | None = None,
    entries: dict[str, str] | None = None,
    tried: LicenceFilesTried | None = None,
    last: bool = False,
) -> bool:
    """Declare for *dep_package* each licence its *metadata* record and its
    installed licence *files* state, and conclude one, by the rules of the
    main package (*variant*: the one concluded where none is stated)
    (:func:`~pitloom.extract._dependency_licences.read_dependency_licences`);
    where they disagree, one conflict record says it. Whether a licence was
    written:
    ``False`` lets the caller ask the next source, an
    ``UNKNOWN``/``NOASSERTION`` held in *weak*, and so are files whose own
    words are the licence only when no source names one. *entries*, the
    package's own provenance entries, takes that of its licences; *weak* also
    the outcome of each source that gave no claim, of the files *tried* and
    of the values. *last*: no later source is asked, so nothing is held.
    *doc* is the creation info, document name and uuid."""
    asked = metadata
    if weak is not None and weak.own_text and not last:
        metadata = weak.with_earlier(metadata)
        files = joined_licences(files, weak.own_text)
    if weak is not None and weak.is_open and tried is None:
        tried = LicenceFilesTried(is_open=True)
    licences = read_dependency_licences(
        str(dep_package.name),
        metadata,
        files,
        variant,
        hold_own_text=weak is not None and not last,
        tried=tried,
    )
    version = dep_package.software_packageVersion
    has_file = bool(files) or licences.is_open
    note_open_licence(str(dep_package.name), version, licences, has_file=has_file)
    if weak is not None and licences.held:
        weak.own_text, weak.beside = licences.held, metadata
    added = attach_package_licenses(
        licences,
        dep_package,
        doc,
        exporter,
    )
    if weak is not None:
        weak.is_open = licences.is_open
        weak.drop_unclear_files(licences.declared)
        weak.note(licences.outcomes)
    if entries is not None:
        entries.update(with_licence_claims(entries, licences))
    if weak is not None and not added and not last:
        weak.hold(placeholder_of(asked, files))
    return added


def emit_weak_license(
    weak: WeakLicense,
    dep_package: spdx3.software_Package,
    doc: LicenceDoc,
    exporter: Spdx3JsonExporter,
    entries: dict[str, str] | None,
) -> None:
    """Declare what is held: a file's own words, else the ``NOASSERTION``,
    with the first stating source's claim in *entries*, the package's own
    provenance entries; nothing when no source stated one. Nothing is
    concluded."""
    if weak.own_text:
        apply_dependency_license(
            weak.beside,
            weak.own_text,
            dep_package,
            doc,
            exporter,
            weak=weak,
            entries=entries,
            last=True,
        )
    elif weak.licence is not None:
        licences = RootLicences((weak.licence,))
        attach_package_licenses(licences, dep_package, doc, exporter)
        if entries is not None:
            entries.update(with_licence_claims(entries, licences))
