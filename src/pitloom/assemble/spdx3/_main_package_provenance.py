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
names each field as the SBOM does (singular: ``author``, ``project_url``,
the last proposed), and marks a name Pitloom made up as a stand-in.

See also: :mod:`pitloom.assemble.spdx3._document_main_package` (the
values) and :mod:`pitloom.assemble.spdx3._main_authors` (the authors).
"""

from __future__ import annotations

from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._document_main_package import used_url_labels
from pitloom.assemble.spdx3._main_authors import holds_originator
from pitloom.core import claim as cm
from pitloom.core.document import UNKNOWN_NAME
from pitloom.core.field_origin import project_url_field
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claims_entry, stand_in_mark
from pitloom.core.project import ProjectMetadata

__all__ = ["UNHELD_PROJECT_FIELDS", "held_project_provenance"]

#: The fields a project reader records that no element of the SBOM holds:
#: their entries are not written (ruled 2026-12-08, Q8 point 2).
UNHELD_PROJECT_FIELDS: Final = frozenset({"readme", "keywords", "requires_python"})
#: A reader's field of the URL table; written per part
#: (:func:`~pitloom.core.field_origin.project_url_field`).
_URLS: Final = "urls"
#: A reader's field name -> the SBOM's (a name is singular).
_SBOM_NAMES: Final = {"authors": "author"}


def _held(field: str, metadata: ProjectMetadata, package: spdx3.Element) -> bool:
    """Whether *package*, the main package of *metadata*, holds a value
    for *field* (a field of a reader's name): ``False`` for a field no
    element holds, a version or description it has not, and authors with
    neither a name nor an address (no ``originatedBy``)."""
    if field in UNHELD_PROJECT_FIELDS:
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
    if not isinstance(entry, cm.ClaimEntry):
        raise InternalError("a urls entry with no claims")
    used = {project_url_field(label) for label in labels}
    return {c.field: claims_entry(c) for c in entry.claims if c.field in used}


def held_project_provenance(
    metadata: ProjectMetadata, package: spdx3.Element
) -> dict[str, str]:
    """The entries of *metadata*'s provenance that *package*, its main
    package, holds a value for, each under the SBOM's name of its field;
    the URL table per used part; the name ``unknown`` an archive reader
    left for a project that states none marked ``stand-in-name``. Every
    other entry (a licence, the dependencies) as it is.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`_url_entries`.
    """
    held: dict[str, str] = {}
    for field, entry in metadata.provenance.items():
        if field == _URLS:
            held.update(_url_entries(entry, used_url_labels(metadata.urls)))
        elif _held(field, metadata, package):
            held[_SBOM_NAMES.get(field, field)] = entry
    if metadata.name == UNKNOWN_NAME and "name" not in metadata.provenance:
        mark = cm.StandIn(field="name", technique=cm.STAND_IN_NAME, value=UNKNOWN_NAME)
        held = {"name": stand_in_mark(mark), **held}
    return held
