# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance record of a downloaded archive: where it came from, the
digest measured from its bytes and the one the index declared, how it was
chosen and the release's status.

SPDX 3 has no property for "this package's archive was obtained from URL X,
digest Y verified against a declared source, chosen because Z" (gap FG-15),
so these facts are one ``field -> provenance string`` map, which
:func:`~pitloom.assemble.spdx3.provenance.emit_provenance` writes on the main
package as every other provenance record is (an Annotation, a comment or
both, as the provenance settings say). Each entry is a typed claim: the
two digests in the claim form
(:func:`~pitloom.core.legacy_entry.claim_entry`), the others as today's
string (:func:`~pitloom.core.legacy_entry.legacy_claim_entry`). Both
printers sanitise each value, so text from the index (a file name, a yank
reason, a URL) cannot add a segment.

See also: :class:`pitloom.core.acquisition.Acquisition` (the record) and
:func:`pitloom.assemble.generate_pypi_sbom` (which sets it).
"""

from __future__ import annotations

import dataclasses
from typing import Final

from pitloom.core import claim
from pitloom.core.acquisition import Acquisition
from pitloom.core.legacy_entry import (
    NO_FIELD,
    PLAIN_FORM,
    LegacyForm,
    LegacySource,
    claim_entry,
    legacy_claim_entry,
)
from pitloom.core.provenance import provenance_segment

__all__ = [
    "DOWNLOADED_FILE_SOURCE",
    "LATEST_RELEASE_METHOD",
    "WHEEL_FILENAME_SOURCE",
    "acquisition_provenance",
]

#: The ``Source`` of the digest measured from the bytes downloaded.
DOWNLOADED_FILE_SOURCE = "downloaded file"
#: The ``Source`` of a wheel's tags: its file name.
WHEEL_FILENAME_SOURCE = "wheel filename"
#: The ``Method`` of a version picked because the URL named none.
LATEST_RELEASE_METHOD = "latest-release"


#: Entries written with no ``Field``, whatever the claim's location.
_NO_FIELD_FORM: Final = LegacyForm(field=NO_FIELD)


def _project_page(acquisition: Acquisition) -> str:
    """The release page: an address Pitloom composes from the project's
    name and the release."""
    page = claim.Claim(
        field="project_url",
        source=claim.SourceRef(label=acquisition.index, kind=claim.KIND_REGISTRY),
        asserter=claim.SBOM_TOOL,
        method=claim.SYNTHESIZED,
        basis=claim.INFERRED,
        value=acquisition.project_url,
    )
    return legacy_claim_entry(page, PLAIN_FORM)


def _download_location(acquisition: Acquisition) -> str:
    """The URL the file was downloaded from, which the index's answer
    lists (its own record); today's entry names the index and the file."""
    location = claim.Claim(
        field="download_location",
        source=claim.SourceRef(label=acquisition.declared_by, kind=claim.KIND_REGISTRY),
        asserter=claim.OTHER_PARTY,
        basis=claim.DECLARED,
        value=acquisition.file_url,
    )
    old = LegacySource(acquisition.index, acquisition.filename)
    return legacy_claim_entry(location, LegacyForm(field=NO_FIELD, source=old))


def _release_version(acquisition: Acquisition) -> str:
    """The release as the index lists it (the uploader's version, relayed):
    the one the URL named (no ``Method``; ``Normalized-From`` the URL's
    spelling when it differs, which is no facet of the claim), or the
    index's latest (rule ``latest``, ``Method``
    :data:`LATEST_RELEASE_METHOD`)."""
    requested = acquisition.requested_version
    rule: str | None = None
    form = _NO_FIELD_FORM
    if requested is None:
        rule = claim.RULE_LATEST
        form = LegacyForm(method=LATEST_RELEASE_METHOD, field=NO_FIELD)
    release = claim.Claim(
        field="release_version",
        source=claim.SourceRef(
            label=acquisition.declared_by,
            kind=claim.KIND_REGISTRY,
            location="#/info/version",
        ),
        asserter=claim.ORIGINATOR,
        basis=claim.DECLARED,
        rule=rule,
        value=acquisition.version,
    )
    found = legacy_claim_entry(release, form)
    if requested is not None and requested != acquisition.version:
        found = provenance_segment(found, "Normalized-From", requested)
    return found


