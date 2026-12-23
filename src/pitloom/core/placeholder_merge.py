# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where two sources of one project's metadata are merged, the first
winning (:func:`pitloom.core.project.merge_project_metadata`): a licence
the first states empty, or a licence or a URL label it states only as a
placeholder, takes the second's (value-strength.md, rules 1 and 2).
Authors need no step here: a list of placeholders only is no statement,
so its reader records no provenance and the merge fills it
(:func:`pitloom.extract.authors.states_authors`).

See also: :mod:`pitloom.core.url_table` (the URL rule),
:mod:`pitloom.core.value_strength` (the classes).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pitloom.core.url_table import filled_urls
from pitloom.core.value_strength import gives_way_to, strength_of

if TYPE_CHECKING:
    from pitloom.core.project import ProjectMetadata

__all__ = ["prefer_claims"]


def prefer_claims(
    merged: ProjectMetadata, primary: ProjectMetadata, secondary: ProjectMetadata
) -> None:
    """On *merged*, *primary* merged over *secondary*: *primary*'s licence
    stated empty or blank (absent, rule 1) or as a placeholder gives way to
    the one *secondary* states (a placeholder only to a real or none one),
    with its provenance (a concluded licence *primary* leaves unstated is
    *secondary*'s already), and each URL label it states empty or as a
    placeholder takes *secondary*'s
    (:func:`~pitloom.core.url_table.filled_urls`)."""
    held, other = primary.license_name, secondary.license_name
    absent = strength_of("licence", held) is None
    if gives_way_to("licence", held, other) or (
        absent and strength_of("licence", other) is not None
    ):
        merged.license_name = secondary.license_name
        merged.provenance.pop("license", None)
        if "license" in secondary.provenance:
            merged.provenance["license"] = secondary.provenance["license"]
    filled = filled_urls(
        primary.urls,
        primary.provenance.get("urls"),
        secondary.urls,
        secondary.provenance.get("urls"),
    )
    if filled is not None:
        merged.urls, merged.provenance["urls"] = filled
