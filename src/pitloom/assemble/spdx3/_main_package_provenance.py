# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The main package's provenance as the SBOM writes it: an entry is about
a value the SBOM holds.

A project reader keeps an entry for every field it read, the ones no
element carries too (``readme``, ``keywords``, ``requires_python``): its
cascade reads them (a declared empty list stops a fallback). The one
writer of a project document's main package (:func:`held_project_provenance`,
called by :func:`pitloom.assemble.spdx3.document.build` and
:func:`pitloom.assemble.spdx3._document_deployed.build_deployed`) leaves
those out, writes the URL table per part for the labels the package uses
(:func:`~pitloom.assemble.spdx3._document_main_package.used_url_labels`),
names each field as the SBOM does (singular: ``author``, ``dependency``,
``locked_dependency``, ``project_url``, the last proposed), and marks a
name Pitloom made up as a stand-in. A value kept over another's says by
which rule, as its conflict record does (:func:`with_conflict_rules`).

See also: :mod:`pitloom.assemble.spdx3._document_main_package` (the
values) and :mod:`pitloom.assemble.spdx3._main_authors` (the authors).
"""

from __future__ import annotations

from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._conflict_written import with_rule, written_record
from pitloom.assemble.spdx3._document_main_package import used_url_labels
from pitloom.assemble.spdx3._main_authors import holds_originator
from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_agrees
from pitloom.core.claim import entry as ce
from pitloom.core.claim.technique_names import TECHNIQUE_MERKLE_ROOT
from pitloom.core.dependency_claims import DEPENDENCY
from pitloom.core.document import UNKNOWN_NAME
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.field_origin import project_url_field
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claims_entry, stand_in_mark
from pitloom.core.project import ProjectMetadata

__all__ = [
    "RETIRED_FIELDS",
    "SBOM_FIELD_NAMES",
    "URLS",
    "held_project_provenance",
    "with_conflict_rules",
]

#: The fields Pitloom writes no entry for: no element of the SBOM holds
#: their value, on any element (a dataset's keywords are not written
#: either). A merge drops them from a merged comment line too.
RETIRED_FIELDS: Final = frozenset({"readme", "keywords", "requires_python"})
#: A reader's field of the URL table; written per part
#: (:func:`~pitloom.core.field_origin.project_url_field`).
URLS: Final = "urls"
#: A reader's field name -> the SBOM's (a name is singular).
SBOM_FIELD_NAMES: Final = {
    "authors": "author",
    "dependencies": DEPENDENCY,
    "locked_dependencies": "locked_dependency",
}


def _held(field: str, metadata: ProjectMetadata, package: spdx3.Element) -> bool:
    """Whether *package*, the main package of *metadata*, holds a value
    for *field* (a field of a reader's name): ``False`` for a field no
    element holds, a version or description it has not, and authors with
    neither a name nor an address (no ``originatedBy``)."""
    if field in RETIRED_FIELDS:
        return False
    if field == "version":
        return bool(getattr(package, "software_packageVersion", None))
    if field == "description":
        return bool(getattr(package, "description", None))
    if field == "authors":
        return holds_originator(metadata)
    return True


def _url_entries(entry: str, labels: frozenset[str]) -> dict[str, str]:
    """The entries of the URL labels *labels* among the claims of *entry*,
    the ``urls`` entry, each on its own (``project_url.<label>``).

    Raises:
        pitloom.core.internal_error.InternalError: *entry* keeps no claims
            (every project reader writes the URL table as a
            :class:`~pitloom.core.claim.ClaimEntry`).
    """
    if not isinstance(entry, ce.ClaimEntry):
        raise InternalError("a urls entry with no claims")
    used = {project_url_field(label) for label in labels}
    return {
        c.field: claims_entry(kept_agrees(c)) for c in entry.claims if c.field in used
    }


def _merkle_root_entry() -> str:
    """The ``verified_using`` entry of a main package: the root Pitloom
    computed over the digests of its files, each measured
    (:func:`~pitloom.assemble.spdx3._document_main_package.build_main_package`
    writes no other); no source, as it was read from no one file."""
    return claims_entry(
        cm.Claim(
            field=VERIFIED_USING_FIELD,
            asserter=cm.SBOM_TOOL,
            method=cm.DERIVED,
            technique=TECHNIQUE_MERKLE_ROOT,
            basis=cm.MEASURED,
        )
    )


def with_conflict_rules(
    entries: dict[str, str],
    metadata: ProjectMetadata,
    licence: cm.ConflictRecord | None = None,
) -> dict[str, str]:
    """*entries*, the main package's by the SBOM's field name, each of a
    field *metadata* has a conflict of with the rule its value was kept by
    (:func:`~pitloom.assemble.spdx3._conflict_written.with_rule`), as its
    conflict record says it. That of its *licence* is made of all that the
    package's sources say, not of a conflict *metadata* holds."""
    ruled = dict(entries)
    if licence is not None and cm.LICENSE_FIELD in ruled:
        ruled[cm.LICENSE_FIELD] = with_rule(ruled[cm.LICENSE_FIELD], licence)
    for name, conflicts in metadata.field_conflicts.items():
        if name == cm.LICENSE_FIELD:
            continue
        field = SBOM_FIELD_NAMES.get(name, name)
        for conflict in conflicts:
            record = written_record(conflict, field)
            if record is not None and field in ruled:
                ruled[field] = with_rule(ruled[field], record)
    return ruled


def held_project_provenance(
    metadata: ProjectMetadata, package: spdx3.Element
) -> dict[str, str]:
    """The entries of *metadata*'s provenance that *package*, its main
    package, holds a value for, each under the SBOM's name of its field;
    the URL table per used part; the name ``unknown`` an archive reader
    left for a project that states none marked ``stand-in-name``; its hash,
    when it has one, as :func:`_merkle_root_entry`. Every other entry (a
    licence, the dependencies) as it is.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`_url_entries`.
    """
    held: dict[str, str] = {}
    for field, entry in metadata.provenance.items():
        if field == URLS:
            located = getattr(package, "software_downloadLocation", None)
            used = used_url_labels(metadata.urls, located)
            held.update(_url_entries(entry, used))
        elif _held(field, metadata, package):
            held[SBOM_FIELD_NAMES.get(field, field)] = entry
    if getattr(package, "verifiedUsing", None):
        held[VERIFIED_USING_FIELD] = _merkle_root_entry()
    if metadata.name == UNKNOWN_NAME and "name" not in metadata.provenance:
        mark = cm.StandIn(field="name", technique=cm.STAND_IN_NAME, value=UNKNOWN_NAME)
        held = {"name": stand_in_mark(mark), **held}
    return held