def _release_status(acquisition: Acquisition) -> str:
    """The release's status (the index's own record of a yank; a
    pre-release is read off the version), and the yank reason when the
    index gives one."""
    note: str | None = None
    if "yanked" in acquisition.status and acquisition.yanked_reason:
        note = acquisition.yanked_reason
    status = claim.Claim(
        field="release_status",
        source=claim.SourceRef(label=acquisition.declared_by, kind=claim.KIND_REGISTRY),
        asserter=claim.OTHER_PARTY,
        basis=claim.DECLARED,
        value=", ".join(acquisition.status),
        note=note,
    )
    return legacy_claim_entry(status, LegacyForm(note=note))


def _wheel_tags(acquisition: Acquisition) -> str:
    """A wheel's tags, parsed from its file name."""
    tags = claim.Claim(
        field="wheel_tags",
        source=claim.SourceRef(
            label=WHEEL_FILENAME_SOURCE,
            kind=claim.KIND_ARTIFACT_NAME,
            location="name",
            container=acquisition.filename,
        ),
        asserter=claim.ORIGINATOR,
        method=claim.PARSED,
        basis=claim.DECLARED,
        value=", ".join(acquisition.tags),
    )
    return legacy_claim_entry(tags, _NO_FIELD_FORM)


def _measured_digest(filename: str, value: str) -> str:
    """The SHA-256 Pitloom measured of the downloaded *filename*."""
    measured = claim.Claim(
        field="sha256",
        source=claim.SourceRef(
            label=DOWNLOADED_FILE_SOURCE,
            kind=claim.KIND_ARTIFACT_CONTENT,
            container=filename,
        ),
        asserter=claim.SBOM_TOOL,
        method=claim.DERIVED,
        technique=claim.TECHNIQUE_CONTENT_HASH,
        basis=claim.MEASURED,
        value=value,
    )
    return claim_entry(measured)


def _declared_digest(declared_by: str, filename: str, value: str) -> str:
    """The SHA-256 the index *declared_by* gives for *filename*: the
    registry computed it."""
    declared = claim.Claim(
        field="sha256_declared",
        source=claim.SourceRef(
            label=declared_by, kind=claim.KIND_REGISTRY, container=filename
        ),
        asserter=claim.OTHER_PARTY,
        basis=claim.DETECTED,
        value=value,
    )
    return claim_entry(declared)


def _wheel_choice(acquisition: Acquisition, skipped: int) -> str:
    """How the wheel was picked and how many other matching ones were not:
    Pitloom's own count over the index's file list."""
    picked = acquisition.chosen_by
    rule: str | None = None
    if picked == claim.RULE_RUNNING_ENVIRONMENT:
        rule = claim.RULE_RUNNING_ENVIRONMENT
    choice = claim.Claim(
        field="compatible_wheels_skipped",
        source=claim.SourceRef(label=acquisition.declared_by, kind=claim.KIND_REGISTRY),
        asserter=claim.SBOM_TOOL,
        method=claim.DERIVED,
        basis=claim.MEASURED,
        rule=rule,
        value=str(skipped),
    )
    if picked is None or rule is not None:
        return legacy_claim_entry(choice, LegacyForm(method=picked))
    # A pick word that names no rule (the record is format-neutral): the
    # word is written as given, with no rule on the claim.
    bare = legacy_claim_entry(dataclasses.replace(choice, value=None), PLAIN_FORM)
    return provenance_segment(
        provenance_segment(bare, "Method", picked), "Value", str(skipped)
    )


def acquisition_provenance(acquisition: Acquisition) -> dict[str, str]:
    """The provenance record of *acquisition*, one entry per fact, in a fixed
    order: the project page, the file and its URL, the SHA-256 measured from
    the bytes (a claim, basis ``measured``) and the one the index declared
    (a claim, basis ``detected``), the release as the index lists it (the one
    the URL named, or the latest),
    its status when it is a pre-release or yanked, a wheel's tags, and how
    many other compatible wheels were skipped (with how the pick was made)."""
    record = {
        "project_url": _project_page(acquisition),
        "download_location": _download_location(acquisition),
        "sha256": _measured_digest(acquisition.filename, acquisition.sha256),
        "sha256_declared": _declared_digest(
            acquisition.declared_by, acquisition.filename, acquisition.declared_sha256
        ),
        "release_version": _release_version(acquisition),
    }
    if acquisition.status:
        record["release_status"] = _release_status(acquisition)
    if acquisition.tags:
        record["wheel_tags"] = _wheel_tags(acquisition)
    if acquisition.compatible_skipped is not None:
        record["compatible_wheels_skipped"] = _wheel_choice(
            acquisition, acquisition.compatible_skipped
        )
    return record
